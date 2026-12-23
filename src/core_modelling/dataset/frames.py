"""Frames: what a stage works on, from the prepared panel (D-030, D-133, D-135).

`build_frames` takes the prepared panel (`panel.build_panel` in memory, or the saved model
input through `model_input.read_model_input`) and builds the stage's parts (`STAGE_PARTS`). EDA
gets the **snapshot**, the `eda.snapshot` period collected whole (every row after the analysis
filters: the keys, the supported candidates, the modelling tags, `eligible`, `target`, `split`),
and **`rows`**, the Spark frame of the eligible rows of the compared periods with the label kept in
the window only, never collected. Training reads the eligible rows with a known target; Evaluation
also scores the test part's null-target rows, for the drift reference only (its metrics read the
known targets). Training gets `train` alone, never a test or validation row (§4.4): the window's
train split, sampled when declared, with the client folds (`folds.py`, checked before the collect),
selected in Spark to the keys, the features, `target`, `split` and the fold columns; its meta
carries the window's population counts on every client, which Training checks against EDA's (D-088).
Evaluation gets `rows`, one Spark frame of the test split and every validation-period row (both
splits), scored inside Spark and never collected: `part` says which, and the strata and the `carry`
columns ride along for the stratified tables and the baselines without joining the features; its
meta's `eligible_rows` holds each period's eligible rows, which a `top_n` slice is a share of: every
eligible client, a null target included, since a list is cut before any target is known.
EDA's kinds come from
the Spark schema (`kinds.py`) and the unsupported columns are dropped before anything is
collected. The meta
also carries the D-088 population counts (only the frames hold the panel), from
`population_counts` over the periods `compared_periods` picks, and each column's
source. Every collect goes through `collect.collect_frame`.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.config import UseCaseConfig
from core_modelling.config.replay import NAME_FIX, check_resolved
from core_modelling.config.schema import column_baselines, snapshot_period
from core_modelling.dataset.collect import collect_frame
from core_modelling.dataset.folds import assign_folds, check_folds, fold_columns, fold_counts
from core_modelling.dataset.kinds import check_level_orders, detect_kinds
from core_modelling.dataset.model_input import read_model_input
from core_modelling.dataset.panel import build_panel
from core_modelling.dataset.split import sample_train
from core_modelling.environment import EnvironmentConfig
from core_modelling.periods import Period, label_by_period, period_spec
from core_modelling.sources import KEYS

STAGE_PARTS = {  # what each stage gets; the other `Frames` fields stay None
    "eda": ["snapshot", "rows"],
    "training": ["train"],  # never a test or validation row (§4.4)
    "evaluation": ["rows"],  # test and validation, in Spark
}
NULL_TARGETS = {  # what a modelling stage does with the eligible rows whose target is null
    "training": "dropped from the train frame",
    "evaluation": "scored in the test part for the drift reference only, never in a metric; "
    "dropped at the validation period",
}


@dataclass
class Frames:
    """What a stage works on: the pandas frames and the Spark `rows` (None when the stage
    doesn't get them, `STAGE_PARTS`), the log (join,
    eligibility, contract, compared-periods, null-target, sampling and collect entries, in
    order) and the meta (hashes, candidates, tags, lineage, the columns' sources, kinds, the
    unsupported columns, the snapshot period, the population counts, the sampling record, the
    fold counts, the collect measurements)."""

    snapshot: pd.DataFrame | None
    rows: DataFrame | None
    train: pd.DataFrame | None
    log: list[dict]
    meta: dict


def build_frames(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    spark: SparkSession,
    stage: str,
    features: list[str] | None = None,
    carry: list[str] | None = None,
) -> Frames:
    """The frames `stage` works on (`STAGE_PARTS`: `eda` the snapshot collected and `rows` left
    in Spark; `training` train collected; `evaluation` `rows` left in Spark), from the model
    input when the config names one, else built in memory with the same logs. `features` is the
    modelling stages' feature set, `resolve_features(ledger, resolved)`: their frames carry the
    keys, those features, `target`, `split` and the stage's own columns only; `eda` reads every
    candidate. `carry` is Evaluation's only: columns that ride along as the strata do (the
    single feature the model lacks, a baseline's column), never among the features."""
    _check_request(cfg, stage, features, carry)
    if cfg.data.model_input is None:
        panel, log, meta = build_panel(cfg, env, spark)
    else:
        panel, log, meta = read_model_input(cfg, env, spark)
    meta["column_sources"] = _column_sources(log, meta["candidates"], meta["lineage"])
    frames: dict = {}
    if stage == "eda":
        frames["snapshot"], frames["rows"] = _eda_frames(panel, cfg, env, log, meta)
    else:
        frames.update(_modelling_frames(panel, cfg, env, log, meta, features, stage, carry or []))
    meta["collect"] = [entry for entry in log if entry["step"] == "collect"]
    return Frames(
        snapshot=frames.get("snapshot"),
        rows=frames.get("rows"),
        train=frames.get("train"),
        log=log,
        meta=meta,
    )


