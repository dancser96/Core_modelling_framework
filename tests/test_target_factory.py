"""Target Factory: the forward window, the null rules, the source checks and the oracle (§4.1).

Hand-made monthly panels check each rule period by period: the window is t+1 … t+w (t never in
it, T8), w comes from config (T13), the rule compares the value at t with the window's values, a
null is ignored unless nothing can be compared (SQL semantics), and the target is null where the
unit lacks a period of the window (the panel edge, a leaver, a gap). A weekly and a daily panel
with explicit dates check that the window counts the config's period, a missing one a gap.
Hand-made sources written to parquet check what `load_targets` refuses: a target column of the
wrong type or values, and periods missing from the target source; and that a NaN in the target
column is no label, like a null, on both tasks and both routes; an upstream target needs a known
label in the last labelled period, and a decimal one is read as the task's type.
On the unit preset, the built flag targets equal the oracle's `realised_target` on the rows the
oracle deems eligible, nulls included, and the conversions per period its acquisitions. The
summary shows the labels up to the window's last period, the `all` row's over the window.
"""

import calendar
import io
import re
from collections.abc import Callable
from contextlib import redirect_stdout
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.config import UseCaseConfig
from core_modelling.environment import EnvironmentConfig
from core_modelling.periods import period_spec
from core_modelling.target_factory import (
    TargetSummary,
    build_targets,
    load_targets,
    run_target_factory,
    target_lineage,
)
from core_modelling.tasks import TASK_SPECS
from synthetic.truth.oracle import realised_target

MISSING = "no row"  # the unit has no row that period
NAN = float("nan")
FIRST = (2024, 11)  # hand-made panels start here, so they cross a year end
# With w = 3, the hand-made target source must have FIRST … 2025-06: eight months.
SHORT_TIME = {
    "observation_window": {"first": date(2024, 11, 1), "last": date(2024, 12, 1)},
    "validation_period": date(2025, 3, 1),
}
UPSTREAM_TRAP = "cc_acquire_next_3_months_flag_trap_upstream_target"  # null in the last 3 months
TARGET_COLUMNS = ["unit_id", "period", "target", "null_in_window"]
# Explicit dates for the weekly and the daily window, crossing a year end: the third period
# (W02, 01-01) is the gap.
WEEKS = [date(2024, 12, 29), date(2025, 1, 5), date(2025, 1, 12), date(2025, 1, 19)]  # Sundays
DAYS = [date(2024, 12, 30), date(2024, 12, 31), date(2025, 1, 1), date(2025, 1, 2)]


def _month(position: int) -> date:
    """The last day of the month `position` months after `FIRST`."""
    year, month = divmod(FIRST[0] * 12 + FIRST[1] - 1 + position, 12)
    return date(year, month + 1, calendar.monthrange(year, month + 1)[1])


def _position(month: date) -> int:
    """How many months `month` is after `FIRST`."""
    return month.year * 12 + month.month - (FIRST[0] * 12 + FIRST[1])


def _panel(spark: SparkSession, values: dict[str, list], column_type: str = "int") -> DataFrame:
    """A keyed frame: each unit's `value` from `FIRST` on, month by month (`MISSING`: no row)."""
    rows = [
        (unit, _month(position), value)
        for unit, series in values.items()
        for position, value in enumerate(series)
        if value != MISSING
    ]
    return spark.createDataFrame(rows, f"unit_id string, period date, value {column_type}")


def _targets(targets: DataFrame, column: str = "target") -> dict[str, list]:
    """The built `column` laid out like `_panel`'s input: per unit, month by month."""
    rows = targets.collect()
    length = max(_position(row.period) for row in rows) + 1
    out = {}
    for row in rows:
        out.setdefault(row.unit_id, [MISSING] * length)[_position(row.period)] = row[column]
    return {unit: _trim(series) for unit, series in out.items()}


def _trim(series: list) -> list:
    """`series` without its trailing `MISSING` months (a unit that left early)."""
    while series and series[-1] == MISSING:
        series = series[:-1]
    return series


def _variant(
    cfg: UseCaseConfig,
    task: str = "binary",
    w: int = 3,
    targets: str | dict | None = "retail_holdings",
    time: dict | None = None,
    **target: object,
) -> UseCaseConfig:
    """`cfg` with another task, window, target source, time fields and target fields,
    re-validated."""
    data = cfg.model_dump()
    data["task"] = task
    data["time"] = {**data["time"], **(time or {}), "target_window": w}
    data["data"]["sources"]["targets"] = targets
    data["data"]["target"] = {**data["data"]["target"], **target}
    return UseCaseConfig.model_validate(data)


