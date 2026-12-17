"""One use case's scoring batch: the scores table, its publication whole or not at all, and
reading batches back (inference.md → The folders, and why; The contract of M2.4).

A batch is the folder `<shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`:
the scores table's parquet files and the batch's record, `_batch.json`. The two partition
columns live in the folder names only, so Spark, Hive and Impala read a use case's folder as one
table. `publish_batch` publishes as the version store does (`lifecycle/versions.py`), through
the transport's `move_into_place` and `discard`: one Spark write into `_staging-<id>` beside the
periods, the rows read back and counted, the record written, then the one rename that refuses an
existing name, which on HDFS is a single step. A call removes only the staging folder it made;
one left by a killed call is named, never deleted. Any other name in the table's folders that
the engines would read is refused by `read_scores`.
A rerun of a period is a new batch beside the old one, and the readers take the newest. Paths
are text and go through the transport and `spark_path`, so the same code runs on `hdfs://`.
"""

import json
import re
import secrets
from datetime import UTC, date, datetime
from functools import reduce

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StringType

from core_modelling import __version__, transport
from core_modelling.artifacts import json_text
from core_modelling.environment import EnvironmentConfig, scores_dir, spark_path
from core_modelling.lifecycle.versions import STAGING_PREFIX, RegisteredVersion
from core_modelling.model.bundle import OUTPUT_COLUMNS

SCORES_SCHEMA_VERSION = 1
BATCH_SCHEMA_VERSION = 1
BATCH_FILE = "_batch.json"
# The columns after the id, in D-143 (f)'s order (inference.md); only ever added at the end.
COLUMNS_AFTER_ID = ("product", "activity", "score", "source", "date_refreshed", "use_case",
                 "model_version", "model_hash", "margin", "framework_version",
                 "schema_version")  # fmt: skip
PARTITION_COLUMNS = ("period", "scoring_batch_id")  # from the folder names only
BATCH_ID = r"\d{8}T\d{6}Z-[0-9a-f]{4}"  # the UTC time to the second, then a token
_PERIOD_FOLDER = re.compile(r"period=(\d{4}-\d{2}-\d{2})")
_BATCH_FOLDER = re.compile(rf"scoring_batch_id=({BATCH_ID})")


def new_batch_id() -> str:
    """A new batch id, the UTC time to the second and a short random token
    (`20261214T093015Z-3f9a`): fixed width, so the ids sort by their time."""
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}"


def score_columns(env: EnvironmentConfig) -> list[str]:
    """The twelve columns inside a batch's files, in their order: the id under
    `scores.id_column`, then `COLUMNS_AFTER_ID`. An id column named like another scores column,
    the two partition columns included and ignoring case as Spark, Hive and Impala do, is
    refused."""
    columns = [env.scores.id_column, *COLUMNS_AFTER_ID]
    names = [name.lower() for name in [*columns, *PARTITION_COLUMNS]]
    if len(set(names)) < len(names):
        raise ValueError(
            f"scores.id_column {env.scores.id_column!r} is the name of another scores column "
            f"(ignoring case, {[*COLUMNS_AFTER_ID, *PARTITION_COLUMNS]}): name the id column "
            "otherwise in the environment file"
        )
    return columns


