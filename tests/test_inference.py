"""One inference call (`inference/run.py`) on a shared root of three use cases, `scored_batch`:
for the validation period every use case scores the panel's eligible clients and gives each one
Evaluation scored (those with a known label) the score Evaluation stored for its run (the test
to read), and each batch's record repeats its version's identities; a reinference of the batch,
with the Python steps on the executors, gives the same scores, one whose model is gone is
refused, and one under other libraries or another framework version warns; a use case that
fails leaves the others published and the call raising; what choosing the versions can refuse
is refused before anything is scored, a call naming no use case included, and an unreadable
version blocks only a call that chooses it; a call's override scores and is recorded; the CLI
refuses a name given twice."""

import json
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest
from conftest import ENTITY, Registered, copy_version_as
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.__main__ import main
from core_modelling.config.identities import short
from core_modelling.dataset.panel import build_panel
from core_modelling.environment import EnvironmentConfig, models_dir, read_source, spark_path
from core_modelling.evaluation.metrics.scores import SCORES_FOLDER
from core_modelling.inference import read_scores, run_inference
from core_modelling.inference.batch import BATCH_FILE, SCORES_SCHEMA_VERSION, call_time, find_batch
from core_modelling.inference.choice import Chosen
from core_modelling.inference.run import IDENTITIES, _stored_software_warnings
from core_modelling.lifecycle.versions import RECORD_FILE, read_record

TWIN, SPEND = "cc_twin", "cc_spend"  # `scored_batch`'s copies of the card and regression versions
VALUES = ["unit_id", "score", "margin"]
SPINE = "retail_mart"  # the card config's spine


def _published(spark: SparkSession, env: EnvironmentConfig, folder: str) -> DataFrame:
    """One batch folder's scores as `VALUES`, the id under the framework's own name."""
    scores = spark.read.parquet(spark_path(folder))
    return scores.select(F.col(env.scores.id_column).alias("unit_id"), "score", "margin")


def _evaluated(spark: SparkSession, trained_env: EnvironmentConfig, of: Registered) -> DataFrame:
    """The scores Evaluation stored for the registered run on its validation period, `VALUES`."""
    folder = models_dir(trained_env, of.cfg, of.run, "evaluation", SCORES_FOLDER)
    stored = spark.read.parquet(spark_path(folder))
    return stored.where(F.col("period") == of.cfg.time.validation_period).select(VALUES)


def _eligible_rows(
    spark: SparkSession, trained_env: EnvironmentConfig, of: Registered
) -> tuple[int, int]:
    """The validation period's eligible rows of the run's panel, and those of them without a
    known label (Evaluation scores the labelled ones only)."""
    panel, _, _ = build_panel(of.cfg, ENTITY, trained_env, spark)
    period = F.col("period") == of.cfg.time.validation_period
    counts = panel.where(period & (F.col("eligible") == 1)).agg(
        F.count(F.lit(1)).alias("rows"), F.count("target").alias("labelled")
    )
    rows, labelled = counts.first()
    return rows, rows - labelled


def _differing_rows(left: DataFrame, right: DataFrame) -> int:
    """The rows of either frame the other lacks, counted with their multiplicity."""
    return left.exceptAll(right).count() + right.exceptAll(left).count()


def _copy_use_case(env: EnvironmentConfig, use_case: str, folder: Path) -> EnvironmentConfig:
    """`env` on a new shared root at `folder/shared` holding a copy of `use_case`'s folder of
    `env`'s shared root (its versions and its batches), so a test changes no session fixture."""
    shared = folder / "shared"
    shutil.copytree(Path(env.roots.shared.removeprefix("file://")) / use_case, shared / use_case)
    roots = env.roots.model_copy(update={"shared": f"file://{shared}"})
    return env.model_copy(update={"roots": roots})


def _check_record(record: dict, registered: dict, rows: int) -> None:
    """A validation-period batch's record against its version's record and the rows the
    outcome table gives: the identities, the rows, the period's position with its warning, how
    the version was chosen, the model library and the scores' format."""
    assert {name: record[name] for name in IDENTITIES} == {
        name: registered[name] for name in IDENTITIES
    }
    assert record["rows_scored"] == record["rows_read_back"] == rows
    assert (record["period_position"], record["version_chosen"]) == ("validation", "latest")
    assert any("is validation for this model" in warning for warning in record["warnings"])
    assert record["model_library"] and record["scores_schema_version"] == SCORES_SCHEMA_VERSION