def test_flag_window_runs_from_t_plus_1_to_t_plus_w(
    spark: SparkSession, cc_config: UseCaseConfig
) -> None:
    """An event at t+1 and at t+w counts, at t+w+1 not; a holder at t gets 0; the last w periods
    are null."""
    cfg = _variant(cc_config, rule="flag_goes_up", column="value")
    targets = build_targets(_panel(spark, {"a": [0, 0, 0, 0, 1, 0, 0, 0]}), cfg)
    assert targets.columns == TARGET_COLUMNS
    # t=0: the event is at t+4 = t+w+1; t=1: at t+w; t=3: at t+1; t=4: a holder at t.
    assert _targets(targets) == {"a": [0, 1, 1, 1, 0, None, None, None]}


def test_flag_window_length_comes_from_config(
    spark: SparkSession, cc_config: UseCaseConfig
) -> None:
    """With w = 2 the same unit's window is t+1 … t+2 and only the last two periods are null."""
    cfg = _variant(cc_config, w=2, rule="flag_goes_up", column="value")
    targets = build_targets(_panel(spark, {"a": [0, 0, 0, 0, 1, 0, 0, 0]}), cfg)
    assert _targets(targets) == {"a": [0, 0, 1, 1, 0, 0, None, None]}


def test_leaver_and_gap_give_null(spark: SparkSession, cc_config: UseCaseConfig) -> None:
    """A period missing from the window nulls the target, even with an event in the periods
    seen."""
    cfg = _variant(cc_config, rule="flag_goes_up", column="value")
    panel = {
        "stays": [0, 0, 0, 0, 0, 0, 0, 0],
        "leaves": [0, 0, 0, 1],  # its last row is month 3: t=1's window needs month 4
        "gap": [0, 1, MISSING, 0, 0, 0, 0, 0],  # no row in month 2
    }
    assert _targets(build_targets(_panel(spark, panel), cfg)) == {
        "stays": [0, 0, 0, 0, 0, None, None, None],
        "leaves": [1, None, None, None],
        "gap": [None, None, MISSING, 0, 0, None, None, None],
    }


@pytest.mark.parametrize("period, dates", [("week", WEEKS), ("day", DAYS)], ids=["weekly", "daily"])
def test_window_counts_the_config_period(
    spark: SparkSession, cc_config: UseCaseConfig, period: str, dates: list[date]
) -> None:
    """On weekly or daily data with w = 2, the window is the next two periods of that length: a
    unit with periods 1, 2, 4 has a gap at 3, so periods 1 and 2 get null; a unit with 1, 2, 3
    labels period 1 from 2 and 3 (an event at 3, two periods ahead)."""
    cfg = _variant(cc_config, w=2, time={"period": period}, rule="flag_goes_up", column="value")
    rows = [("gap", dates[0], 0), ("gap", dates[1], 0), ("gap", dates[3], 1)]
    rows += [("full", dates[0], 0), ("full", dates[1], 0), ("full", dates[2], 1)]
    source = spark.createDataFrame(rows, "unit_id string, period date, value int")
    built = {(r.unit_id, r.period): r.target for r in build_targets(source, cfg).collect()}
    assert built == {
        ("gap", dates[0]): None, ("gap", dates[1]): None, ("gap", dates[3]): None,
        ("full", dates[0]): 1, ("full", dates[1]): None, ("full", dates[2]): None,
    }  # fmt: skip


@pytest.mark.parametrize(
    "series, target, held_null",
    [
        ([0, 0, 1, 1], 1, False),
        ([1, 1, 1, 1], 0, False),
        ([1, 0, 1, 1], 0, False),  # a rise compared with t, not period on period
        ([0, None, 1, 1], 1, True),  # a null beside a 1 is ignored
        ([0, None, None, None], None, True),  # nothing to compare with
        ([None, 0, 1, 1], None, True),  # nothing at t to compare
    ],
    ids=["rise", "holder", "drop then rise", "null beside 1", "all null", "null at t"],
)  # fmt: skip
def test_flag_goes_up_compares_t_with_the_window(
    spark: SparkSession,
    cc_config: UseCaseConfig,
    series: list,
    target: int | None,
    held_null: bool,
) -> None:
    """The target at t from the values t … t+3 with w = 3: 1 when some window flag exceeds t's,
    0 otherwise, null only when nothing can be compared; `null_in_window` marks a raw null."""
    cfg = _variant(cc_config, rule="flag_goes_up", column="value")
    targets = build_targets(_panel(spark, {"a": series}), cfg)
    assert _targets(targets) == {"a": [target, None, None, None]}
    assert _targets(targets, "null_in_window") == {"a": [held_null, None, None, None]}