def scores_table(
    scored: DataFrame, version: RegisteredVersion, env: EnvironmentConfig, refreshed: date
) -> DataFrame:
    """The scores table of one use case's batch, one row per row of `scored`. `scored` is
    `score_rows`' output with `keep=["unit_id"]`: `unit_id` as text, then `margin`,
    `score_raw` and `score` as doubles. Returns the twelve columns of `score_columns`, typed as
    inference.md's table says: the id as text, `date_refreshed` the date `refreshed`,
    `schema_version` a 32-bit integer; the labels, the use case and the model hash from the
    version's record (null labels when unset), `source` from the environment file."""
    columns = score_columns(env)
    _check_scored(scored)
    record = version.record
    values = {
        "product": F.lit(record["product"]).cast("string"),
        "activity": F.lit(record["activity"]).cast("string"),
        "score": F.col("score").cast("double"),
        "source": F.lit(env.scores.source).cast("string"),
        "date_refreshed": F.lit(refreshed).cast("date"),
        "use_case": F.lit(record["use_case"]).cast("string"),
        "model_version": F.lit(version.version).cast("string"),
        "model_hash": F.lit(record["model_hash"]).cast("string"),
        "margin": F.col("margin").cast("double"),
        "framework_version": F.lit(__version__).cast("string"),
        "schema_version": F.lit(SCORES_SCHEMA_VERSION).cast("int"),
    }
    return scored.select(
        F.col("unit_id").alias(columns[0]),
        *(values[name].alias(name) for name in COLUMNS_AFTER_ID),
    )


def _check_scored(scored: DataFrame) -> None:
    """Refuse rows that are not `score_rows`' output with `keep=["unit_id"]`, or whose
    `unit_id` is not text: a cast here could change an id (a double's `1.0E7`)."""
    expected = ["unit_id", *OUTPUT_COLUMNS]
    if scored.columns != expected:
        raise ValueError(
            f"the scored rows hold {scored.columns}; the scores table is built from score_rows' "
            f"output with keep=['unit_id'], {expected}"
        )
    found = scored.schema["unit_id"].dataType
    if not isinstance(found, StringType):
        raise ValueError(
            f"the scored rows' unit_id is {found.simpleString()}, not text: the id is cast to "
            "text when the sources are read"
        )


def publish_batch(
    env: EnvironmentConfig,
    spark: SparkSession,
    use_case: str,
    period: date,
    batch_id: str,
    table: DataFrame,
    record: dict,
) -> str:
    """Publish `table` (`scores_table`'s) and `record` as the batch `batch_id` of `use_case` for
    `period`, whole or not at all, and return the batch's folder. Staging folders already there
    are printed; one Spark write into `_staging-<id>`, the rows read back and counted against
    `record["rows_scored"]`, `_batch.json` written with `rows_read_back` and `finished_at` (the
    UTC time to the second, ISO), then the exclusive rename into
    `period=<yyyy-MM-dd>/scoring_batch_id=<id>/`. On any failure the call removes its own
    staging folder, and nothing else."""
    _check_publishable(env, table, record, period, batch_id)
    rows_scored = record["rows_scored"]
    staging = scores_dir(env, use_case, f"{STAGING_PREFIX}{batch_id}")
    target = _batch_folder(env, use_case, period, batch_id)
    _check_staging(spark, scores_dir(env, use_case), f"{STAGING_PREFIX}{batch_id}")
    try:
        table.write.mode("errorifexists").parquet(spark_path(staging))
        counted = spark.read.parquet(spark_path(staging)).count()
        if counted != rows_scored:
            raise ValueError(
                f"{staging}: {counted} rows read back, {rows_scored} scored; nothing was published"
            )
        finished = datetime.now(UTC).isoformat(timespec="seconds")
        written = {**record, "rows_read_back": counted, "finished_at": finished}
        text = json_text(written, BATCH_FILE)
        transport.write_bytes(spark, f"{staging}/{BATCH_FILE}", text.encode("utf-8"))
        transport.move_into_place(
            spark,
            staging,
            target,
            taken=f"{target} exists: this batch is published already; this call published nothing",
            published=f"{target} is there: this call may have published it",
        )
    except BaseException as error:
        transport.discard(spark, staging, error)
        raise
    return target