def _check_request(
    cfg: UseCaseConfig, stage: str, features: list[str] | None, carry: list[str] | None
) -> None:
    """A stage the frames serve; `carry` for Evaluation only; `eda` without `features`; a
    modelling stage with a validation period and a non-empty `features` naming each feature
    once; for Training the resolved config and no held, excluded or declared baseline column
    (§4.6; Evaluation reads the features its model was trained on). Checked before the panel is
    built."""
    if stage not in STAGE_PARTS:
        raise ValueError(f"unknown stage {stage!r}; the frames serve {sorted(STAGE_PARTS)}")
    if carry is not None and stage != "evaluation":
        raise ValueError(
            f"`carry` is Evaluation's (the columns its baselines read); the {stage} frames "
            "carry none"
        )
    if stage == "eda":
        if features is not None:
            raise ValueError(
                "eda reads every candidate: build its frames without `features` (Training's and "
                "Evaluation's feature set)"
            )
        return
    if cfg.time.validation_period is None:
        raise ValueError(
            "time.validation_period is null: an EDA-only config; Training and Evaluation need it"
        )
    if features is None:
        raise ValueError(
            f"the {stage} frames need `features`: pass resolve_features(ledger, resolved)"
        )
    if not features:
        raise ValueError(
            f"`features` is empty: the {stage} frames need at least one; resolve_features(ledger, "
            "resolved) is empty when every candidate is excluded, held or unsupported"
        )
    if len(set(features)) != len(features):
        repeated = sorted({name for name in features if features.count(name) > 1})
        raise ValueError(
            f"`features` repeats {repeated}: pass each name once, as resolve_features(ledger, "
            "resolved) does"
        )
    if stage == "training":
        check_resolved(cfg, "build_frames for training")  # a loaded config's lists are empty
        out = {*cfg.features.held, *cfg.features.excluded, *column_baselines(cfg).values()}
        barred = [name for name in features if name in out]
        if barred:
            raise ValueError(
                f"`features` names {barred}, held, excluded or a declared baseline in the "
                "resolved config: Training is built without them; pass "
                "resolve_features(ledger, resolved)"
            )


def _column_sources(log: list[dict], candidates: list[str], lineage: list[str]) -> dict[str, str]:
    """Each candidate and lineage column → its source, from the join entries' `columns` under
    their read names (the read side's `rename` entry). The feature sources' entries come first,
    so a column is a target source's only when no feature source has it; the column-clash check
    makes it unique among the feature sources. A candidate in no entry fails loud; a lineage
    column in none (an upstream target's) has no source."""
    renamed = {old: new for e in log if e["step"] == "rename" for old, new in e["renamed"].items()}
    sources: dict[str, str] = {}
    for entry in (e for e in log if e["step"] == "join"):
        for column in entry["columns"]:
            sources.setdefault(renamed.get(column, column), entry["source"])
    missing = [name for name in candidates if name not in sources]
    if missing:
        raise ValueError(f"the candidates {missing} are in no source's join entry (`columns`)")
    return {name: sources[name] for name in [*candidates, *lineage] if name in sources}


