"""Target Factory: the target at each unit and period, from the unit's later periods (§4.1).

The target source (`data.sources.targets`, else the spine) is read keyed
(`sources.read_keyed_source`) and checked before any target is built: the target column exists
and its type and values suit the task (`TASK_SPECS`), and the source has every period from the
observation window's first to the last labelled period (`last_labelled_period`), + w for a
target built here. With `data.target.rule` set, the task's rule compares the value at t with the
forward window t+1 … t+w of the same unit (`build_targets`). A NaN in the target column is no
label, like a null: it is read as a null once, before the task's column check, so the rule, the
checks and every later `target is not null` filter hold on both routes, and its count is logged
and printed with a pointer upstream (`CLAUDE.md` §3: shown, never repaired). Without a rule, the
upstream `column` is the target, refused without a known label in the last labelled period; a
last known label elsewhere than w periods before the source's end is a warning, and a source too
short for that check is said to be. The target column is cast once, after its check, to the
task's `target_type`. Targets are built over every row of the source,
lazily in Spark, so every period with a complete window carries its label; the dataset selects
the eligible rows and joins them (docs/components/target_factory.md). The lineage, the columns
the target was built from, is excluded from the candidates (T12). `run_target_factory` reads the
source once and prints and returns a `TargetSummary`.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, FloatType

from core_modelling.config import UseCaseConfig
from core_modelling.environment import EnvironmentConfig
from core_modelling.periods import period_spec
from core_modelling.sources import KEYS, check_periods_covered, read_keyed_source, source_name
from core_modelling.tasks import TASK_SPECS


def build_targets(source: DataFrame, cfg: UseCaseConfig) -> DataFrame:
    """The target of every row of a keyed source by the task's rule over the unit's forward
    window t+1 … t+w, lazily: one row per source row, exactly `unit_id, period, target,
    null_in_window`.

    The window counts periods by the period spec's index (a month, a week or a day, never
    `add_months`, T19), never holds the current period (T8) and takes `w` from config only (T13).
    `target` is null wherever the unit lacks any of the w periods (the panel edge, a leaver, a
    gap; D-029 (c)); a null value follows SQL semantics (never an event; a null target when
    nothing can be compared) and is the source's business to fill. `null_in_window` says whether
    the raw column held a null at t or in the window, null where the window is incomplete, so its
    average is the share among complete windows.
    """
    rule, column = cfg.data.target.rule, cfg.data.target.column
    rules = TASK_SPECS[cfg.task]["target_rules"]
    w = cfg.time.target_window
    # Consecutive periods as consecutive integers: a period the unit has no row for is a gap,
    # never skipped.
    period_index = period_spec(cfg).spark_index(F.col("period"))
    forward = Window.partitionBy("unit_id").orderBy(period_index).rangeBetween(1, w)
    value = F.col(column)
    complete = F.count(F.lit(1)).over(forward) == w  # rows: a leaver or a gap gives null
    target = F.when(complete, rules[rule](value, forward))
    known_in_window = F.count(value).over(forward)
    null_in_window = F.when(complete, value.isNull() | (known_in_window < w))
    return source.select(
        "unit_id", "period", target.alias("target"), null_in_window.alias("null_in_window")
    )


def _check_target_column(source: DataFrame, cfg: UseCaseConfig, name: str, log: dict) -> DataFrame:
    """The source with its target column checked: the column is in the source, its NaN are read
    as nulls (`_read_nan_as_null`), the task can read what remains (a 0/1 flag, an amount), and it
    is cast to the task's type: a decimal would reach the logs and the metrics as `Decimal`s."""
    column = cfg.data.target.column
    if column not in source.columns:
        raise ValueError(
            f"target source {name!r} has no target column {column!r}; its columns: "
            f"{source.columns} (a source column named like a key is read as `source_<name>`)"
        )
    source = _read_nan_as_null(source, cfg, name, log)
    spec = TASK_SPECS[cfg.task]
    spec["check_target_column"](source, column, name)
    return source.withColumn(column, F.col(column).cast(spec["target_type"]))