def test_validation_period_scores_equal_those_evaluation_stored(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    registered_card: Registered,
    registered_regression: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
) -> None:
    """One call scores the three use cases once each, each batch id the call's time and its
    version. Each scores every
    eligible client of the validation period, with or without a known label, once; and every
    client Evaluation scored (the labelled ones) gets the score and the margin it stored for
    that run: the version, the rows and the scoring path are those of the evaluated model. Each
    batch's record repeats its version's identities and the rows (`_check_record`)."""
    env, outcome = scored_batch
    card = registered_card.record["use_case"]
    assert list(outcome["use_case"]) == sorted([card, SPEND, TWIN])
    assert set(outcome["outcome"]) == {"published"}
    assert list(outcome["scoring_batch_id"]) == [
        f"{call_time(outcome['scoring_batch_id'].iloc[0])}-{version}"
        for version in outcome["version"]
    ]
    runs = {card: registered_card, TWIN: registered_card, SPEND: registered_regression}
    counts = {
        of.run: _eligible_rows(spark, trained_env, of)
        for of in (registered_card, registered_regression)
    }
    records = find_batch(env, spark, outcome["scoring_batch_id"].iloc[0])
    for row in outcome.itertuples():
        published = _published(spark, env, row.detail)
        stored = _evaluated(spark, trained_env, runs[row.use_case])
        eligible, unlabelled = counts[runs[row.use_case].run]
        assert published.count() == published.select("unit_id").distinct().count() == row.rows
        assert row.rows == eligible and stored.count() == eligible - unlabelled > 0
        assert stored.exceptAll(published).count() == 0
        registered = read_record(env, spark, row.use_case, row.version)
        _check_record(records[row.use_case], registered, row.rows)
    period = registered_card.cfg.time.validation_period
    scores = read_scores(env, spark, [card, SPEND], period)
    assert scores.count() == outcome.loc[outcome["use_case"] != TWIN, "rows"].sum()


def test_reinference_on_the_executors_gives_the_same_scores(
    spark: SparkSession,
    registered_card: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
) -> None:
    """`from_batch` scores the stored batch's use cases with its versions, and with the Python
    steps on the executors every score and margin equals the first batch's, scored on the
    driver; the new batch's records name the call they were reinferred from by its time."""
    env, first = scored_batch
    batch_id = first["scoring_batch_id"].iloc[0]
    on_executors = env.spark.model_copy(update={"python_on": "executors"})
    period = registered_card.cfg.time.validation_period
    again = run_inference(
        env.model_copy(update={"spark": on_executors}), spark, period, ENTITY, from_batch=batch_id
    )
    assert list(again["use_case"]) == list(first["use_case"])
    assert list(again["version"]) == list(first["version"])
    for before, after in zip(first.itertuples(), again.itertuples(), strict=True):
        assert _differing_rows(
            _published(spark, env, before.detail), _published(spark, env, after.detail)
        ) == 0  # fmt: skip
    records = find_batch(env, spark, again["scoring_batch_id"].iloc[0])
    assert {record["from_batch"] for record in records.values()} == {call_time(batch_id)}
    assert {record["version_chosen"] for record in records.values()} == {"from_batch"}
    assert {record["python_on"] for record in records.values()} == {"executors"}


def test_a_reinference_warns_when_the_libraries_or_the_framework_differ() -> None:
    """A reinference warns for each model library and for the framework installed in another
    version than the stored batch scored with, and not at all when both are the stored ones."""
    stored = {"model_library": {"lightgbm": "4.6.0", "xgboost": "3.2.0"},
              "framework_version": "0.4.0"}  # fmt: skip
    chosen = Chosen("cc", "v001", "from_batch", {}, stored, "20261217T010203Z-v001")
    assert _stored_software_warnings(chosen, stored) == []
    record = {"model_library": {"lightgbm": "4.6.0", "xgboost": "3.3.0"},
              "framework_version": "0.5.0"}  # fmt: skip
    assert _stored_software_warnings(chosen, record) == [
        "xgboost 3.3.0 is installed and the stored batch scored with 3.2.0, so this batch may "
        "not reproduce it",
        "core_modelling 0.5.0 scores and the stored batch was scored by 0.4.0, so this batch may "
        "not reproduce it",
    ]