def _eda_frames(
    panel: DataFrame, cfg: UseCaseConfig, env: EnvironmentConfig, log: list[dict], meta: dict
) -> tuple[pd.DataFrame, DataFrame]:
    """EDA's two frames from the prepared panel, the unsupported candidates and the
    baseline columns that are no candidate dropped from both:
    - the snapshot, collected: every panel row of the snapshot period with every remaining column;
    - `rows`, a lazy Spark plan the EDA stage persists for its passes: the eligible rows of the
      compared periods with `unit_id, period`, the supported candidates and `target` (null
      outside the window).

    The kinds, the unsupported columns, the snapshot period and the population counts join the
    meta, the compared periods' and the collect's entries the log. The contract has checked
    that every window period, the snapshot's among them, has eligible rows.
    """
    spec = period_spec(cfg)
    supported = _supported_candidates(panel, cfg, meta)
    panel = panel.drop(*meta["unsupported"], *meta["baselines"])
    available = sorted(row.period for row in panel.select("period").distinct().collect())
    snapshot_date = snapshot_period(cfg)
    meta["snapshot_period"] = spec.label(snapshot_date)
    periods = compared_periods(cfg, available)
    log.append(_compared_entry(periods, spec))
    snapshot, entry = collect_frame(panel.where(F.col("period") == snapshot_date), "snapshot", env)
    log.append(entry)
    compared = [period for group in periods.values() for period in group]
    label = F.when(
        F.col("period").isin(periods["window"]), F.col("target")
    )  # the window only (§4.4)
    rows = panel.where((F.col("eligible") == 1) & F.col("period").isin(compared)).select(
        *KEYS, *supported, label.alias("target")
    )
    meta["population"] = population_counts(panel, cfg, periods)
    return snapshot, rows


def _supported_candidates(panel: DataFrame, cfg: UseCaseConfig, meta: dict) -> list[str]:
    """The candidates of a supported kind, in order; the kinds (supported ones) and the
    unsupported columns (column → type) join the meta, printed. None supported fails loud."""
    kinds = detect_kinds(panel.schema, meta["candidates"], cfg.features.kinds)
    check_level_orders(cfg.features.order, kinds)
    unsupported = {
        name: panel.schema[name].dataType.simpleString()
        for name, kind in kinds.items()
        if kind == "unsupported"
    }
    supported = [name for name in meta["candidates"] if name not in unsupported]
    if not supported:
        raise ValueError(
            f"every candidate has an unsupported type ({unsupported}): EDA needs a numeric or "
            "categorical one; widen features.candidates or derive one upstream (features.kinds "
            "re-kinds numeric, string and boolean columns only)"
        )
    meta.update(kinds={name: kinds[name] for name in supported}, unsupported=unsupported)
    summary = ", ".join(
        f"{sum(k == kind for k in kinds.values())} {kind}" for kind in ("numeric", "categorical")
    )
    print(f"kinds: {summary}" + (f"; unsupported, dropped: {unsupported}" if unsupported else ""))
    return supported


def compared_periods(cfg: UseCaseConfig, available: list[date]) -> dict[str, list[date]]:
    """The periods EDA compares, by group, from the periods the panel holds: `window` (inside
    the observation window), `gap` (after it and before the validation period; none without
    one) and `latest` (the latest period after the validation period, or after the window when
    there is none; at most one); the validation period itself never appears."""
    spec, window = period_spec(cfg), cfg.time.observation_window
    index = {period: spec.index(period) for period in sorted(available)}
    first, last = spec.index(window.first), spec.index(window.last)
    v = cfg.time.validation_period
    bound = last if v is None else spec.index(v)
    after = [period for period, i in index.items() if i > bound]
    return {
        "window": [period for period, i in index.items() if first <= i <= last],
        "gap": [period for period, i in index.items() if last < i < bound],
        "latest": after[-1:],
    }


def _compared_entry(periods: dict, spec: Period) -> dict:
    """The `compared_periods` log entry, printed: the labels per group (`window`, `gap`,
    `latest`)."""
    labels = {group: [spec.label(period) for period in dates] for group, dates in periods.items()}
    shown = "; ".join(f"{group} {', '.join(names) or 'none'}" for group, names in labels.items())
    print(f"compared periods: {shown}")
    return {"step": "compared_periods", **labels}


