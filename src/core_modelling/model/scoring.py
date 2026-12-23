"""Scoring: the one path from raw feature values to `margin`, `score_raw` and `score`.

`score_frame` encodes a pandas frame with the bundle's encoder, predicts the margin through the
family and applies the calibration; Training's self-check (`check_bundle`), Evaluation and
Inference all score through it. `score_rows` scores a Spark frame with it and counts the
encoder's nulls and unseen levels beside, where `spark.python_on` says (D-144 (d)):

- `driver`, the default: the pruned rows are persisted and split into hash buckets of
  `unit_id`, as many as keep one collect inside the collect budget and the session's result
  limit; each chunk is collected, scored and counted on the driver, and the chunks' scores go
  back as one Spark frame. Nothing runs Python on Spark's workers. The budget sizes a chunk
  only: the driver's JVM holds every chunk's kept columns and scores until they are written.
  The round trip needs Arrow without its fallback, which is checked.
- `executors`: `mapInPandas` runs `score_frame` on Spark's Python workers, and the counts take
  a second pass. The driver ships the bundle's bytes in the function's closure, never a path,
  so an executor needs no access to the folder; each partition refuses a model library version
  other than the driver's, builds the bundle once from those bytes, verifying `model_hash`
  again, and writes nothing to disk. A partition predicts on its task's CPUs
  (`spark.task.cpus`): LightGBM and XGBoost default to every core of the host, which the
  executor's other tasks share (measured; CatBoost's default too, though its scoring measured
  near one core), and the scores are the same at any count.

Both modes score with `score_frame` and count with `_count_encoding`, so their scores and
counts are equal to the last bit, with one exception no feature has today: pandas holds an
integer column as floats in a chunk or batch with a null, so an integer-typed categorical's
level above 2^53 can code differently from mode to mode. Both modes refuse a frame with no
rows; a row with nulls is scored like any other.
"""

from collections.abc import Iterator
from functools import reduce

import numpy as np
import pandas as pd
from pyspark import TaskContext
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

from core_modelling.config.identities import short
from core_modelling.dataset.collect import count_chunks, estimate_collect
from core_modelling.environment import EnvironmentConfig
from core_modelling.libraries import library_version
from core_modelling.model.bundle import OUTPUT_COLUMNS, Bundle, build_bundle, read_bundle_files
from core_modelling.model.calibration import apply_calibration
from core_modelling.model.encoder import encode_frame
from core_modelling.model.families import FAMILIES

COUNT_COLUMNS = ["group", "feature", "rows", "nulls", "unseen"]  # what `score_rows` counts
# `unseen` is null where the feature's kind has no unseen level (a numeric)
COUNT_TYPES = {"rows": "int64", "nulls": "int64", "unseen": "Int64"}
ARROW_SETTINGS = {  # as `get_spark_session` sets them; driver mode's round trip needs both
    "spark.sql.execution.arrow.pyspark.enabled": "true",
    "spark.sql.execution.arrow.pyspark.fallback.enabled": "false",
}
NO_ROWS = "score_rows: the frame has no rows, so there is nothing to score"


def score_frame(bundle: Bundle, frame: pd.DataFrame, threads: int | None = None) -> pd.DataFrame:
    """The scores of a frame of raw feature values (any rows holding the bundle's features; a
    missing one fails in `encode_frame`): `OUTPUT_COLUMNS` as float64 on the frame's index. A
    non-finite value fails loud (the `log` link overflows to inf near a margin of 710).
    `threads` caps the model library's threads (None: its default, every core); the scores are
    the same at any count."""
    encoded, _ = encode_frame(frame, bundle.encoder)
    margin = FAMILIES[bundle.family].predict(bundle.booster, encoded, threads)
    score_raw, score = apply_calibration(margin, bundle.calibration, bundle.task)
    columns = {"margin": margin, "score_raw": score_raw, "score": score}
    for name, values in columns.items():
        count = int((~np.isfinite(values)).sum())
        if count:
            raise ValueError(
                f"the bundle {short(bundle.model_hash)} gives {count} of {len(values)} rows a "
                f"non-finite {name}; a score is always a finite number"
            )
    return pd.DataFrame(columns, index=frame.index, columns=OUTPUT_COLUMNS)