def test_a_failing_use_case_leaves_the_others_published_and_the_call_raising(
    spark: SparkSession, registered_card: Registered, tmp_path: Path
) -> None:
    """A use case whose version fails its check when opened is caught: the other one of the
    call is published, the failed one has no batch, and the call raises naming it."""
    shared = tmp_path / "shared"
    card, damaged = registered_card.record["use_case"], "cc_damaged"
    for name in (card, damaged):
        copy_version_as(registered_card, shared, name)
    for file in (shared / damaged).rglob("bundle.json"):
        file.write_text(file.read_text() + " ")  # the record's hash of the file no longer holds
    roots = registered_card.env.roots.model_copy(update={"shared": f"file://{shared}"})
    env = registered_card.env.model_copy(update={"roots": roots})
    period = registered_card.cfg.time.validation_period
    with pytest.raises(ExceptionGroup, match=f"failed for {damaged} .published: {card}") as raised:
        run_inference(env, spark, period, ENTITY, [card, damaged])
    assert len(raised.value.exceptions) == 1
    assert read_scores(env, spark, [card], period).count() > 0
    assert not (shared / damaged / "07_model_output").exists()


def test_choosing_the_versions_refuses_before_anything_is_scored(
    spark: SparkSession,
    registered_card: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
) -> None:
    """A run number where a version is expected, another entity, a source none of the versions
    was trained on, a period that is no plain date, no use case named (None or empty), an
    unknown or empty version, `versions` naming a use case the call does not score,
    `from_batch` beside `use_cases`, a version that is no text, a use case named twice in two
    cases and one with nothing registered stop the call; several refusals are named in one
    error; and no batch is added."""
    env, outcome = scored_batch
    card = registered_card.record["use_case"]
    period = registered_card.cfg.time.validation_period
    shared = Path(env.roots.shared.removeprefix("file://"))
    before = sorted(path.name for path in shared.rglob("scoring_batch_id=*"))
    with pytest.raises(ValueError, match="'r001' is a run number"):
        run_inference(env, spark, period, ENTITY, [card], versions={card: "r001"})
    with pytest.raises(ValueError, match="it is entity entity_a's, the call scores entity_b"):
        run_inference(env, spark, period, "entity_b", [card])
    other = {"mistyped": {"format": "table", "table": "anything"}}
    with pytest.raises(ValueError, match="`sources` names mistyped"):
        run_inference(env, spark, period, ENTITY, [card], sources=other)
    with pytest.raises(TypeError, match="period is a date"):
        run_inference(env, spark, pd.Timestamp(period), ENTITY, [card])
    refused = [
        ({"use_cases": None}, "`use_cases` is None: name the use cases to score"),
        ({"use_cases": []}, r"`use_cases` is \[\]: name the use cases to score"),
        ({"versions": {card: "v009"}}, "no version v009"),
        ({"versions": {card: ""}}, "no version ; its versions"),
        ({"versions": {TWIN: "v001"}}, r"`versions` names \['cc_twin'\], which the call does not"),
        ({"from_batch": outcome["scoring_batch_id"].iloc[0]}, "name neither `use_cases`"),
        ({"versions": {card: 2}}, re.escape(f"versions['{card}'] is 2: name a version as text")),
        ({"use_cases": [card, card.upper()]}, rf"names \['{card}'\] more than once, ignoring"),
        ({"use_cases": ["cc_nothing"]}, "cc_nothing has nothing registered under .*cc_nothing"),
    ]
    for arguments, message in refused:
        with pytest.raises(ValueError, match=message):
            run_inference(env, spark, period, ENTITY, **{"use_cases": [card], **arguments})
    with pytest.raises(ValueError, match="'r001' is a run number") as raised:
        run_inference(env, spark, period, ENTITY, [card, "cc_nothing"], versions={card: "r001"})
    assert "cc_nothing has nothing registered" in str(raised.value)
    assert sorted(path.name for path in shared.rglob("scoring_batch_id=*")) == before