def _modelling_frames(
    panel: DataFrame,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    log: list[dict],
    meta: dict,
    features: list[str],
    stage: str,
    carry: list[str],
) -> dict[str, pd.DataFrame | DataFrame]:
    """The modelling stage's part from the eligible rows (`_modelling_rows`): Training's
    `train` (`_training_frame`, a known target only), Evaluation's `rows` (`_evaluation_rows`,
    with `carry`). The null-target entry joins the log; Evaluation's meta gains
    `eligible_rows`, `{period label: eligible rows}` of the window's periods and the validation
    period over both splits, from the null-target pass's own count. It counts the rows with a
    null target on purpose: a `top_n` list is cut from every eligible client, whether or not
    its target is known yet. A feature that is no candidate
    of the panel, or a feature or stratum named like a further dealing's fold column, fails
    loud."""
    unknown = [name for name in features if name not in meta["candidates"]]
    if unknown:
        raise ValueError(
            f"features names {unknown}, which are not candidates of the panel (features."
            "candidates resolved over the sources' columns, minus the lineage and the framework's "
            "columns); pass resolve_features(ledger, resolved)"
        )
    # `part` and `cv_fold` are read as `source_<name>` (`HELPER_COLUMNS`); the further dealings'
    # columns depend on `training.fold_repeats`, so a source column may still carry one's name
    later = {name.lower() for name in fold_columns(cfg.training.fold_repeats)[1:]}
    clashing = [name for name in (*features, *cfg.strata.variables) if name.lower() in later]
    if clashing:
        raise ValueError(
            f"the features or strata {clashing} are named like a fold column of a further "
            f"dealing ({sorted(later)}, training.fold_repeats); rename the source column upstream"
        )
    kinds = detect_kinds(panel.schema, meta["candidates"], cfg.features.kinds)
    meta["kinds"] = {name: kinds[name] for name in features}  # the panel's, for Training's gate
    modelling, null_log, eligible_rows = _modelling_rows(panel, cfg, stage)
    log.append(null_log)
    if stage == "training":
        meta["population"] = _window_population(panel, cfg)
        known = modelling.where(F.col("target").isNotNull())
        return {"train": _training_frame(known, cfg, env, log, meta, features)}
    meta["eligible_rows"] = eligible_rows
    return {"rows": _evaluation_rows(modelling, cfg, meta, features, carry)}


def population_counts(
    panel: DataFrame, cfg: UseCaseConfig, periods: dict[str, list[date]]
) -> pd.DataFrame:
    """The D-088 counts on the panel after the analysis filters, before any sample, collected:
    one row per compared period, `period` (its label), `rows`, `eligible_rows`, `known_target`,
    `positive_rows`. The labelled counts cover the eligible rows of the window periods only, null
    elsewhere (N10: a row with a null target is in `eligible_rows` and out of `known_target`).
    Positive is a non-zero label, for a flag and an amount alike. A unit has one row per period
    (`read_keyed_source` refuses a repeated key), so a count of rows is a count of units."""
    compared = [period for group in periods.values() for period in group]
    eligible = F.col("eligible") == 1
    label = F.when(eligible & F.col("period").isin(periods["window"]), F.col("target"))
    table = (
        panel.where(F.col("period").isin(compared))
        .groupBy("period")
        .agg(
            F.count(F.lit(1)).alias("rows"),
            F.count(F.when(eligible, True)).alias("eligible_rows"),
            F.count(label).alias("known_target"),
            F.count(F.when(label != 0, True)).alias("positive_rows"),
        )
        .orderBy("period")
        .toPandas()
    )
    labelled = ["known_target", "positive_rows"]
    in_window = table["period"].isin(periods["window"])
    table[labelled] = table[labelled].where(in_window).astype("Int64")  # 3042, never 3042.0
    table["period"] = table["period"].map(period_spec(cfg).label)
    return table


def _window_population(panel: DataFrame, cfg: UseCaseConfig) -> pd.DataFrame:
    """The D-088 counts of the window's periods on every client of the panel, before the client
    split and any sampling (`population_counts`, one row per window period):
    what Training compares with the counts EDA stored, so a panel that changed under an
    unchanged data definition is refused (training.md → "The gate")."""
    spec, window = period_spec(cfg), cfg.time.observation_window
    indices = range(spec.index(window.first), spec.index(window.last) + 1)
    return population_counts(panel, cfg, {"window": [spec.from_index(i) for i in indices]})