def _check_publishable(
    env: EnvironmentConfig, table: DataFrame, record: dict, period: date, batch_id: str
) -> None:
    """Refuse, before anything is staged: a batch id that is not one (it would also lead a path
    elsewhere); a period that is not exactly a date, since a datetime names a folder
    (`period=2026-11-30 00:00:00`) the readers never find; a table without the scores table's
    columns; a record of another batch or scores format, batch, period or id column than the
    folder and table it is published as; and a record whose `rows_scored`, which the rows read
    back are counted against, is not an int."""
    _check_batch_id(batch_id)
    if type(period) is not date:  # isinstance would let a datetime through
        raise ValueError(
            f"the period is {period!r}, a {type(period).__name__}, not a date; nothing was "
            "published"
        )
    columns = score_columns(env)
    if table.columns != columns:
        raise ValueError(
            f"the table holds {table.columns}, not the scores table's {columns}: build it with "
            "scores_table; nothing was published"
        )
    expected = {"batch_schema_version": BATCH_SCHEMA_VERSION,
                "scores_schema_version": SCORES_SCHEMA_VERSION, "scoring_batch_id": batch_id,
                "period": str(period), "id_column": columns[0]}  # fmt: skip
    found = {key: record.get(key) for key in expected} | {"period": str(record.get("period"))}
    if found != expected:
        raise ValueError(
            f"the batch's record holds {found}, where it is published as {expected}, the id "
            "column the table's first; nothing was published"
        )
    rows = record.get("rows_scored")
    if type(rows) is not int:  # isinstance would let a bool through
        raise ValueError(
            f"the batch's record holds rows_scored {rows!r}, not an int; nothing was published"
        )


def _check_staging(spark: SparkSession, scores: str, own: str) -> None:
    """Print the staging folders under the use case's scores folder `scores`, left by a call
    that did not finish or made by one running now: the framework never deletes them. One
    named `own`, this call's, is refused: a batch id is used once, so it is not this call's."""
    left = [name for name in transport.list_names(spark, scores) if name.startswith(STAGING_PREFIX)]
    if left:
        print(
            f"{scores}: {left} left by a call that did not finish, or made by one running now; "
            "the framework never deletes them"
        )
    if own in left:
        raise FileExistsError(
            f"{scores}/{own} exists, so its batch id is taken; nothing was published"
        )


def read_scores(
    env: EnvironmentConfig, spark: SparkSession, use_cases: list[str], period: date | None = None
) -> DataFrame:
    """The scores of `use_cases`: per use case and period (`period` alone, when given) its
    newest batch, read from that batch's folder alone after its record is checked
    (`_read_batch_record`). Returns the fourteen columns: the twelve of `score_columns`, the id
    under this environment's `scores.id_column`, then `period` as a date and `scoring_batch_id`
    as text, from the folder names. A use case with no batch (for `period`) is refused, and so is
    a batch whose files no longer hold the rows its record read back: each batch read costs one
    Spark count, answered from the parquet footers."""
    id_column = score_columns(env)[0]
    if not use_cases or len({name.lower() for name in use_cases}) < len(use_cases):
        raise ValueError(f"read_scores takes one or more use cases, each once, not {use_cases}")
    frames = [
        _read_batch_rows(env, spark, use_case, day, batch_id, id_column)
        for use_case in use_cases
        for day, batch_id in _newest_batches(env, spark, use_case, period).items()
    ]
    return reduce(DataFrame.unionByName, frames)


def _newest_batches(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, period: date | None
) -> dict[str, str]:
    """The newest batch id of `use_case` by period (`yyyy-MM-dd`), for `period` alone when
    given; a use case with none is refused, naming it."""
    scores = scores_dir(env, use_case)
    days = _matching(transport.list_names(spark, scores), _PERIOD_FOLDER, scores)
    if period is not None:
        days = [day for day in days if day == str(period)]
    newest = {}
    for day in days:
        folder = f"{scores}/period={day}"
        ids = _matching(transport.list_names(spark, folder), _BATCH_FOLDER, folder)
        if ids:
            newest[day] = _newest(ids, folder)
    if not newest:
        wanted = "for any period" if period is None else f"for the period {period}"
        raise FileNotFoundError(
            f"use case {use_case!r} has no published batch {wanted} in {scores}"
        )
    return newest