@pytest.mark.parametrize(
    "series, expected",
    [
        ([1, 1, 0, 1], [1, None, None, None]),
        ([1, 1, 1, 1], [0, None, None, None]),
        ([0, 0, 1, 0], [0, None, None, None]),  # a non-holder at t, the mirror of a holder
        ([None, 1, 0, 0], [None, None, None, None]),
        ([1, None, None, None], [None, None, None, None]),
        ([1, 1, MISSING, 0], [None, None, MISSING, None]),
    ],
    ids=["goes down", "stays up", "non-holder", "null at t", "no forward flag known",
         "no row in the window"],
)  # fmt: skip
def test_flag_goes_down_mirrors_flag_goes_up(
    spark: SparkSession, cc_config: UseCaseConfig, series: list, expected: list
) -> None:
    """The target at t from the values t … t+3 with w = 3: 1 when the flag is 1 at t and 0 in
    some window period, 0 otherwise, null when the flag at t or every window flag is null, or a
    window period has no row."""
    cfg = _variant(cc_config, rule="flag_goes_down", column="value")
    assert _targets(build_targets(_panel(spark, {"a": series}), cfg)) == {"a": expected}


def test_forward_sum_skips_nulls(spark: SparkSession, cc_config: UseCaseConfig) -> None:
    """The sum over t+1 … t+w, nulls skipped, null when the whole window is; t's own never
    enters."""
    cfg = _variant(cc_config, task="regression", rule="forward_sum", column="value")
    panel = {"a": [100.0, 1.0, None, 2.0], "b": [0.0, None, None, None]}
    targets = build_targets(_panel(spark, panel, "double"), cfg)
    assert _targets(targets) == {"a": [3.0, None, None, None], "b": [None, None, None, None]}
    assert _targets(targets, "null_in_window") == {"a": [True, None, None, None],
                                                   "b": [True, None, None, None]}  # fmt: skip


def test_null_in_window_is_null_where_the_window_is_incomplete(
    spark: SparkSession, cc_config: UseCaseConfig
) -> None:
    """A boolean for every complete window (true where the raw column had a null at t or in it:
    a's null at month 1 is in t=0's window and at t=1's own t), null at the panel edge and
    before a gap, whatever the raw values there."""
    cfg = _variant(cc_config, rule="flag_goes_up", column="value")
    panel = {"a": [0, None, 1, 1, 0], "b": [0, 0, 0, 0, 0], "gap": [0, MISSING, 0, 0, 0]}
    assert _targets(build_targets(_panel(spark, panel), cfg), "null_in_window") == {
        "a": [True, True, None, None, None],
        "b": [False, False, None, None, None],
        "gap": [None, MISSING, None, None, None],
    }


def test_null_value_share_counts_windows_with_a_raw_null(
    spark: SparkSession, cc_config: UseCaseConfig
) -> None:
    """The summary's `null_value_share` is the share of complete windows whose raw window held a
    null, even where the target could still be built; `null_share` stays the targets' own."""
    cfg = _variant(cc_config, time=SHORT_TIME, rule="flag_goes_up", column="value")
    targets = build_targets(_panel(spark, {"a": [0, None, 1, 1], "b": [0, 0, 1, 1]}), cfg)
    summary = TASK_SPECS["binary"]["summarise_targets"](targets, cfg)
    # a's window at t=0 held a null: 1 of the 2 complete windows, in month 0 and in all; the
    # incomplete windows of months 1 … 3 are null, so their share is unknown
    assert summary["period"].tolist() == ["2024-11", "2024-12", "2025-01", "2025-02", "all"]
    assert summary["null_value_share"].fillna(-1).tolist() == [0.5, -1, -1, -1, 0.5]
    assert summary["null_share"].tolist() == [0, 1, 1, 1, 0.75]


