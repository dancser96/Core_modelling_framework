"""One use case's scoring batch with the shared root on a second local folder, given as a
`file://` URI so that no shared path can pass through `pathlib`: the scores table's columns, a
batch published whole or not at all, and the readers (inference.md → The folders, and why). The
scored rows and the version are small constructed stand-ins, with no trained model."""

import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from pyspark.sql import DataFrame, SparkSession

from core_modelling import __version__, transport
from core_modelling.environment import (
    EnvironmentConfig,
    Roots,
    ScoreSettings,
    scores_dir,
    spark_path,
)
from core_modelling.inference.batch import (
    _PERIOD_FOLDER,
    BATCH_FILE,
    BATCH_ID,
    _matching,
    call_time,
    find_batch,
    publish_batch,
    read_scores,
    score_columns,
    scores_table,
)
from core_modelling.inference.choice import Call
from core_modelling.lifecycle.versions import RegisteredVersion

USE_CASE = "demo_use_case"
PERIOD, EARLIER = date(2026, 11, 30), date(2026, 10, 31)
REFRESHED = date(2026, 12, 1)
# Three calls' batch ids, in the order they ran, each with the version that scored
FIRST, SECOND, THIRD = "20261201T090000Z-v001", "20261202T090000Z-v002", "20261203T090000Z-v001"
COLUMNS = ["customer_id", "product", "activity", "score", "source", "date_refreshed", "use_case",
           "model_version", "model_hash", "margin", "framework_version",
           "schema_version"]  # fmt: skip
TYPES = {"customer_id": "string", "product": "string", "activity": "string", "score": "double",
         "source": "string", "date_refreshed": "date", "use_case": "string",
         "model_version": "string", "model_hash": "string", "margin": "double",
         "framework_version": "string", "schema_version": "int", "period": "date",
         "scoring_batch_id": "string"}  # fmt: skip


@pytest.fixture
def env(tmp_path: Path) -> EnvironmentConfig:
    """An environment whose shared root is a second local folder, given as a `file://` URI, and
    whose id column is `customer_id`."""
    roots = Roots(data=str(tmp_path / "data"), shared=f"file://{tmp_path / 'shared'}")
    scores = ScoreSettings(id_column="customer_id", source="team_a")
    return EnvironmentConfig(schema_version=1, entity="entity_a", roots=roots, scores=scores)


def scores_folder(tmp_path: Path) -> Path:
    """The use case's scores folder on the shared root, as the disk shows it."""
    return tmp_path / "shared" / USE_CASE / "07_model_output"


def build_version(version: str) -> RegisteredVersion:
    """A registered version as the scores table reads it: the record's labels, use case and
    model hash; no folder, bundle or resolved config."""
    record = {"use_case": USE_CASE, "model_version": version, "product": "cards",
              "activity": None, "model_hash": "a" * 64}  # fmt: skip
    return RegisteredVersion(USE_CASE, version, "", record, bundle=None, resolved=None)


def build_scored(spark: SparkSession, scores: list[float]) -> DataFrame:
    """`score_rows`' output with `keep=["unit_id"]` for one unit per score: `u0`, `u1`…"""
    rows = [(f"u{index}", score - 0.5, score, score) for index, score in enumerate(scores)]
    return spark.createDataFrame(
        rows, "unit_id string, margin double, score_raw double, score double"
    )


def build_record(batch_id: str, rows: int, period: date = PERIOD) -> dict:
    """The part of a batch's record the publish reads: its formats, batch, period and rows."""
    return {"batch_schema_version": 1, "scores_schema_version": 1, "scoring_batch_id": batch_id,
            "period": period, "use_case": USE_CASE, "id_column": "customer_id",
            "rows_scored": rows, "rows_read_back": None}  # fmt: skip


def publish(
    spark: SparkSession,
    env: EnvironmentConfig,
    batch_id: str,
    version: str = "v001",
    scores: tuple[float, ...] = (0.2, 0.5, 0.9),
    period: date = PERIOD,
) -> str:
    """Publish one batch of `scores` scored by `version`; returns its folder."""
    table = scores_table(build_scored(spark, list(scores)), build_version(version), env, REFRESHED)
    record = build_record(batch_id, len(scores), period)
    return publish_batch(env, spark, USE_CASE, period, batch_id, table, record)


def batch_on_disk(tmp_path: Path, batch_id: str) -> Path:
    """The folder of the batch `batch_id` of `PERIOD`, as the disk shows it."""
    return scores_folder(tmp_path) / "period=2026-11-30" / f"scoring_batch_id={batch_id}"