def _training_frame(
    modelling: DataFrame,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    log: list[dict],
    meta: dict,
    features: list[str],
) -> pd.DataFrame:
    """Training's `train`, collected: one row per unit and period of the window's train split,
    sampled when declared, with the columns `unit_id, period`, `features`, `target`, `split` and
    the fold columns (`assign_folds`, on the rows as sampled, so the trained rows are what is
    balanced). The fold counts are checked (`check_folds`) before the collect. The sampling and
    collect entries join the log, the sampling record and the fold counts the meta."""
    # the sampling and the folds that follow draw on the keys and `target`, all kept, so the
    # select changes no row
    train = _window(modelling, cfg).where("split = 'train'")
    train, record = sample_train(train.select(*KEYS, *features, "target", "split"), cfg)
    log.append(record)
    meta["sampling"] = record
    train = assign_folds(train, cfg)
    meta["folds"] = fold_counts(train, cfg)
    check_folds(meta["folds"])
    known = int(meta["folds"].loc[meta["folds"]["dealing"] == 1, "rows"].sum())  # each row once
    frame, entry = collect_frame(train, "train", env, rows=known)
    log.append(entry)
    return frame


def _evaluation_rows(
    modelling: DataFrame, cfg: UseCaseConfig, meta: dict, features: list[str], carry: list[str]
) -> DataFrame:
    """Evaluation's `rows`, a lazy Spark frame never collected: one row per unit, period and
    part, the window's test split (`part` `test`, a null target included: its scores describe
    the population the drift reference holds, and no metric reads them) then every row of the
    validation period with a known target, both splits (`part` `validation`), with the columns
    `unit_id, period, part`, `features`, the strata and then `carry` not among them (each
    once), `target`, `split`. The strata and
    `carry` ride along for the stratified tables and the baselines and never join `features`; a
    stratum that is no candidate fails loud, and so does a carried column that is neither one
    nor a declared baseline column of the panel (`meta["baselines"]`). No modelling tag: every row
    is eligible, so each is 1."""
    candidates = meta["candidates"]
    for setting, names, riding_columns in (
        ("strata.variables", cfg.strata.variables, candidates),
        ("carry", carry, [*candidates, *meta["baselines"]]),
    ):
        unknown = [name for name in names if name not in riding_columns]
        if unknown:
            raise ValueError(
                f"{setting} names {unknown}, which are not candidates of the panel; a column "
                f"riding along is a candidate column (a lineage or framework column is none). "
                f"{NAME_FIX}"
            )
    test = _window(modelling, cfg).where("split = 'test'").withColumn("part", F.lit("test"))
    validation = modelling.where(
        (F.col("period") == cfg.time.validation_period) & F.col("target").isNotNull()
    )
    validation = validation.withColumn("part", F.lit("validation"))
    along = dict.fromkeys([*cfg.strata.variables, *carry])  # each once, in order
    riding = [name for name in along if name not in features]
    columns = [*KEYS, "part", *features, *riding, "target", "split"]
    return test.unionByName(validation).select(*columns)


def _window(panel: DataFrame, cfg: UseCaseConfig) -> DataFrame:
    """The panel's rows in the observation window."""
    window = cfg.time.observation_window
    return panel.where(F.col("period").between(window.first, window.last))


def _modelling_rows(
    panel: DataFrame, cfg: UseCaseConfig, stage: str
) -> tuple[DataFrame, dict, dict[str, int]]:
    """The eligible rows, a null target included, in the window and, for Evaluation, at the
    validation period only (the panel carries labels beyond them, which no fit may see, §4.4);
    the share of eligible rows with a null target, per period, logged and printed with what the
    `stage` does with them (`NULL_TARGETS`); and from the same pass the eligible rows per period
    label, null targets included."""
    eligible = panel.where(F.col("eligible") == 1)
    window, spec = cfg.time.observation_window, period_spec(cfg)
    periods = F.col("period").between(window.first, window.last)
    if stage == "evaluation":
        periods |= F.col("period") == cfg.time.validation_period
    eligible = eligible.where(periods)
    counts = (
        eligible.groupBy("period")
        .agg(
            (1 - F.count("target") / F.count(F.lit(1))).alias("null_share"),
            F.count(F.lit(1)).alias("eligible_rows"),
        )
        .orderBy("period")
        .collect()
    )
    shares = label_by_period(counts, "null_share", spec)
    print(f"null targets {NULL_TARGETS[stage]}, per period: "
          + ", ".join(f"{p} {s:.1%}" for p, s in shares.items()))  # fmt: skip
    entry = {"step": "null_target", "share": shares}
    population = label_by_period(counts, "eligible_rows", spec)
    return eligible, entry, population