def _read_nan_as_null(source: DataFrame, cfg: UseCaseConfig, name: str, log: dict) -> DataFrame:
    """The source with a NaN in a float or double target column read as a null (no label, like a
    null): when there is any, their count goes to the source's `log` as `nan_as_null` and is
    printed with its share of the rows; without one, or in another column type (which holds no
    NaN), the source comes back as it is."""
    column = cfg.data.target.column
    if not isinstance(source.schema[column].dataType, FloatType | DoubleType):
        return source
    value = F.col(column)
    nan_rows, rows = source.agg(F.count(F.when(F.isnan(value), True)), F.count(F.lit(1))).first()
    if not nan_rows:
        return source
    log["nan_as_null"] = nan_rows
    print(
        f"source {name!r}: {nan_rows:,} of {rows:,} rows hold NaN in the target column "
        f"{column!r} ({nan_rows / rows:.2%}), read as no label like a null; a missing value "
        "should be null upstream, where the source is written"
    )
    return source.withColumn(column, F.when(~F.isnan(value), value))


def _check_upstream_labels(source: DataFrame, cfg: UseCaseConfig, log: dict) -> None:
    """An upstream target has a known label in the last labelled period, else it is refused; the
    last period with one joins the source's `log` as `last_known`. When the source reaches that
    period + w, its last w periods are compared with the window (`_note_upstream_tail`); one that
    ends earlier holds nothing to tell a matured label from one filled too early, a warning
    printed and kept as `upstream_tail` too."""
    spec, column = period_spec(cfg), cfg.data.target.column
    rows = source.where(F.col(column).isNotNull()).select("period").distinct().collect()
    known = {spec.index(row.period) for row in rows}
    last, field = last_labelled_period(cfg)
    if spec.index(last) not in known:
        raise ValueError(
            f"upstream target {column!r} of {log['source']!r} has no known label in "
            f"{spec.label(last)} ({field}): upstream has not labelled it yet, or its window is "
            f"longer than time.target_window ({cfg.time.target_window})"
        )
    log["last_known"] = spec.from_index(max(known))
    end = log["periods"][-1]
    matured = spec.from_index(spec.index(last) + cfg.time.target_window)
    if spec.index(end) >= spec.index(matured):
        _note_upstream_tail(cfg, log)
        return
    log["upstream_tail"] = (
        f"upstream target {column!r} of {log['source']!r}: the source ends at {spec.label(end)}, "
        f"before {spec.label(matured)} ({field} + target_window): whether its labels had matured "
        "cannot be checked"
    )
    print(f"warning: {log['upstream_tail']}")


def _note_upstream_tail(cfg: UseCaseConfig, log: dict) -> None:
    """A warning, printed and kept in the source's `log` as `upstream_tail`, when an upstream
    target's last known label is not in the period w before the source's end, the last one where
    a target over t+1 … t+w is known: a later one may be immature (§4.1), an earlier one may mean
    a longer window, whose training labels would reach into the validation period's (§4.2)."""
    spec, w = period_spec(cfg), cfg.time.target_window
    expected = spec.from_index(spec.index(log["periods"][-1]) - w)
    if log["last_known"] == expected:
        return
    if log["last_known"] > expected:
        cause = "upstream fills immature labels, or uses a shorter window"
    else:
        cause = "the labels lag the source, or upstream uses a longer window"
    log["upstream_tail"] = (
        f"upstream target {cfg.data.target.column!r} of {log['source']!r} has its last known "
        f"label in {spec.label(log['last_known'])}; with time.target_window {w} and a source "
        f"ending at {spec.label(log['periods'][-1])} it should be {spec.label(expected)}: {cause}"
    )
    print(f"warning: {log['upstream_tail']}")


def last_labelled_period(cfg: UseCaseConfig) -> tuple[date, str]:
    """The last period whose labels the config needs, with its field: the validation period, or
    the window's last period in an EDA-only config (`time.validation_period` null)."""
    if cfg.time.validation_period is None:
        return cfg.time.observation_window.last, "time.observation_window.last"
    return cfg.time.validation_period, "time.validation_period"