def _newest(batch_ids: list[str], where: str) -> str:
    """The newest of the batches `batch_ids` of the period folder `where`, by the time in their
    ids; two that ran in the same second are refused, since neither is the newer."""
    newest = max(batch_ids)
    tied = [batch for batch in batch_ids if batch.split("-")[0] == newest.split("-")[0]]
    if len(tied) > 1:
        raise ValueError(
            f"{where}: the batches {tied} ran in the same second, so none is the newest: rename "
            "one of the two batch folders to a name that starts with _ and holds no = (such as "
            "_superseded-<id>), which the readers and Spark, Hive and Impala skip"
        )
    return newest


def _read_batch_rows(
    env: EnvironmentConfig,
    spark: SparkSession,
    use_case: str,
    day: str,
    batch_id: str,
    id_column: str,
) -> DataFrame:
    """One batch's rows from its folder: the id from the column its record names, renamed to
    `id_column`, the other eleven columns, then `period` (the date `day`) and
    `scoring_batch_id`."""
    folder = _batch_folder(env, use_case, day, batch_id)
    record = _read_batch_record(spark, folder, batch_id, use_case, day)
    rows = _read_counted(spark, folder, record.get("rows_read_back"))
    return rows.select(
        F.col(record["id_column"]).alias(id_column),
        *COLUMNS_AFTER_ID,
        F.lit(day).cast("date").alias("period"),
        F.lit(batch_id).alias("scoring_batch_id"),
    )


def _read_counted(spark: SparkSession, folder: str, read_back: int | None) -> DataFrame:
    """The parquet files of the batch at `folder`, refused, naming the folder and both counts,
    unless they hold `read_back` rows, the count its record stored at publication: files lost
    or added since. A folder with no data file is counted 0 without Spark, whose schema
    inference would fail on it with no word of the batch, and is refused whatever its record
    says."""
    files = [
        name for name in transport.list_names(spark, folder) if not name.startswith(("_", "."))
    ]
    rows = spark.read.parquet(spark_path(folder)) if files else None
    counted = 0 if rows is None else rows.count()
    if rows is None or counted != read_back:
        raise ValueError(
            f"{folder}: its files hold {counted} rows, where its {BATCH_FILE} read back "
            f"{read_back}: files were lost or added since it was published; nothing was read"
        )
    return rows


def find_batch(env: EnvironmentConfig, spark: SparkSession, batch_id: str) -> dict[str, dict]:
    """The stored records of the batch `batch_id` by use case, keyed by the use case folders'
    names as listed: every use case folder under the shared root with that batch in one of its
    periods. Names under a scores folder that fit no period folder are skipped, since one batch
    is looked up (`read_scores` refuses them). No batch found is refused, and so are a use case
    holding it in two periods, which no call publishes, and a record `_read_batch_record`
    refuses."""
    _check_batch_id(batch_id)
    root = env.roots.shared or env.roots.data  # a null shared root is the data root
    records = {}
    for use_case in transport.list_names(spark, root):
        scores = scores_dir(env, use_case)
        days = [match.group(1) for name in transport.list_names(spark, scores)
                if (match := _PERIOD_FOLDER.fullmatch(name))]  # fmt: skip
        folders = {day: _batch_folder(env, use_case, day, batch_id) for day in days}
        held = {day: folder for day, folder in folders.items() if transport.exists(spark, folder)}
        if len(held) > 1:
            raise ValueError(
                f"batch {batch_id} is in several periods of {use_case!r}: {list(held.values())}"
            )
        for day, folder in held.items():
            records[use_case] = _read_batch_record(spark, folder, batch_id, use_case, day)
    if not records:
        raise FileNotFoundError(f"no use case under {root} holds the batch {batch_id}")
    return records


