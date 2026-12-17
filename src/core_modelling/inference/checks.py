"""The checks at scoring (`docs/components/inference.md` → "The checks"): what makes a score wrong
is refused, a type that converts without loss is converted (the caller warns), and what makes a
score questionable is measured and set beside the version's `scoring_reference`, never refused:
judging a move is Monitoring's. `convert_types` runs on the eligible rows before `score_rows`;
`describe_scores` on its scores; `encoding_shares` reads its counts; `period_position` and
`compare_with_training` read the version's record (`docs/components/lifecycle.md` →
`registration.json`). Each Spark check is one aggregate; no row is collected.
"""

import math
import re
from datetime import date

import pandas as pd
from pyspark.sql import Column, DataFrame, Row
from pyspark.sql import functions as F
from pyspark.sql.types import (
    BooleanType,
    DataType,
    DateType,
    NumericType,
    StringType,
    TimestampNTZType,
    TimestampType,
)

from core_modelling.model.encoder import CATEGORICAL_KINDS, check_raw_types
from core_modelling.periods import PERIODS
from core_modelling.tasks import TASK_SPECS

# A Spark type's family, the encoder's `raw_type` it is compared with; a timestamp is a date.
FAMILY_BY_TYPE = (
    (StringType, "text"),
    (NumericType, "number"),
    (BooleanType, "boolean"),
    (DateType, "date"),
    (TimestampType, "date"),
    (TimestampNTZType, "date"),
)
CONVERTIBLE = {("text", "number"), ("number", "text")}  # (arriving family, trained raw type)
DECILES = [step / 10 for step in range(1, 10)]
QUANTILE_ACCURACY = 10_000  # percentile_approx's: a decile's rank error is at most 1/10 000 of rows
OUT_OF_SAMPLE = "after_validation"  # after the validation period: no stage has seen it


def convert_types(rows: DataFrame, encoder: dict) -> tuple[DataFrame, list[dict]]:
    """The rows with each final feature whose Spark type family differs from the encoder's
    `raw_type` converted, and the conversions made, `[{feature, from, to}]` in the encoder's
    order. Text converts to a double when every non-null value parses under Spark's non-ANSI cast,
    which also accepts "NaN", "Infinity" and Java forms such as "1.5d" and rounds beyond about 15
    digits; none of these counts as lost. A whole number converts to the text the trained levels
    are written in ("3", never "3.0"). A feature trained on no value (`raw_type` null) is not
    compared. Refused, naming the features: a missing column, any other difference, a value the
    conversion would lose, and a converted categorical none of whose values matches a trained
    level (kept or pooled). One Spark aggregate checks every conversion."""
    check_raw_types(encoder)
    planned = _planned_conversions(rows, encoder)
    if not planned:
        return rows, []
    converted = {entry["name"]: CONVERT_TO[entry["raw_type"]](F.col(entry["name"]))
                 for entry, _ in planned}  # fmt: skip
    counts = rows.agg(*_conversion_counts(planned, converted)).first()
    _check_conversions(planned, counts)
    conversions = [{"feature": entry["name"], "from": family, "to": entry["raw_type"]}
                   for entry, family in planned]  # fmt: skip
    return rows.withColumns(converted), conversions


def _planned_conversions(rows: DataFrame, encoder: dict) -> list[tuple[dict, str]]:
    """Each encoder entry whose column's type family differs from its `raw_type`, with the
    family it arrives in; fail loud on a missing column or a difference that does not convert."""
    missing = [e["name"] for e in encoder["features"] if e["name"] not in rows.columns]
    if missing:
        raise ValueError(f"the rows to score lack the final features {missing}")
    planned, wrong = [], []
    for entry in encoder["features"]:
        data_type = rows.schema[entry["name"]].dataType
        family = _type_family(data_type)
        if entry["raw_type"] is None or family == entry["raw_type"]:
            continue
        if (family, entry["raw_type"]) in CONVERTIBLE:
            planned.append((entry, family))
        else:
            wrong.append(f"{entry['name']} ({family or data_type.simpleString()}, trained as "
                         f"{entry['raw_type']})")  # fmt: skip
    if wrong:
        raise ValueError(
            f"the features {wrong} arrive in another type than they were trained on; only text "
            "to number and a whole number to text for a categorical convert: fix the type upstream"
        )
    return planned


def _type_family(data_type: DataType) -> str | None:
    """The family of a Spark type (`FAMILY_BY_TYPE`), None for any other type."""
    return next((family for kind, family in FAMILY_BY_TYPE if isinstance(data_type, kind)), None)


def _whole_text(column: Column) -> Column:
    """A number as the text of a whole number ("3"), null when it is not whole (NaN and infinity
    included) or beyond 38 digits."""
    return F.when(column % 1 == 0, column.cast("decimal(38,0)").cast("string"))


CONVERT_TO = {"number": lambda column: column.cast("double"), "text": _whole_text}