def test_the_column_order_is_pinned_and_a_clashing_id_column_is_refused(
    env: EnvironmentConfig,
) -> None:
    """The twelve columns in the contract's order, the id first under `scores.id_column`; an id
    column named like another scores column, a partition column included and in any case, is
    refused."""
    assert score_columns(env) == COLUMNS
    for name in ("score", "Period", "SCHEMA_VERSION"):
        clashing = env.model_copy(update={"scores": ScoreSettings(id_column=name)})
        with pytest.raises(ValueError, match=f"scores.id_column '{name}' is the name of"):
            score_columns(clashing)


def test_a_batch_id_is_the_call_time_and_the_version() -> None:
    """A call's time is its UTC start to the second; a batch id is that time and a version;
    `call_time` takes either and gives the time, and refuses any other text."""
    started = datetime(2026, 12, 17, 1, 2, 3, 456_789, tzinfo=UTC)
    call = Call(PERIOD, {}, None, started)
    assert call.time == "20261217T010203Z"
    for batch_id in ("20261217T010203Z-v001", "20261217T010203Z-v1000"):
        assert re.fullmatch(BATCH_ID, batch_id) and call_time(batch_id) == call.time
    assert call_time(call.time) == call.time
    for wrong in ("20261217T010203Z-3f9a", "20261217T010203Z-r001", "20261217T010203Z-", "v001"):
        assert not re.fullmatch(BATCH_ID, wrong)
        with pytest.raises(ValueError, match="is neither a call's time nor a batch id"):
            call_time(wrong)


def test_a_folder_name_the_engines_read_must_be_one_the_framework_publishes() -> None:
    """The readers skip a name starting with `.`, or with `_` and holding no `=`, as Spark, Hive
    and Impala all do, and refuse any other name that is no period folder, naming the folder
    and the name: Spark reads `_name=value` as a partition folder."""
    names = [
        "_staging-20261130T235959Z-v001",
        ".hidden",
        "period=2026-10-31",
        "period=2026-11-30",
    ]
    assert _matching(names, _PERIOD_FOLDER, "scores") == ["2026-10-31", "2026-11-30"]
    for stray in ("period=2026-11-30 copy", "_period=2026-09-30"):
        with pytest.raises(ValueError, match=f"^scores holds '{stray}', which Spark"):
            _matching([*names, stray], _PERIOD_FOLDER, "scores")