def check_bundle(
    bundle: Bundle, sample: pd.DataFrame, expected: pd.DataFrame, threads: int | None = None
) -> None:
    """The self-check at save: the bundle as reloaded from its folder must score `sample` (raw
    feature values, about 1,000 train rows) exactly as `expected` (the model in memory's
    `OUTPUT_COLUMNS` on the sample's index), predicted on `threads`. An empty sample, a
    difference or a non-finite expectation fails loud, naming the first such column and the
    largest difference."""
    name = f"the bundle {short(bundle.model_hash)}"
    if sample.empty:
        raise ValueError(f"{name}: the self-check got no rows to score; it compares nothing")
    scores = score_frame(bundle, sample, threads)
    missing = [column for column in OUTPUT_COLUMNS if column not in expected.columns]
    if missing:
        raise ValueError(f"{name}: the expected scores lack the columns {missing}")
    if not expected.index.equals(scores.index):
        raise ValueError(
            f"{name}: the expected scores are not on the sample's index; score the same rows "
            "in the same order"
        )
    for column in OUTPUT_COLUMNS:
        found, wanted = scores[column].to_numpy(), expected[column].to_numpy(dtype=np.float64)
        if not np.isfinite(wanted).all():  # `score_frame` refused any in `found`
            raise ValueError(
                f"{name}: the expected scores hold a non-finite {column}; a score is always "
                "a finite number"
            )
        if not np.array_equal(found, wanted):
            raise ValueError(
                f"{name}: the reloaded bundle's {column} differs from the model in memory by "
                f"up to {np.abs(found - wanted).max():.3g}; the bundle does not score as the "
                "trained model did, so it must not be used"
            )


def score_rows(
    env: EnvironmentConfig,
    spark: SparkSession,
    folder: str,
    rows: DataFrame,
    keep: list[str],
    group: str | None = None,
) -> tuple[DataFrame, pd.DataFrame]:
    """`rows` (one row per client and period, `unit_id` among the columns) scored by the bundle
    at `folder` where `env.spark.python_on` says, and the encoder's counts.

    Returns the scores as a Spark frame, one row per input row: the `keep` columns with their
    Spark types, then `OUTPUT_COLUMNS` as doubles; and the counts as pandas, `COUNT_COLUMNS` by
    group and then in the bundle's feature order: per value of the column `group` and feature
    the rows and the encoder's nulls and unseen levels (`COUNT_TYPES`). A row whose `group` is
    null is scored and not counted; None counts every row as one group, whose `group` is None.
    The columns are checked and the bundle is built and verified once from the folder's bytes
    before Spark runs; both modes give the same scores and counts to the last bit, and both
    refuse a frame with no rows (`NO_ROWS`)."""
    files = read_bundle_files(folder)
    bundle = build_bundle(files, folder)
    _check_spark_columns(folder, rows, keep, bundle.features, group)
    scores = [StructField(name, DoubleType()) for name in OUTPUT_COLUMNS]
    schema = StructType([rows.schema[name] for name in keep] + scores)
    if env.spark.python_on == "executors":
        if rows.isEmpty():
            raise ValueError(NO_ROWS)
        scored = _score_on_executors(files, bundle, folder, rows, keep, schema)
        return scored, _order_counts(_count_on_executors(rows, bundle, group), bundle.features)
    return _score_on_driver(env, spark, bundle, rows, keep, group, schema)