def test_an_unreadable_version_blocks_only_a_call_that_chooses_it(
    spark: SparkSession,
    registered_card: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
    tmp_path: Path,
) -> None:
    """A later version whose record this framework cannot read (`v002`, a copy of `v001`
    with one key more, as a newer format would add) is the latest, so a call that names the use
    case alone is refused naming its record and never falls back to `v001`; naming `v001`
    scores it."""
    card = registered_card.record["use_case"]
    env = _copy_use_case(scored_batch[0], card, tmp_path)
    models = tmp_path / "shared" / card / "06_models"
    shutil.copytree(models / "v001", models / "v002")
    record = json.loads((models / "v002" / RECORD_FILE).read_text())
    (models / "v002" / RECORD_FILE).write_text(json.dumps({**record, "added_later": None}))
    period = registered_card.cfg.time.validation_period
    with pytest.raises(ValueError, match=r"v002/registration.json.*carries \['added_later'\]"):
        run_inference(env, spark, period, ENTITY, [card])
    outcome = run_inference(env, spark, period, ENTITY, [card], versions={card: "v001"})
    assert list(outcome["version"]) == ["v001"] and list(outcome["outcome"]) == ["published"]


def test_a_reinference_whose_model_is_gone_is_refused(
    spark: SparkSession,
    registered_card: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
    tmp_path: Path,
) -> None:
    """A stored batch whose model hash is not that of the version now under its name is
    refused before anything is scored, naming both short hashes."""
    first_env, first = scored_batch
    card = registered_card.record["use_case"]
    batch_id = first.loc[first["use_case"] == card, "scoring_batch_id"].iloc[0]
    env = _copy_use_case(first_env, card, tmp_path)
    scores = tmp_path / "shared" / card / "07_model_output"
    [path] = scores.glob(f"period=*/scoring_batch_id={batch_id}/{BATCH_FILE}")
    path.write_text(json.dumps({**json.loads(path.read_text()), "model_hash": "f" * 64}))
    gone, now = "f" * 12, short(registered_card.record["model_hash"])
    period = registered_card.cfg.time.validation_period
    with pytest.raises(ValueError, match=f"by model {gone} and v001 is now model {now}"):
        run_inference(env, spark, period, ENTITY, from_batch=batch_id)


def test_an_override_scores_and_is_recorded(
    spark: SparkSession,
    registered_card: Registered,
    scored_batch: tuple[EnvironmentConfig, pd.DataFrame],
    tmp_path: Path,
) -> None:
    """A call's `sources` naming a table for the card's spine (its rows as a temporary view)
    scores, and the batch's record marks the source overridden and not as trained, with the
    warning saying so."""
    card = registered_card.record["use_case"]
    env = _copy_use_case(scored_batch[0], card, tmp_path)
    view = "spine_as_table"
    read_source(spark, env, ENTITY, SPINE).createOrReplaceTempView(view)
    period = registered_card.cfg.time.validation_period
    try:
        outcome = run_inference(
            env, spark, period, ENTITY, [card], sources={SPINE: {"format": "table", "table": view}}
        )
    finally:
        spark.catalog.dropTempView(view)
    record = find_batch(env, spark, outcome["scoring_batch_id"].iloc[0])[card]
    entry = record["sources"][SPINE]
    assert (entry["table"], entry["overridden"], entry["as_trained"]) == (view, True, False)
    warning = f"source {SPINE} is read from {view} (named by the call), not where it was trained"
    assert warning in record["warnings"]


def test_the_cli_refuses_a_name_given_twice() -> None:
    """`infer` refuses a use case named twice in `--version`, and a source twice in `--source`,
    ignoring case, before anything is read: a dict would keep the last one without a word."""
    call = ["infer", "cc", "--period", "2026-11-30", "--entity", ENTITY]
    with pytest.raises(ValueError, match=r"--version names \['cc'\] more than once"):
        main([*call, "--version", "cc=v001", "--version", "CC=v002"])
    with pytest.raises(ValueError, match=r"--source names \['feed'\] more than once"):
        main([*call, "--source", "feed=one", "--source", "Feed=two"])