def _read_batch_record(
    spark: SparkSession, folder: str, batch_id: str, use_case: str, period: str
) -> dict:
    """The record (`_batch.json`) of the batch `batch_id` published at `folder`, the folder of
    `use_case` and of the period `period` (`yyyy-MM-dd`). A missing one, one that is no JSON
    object, one of another `batch_schema_version` or `scores_schema_version` (both numbers
    named), one of another batch, and one `_check_record_folder` refuses are refused, naming the
    folder."""
    path = f"{folder}/{BATCH_FILE}"
    if not transport.exists(spark, path):
        raise FileNotFoundError(f"{folder} holds no {BATCH_FILE}: it is no published batch")
    try:
        record = json.loads(transport.read_bytes(spark, path))
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        raise ValueError(f"{path} is not valid JSON ({err})") from err
    if not isinstance(record, dict):
        raise ValueError(f"{path} holds a {type(record).__name__}, not a JSON object")
    for key, known in (("batch_schema_version", BATCH_SCHEMA_VERSION),
                       ("scores_schema_version", SCORES_SCHEMA_VERSION)):  # fmt: skip
        if record.get(key) != known:
            raise ValueError(
                f"{folder}: {key} {record.get(key)}; this framework reads {known}: read it with "
                "the framework version that published it"
            )
    if record.get("scoring_batch_id") != batch_id:
        raise ValueError(
            f"{path} records the batch {record.get('scoring_batch_id')}, not {batch_id}: a "
            "record belongs to the one folder it is published as"
        )
    _check_record_folder(record, path, use_case, period)
    return record


def _check_record_folder(record: dict, path: str, use_case: str, period: str) -> None:
    """Refuse the record at `path` when its `use_case` (ignoring case: a use case's folder is its
    name lower-cased, `scores_dir`) or its `period` is not its folder's, naming the key and both
    values, and when it names no `id_column`, which the rows' id is read from."""
    found = {"use_case": str(record.get("use_case")).lower(), "period": record.get("period")}
    for key, wanted in (("use_case", use_case.lower()), ("period", period)):
        if found[key] != wanted:
            raise ValueError(
                f"{path} records {key} {record.get(key)!r}, not its folder's {wanted!r}: a "
                "record belongs to the one folder it is published as"
            )
    if not isinstance(record.get("id_column"), str):
        raise ValueError(
            f"{path} records id_column {record.get('id_column')!r}, not a column name: its rows' "
            "id cannot be read"
        )


def _batch_folder(env: EnvironmentConfig, use_case: str, period: date | str, batch_id: str) -> str:
    """`<shared>/<use_case>/07_model_output/period=<yyyy-MM-dd>/scoring_batch_id=<id>`."""
    return scores_dir(env, use_case, f"period={period}", f"scoring_batch_id={batch_id}")


def _matching(names: list[str], pattern: re.Pattern, folder: str) -> list[str]:
    """The values in the names `names` listed under `folder`, each matched whole by `pattern`.
    A name starting with `.`, or with `_` and holding no `=`, is skipped, as Spark, Hive and
    Impala all skip it (Spark reads `_name=value` as a partition folder); any other name that
    does not fit is refused, since the engines would read it as part of the table."""
    values = []
    for name in names:
        if name.startswith(".") or (name.startswith("_") and "=" not in name):
            continue
        match = pattern.fullmatch(name)
        if match is None:
            raise ValueError(
                f"{folder} holds {name!r}, which Spark, Hive or Impala reads as part of the "
                f"scores table, but no folder the framework publishes ({pattern.pattern}): move "
                "it out, or start its name with _ and keep = out of it"
            )
        values.append(match.group(1))
    return values


def _check_batch_id(batch_id: str) -> None:
    """Refuse a name that is not a batch id (`20261214T093015Z-3f9a`)."""
    if not isinstance(batch_id, str) or not re.fullmatch(BATCH_ID, batch_id):
        raise ValueError(
            f"{batch_id!r} is not a batch id: the UTC time and a token, such as "
            "20261214T093015Z-3f9a"
        )