def _score_on_driver(
    env: EnvironmentConfig,
    spark: SparkSession,
    bundle: Bundle,
    rows: DataFrame,
    keep: list[str],
    group: str | None,
    schema: StructType,
) -> tuple[DataFrame, pd.DataFrame]:
    """`score_rows` under `driver`: the rows pruned to `keep`, the features, `group` and
    `unit_id` are persisted, counted and split into hash buckets of `unit_id`, as many as
    `count_chunks` gives for `estimate_collect`'s estimate. Each bucket is collected, scored by
    `score_frame` on `env.threads` and counted (`_count_encoding`); its scores go back to Spark
    with `schema`, and the chunks are unioned into the one frame returned. A session off Arrow
    and a frame with no rows are refused, an empty bucket is skipped, the chunks must hold
    every row, and the persisted rows are released whatever happens.

    The budget bounds one chunk's collect, not the driver's peak: each chunk's scores go back
    as data held in the driver's JVM (`createDataFrame`), so until the frame returned is
    written the driver holds the `keep` columns and scores of every row."""
    _check_arrow(spark)
    columns = dict.fromkeys([*keep, *bundle.features, *([group] if group else []), "unit_id"])
    pruned = rows.select(*columns).persist()
    try:
        total = pruned.count()
        if total == 0:
            raise ValueError(NO_ROWS)
        chunks = count_chunks(spark, env, estimate_collect(pruned, "rows", total)["estimate_bytes"])
        print(f"score_rows on the driver: {total:,} rows; chunks: {chunks}")
        bucket = F.pmod(F.xxhash64("unit_id"), F.lit(chunks))
        scored, counts, collected = [], [], 0
        for index in range(chunks):
            chunk = pruned.where(bucket == index).toPandas()
            if chunk.empty:
                continue
            collected += len(chunk)
            scores = score_frame(bundle, chunk, env.threads)
            counts.append(_count_encoding(chunk, bundle.encoder, group))
            scored.append(spark.createDataFrame(pd.concat([chunk[keep], scores], axis=1), schema))
    finally:
        pruned.unpersist()
    if collected != total:
        raise ValueError(
            f"score_rows: the chunks held {collected:,} rows, the rows {total:,}; a row was "
            "lost or repeated between them"
        )
    summed = pd.concat(counts, ignore_index=True).groupby(["group", "feature"], dropna=False)
    numbers = summed[["rows", "nulls", "unseen"]].sum(min_count=1).reset_index()
    return reduce(DataFrame.union, scored), _order_counts(numbers, bundle.features)