def _conversion_counts(
    planned: list[tuple[dict, str]], converted: dict[str, Column]
) -> list[Column]:
    """Per planned conversion `i` the aggregates `_check_conversions` reads: `lost_i`, the
    non-null values that convert to null, and for a categorical `known_i`, its non-null values,
    and `matched_i`, those whose level text is a trained level."""
    counts = []
    for i, (entry, _) in enumerate(planned):
        value = converted[entry["name"]]
        lost = F.col(entry["name"]).isNotNull() & value.isNull()
        counts.append(F.count(F.when(lost, 1)).alias(f"lost_{i}"))
        if entry["kind"] in CATEGORICAL_KINDS:
            # a converted number's level text, as `level_text` writes it
            text = value
            if entry["raw_type"] == "number":
                text = F.coalesce(_whole_text(value), value.cast("string"))
            trained = [*entry["levels"], *entry.get("pooled", [])]
            counts.append(F.count(value).alias(f"known_{i}"))
            counts.append(F.count(F.when(text.isin(trained), 1)).alias(f"matched_{i}"))
    return counts


def _check_conversions(planned: list[tuple[dict, str]], counts: Row) -> None:
    """Fail loud, naming the features, when a conversion would lose a value or a converted
    categorical holds values of which none is a trained level (an all-null one is not refused)."""
    lost = [entry["name"] for i, (entry, _) in enumerate(planned) if counts[f"lost_{i}"]]
    if lost:
        raise ValueError(
            f"converting the features {lost} to their trained type would lose values (text that "
            "does not parse as a number, or a number that is not whole): fix the type upstream"
        )
    unmatched = [entry["name"] for i, (entry, _) in enumerate(planned)
                 if entry["kind"] in CATEGORICAL_KINDS
                 and counts[f"known_{i}"] and not counts[f"matched_{i}"]]  # fmt: skip
    if unmatched:
        raise ValueError(
            f"the categoricals {unmatched} were converted to their trained type, but none of "
            "their values is a level the model was trained on: the column holds other codes; fix "
            "it upstream"
        )


def period_position(period: date, record: dict) -> str:
    """Where `period` lies for the version of `record`: `before_window`, `in_window`,
    `after_window` (between the window and the validation period, a gap that can be longer than
    the forward window), `validation` or `OUT_OF_SAMPLE` (`after_validation`). The record holds
    the window and validation period as labels, whose kind (month, week, day) is told by their
    shape; labels of one kind sort as their periods do."""
    window, validation = record["observation_window"], record["validation_period"]
    label = _label_like(period, validation)
    if label > validation:
        return OUT_OF_SAMPLE
    if label == validation:
        return "validation"
    if label > window["last"]:
        return "after_window"
    return "in_window" if label >= window["first"] else "before_window"


def _label_like(period: date, label: str) -> str:
    """`period`'s label of the one period kind whose labels have `label`'s shape (its digits
    read as any digit); fail loud when no kind or several do."""
    shape = re.sub(r"\d", "0", label)
    labels = [spec.label(period) for spec in PERIODS.values()]
    matching = [text for text in labels if re.sub(r"\d", "0", text) == shape]
    if len(matching) != 1:
        raise ValueError(f"the record's period label {label!r} is not a label of one period kind")
    return matching[0]


def describe_scores(scores: DataFrame, task: str) -> dict:
    """The column `score` in one pass: `{rows, mean, min, max, deciles}`, ints and floats, the
    nine deciles from `percentile_approx` (a rank error of at most 1/`QUANTILE_ACCURACY` of the
    rows). Refused: no row, a null, NaN or infinite score, and a score outside the task's
    `prediction_range` (0 to 1 for a probability; a regression has none)."""
    if task not in TASK_SPECS:
        raise ValueError(f"the task {task!r} is not one of {list(TASK_SPECS)}")
    if "score" not in scores.columns:
        raise ValueError(f"the scores lack the column 'score'; they hold {scores.columns}")
    score, bounds = F.col("score"), TASK_SPECS[task]["prediction_range"]
    bad = score.isNull() | F.isnan(score) | (F.abs(score) == math.inf)
    outside = ~bad & ((score < bounds[0]) | (score > bounds[1])) if bounds else F.lit(False)
    row = scores.agg(
        F.count(F.lit(1)).alias("rows"), F.count(F.when(bad, 1)).alias("bad"),
        F.count(F.when(outside, 1)).alias("outside"), F.mean(score).alias("mean"),
        F.min(score).alias("min"), F.max(score).alias("max"),
        F.percentile_approx(score, DECILES, QUANTILE_ACCURACY).alias("deciles"),
    ).first()  # fmt: skip
    if not row["rows"]:
        raise ValueError("there are no scores to describe")
    if row["bad"]:
        raise ValueError(f"{row['bad']} of {row['rows']} scores are null, NaN or infinite")
    if row["outside"]:
        raise ValueError(
            f"{row['outside']} of {row['rows']} scores lie outside {bounds}, the range of a "
            f"{task} score"
        )
    return {"rows": row["rows"], "mean": row["mean"], "min": row["min"], "max": row["max"],
            "deciles": list(row["deciles"])}  # fmt: skip


