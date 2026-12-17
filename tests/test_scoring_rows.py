"""The rows a period is scored on (`dataset/scoring_rows.py`), on the card run's registered
version and its environment: for a window period they are the eligible rows of the panel
Training and Evaluation read (§4.9; the test to read), the newest period is scored without a
label, a period not held as a date or a feature source without the period is refused, and a
call's `sources` reads the table it names."""

from collections.abc import Callable, Iterator
from datetime import date, datetime

import pandas as pd
import pytest
from conftest import ENTITY, Registered
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.config import UseCaseConfig
from core_modelling.dataset.panel import build_panel, join_feature_sources
from core_modelling.dataset.scoring_rows import _check_entity_and_period, build_scoring_rows
from core_modelling.environment import read_source
from core_modelling.lifecycle.versions import RegisteredVersion, open_version
from core_modelling.periods import period_spec
from core_modelling.sources import KEYS, read_keyed_source

SPINE = "retail_mart"
EXTRACT = "retail_fs_extract"  # the card config's joined feature source, on its own key names
EXTRACT_PERIOD = "as_of_date"  # the extract's period column as written
FEATURE = "bureau_score"  # a column of the extract that no eligibility step reads


@pytest.fixture(scope="module")
def version(spark: SparkSession, registered_card: Registered) -> RegisteredVersion:
    """The card run's registered version, opened once: its resolved config and its bundle."""
    record = registered_card.record
    env, use_case = registered_card.env, record["use_case"]
    with open_version(env, spark, use_case, record["model_version"]) as opened:
        return opened


@pytest.fixture
def as_table(spark: SparkSession) -> Iterator[Callable[[DataFrame, str], dict]]:
    """A function registering a frame as a temporary view and giving its source entry,
    `{"format": "table", "table": <name>}`; the views are dropped after the test."""
    names = []

    def register(frame: DataFrame, name: str) -> dict:
        """The entry of `frame` registered as the view `name`."""
        frame.createOrReplaceTempView(name)
        names.append(name)
        return {"format": "table", "table": name}

    yield register
    for name in names:
        spark.catalog.dropTempView(name)


def test_rows_of_a_window_period_are_those_the_modelling_stages_read(
    spark: SparkSession, registered_card: Registered, version: RegisteredVersion
) -> None:
    """For a period of the observation window, the scoring rows are that period's eligible rows
    of the panel Training and Evaluation read (`build_panel`, the dataset's own path): the same
    units, every candidate's values equal (the final features among them), and the matched
    share of the panel's join log at that period. The rows carry no target, split, `eligible`
    nor tag, and each compared column has the panel's Spark type."""
    resolved, env = version.resolved, registered_card.env
    period = resolved.time.observation_window.last
    rows, log = build_scoring_rows(resolved, ENTITY, env, spark, period)
    panel, panel_log, meta = build_panel(resolved, ENTITY, env, spark)
    assert set(version.bundle.features) <= set(meta["candidates"])
    assert not {"target", "split", "eligible", *meta["tags"]} & set(rows.columns)
    columns = [*KEYS, *meta["candidates"]]
    expected = panel.where((F.col("period") == period) & (F.col("eligible") == 1)).select(columns)
    scored = rows.select(columns)
    assert scored.dtypes == expected.dtypes
    assert scored.count() == expected.count() == log["eligible_rows"] > 0
    assert log["eligible_rows"] == log["eligibility"][-1]["rows_out"]
    assert scored.exceptAll(expected).count() == expected.exceptAll(scored).count() == 0
    label = period_spec(resolved).label(period)
    join = {entry["source"]: entry for entry in panel_log if entry["step"] == "join"}
    spine_rows = join[SPINE]["rows"][label]
    assert log["rows"][SPINE] == spine_rows
    assert log["matched_share"] == {EXTRACT: join[EXTRACT]["matched"][label] / spine_rows}


def test_the_newest_period_is_scored_without_its_forward_window(
    spark: SparkSession, registered_card: Registered, version: RegisteredVersion
) -> None:
    """The newest period every feature source holds has no label, as the target source holds
    no period after it, and its rows are scored: the target's forward window is never read
    (§4.1)."""
    resolved, env = version.resolved, registered_card.env
    _, joined = join_feature_sources(resolved, ENTITY, env, spark)
    period = max(set.intersection(*(set(source.log["periods"]) for source in joined)))
    target_source = resolved.entities[ENTITY].sources.targets
    _, target_log = read_keyed_source(resolved, ENTITY, target_source, env, spark)
    assert target_log["periods"][-1] <= period  # no period of its target window exists
    rows, log = build_scoring_rows(resolved, ENTITY, env, spark, period)
    assert rows.count() == log["eligible_rows"] > 0


@pytest.mark.parametrize(
    "period", [datetime(2025, 8, 31), pd.Timestamp("2025-08-31")], ids=["datetime", "timestamp"]
)
def test_a_period_not_held_as_a_date_is_refused(cc_config: UseCaseConfig, period: date) -> None:
    """A datetime or a pandas Timestamp at a period's last day passes the last-day check but
    matches no period of the frame (a date column), so it is refused naming its type."""
    with pytest.raises(TypeError, match=r"period must be a datetime\.date, not"):
        _check_entity_and_period(cc_config, ENTITY, period)


def test_a_source_without_the_period_is_refused_naming_it(
    spark: SparkSession,
    registered_card: Registered,
    version: RegisteredVersion,
    as_table: Callable[[DataFrame, str], dict],
) -> None:
    """A joined feature source with no row at the period refuses the call, naming the source
    and the period: its columns would be null on every row."""
    resolved, env = version.resolved, registered_card.env
    period = resolved.time.observation_window.last
    extract = read_source(spark, env, ENTITY, EXTRACT)
    entry = as_table(extract.where(F.last_day(EXTRACT_PERIOD) != period), "extract_without_period")
    label = period_spec(resolved).label(period)
    with pytest.raises(ValueError, match=rf"\['{EXTRACT}'\] have no row at {label}"):
        build_scoring_rows(resolved, ENTITY, env, spark, period, {EXTRACT: entry})


def test_an_override_reads_the_table_it_names(
    spark: SparkSession,
    registered_card: Registered,
    version: RegisteredVersion,
    as_table: Callable[[DataFrame, str], dict],
) -> None:
    """`sources` replaces a logical source for the call: the rows carry the named table's
    values (a copy of the extract with one feature emptied), and the log records the entry
    read, marked overridden."""
    resolved, env = version.resolved, registered_card.env
    period = resolved.time.observation_window.last
    extract = read_source(spark, env, ENTITY, EXTRACT)
    at_period = extract.where(F.last_day(EXTRACT_PERIOD) == period)
    assert at_period.where(F.col(FEATURE).isNotNull()).limit(1).count() == 1
    emptied = F.lit(None).cast(extract.schema[FEATURE].dataType)
    entry = as_table(extract.withColumn(FEATURE, emptied), "extract_without_feature")
    rows, log = build_scoring_rows(resolved, ENTITY, env, spark, period, {EXTRACT: entry})
    assert rows.where(F.col(FEATURE).isNotNull()).count() == 0 < rows.count()
    read = {
        **entry,
        "path": None,
        "overridden": True,
        "period_tag": "period end",
        "id_type": "string",
    }
    assert log["sources"][EXTRACT] == read
    assert log["sources"][SPINE]["overridden"] is False