def _score_on_executors(
    files: dict[str, bytes],
    bundle: Bundle,
    folder: str,
    rows: DataFrame,
    keep: list[str],
    schema: StructType,
) -> DataFrame:
    """`score_rows`' scores under `executors`, lazy: `rows` scored by `mapInPandas` on Spark's
    Python workers with `schema`. The bundle's bytes (`files`, already verified by building
    `bundle` from them) ship with the driver's versions of the model library; each partition
    refuses other versions, then builds the bundle once."""
    driver = {library: library_version(library) for library in bundle.content["library_version"]}

    def score_batches(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
        """One partition's batches, each as its `keep` columns and scores; the bundle is built
        from the shipped bytes once for the partition (`folder` is only named in messages), and
        the library predicts on the task's own cores."""
        _check_library_versions(driver)
        bundle = build_bundle(files, folder)
        threads = _task_threads()
        for batch in batches:
            yield pd.concat([batch[keep], score_frame(bundle, batch, threads)], axis=1)

    columns = dict.fromkeys([*keep, *bundle.features])
    return rows.select(*columns).mapInPandas(score_batches, schema)


def _count_on_executors(rows: DataFrame, bundle: Bundle, group: str | None) -> pd.DataFrame:
    """`score_rows`' counts under `executors`, in one Spark pass: each batch counted on Spark's
    Python workers (`_count_encoding`), the counts summed by group and feature in Spark and
    collected (one row per group and feature)."""
    encoder = bundle.encoder
    group_type = StringType() if group is None else rows.schema[group].dataType
    numbers = [StructField(name, LongType()) for name in COUNT_TYPES]
    schema = StructType([StructField("group", group_type), StructField("feature", StringType()),
                         *numbers])  # fmt: skip

    def count_batches(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
        """One partition's counts, batch by batch."""
        for batch in batches:
            yield _count_encoding(batch, encoder, group)

    columns = dict.fromkeys([*([group] if group else []), *bundle.features])
    counted = rows.select(*columns).mapInPandas(count_batches, schema)
    sums = [F.sum(name).alias(name) for name in COUNT_TYPES]
    return counted.groupBy("group", "feature").agg(*sums).toPandas()


def _count_encoding(frame: pd.DataFrame, encoder: dict, group: str | None) -> pd.DataFrame:
    """The encoder's counts on one batch or chunk of raw feature values: per value of the column
    `group` (a null value not counted; None: every row as one group, `group` None) and feature,
    `COUNT_COLUMNS` as `COUNT_TYPES`. Each count is `encode_frame`'s share times the rows,
    rounded, so a level is told seen or unseen exactly as scoring codes it; no rows, no counts."""
    groups = frame.groupby(group, sort=False) if group else [(None, frame)]
    counts = []
    for value, part in groups:
        if part.empty:  # only an empty frame counted as one group
            continue
        _, shares = encode_frame(part, encoder)
        counts.append(pd.DataFrame(
            {"group": value, "feature": shares["feature"], "rows": len(part),
             "nulls": np.rint(shares["null_share"] * len(part)),
             "unseen": np.rint(shares["unseen_share"] * len(part))}
        ))  # fmt: skip
    table = pd.concat(counts, ignore_index=True) if counts else pd.DataFrame(columns=COUNT_COLUMNS)
    return table.astype(COUNT_TYPES)


def _order_counts(table: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """The counts summed by group and feature as `score_rows` returns them: `COUNT_COLUMNS` as
    `COUNT_TYPES`, by group and then in the bundle's feature order (`features`), with a fresh
    index; a group of None stays None (pandas' sum by group makes it NaN)."""
    position = table["feature"].map({name: index for index, name in enumerate(features)})
    table = table.assign(position=position).sort_values(["group", "position"])
    group = table["group"].astype(object)
    table = table.assign(group=group.where(group.notna(), None)).astype(COUNT_TYPES)
    return table[COUNT_COLUMNS].reset_index(drop=True)


def _task_threads() -> int:
    """The CPUs Spark gives the running task (`spark.task.cpus`, 1 by default): each library
    would otherwise predict on every core of the host while the executor runs a task per core."""
    context = TaskContext.get()
    if context is None:
        raise RuntimeError("score_rows: the partition runs outside a Spark task")
    return context.cpus()


def _check_arrow(spark: SparkSession) -> None:
    """Fail loud unless the session converts to and from pandas through Arrow with no fallback
    (`ARROW_SETTINGS`): off Arrow, a null in a kept double comes back from pandas as NaN, which
    `IS NOT NULL` then keeps, so a null target would enter every metric."""
    found = {key: spark.conf.get(key).lower() for key in ARROW_SETTINGS}
    if found != ARROW_SETTINGS:
        raise ValueError(
            f"score_rows on the driver needs {ARROW_SETTINGS}, and the session has {found}; "
            "create it with `get_spark_session` and leave these settings as it sets them"
        )


def _check_library_versions(driver: dict[str, str]) -> None:
    """Fail loud when this process's model library differs from the driver's (`driver`: name
    to version): a partition must score with the driver's library, and on an executor a
    warning would go to a log nobody reads."""
    for library, expected in driver.items():
        installed = library_version(library)
        if installed != expected:
            raise RuntimeError(
                f"score_rows: this executor has {library} {installed}, the driver "
                f"{expected}; install one version on the driver and every executor"
            )


def _check_spark_columns(
    folder: str, rows: DataFrame, keep: list[str], features: list[str], group: str | None
) -> None:
    """Fail loud before Spark runs when `keep` names a column `rows` lacks, a score column or
    one column twice, when `rows` lacks `unit_id`, the `group` column or a feature of the
    bundle at `folder`."""
    reserved = [name for name in keep if name in OUTPUT_COLUMNS]
    if reserved:  # first: a score name is refused whether or not the rows hold such a column
        raise ValueError(f"score_rows: keep names {reserved}; the score columns are added")
    absent = [name for name in keep if name not in rows.columns]
    if absent:
        raise ValueError(f"score_rows: keep names {absent}, which the rows lack")
    repeated = sorted({name for name in keep if keep.count(name) > 1})
    if repeated:
        raise ValueError(f"score_rows: keep names {repeated} more than once")
    needed = ["unit_id", *([group] if group else [])]
    lacking = [name for name in needed if name not in rows.columns]
    if lacking:
        raise ValueError(
            f"score_rows: the rows lack {lacking}: every row scored is a client's (`unit_id`), "
            "and `group` names one of their columns"
        )
    missing = [name for name in features if name not in rows.columns]
    if missing:
        raise ValueError(
            f"score_rows: the rows lack the features {missing} of the bundle at {folder}"
        )