def _read_target_source(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, dict]:
    """The target source (the spine when `targets` is omitted), keyed and checked: the
    target column readable by the task, its NaN read as null, every period up to the last
    labelled period (+ w under a rule), and an upstream target's labels; with the source's log."""
    _check_target_names(cfg)
    sources = cfg.data.sources
    # without a target source, the first feature source (the spine, D-129)
    entry = sources.features[0] if sources.targets is None else sources.targets
    source, log = read_keyed_source(cfg, entry, env, spark)
    source = _check_target_column(source, cfg, source_name(entry), log)
    spec, first = period_spec(cfg), cfg.time.observation_window.first
    last, field = last_labelled_period(cfg)
    if cfg.data.target.rule is None:  # the labels are ready: no later period is read
        check_periods_covered(log, first, last, "target source", field, spec)
        _check_upstream_labels(source, cfg, log)
        return source, log
    # Every period up to the last labelled period + w: a gap nulls the w targets before it, a
    # source ending earlier leaves its labels immature (one unbroken range; real panels have it).
    matured = spec.from_index(spec.index(last) + cfg.time.target_window)
    check_periods_covered(log, first, matured, "target source", f"{field} + target_window", spec)
    return source, log


def _targets_from(source: DataFrame, cfg: UseCaseConfig) -> DataFrame:
    """The targets of a read target source: built by the rule, or the upstream column as is."""
    if cfg.data.target.rule is not None:
        return build_targets(source, cfg)
    column = F.col(cfg.data.target.column)
    unknown = F.lit(None).cast("boolean").alias("null_in_window")  # upstream built it
    return source.select("unit_id", "period", column.alias("target"), unknown)


def load_targets(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, dict]:
    """The targets of the target source (the spine when `targets` is omitted), lazily,
    one row per source row (`unit_id, period, target, null_in_window`): built by the rule, or the
    upstream column with `null_in_window` null; with the source's log."""
    source, log = _read_target_source(cfg, env, spark)
    return _targets_from(source, cfg), log


def target_lineage(cfg: UseCaseConfig) -> list[str]:
    """The columns the target is built from, excluded from the candidates: `column`, then the
    config's `lineage`, without repeats."""
    _check_target_names(cfg)
    return list(dict.fromkeys([cfg.data.target.column, *cfg.data.target.lineage]))


def _check_target_names(cfg: UseCaseConfig) -> None:
    """`data.target` names no key: a source column of that name is read as `source_<name>`, and
    a lineage entry naming the key would leave that column a candidate (§4.6)."""
    for name in (cfg.data.target.column, *cfg.data.target.lineage):
        if name in KEYS:
            raise ValueError(
                f"data.target names {name!r}, a key; a source column named {name!r} is read as "
                f"'source_{name}': name it so"
            )


@dataclass(frozen=True)
class TargetSummary:
    """What `run_target_factory` returns: the per-period target summary and the occurrences per
    period, the events in the target column itself up to the window's last period + w (None for
    an upstream target, decided before anything runs)."""

    per_period: pd.DataFrame
    occurrences: pd.DataFrame | None


def run_target_factory(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> TargetSummary:
    """The task's target summary over every period of the target source and, for a built target,
    the occurrences per period, printed and returned; writes nothing (the model input is saved
    by `save_model_input`)."""
    source, log = _read_target_source(cfg, env, spark)
    spec = TASK_SPECS[cfg.task]
    per_period = spec["summarise_targets"](_targets_from(source, cfg), cfg)
    print(
        f"the targets of every row of {log['source']}, null where the forward window is "
        "incomplete; label columns up to the observation window's last period, the all row's "
        "over the window's periods; before eligibility, which the dataset applies; "
        "null_value_share: rows whose window held a null in the target column, among the "
        "complete windows (unknown for an upstream target)"
    )
    print(per_period.to_string(index=False))
    if cfg.data.target.rule is None:
        # The upstream column is the label, not the event column it was built from: its
        # positives are the summary's, and over the whole span they would show later labels.
        print("occurrences per period: not available for an upstream target")
        return TargetSummary(per_period, None)
    occurrences = spec["summarise_occurrences"](source, cfg)
    print(
        f"the occurrences per period of {cfg.data.target.column} in {log['source']}, before "
        "eligibility: the events themselves, null after the window's last period + w, where "
        "they are later labels' outcomes"
    )
    print(occurrences.to_string(index=False))
    return TargetSummary(per_period, occurrences)