def test_a_use_case_folder_reads_back_with_its_partition_columns(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A published batch is its period's folder with nothing staged left; Spark pointed at the
    use case's folder reads the twelve columns typed as the contract says, then `period` as a
    date and the batch id as text, and skips `_batch.json`, which records the rows read back
    and the UTC time the publish finished, to the second."""
    before = datetime.now(UTC).replace(microsecond=0)
    folder = publish(spark, env, FIRST)
    assert folder == scores_dir(env, USE_CASE, "period=2026-11-30", f"scoring_batch_id={FIRST}")
    assert transport.list_names(spark, scores_dir(env, USE_CASE)) == ["period=2026-11-30"]
    table = spark.read.parquet(spark_path(scores_dir(env, USE_CASE)))
    assert {field.name: field.dataType.simpleString() for field in table.schema} == TYPES
    assert table.columns == [*COLUMNS, "period", "scoring_batch_id"]
    row = table.where("customer_id = 'u0'").collect()
    assert [item.asDict() for item in row] == [
        {"customer_id": "u0", "product": "cards", "activity": None, "score": 0.2,
         "source": "team_a", "date_refreshed": REFRESHED, "use_case": USE_CASE,
         "model_version": "v001", "model_hash": "a" * 64, "margin": 0.2 - 0.5,
         "framework_version": __version__, "schema_version": 1, "period": PERIOD,
         "scoring_batch_id": FIRST}
    ]  # fmt: skip
    record = json.loads((batch_on_disk(tmp_path, FIRST) / BATCH_FILE).read_text())
    assert (record["rows_scored"], record["rows_read_back"]) == (3, 3)
    assert record["period"] == str(PERIOD)
    finished = datetime.fromisoformat(record["finished_at"])
    assert finished.tzinfo == UTC and before <= finished <= datetime.now(UTC)
    assert record["finished_at"] == finished.isoformat(timespec="seconds")


def test_a_rerun_is_a_second_batch_and_read_scores_reads_the_newest(
    spark: SparkSession, env: EnvironmentConfig
) -> None:
    """A rerun of a period is a second batch folder beside the first; `read_scores` reads the
    newest batch of each period (the one period when named) with the fourteen columns, and
    refuses a use case or a period with none; `find_batch` finds the older batch's record by
    its id or by its call's time alone."""
    publish(spark, env, FIRST, "v001")
    publish(spark, env, SECOND, "v002", scores=(0.4, 0.6))
    publish(spark, env, THIRD, "v001", period=EARLIER)
    batches = transport.list_names(spark, scores_dir(env, USE_CASE, "period=2026-11-30"))
    assert batches == [f"scoring_batch_id={FIRST}", f"scoring_batch_id={SECOND}"]
    newest = read_scores(env, spark, [USE_CASE], PERIOD)
    assert newest.columns == [*COLUMNS, "period", "scoring_batch_id"]
    assert {field.name: field.dataType.simpleString() for field in newest.schema} == TYPES
    picked = newest.select("customer_id", "model_version", "period", "scoring_batch_id")
    assert sorted(map(tuple, picked.collect())) == [
        ("u0", "v002", PERIOD, SECOND),
        ("u1", "v002", PERIOD, SECOND),
    ]
    every = read_scores(env, spark, [USE_CASE]).groupBy("period", "scoring_batch_id").count()
    assert sorted(map(tuple, every.collect())) == [(EARLIER, THIRD, 3), (PERIOD, SECOND, 2)]
    with pytest.raises(FileNotFoundError, match="'other_use_case' has no published batch"):
        read_scores(env, spark, [USE_CASE, "other_use_case"], PERIOD)
    with pytest.raises(FileNotFoundError, match="no published batch for the period 2026-09-30"):
        read_scores(env, spark, [USE_CASE], date(2026, 9, 30))
    found = find_batch(env, spark, FIRST)
    assert list(found) == [USE_CASE]
    assert (found[USE_CASE]["scoring_batch_id"], found[USE_CASE]["rows_read_back"]) == (FIRST, 3)
    assert find_batch(env, spark, call_time(FIRST)) == found
    with pytest.raises(FileNotFoundError, match="holds a batch of the call 20261204T090000Z$"):
        find_batch(env, spark, "20261204T090000Z-v001")


@pytest.mark.parametrize("key", ["batch_schema_version", "scores_schema_version"])
def test_a_batch_of_another_format_is_refused_by_both_readers(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path, key: str
) -> None:
    """A batch whose record has another `batch_schema_version` or `scores_schema_version` is
    refused by `read_scores` and `find_batch`, naming its folder and both numbers."""
    publish(spark, env, FIRST)
    path = batch_on_disk(tmp_path, FIRST) / BATCH_FILE
    path.write_text(json.dumps({**json.loads(path.read_text()), key: 2}))
    refused = rf"scoring_batch_id={FIRST}: {key} 2; this framework reads 1"
    with pytest.raises(ValueError, match=refused):
        read_scores(env, spark, [USE_CASE], PERIOD)
    with pytest.raises(ValueError, match=refused):
        find_batch(env, spark, FIRST)


def test_find_batch_refuses_a_record_of_another_use_case(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A batch whose record names another use case than its folder is refused by `find_batch`,
    naming both."""
    publish(spark, env, FIRST)
    path = batch_on_disk(tmp_path, FIRST) / BATCH_FILE
    path.write_text(json.dumps({**json.loads(path.read_text()), "use_case": "other_use_case"}))
    refused = f"records use_case 'other_use_case', not its folder's '{USE_CASE}'"
    with pytest.raises(ValueError, match=refused):
        find_batch(env, spark, FIRST)


def test_read_scores_refuses_a_batch_moved_under_another_period(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A published batch whose folder is moved under another period's folder is refused by
    `read_scores`, naming the key and both periods: the period comes from the folder name, so it
    is checked against the record's."""
    publish(spark, env, FIRST)
    moved = scores_folder(tmp_path) / "period=2026-10-31" / f"scoring_batch_id={FIRST}"
    moved.parent.mkdir()
    batch_on_disk(tmp_path, FIRST).rename(moved)
    with pytest.raises(ValueError, match="records period '2026-11-30', not its folder's '2026-10"):
        read_scores(env, spark, [USE_CASE], EARLIER)


def test_a_failed_publish_removes_its_own_staging_and_keeps_one_left_behind(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A staging folder left by a killed call is named by every later call and never deleted;
    a publish whose rows read back differ from those scored removes what it staged and
    publishes nothing; a record of another batch, scores format or id column, a `rows_scored`
    that is no int,
    a period that is a datetime and a name that is no batch id are refused before anything is
    staged."""
    left = scores_folder(tmp_path) / "_staging-20261130T235959Z-v001"
    left.mkdir(parents=True)
    (left / "part-0.parquet").write_bytes(b"left")
    table = scores_table(
        build_scored(spark, [0.2, 0.5, 0.9]), build_version("v001"), env, REFRESHED
    )
    with pytest.raises(ValueError, match="3 rows read back, 4 scored; nothing was published"):
        publish_batch(env, spark, USE_CASE, PERIOD, FIRST, table, build_record(FIRST, 4))
    assert left.name in capsys.readouterr().out
    assert [path.name for path in scores_folder(tmp_path).iterdir()] == [left.name]
    with pytest.raises(ValueError, match="where it is published as"):
        publish_batch(env, spark, USE_CASE, PERIOD, FIRST, table, build_record(SECOND, 3))
    with pytest.raises(ValueError, match="'scores_schema_version': 2, 'scoring_batch_id'"):
        record = {**build_record(FIRST, 3), "scores_schema_version": 2}
        publish_batch(env, spark, USE_CASE, PERIOD, FIRST, table, record)
    with pytest.raises(ValueError, match="'id_column': 'unit_id'}, where it is published as"):
        record = {**build_record(FIRST, 3), "id_column": "unit_id"}
        publish_batch(env, spark, USE_CASE, PERIOD, FIRST, table, record)
    with pytest.raises(ValueError, match="rows_scored '3', not an int"):
        record = {**build_record(FIRST, 3), "rows_scored": "3"}
        publish_batch(env, spark, USE_CASE, PERIOD, FIRST, table, record)
    with pytest.raises(ValueError, match=r"the period is datetime\.datetime\(2026, 11, 30, 0, 0\)"):
        midnight = datetime(2026, 11, 30)
        record = build_record(FIRST, 3, midnight)
        publish_batch(env, spark, USE_CASE, midnight, FIRST, table, record)
    with pytest.raises(ValueError, match="'../escape' is not a batch id"):
        publish_batch(env, spark, USE_CASE, PERIOD, "../escape", table, build_record(FIRST, 3))
    publish(spark, env, SECOND)
    assert left.name in capsys.readouterr().out
    names = transport.list_names(spark, scores_dir(env, USE_CASE))
    assert names == [left.name, "period=2026-11-30"]
    assert (left / "part-0.parquet").read_bytes() == b"left"
    assert read_scores(env, spark, [USE_CASE]).count() == 3


def test_read_scores_refuses_a_batch_whose_files_were_lost(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A batch that lost a part file after its publication, and one that lost them all, are
    refused by `read_scores`, naming the folder and both counts, never read short or left to
    Spark's schema inference."""
    publish(spark, env, FIRST)
    # Spark writes an empty part file for partition 0, the smallest, so the largest holds rows.
    parts = sorted(batch_on_disk(tmp_path, FIRST).glob("part-*"), key=lambda p: p.stat().st_size)
    parts[-1].unlink()
    folder = re.escape(scores_dir(env, USE_CASE, "period=2026-11-30", f"scoring_batch_id={FIRST}"))
    with pytest.raises(ValueError, match=rf"^{folder}: its files hold [0-2] rows, where its "):
        read_scores(env, spark, [USE_CASE], PERIOD)
    for part in parts[:-1]:
        part.unlink()
    with pytest.raises(
        ValueError, match=r"its files hold 0 rows, where its _batch\.json read back 3"
    ):
        read_scores(env, spark, [USE_CASE], PERIOD)


def test_find_batch_skips_a_stray_name_in_another_use_case(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A name that fits no period folder under another use case's scores does not stop
    `find_batch` from finding the batch; `read_scores` of that use case refuses it."""
    publish(spark, env, FIRST)
    (tmp_path / "shared" / "other_use_case" / "07_model_output" / "backup").mkdir(parents=True)
    assert list(find_batch(env, spark, FIRST)) == [USE_CASE]
    with pytest.raises(ValueError, match="07_model_output holds 'backup', which Spark"):
        read_scores(env, spark, ["other_use_case"])


def test_a_published_batch_is_never_overwritten(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A publish onto a batch folder that exists is refused by the exclusive rename: the first
    batch stays whole and the second publish's staging folder is removed."""
    publish(spark, env, FIRST)
    with pytest.raises(FileExistsError, match="exists; this call published nothing"):
        publish(spark, env, FIRST, scores=(0.4, 0.6))
    assert [path.name for path in scores_folder(tmp_path).iterdir()] == ["period=2026-11-30"]
    assert read_scores(env, spark, [USE_CASE]).count() == 3