def test_target_lineage_is_the_column_then_the_listed_ones(cc_config: UseCaseConfig) -> None:
    """The rule's column first, then the config's lineage in order, without repeats."""
    assert target_lineage(cc_config) == ["cc_flag"]
    cfg = _variant(cc_config, lineage=["cc_status", "cc_flag", "cc_limit"])
    assert target_lineage(cfg) == ["cc_flag", "cc_status", "cc_limit"]


@pytest.mark.parametrize(
    "target, name", [({"column": "period"}, "period"), ({"lineage": ["unit_id"]}, "unit_id")]
)
def test_target_naming_a_key_is_refused(cc_config: UseCaseConfig, target: dict, name: str) -> None:
    """A target column or lineage entry named like a key fails pointing at `source_<name>`: a
    lineage `period` would reserve the key and leave `source_period` a candidate (§4.6)."""
    cfg = _variant(cc_config, **target)
    with pytest.raises(
        ValueError, match=f"data.target names '{name}', a key; .* 'source_{name}': name it so"
    ):
        target_lineage(cfg)


def test_boolean_flag_reads_as_0_1(
    spark: SparkSession, write_sources: Callable[..., EnvironmentConfig], cc_config: UseCaseConfig
) -> None:
    """A boolean flag passes the column check and builds the same targets as a 0/1 one, a null
    at t giving a null target."""
    flags = [False, None, True, False, False, False, False, False]
    env = write_sources({"retail_holdings": _panel(spark, {"a": flags}, "boolean")})
    cfg = _variant(cc_config, time=SHORT_TIME, rule="flag_goes_up", column="value")
    targets, _ = load_targets(cfg, env, spark)
    assert _targets(targets) == {"a": [1, None, 0, 0, 0, None, None, None]}


@pytest.mark.parametrize(
    "task, column, values, column_type, error, message",
    [
        ("binary", "value", ["N", "Y"], "string", TypeError, "'value' is string, not a 0/1 flag"),
        ("binary", "value", [1, 2, 2, 2], "int", ValueError, r"only 0, 1 and nulls.*e\.g\. \[2\]"),
        ("binary", "value", [0.0, NAN, 2.0], "double", ValueError, r"e\.g\. \[2\.0\]"),
        ("regression", "value", ["1.5"], "string", TypeError, "'value' is string, not numeric"),
        ("binary", "other", [0, 1], "int", ValueError, r"no target column 'other'; its columns: "
         r"\['unit_id', 'period', 'value'\]"),
    ],
    ids=["string flag", "flag 2", "double flag 2", "string amount", "missing column"],
)  # fmt: skip
def test_target_column_the_task_cannot_read_is_refused(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    task: str,
    column: str,
    values: list,
    column_type: str,
    error: type[Exception],
    message: str,
) -> None:
    """A target column of the wrong type or values fails naming the source and the column, before
    any target is built."""
    env = write_sources({"retail_holdings": _panel(spark, {"a": values}, column_type)})
    rule = {"binary": "flag_goes_up", "regression": "forward_sum"}[task]
    cfg = _variant(cc_config, task=task, time=SHORT_TIME, rule=rule, column=column)
    with pytest.raises(error, match=f"'retail_holdings'.*{message}"):
        load_targets(cfg, env, spark)


@pytest.mark.parametrize(
    "task, rule, values",
    [
        ("binary", "flag_goes_up", [0.0, NAN, 1.0, 1.0, 0.0, NAN, 0.0, 0.0]),
        ("regression", "forward_sum", [1.5, NAN, 0.0, 2.0, NAN, 3.0, 1.0, 0.0]),
        ("binary", None, [0.0, NAN, 1.0, 0.0, 1.0, NAN, None, None]),  # a tail NaN: no value
        ("regression", None, [1.5, NAN, 0.0, 2.0, 3.0, NAN, None, None]),
    ],
    ids=["binary rule", "regression rule", "binary upstream", "regression upstream"],
)
def test_nan_target_is_no_label_like_a_null(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    task: str,
    rule: str | None,
    values: list,
) -> None:
    """A few NaN among known values pass the column check, give exactly the targets a null in
    their place gives (built by a rule or read as an upstream target) and are counted in the log
    and in what the read prints, pointing upstream."""
    nulls = [None if value != value else value for value in values]  # NaN is not equal to itself
    env = write_sources({"retail_holdings": _panel(spark, {"a": values}, "double"),
                         "extract": _panel(spark, {"a": nulls}, "double")})  # fmt: skip
    cfg = _variant(cc_config, task=task, time=SHORT_TIME, rule=rule, column="value")
    with redirect_stdout(io.StringIO()) as printed:
        built, log = load_targets(cfg, env, spark)
    expected, _ = load_targets(_variant(cfg, task=task, targets="extract"), env, spark)
    assert built.exceptAll(expected).count() == expected.exceptAll(built).count() == 0
    assert log["nan_as_null"] == 2
    assert (
        "'retail_holdings': 2 of 8 rows hold NaN in the target column 'value' (25.00%), read as "
        "no label like a null; a missing value should be null upstream" in printed.getvalue()
    )


