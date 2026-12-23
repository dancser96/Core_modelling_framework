"""The collect to the driver: `collect_frame` prints every collect's size and, above the collect
budget, the callout worded for the frame; it never stops (D-133). `estimate_collect` sizes a
frame before it, and `count_chunks` sizes driver-mode scoring's chunks from the same estimate.
"""

import math

import pandas as pd
from pyspark.sql import DataFrame, SparkSession

from core_modelling.environment import EnvironmentConfig

SAMPLE_ROWS = 10_000  # measured for bytes per row before a collect
GB = 1024**3
SPARK_SETTINGS = "spark.driver.maxResultSize caps the collect, spark.driver.memory holds the frame"
TRAINING_CALLOUT = (
    "declare training.sampling (negative_downsampling for a rare binary target, client_sample "
    "for a common target or regression) or raise collect_budget_gb in the environment file with "
    f"the Spark settings ({SPARK_SETTINGS})"
)
SNAPSHOT_CALLOUT = (
    "raise collect_budget_gb in the environment file with the Spark settings "
    f"({SPARK_SETTINGS}), or pick a smaller eda.snapshot population through eligibility, which "
    "changes the data-definition hash and reruns EDA; the analysis population is never sampled"
)
EXPLANATION_CALLOUT = (
    "the explanation sample is a capped, seeded sample of test rows with the model's features, "
    "so its size follows the feature count; raise collect_budget_gb in the environment file "
    f"with the Spark settings ({SPARK_SETTINGS})"
)
CALLOUTS = {
    "snapshot": SNAPSHOT_CALLOUT,
    "train": TRAINING_CALLOUT,
    "explanation_sample": EXPLANATION_CALLOUT,
}


def estimate_collect(frame: DataFrame, name: str, rows: int | None = None) -> dict:
    """The frame's exact rows (counted unless the caller knows them: `rows`), its bytes per row
    measured on a sample in pandas and the estimate at the conversion peak (twice the frame,
    D-133); an empty frame fails loud. The sample is read even when `rows` is known, since
    bytes per row is not, and the budget check runs before the collect."""
    if rows is None:
        rows = frame.count()
    if rows == 0:
        raise ValueError(f"the frame {name!r} is empty: no row to collect")
    sample = frame.limit(SAMPLE_ROWS).toPandas()
    bytes_per_row = sample.memory_usage(deep=True).sum() / len(sample)
    estimate = int(2 * rows * bytes_per_row)
    return {"rows": rows, "columns": len(frame.columns), "estimate_bytes": estimate}


def count_chunks(spark: SparkSession, env: EnvironmentConfig, estimate_bytes: int) -> int:
    """How many chunks keep each collect of a frame estimated at `estimate_bytes`
    (`estimate_collect`'s) inside the collect budget and the session's result limit: the
    estimate over the smaller, rounded up, at least 1. The limit is the running session's
    `spark.driver.maxResultSize` (Spark's `1g` when unset, `0` for none), parsed by Spark's own
    rule; it is read, never set (D-133). A budget below one byte fails loud."""
    text = spark.sparkContext.getConf().get("spark.driver.maxResultSize", "1g")
    # `_jvm` is private PySpark, kept for Spark's own size parser on the pinned 3.5
    limit = spark._jvm.org.apache.spark.network.util.JavaUtils.byteStringAsBytes(text)
    budget = int(env.collect_budget_gb * GB)
    if budget <= 0:
        raise ValueError(
            f"collect_budget_gb is {env.collect_budget_gb}: a chunk needs a budget of some bytes"
        )
    cap = budget if limit == 0 else min(budget, limit)
    return max(1, math.ceil(estimate_bytes / cap))


def collect_frame(
    frame: DataFrame, name: str, env: EnvironmentConfig, rows: int | None = None
) -> tuple[pd.DataFrame, dict]:
    """The frame collected to pandas after the printout: rows, columns and the estimate; above
    the budget the callout worded for the frame (`CALLOUTS`) with the budget, and the collect
    proceeds. Sorted by the keys with a fresh index; the measured size joins the entry. `rows`
    is the frame's row count when the caller already knows it (no count is run); a collect of
    another size fails loud."""
    estimate = estimate_collect(frame, name, rows)
    budget = int(env.collect_budget_gb * GB)
    print(f"collect {name}: {estimate['rows']:,} rows × {estimate['columns']} columns, "
          f"≈ {estimate['estimate_bytes'] / GB:.2f} GB at the conversion peak")  # fmt: skip
    if estimate["estimate_bytes"] > budget:  # the budget is the environment's: named only here
        print(f"  above the budget ({env.collect_budget_gb} GB): {CALLOUTS[name]}; "
              "collecting anyway")  # fmt: skip
    # toPandas() after joins and shuffles has no set row order, and a positional seeded sample
    # (the association's cap) must pick the same rows on a rerun of the same data (T34, §4.10);
    # sorted in Spark, so pandas holds no second copy at the peak
    collected = frame.orderBy("unit_id", "period").toPandas()
    if len(collected) != estimate["rows"]:
        raise ValueError(
            f"collect {name}: {len(collected):,} rows collected, {estimate['rows']:,} expected; "
            "the rows known before the collect are not the frame's"
        )
    measured = int(collected.memory_usage(deep=True).sum())
    print(f"  collected {name}: {measured / GB:.2f} GB in pandas")
    entry = {"step": "collect", "frame": name, **estimate, "measured_bytes": measured,
             "budget_bytes": budget}  # fmt: skip
    return collected, entry