def encoding_shares(counts: pd.DataFrame) -> dict[str, dict]:
    """Each final feature's `{null_share, unseen_share}` from `score_rows`' counts of one group
    (`COUNT_COLUMNS`, in the bundle's feature order), the shape of `scoring_reference.features`;
    `unseen_share` None where the encoder counts no unseen level (a numeric). Fail loud on counts
    of several groups, a feature twice or no rows."""
    if counts["group"].nunique(dropna=False) != 1 or not counts["feature"].is_unique:
        raise ValueError("the counts are not of one group with each feature once")
    if (counts["rows"] <= 0).any():
        raise ValueError("the counts hold a feature counted on no row")
    shares = {}
    for row in counts.itertuples():
        unseen = None if pd.isna(row.unseen) else float(row.unseen / row.rows)
        shares[row.feature] = {"null_share": float(row.nulls / row.rows), "unseen_share": unseen}
    return shares


def compare_with_training(batch: dict, record: dict) -> list[dict]:
    """The batch's measures beside the version's `scoring_reference`, one row
    `{measure, name, batch, training, move}` each, the largest moves first. `batch` holds
    `_batch.json`'s `features`, `matched_share`, `rows_scored` and `score`. The rows: each
    feature's `null_share` and `unseen_share` (one null on both sides, a numeric's unseen share,
    is left out), each source's one-period `matched_share` and the `eligible_rows` against the
    window's per-period `[min, max]` (the reference holds both as `{period label: value}`, a
    source's shares under its name), and the `mean_score` against `target_mean`. The move is
    non-negative and reads as a share of the scale: a share's absolute difference; a matched
    share's absolute distance outside its range (0 inside); the rows' distance outside the
    range relative to its nearer end (0 inside); the mean's absolute difference relative to the
    training mean (absolute when that is 0). Refused: the batch and the reference naming
    different features or sources, a share null on one side only, and a source with no period
    in the reference; the batch is the same version's, so each is a fault in the caller, never
    a data issue."""
    reference = record["scoring_reference"]
    _check_names(batch["features"], reference["features"], "final features")
    _check_names(batch["matched_share"], reference["matched_share"], "joined sources")
    rows = []
    for feature, shares in batch["features"].items():
        trained = reference["features"][feature]
        for measure, value in shares.items():
            if value is None and trained[measure] is None:
                continue  # a share that applies to neither side: a numeric's unseen share
            rows.append(_share_row(measure, feature, value, trained[measure]))
    for source, share in batch["matched_share"].items():
        rows.append(_matched_row(source, share, reference["matched_share"][source]))
    rows.append(_rows_row(batch["rows_scored"], reference["eligible_rows"]))
    rows.append(_mean_row(batch["score"]["mean"], reference["target_mean"]))
    return sorted(rows, key=lambda row: -row["move"])


def _check_names(measured: dict, reference: dict, what: str) -> None:
    """Fail loud when the batch and the reference do not name the same things."""
    only_reference = sorted(set(reference) - set(measured))
    only_batch = sorted(set(measured) - set(reference))
    if only_reference or only_batch:
        raise ValueError(
            f"the batch and the reference name different {what}: only the reference names "
            f"{only_reference}, only the batch {only_batch}"
        )


def _share_row(measure: str, name: str, value: float | None, trained: float | None) -> dict:
    """A share's comparison row, its move the absolute difference; fail loud when one side is
    null (the caller leaves out a share null on both)."""
    if value is None or trained is None:
        side = "batch" if value is None else "reference"
        raise ValueError(f"the {measure} of {name} is null in the {side} only")
    return {"measure": measure, "name": name, "batch": value, "training": trained,
            "move": abs(value - trained)}  # fmt: skip


def _matched_row(source: str, share: float, trained: dict[str, float]) -> dict:
    """A source's matched share of the batch's one period against the window's shares per
    period as `[min, max]`; the move the absolute distance outside that range, 0 inside it.
    Fail loud on a source with no period in the reference."""
    if not trained:
        raise ValueError(f"the reference holds no period's matched_share of {source}")
    low, high = min(trained.values()), max(trained.values())
    return {"measure": "matched_share", "name": source, "batch": share, "training": [low, high],
            "move": max(low - share, share - high, 0.0)}  # fmt: skip


def _rows_row(rows: int, eligible: dict[str, int]) -> dict:
    """The rows scored against the window's eligible rows per period as `[min, max]`; the move
    the distance outside that range relative to its nearer end, 0 inside it."""
    low, high = min(eligible.values()), max(eligible.values())
    move = (low - rows) / max(low, 1) if rows < low else max(rows - high, 0) / max(high, 1)
    return {"measure": "eligible_rows", "name": None, "batch": rows, "training": [low, high],
            "move": move}  # fmt: skip


def _mean_row(mean: float, target_mean: float) -> dict:
    """The mean score against the train split's mean target; the move the absolute difference
    relative to the training mean, absolute when that is 0."""
    move = abs(mean - target_mean) / (abs(target_mean) or 1.0)
    return {"measure": "mean_score", "name": None, "batch": mean, "training": target_mean,
            "move": move}  # fmt: skip