@pytest.mark.parametrize("task, rule", [("binary", "flag_goes_up"), ("regression", "forward_sum")])
def test_all_nan_target_fails_as_no_known_target(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    task: str,
    rule: str,
) -> None:
    """A target column of NaN only builds no known target, so the task's contract check fails
    with its existing error."""
    env = write_sources({"retail_holdings": _panel(spark, {"a": [NAN] * 8}, "double")})
    cfg = _variant(cc_config, task=task, time=SHORT_TIME, rule=rule, column="value")
    targets, _ = load_targets(cfg, env, spark)
    with pytest.raises(ValueError, match=r"the target is constant.* 0 known rows"):
        TASK_SPECS[task]["contract_checks"][0](targets, cfg)


@pytest.mark.parametrize("task", ["binary", "regression"])
def test_all_nan_upstream_target_has_no_known_label(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    task: str,
) -> None:
    """A ready-made target of NaN only is read as all nulls, so no period has a known label."""
    env = write_sources({"retail_holdings": _panel(spark, {"a": [NAN] * 8}, "double")})
    cfg = _variant(cc_config, task=task, time=SHORT_TIME, rule=None, column="value")
    with pytest.raises(ValueError, match=r"no known label in 2025-03"):
        load_targets(cfg, env, spark)


@pytest.mark.parametrize(
    "series, missing",
    [([0, 0, 0, MISSING, 0, 0, 0, 0], "2025-02"), ([0] * 7, "2025-06")],
    ids=["gap", "ends before v + w"],
)
def test_target_source_missing_a_period_is_refused(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    series: list,
    missing: str,
) -> None:
    """A period missing between the window's first and the validation period + w fails naming it
    and the two config bounds."""
    env = write_sources({"retail_holdings": _panel(spark, {"a": series, "b": series})})
    cfg = _variant(cc_config, time=SHORT_TIME, rule="flag_goes_up", column="value")
    with pytest.raises(
        ValueError,
        match=rf"'retail_holdings' lacks the periods \['{missing}'\].*from 2024-11 "
        r"\(time\.observation_window\.first\) to 2025-06 "
        r"\(time\.validation_period \+ target_window\)",
    ):
        load_targets(cfg, env, spark)


def _compare_with_oracle(
    targets: DataFrame, mart: pd.DataFrame, oracle_target: str, w: int, eligible: pd.Series
) -> None:
    """Assert the built targets equal the oracle's realised target on the `eligible` mart rows,
    nulls included; the oracle's integer ids and first-day months are moved to the string ids
    and last-day periods of the keyed source to match."""
    expected = pd.DataFrame(
        {
            "unit_id": mart["client_id"].astype(str),
            "period": pd.to_datetime(mart["snapshot_month"]) + pd.offsets.MonthEnd(0),
            "expected": realised_target(mart, oracle_target, w),
        }
    )[eligible]
    built = targets.toPandas()
    assert len(built) == len(mart)
    built["period"] = pd.to_datetime(built["period"])
    both = expected.merge(built, on=["unit_id", "period"], validate="one_to_one")
    assert len(both) == len(expected)
    assert both["expected"].notna().any() and both["expected"].isna().any()
    assert (both["target"] > 0).any()  # positives (a 1, a spend) among the compared rows
    pd.testing.assert_series_equal(
        both["target"].astype(float), both["expected"], check_names=False
    )


def test_flag_goes_up_matches_the_oracle(
    spark: SparkSession,
    unit: tuple[pd.DataFrame, pd.DataFrame, dict],
    unit_env: EnvironmentConfig,
    cc_config: UseCaseConfig,
) -> None:
    """The skeleton's target from the holdings equals the oracle's `cc_acquire` on the non-holders
    at t (the oracle nulls holders by its own eligibility; the rule gives them 0)."""
    mart = unit[0]
    targets, _ = load_targets(cc_config, unit_env, spark)
    w = cc_config.time.target_window
    _compare_with_oracle(targets, mart, "cc_acquire", w, mart["cc_flag"] == 0)


def test_forward_sum_matches_the_oracle(
    spark: SparkSession,
    unit: tuple[pd.DataFrame, pd.DataFrame, dict],
    unit_env: EnvironmentConfig,
    cc_config: UseCaseConfig,
) -> None:
    """Card spend summed from the spine equals the oracle's next-3-month spend for card holders."""
    mart = unit[0]
    cfg = _variant(
        cc_config, task="regression", targets=None, rule="forward_sum", column="spend_cc_vol"
    )
    targets, log = load_targets(cfg, unit_env, spark)
    assert log["source"] == "retail_mart"
    w = cfg.time.target_window
    _compare_with_oracle(targets, mart, "spend_cc_next_3_months", w, mart["cc_flag"] == 1)


def test_upstream_column_is_the_target(
    spark: SparkSession, unit_env: EnvironmentConfig, cc_config: UseCaseConfig
) -> None:
    """Without a rule the target is the upstream column itself, row for row, nulls included, and
    whether its window held a null is unknown."""
    cfg = _variant(cc_config, targets=None, rule=None, column=UPSTREAM_TRAP)
    targets, log = load_targets(cfg, unit_env, spark)
    raw = spark.read.parquet(unit_env.sources["retail_mart"].path)
    expected = raw.select(
        F.col("client_id").cast("string").alias("unit_id"),
        F.last_day("snapshot_month").alias("period"),
        F.col(UPSTREAM_TRAP).alias("target"),
        F.lit(None).cast("boolean").alias("null_in_window"),
    )
    assert log["source"] == "retail_mart"
    assert targets.columns == TARGET_COLUMNS
    assert targets.count() == expected.count()
    assert targets.exceptAll(expected).count() == expected.exceptAll(targets).count() == 0


@pytest.mark.parametrize(
    "series, note",
    [
        ([0, 1, 0, 0, 1], "^upstream .* ends at 2025-03, before 2025-06 .* cannot be checked"),
        ([0, 1, 0, 0, 1, None, None, None], None),
        ([0, 1, 0, 0, 1, 1, None, None], "in 2025-04; .* should be 2025-03: upstream fills"),
        ([0, 1, 0, 0, 1, *[None] * 5], "in 2025-03; .* should be 2025-05: the labels lag"),
    ],
    ids=["matured periods only", "null tail", "filled tail", "lagging labels"],
)
def test_upstream_labels_need_the_last_labelled_period_only(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    series: list,
    note: str | None,
) -> None:
    """An upstream target is read when the validation period (2025-03) has a known label: a table
    ending w periods later with a null tail without a word; one ending earlier with a line that
    its labels' maturity cannot be checked; a last known label elsewhere than w periods before
    the source's end with another. Both are printed as warnings and logged."""
    env = write_sources({"retail_holdings": _panel(spark, {"a": series})})
    cfg = _variant(cc_config, time=SHORT_TIME, rule=None, column="value")
    with redirect_stdout(io.StringIO()) as printed:
        targets, log = load_targets(cfg, env, spark)
    assert _targets(targets) == {"a": series}
    if note is None:
        assert "upstream_tail" not in log and "warning" not in printed.getvalue()
    else:
        assert re.search(note, log["upstream_tail"])
        assert f"warning: {log['upstream_tail']}" in printed.getvalue()


def test_upstream_target_without_a_label_at_the_validation_period_is_refused(
    spark: SparkSession, write_sources: Callable[..., EnvironmentConfig], cc_config: UseCaseConfig
) -> None:
    """An upstream column null from the validation period on is refused naming the period: not
    labelled yet, or built with a longer window than `w` (§4.2)."""
    upstream = _panel(spark, {"a": [0, 0, 0, 0, None, None, None, None]})
    env = write_sources({"retail_holdings": upstream})
    cfg = _variant(cc_config, time=SHORT_TIME, rule=None, column="value")
    with pytest.raises(ValueError, match=r"no known label in 2025-03 \(time\.validation_period\)"):
        load_targets(cfg, env, spark)


@pytest.mark.parametrize("rule", [True, False], ids=["rule", "upstream"])
@pytest.mark.parametrize("task, kind", [("binary", "int"), ("regression", "double")])
def test_decimal_target_is_read_as_the_tasks_type(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
    task: str,
    kind: str,
    rule: bool,
) -> None:
    """A target column stored as a decimal gives an int flag or a double amount on both routes,
    never a `Decimal`, which no log or metric reads."""
    values = [Decimal(value) for value in (0, 1, 0, 0, 1, 0, 0, 0)]
    env = write_sources({"retail_holdings": _panel(spark, {"a": values}, "decimal(5,0)")})
    built = {"binary": "flag_goes_up", "regression": "forward_sum"}[task]
    cfg = _variant(cc_config, task=task, time=SHORT_TIME, rule=built if rule else None,
                   column="value")  # fmt: skip
    targets, _ = load_targets(cfg, env, spark)
    assert dict(targets.dtypes)["target"] == kind


@pytest.fixture(scope="module")
def card_run(
    spark: SparkSession, unit_env: EnvironmentConfig, cc_config: UseCaseConfig
) -> tuple[TargetSummary, str]:
    """The card config's Target Factory on the unit preset, run once: the summary and what it
    printed."""
    with redirect_stdout(io.StringIO()) as printed:
        summary = run_target_factory(cc_config, unit_env, spark)
    return summary, printed.getvalue()


def test_run_target_factory_summary(
    unit: tuple[pd.DataFrame, pd.DataFrame, dict],
    cc_config: UseCaseConfig,
    card_run: tuple[TargetSummary, str],
) -> None:
    """One row per period plus `all`; rows add up; the last w periods are null, their null-value
    share unknown; no complete window held a null (the synthetic flags have none); the label
    columns for every period up to the window's last, the ones before the window included, none
    after it (the validation period among them), the `all` row's over the window; events ≤
    rows."""
    mart, w = unit[0], cc_config.time.target_window
    summary, out = card_run
    assert isinstance(summary, TargetSummary)
    periods, total = summary.per_period.iloc[:-1], summary.per_period.iloc[-1]
    assert total["period"] == "all" and len(periods) == mart["snapshot_month"].nunique()
    assert periods["rows"].sum() == total["rows"] == len(mart)
    assert (periods["null_share"].iloc[-w:] == 1).all()
    assert (periods["null_share"].iloc[:-w] < 1).all()
    assert (periods["null_value_share"].iloc[:-w] == 0).all()
    assert periods["null_value_share"].iloc[-w:].isna().all() and total["null_value_share"] == 0
    window, label = cc_config.time.observation_window, period_spec(cc_config).label
    before, after = periods["period"] < label(window.first), periods["period"] > label(window.last)
    in_window = periods[~before & ~after]
    labels = ["mean_target", "positive_rows", "positive_events"]
    assert len(in_window) == 6 and before.sum() == 5
    assert periods.loc[~after, labels].notna().all().all()
    assert periods.loc[after, labels].isna().all().all()
    assert total["positive_rows"] == in_window["positive_rows"].sum()
    assert (in_window["positive_events"] == in_window["positive_rows"]).all()
    assert 0 < total["positive_events"] < total["positive_rows"]
    assert "label columns up to the observation window's last period" in out
    assert "null_value_share: rows whose window held a null" in out
    assert "the occurrences per period of cc_flag" in out


@pytest.mark.parametrize(
    "rule, event, counted",
    [("flag_goes_up", "conversions", [1, 0, 0, 1]), ("flag_goes_down", "closures", [0, 1, 1, 0])],
)
def test_binary_occurrences_count_the_rule_own_changes(
    spark: SparkSession, cc_config: UseCaseConfig, rule: str, event: str, counted: list
) -> None:
    """Each rule's own event:a conversion is a 1 after a 0 at the previous consecutive
    period (a's two rises), a closure a 0 after a 1 (`first`'s drop and a's first; its second
    falls in 2025-04); a unit's first row never counts (`first`), nor a row after a gap
    (`gap`); `flag_rows` counts the 1s. Both are filled up to the window's last + w (2025-03),
    null after it (2025-04); the source's first period has no count (no previous period)."""
    cfg = _variant(cc_config, time=SHORT_TIME, rule=rule, column="value")
    panel = {"a": [0, 1, 1, 0, 1, 0], "first": [1, 1, 0], "gap": [0, MISSING, 1, 1]}
    table = TASK_SPECS["binary"]["summarise_occurrences"](_panel(spark, panel), cfg)
    assert table.columns.tolist() == ["period", event, "flag_rows"]
    assert table["period"].tolist() == ["2024-11", "2024-12", "2025-01", "2025-02", "2025-03",
                                        "2025-04"]  # fmt: skip
    measured, later = table.iloc[:-1], table.iloc[-1]
    assert pd.isna(measured[event].iloc[0])
    assert measured[event].iloc[1:].tolist() == counted
    assert measured["flag_rows"].tolist() == [1, 2, 2, 1, 1]
    assert later[[event, "flag_rows"]].isna().all()


def test_regression_occurrences_sum_the_amounts(
    spark: SparkSession, cc_config: UseCaseConfig
) -> None:
    """Per period the total is the column's sum, nulls skipped, and `nonzero_rows` its non-zero
    values."""
    cfg = _variant(cc_config, task="regression", rule="forward_sum", column="value")
    panel = {"a": [1.5, 0.0, None, 2.0], "b": [5.0, 3.0, 4.0, MISSING]}
    table = TASK_SPECS["regression"]["summarise_occurrences"](_panel(spark, panel, "double"), cfg)
    assert table.to_dict("list") == {
        "period": ["2024-11", "2024-12", "2025-01", "2025-02"],
        "total_amount": [6.5, 3.0, 4.0, 2.0],
        "nonzero_rows": [2, 1, 1, 1],
    }


def test_conversions_equal_the_oracle_acquisitions(
    unit: tuple[pd.DataFrame, pd.DataFrame, dict], card_run: tuple[TargetSummary, str]
) -> None:
    """On the unit preset the conversions in each period up to the window's last + w equal the
    oracle's card acquisitions then: its one-month realised target at t, a non-holder at t
    holding at t+1, counted at t+1."""
    mart = unit[0]
    occurrences = card_run[0].occurrences
    acquired = realised_target(mart, "cc_acquire", 1) == 1
    month = pd.PeriodIndex(pd.to_datetime(mart["snapshot_month"]), freq="M") + 1
    expected = pd.Series(month[acquired]).astype(str).value_counts()
    conversions = occurrences.set_index("period")["conversions"].dropna().astype(int)
    assert conversions.sum() > 0 and conversions.index[-1] == "2025-11"  # window's last + w
    pd.testing.assert_series_equal(
        conversions, expected.reindex(conversions.index, fill_value=0), check_names=False
    )


def test_upstream_target_has_no_occurrences(
    spark: SparkSession, unit_env: EnvironmentConfig, cc_config: UseCaseConfig
) -> None:
    """An upstream column is the label, not the event column: its occurrences are not
    available."""
    cfg = _variant(cc_config, targets=None, rule=None, column=UPSTREAM_TRAP)
    assert run_target_factory(cfg, unit_env, spark).occurrences is None


def test_target_source_with_its_own_key_names_builds_the_same_targets(
    spark: SparkSession,
    write_sources: Callable[..., EnvironmentConfig],
    cc_config: UseCaseConfig,
) -> None:
    """A `{source, keys}` target source with its own key columns builds the targets a source
    keyed by `data.keys` builds."""
    panel = _panel(spark, {"a": [0, 0, 1, 1, 1, 1, 1, 1], "b": [1] * 8})
    extract = panel.withColumnRenamed("unit_id", "customer_no")
    extract = extract.withColumnRenamed("period", "as_of_date")
    env = write_sources({"retail_holdings": panel, "extract": extract})
    rule = {"time": SHORT_TIME, "rule": "flag_goes_up", "column": "value"}
    entry = {"source": "extract", "keys": {"unit_id": "customer_no", "period": "as_of_date"}}
    expected, _ = load_targets(_variant(cc_config, **rule), env, spark)
    built, log = load_targets(_variant(cc_config, targets=entry, **rule), env, spark)
    assert log["source"] == "extract"
    assert built.exceptAll(expected).count() == expected.exceptAll(built).count() == 0
