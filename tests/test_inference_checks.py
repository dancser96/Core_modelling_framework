"""The checks at scoring (`inference/checks.py`): each type conversion and each refusal on small
Spark frames, the score's description and its refusals, the period's position for the version,
and the comparison with the version's scoring reference, largest move first."""

from datetime import date

import pandas as pd
import pytest
from pyspark.sql import SparkSession
from pyspark.sql.types import DoubleType, StringType

from core_modelling.inference.checks import (
    compare_with_training,
    convert_types,
    describe_scores,
    encoding_shares,
    period_position,
)
from core_modelling.model.scoring import COUNT_TYPES

ENCODER = {
    "features": [
        {"name": "income", "kind": "numeric", "raw_type": "number"},
        {
            "name": "code",
            "kind": "unordered",
            "levels": ["1", "2"],
            "pooled": [],
            "raw_type": "text",
        },
        {"name": "grade", "kind": "ordered", "levels": ["3", "4"], "raw_type": "text"},
        {
            "name": "tier",
            "kind": "unordered",
            "levels": ["5"],
            "pooled": ["7"],
            "raw_type": "number",
        },
        {
            "name": "region",
            "kind": "unordered",
            "levels": ["north"],
            "pooled": [],
            "raw_type": "text",
        },
        {"name": "blank", "kind": "unordered", "levels": [], "pooled": [], "raw_type": None},
    ]
}
MONTHLY = {"observation_window": {"first": "2025-01", "last": "2025-06"},
           "validation_period": "2025-09"}  # fmt: skip


def test_convert_types_converts_without_loss(spark: SparkSession) -> None:
    """Text that parses becomes a double; a whole number of a categorical trained on text becomes
    the trained levels' text ("3", not "3.0"), also when none of its values is a trained level
    (Monitoring judges its unseen share); a column of its trained family and one trained on no
    value are left as they are."""
    rows = spark.createDataFrame(
        [(" 1.5", 1, 3.0, "7", "north", True), ("2", 2, 4.0, "5", None, None),
         (None, None, None, None, "south", None)],
        "income string, code bigint, grade double, tier string, region string, blank boolean",
    )  # fmt: skip
    converted, conversions = convert_types(rows, ENCODER)
    assert conversions == [
        {"feature": "income", "from": "text", "to": "number"},
        {"feature": "code", "from": "number", "to": "text"},
        {"feature": "grade", "from": "number", "to": "text"},
        {"feature": "tier", "from": "text", "to": "number"},
    ]
    assert converted.columns == rows.columns
    assert converted.schema["income"].dataType == DoubleType()
    assert converted.schema["code"].dataType == StringType()
    values = [tuple(row) for row in converted.collect()]
    assert values == [(1.5, "1", "3", 7.0, "north", True), (2.0, "2", "4", 5.0, None, None),
                      (None, None, None, None, "south", None)]  # fmt: skip
    unseen = spark.createDataFrame([(7,), (8,)], "code bigint")
    entry = {"name": "code", "kind": "unordered", "levels": ["1"], "pooled": [], "raw_type": "text"}
    converted, _ = convert_types(unseen, {"features": [entry]})
    assert [row.code for row in converted.collect()] == ["7", "8"]


REFUSED = "refused_qz"  # a feature name no message holds by chance


@pytest.mark.parametrize(
    ("schema", "values", "entry", "message"),
    [
        (f"{REFUSED} string", ["1.5", "abc"], {"kind": "numeric", "raw_type": "number"},
         "lose values"),
        (f"{REFUSED} double", [2.5], {"kind": "ordered", "levels": ["2"], "raw_type": "text"},
         "lose"),
        (
            f"{REFUSED} boolean",
            [True],
            {"kind": "unordered", "levels": ["true"], "pooled": [], "raw_type": "text"},
            "another type",
        ),
        ("other double", [1.0], {"kind": "numeric", "raw_type": "number"},
         "lack the final features"),
    ],
)  # fmt: skip
def test_convert_types_refuses(
    spark: SparkSession, schema: str, values: list, entry: dict, message: str
) -> None:
    """A value the conversion would lose, a difference that does not convert and a missing
    column are refused, naming the feature."""
    rows = spark.createDataFrame([(value,) for value in values], schema)
    with pytest.raises(ValueError, match=message) as refused:
        convert_types(rows, {"features": [{"name": REFUSED, **entry}]})
    assert REFUSED in str(refused.value)


def test_describe_scores(spark: SparkSession) -> None:
    """The rows, mean, range and nine deciles of the scores; a regression's score keeps any
    finite value."""
    scores = spark.createDataFrame([(step / 100,) for step in range(100)], "score double")
    described = describe_scores(scores, "binary")
    assert described["rows"] == 100
    assert described["mean"] == pytest.approx(0.495)
    assert (described["min"], described["max"]) == (0.0, 0.99)
    assert described["deciles"] == pytest.approx([0.09 + step / 10 for step in range(9)])
    wide = spark.createDataFrame([(-3.0,), (1.2,)], "score double")
    assert describe_scores(wide, "regression")["max"] == 1.2


@pytest.mark.parametrize(
    ("task", "values", "message"),
    [
        ("binary", [0.5, 1.2], "outside"),
        ("binary", [0.5, float("nan")], "NaN"),
        ("regression", [0.5, float("inf")], "infinite"),
    ],
)
def test_describe_scores_refuses(
    spark: SparkSession, task: str, values: list[float], message: str
) -> None:
    """A NaN or infinite score is refused for every task, a probability outside 0 to 1 too."""
    scores = spark.createDataFrame([(value,) for value in values], "score double")
    with pytest.raises(ValueError, match=message):
        describe_scores(scores, task)


@pytest.mark.parametrize(
    ("period", "record", "position"),
    [
        (date(2024, 12, 31), MONTHLY, "before_window"),
        (date(2025, 1, 31), MONTHLY, "in_window"),
        (date(2025, 6, 30), MONTHLY, "in_window"),
        (date(2025, 7, 31), MONTHLY, "after_window"),
        (date(2025, 9, 30), MONTHLY, "validation"),
        (date(2025, 10, 31), MONTHLY, "after_validation"),
        (
            date(2025, 4, 6),
            {
                "observation_window": {"first": "2025-W01", "last": "2025-W10"},
                "validation_period": "2025-W14",
            },
            "validation",
        ),  # fmt: skip
    ],
)
def test_period_position(period: date, record: dict, position: str) -> None:
    """A period's position against the record's window and validation period, monthly and
    weekly."""
    assert period_position(period, record) == position


def test_encoding_shares() -> None:
    """Each feature's null and unseen share of `score_rows`' counts, unseen None for a numeric."""
    counts = pd.DataFrame({"group": [None, None], "feature": ["income", "code"], "rows": [200, 200],
                           "nulls": [20, 0], "unseen": [None, 10]}).astype(COUNT_TYPES)  # fmt: skip
    assert encoding_shares(counts) == {
        "income": {"null_share": 0.1, "unseen_share": None},
        "code": {"null_share": 0.0, "unseen_share": 0.05},
    }


BATCH = {
    "features": {"income": {"null_share": 0.30, "unseen_share": None},
                 "code": {"null_share": 0.0, "unseen_share": 0.02}},
    "matched_share": {"accounts": 0.95},
    "rows_scored": 850,
    "score": {"mean": 0.033},
}  # fmt: skip
REFERENCE = {
    "features": {"income": {"null_share": 0.10, "unseen_share": None},
                 "code": {"null_share": 0.0, "unseen_share": 0.01}},
    "matched_share": {"accounts": {"2025-01": 0.90, "2025-02": 0.93}},
    "eligible_rows": {"2025-01": 1000, "2025-02": 1100},
    "target_mean": 0.03,
}  # fmt: skip


def test_compare_with_training_orders_by_move() -> None:
    """The comparison rows come largest move first, and a numeric's unseen share is left out."""
    rows = compare_with_training(BATCH, {"scoring_reference": REFERENCE})
    assert [(row["measure"], row["name"]) for row in rows] == [
        ("null_share", "income"),
        ("eligible_rows", None),
        ("mean_score", None),
        ("matched_share", "accounts"),
        ("unseen_share", "code"),
        ("null_share", "code"),
    ]
    assert rows[1]["training"] == [1000, 1100] and rows[1]["move"] == pytest.approx(0.15)
    assert rows[2]["move"] == pytest.approx(0.1)
    assert rows[3]["training"] == [0.90, 0.93] and rows[3]["move"] == pytest.approx(0.02)


@pytest.mark.parametrize(("share", "move"), [(0.91, 0.0), (0.93, 0.0), (0.85, 0.05)])
def test_compare_with_training_measures_a_matched_share_outside_the_window_range(
    share: float, move: float
) -> None:
    """A source's matched share moves by its absolute distance outside the window's per-period
    `[min, max]`, 0 inside it."""
    batch = {**BATCH, "matched_share": {"accounts": share}}
    rows = compare_with_training(batch, {"scoring_reference": REFERENCE})
    (matched,) = [row for row in rows if row["measure"] == "matched_share"]
    assert matched["move"] == pytest.approx(move)


@pytest.mark.parametrize(
    ("trained", "training", "move"),
    [
        ({"2025-01": 0.0, "2025-02": 0.95, "2025-03": 0.96}, [0.95, 0.96], 0.93),
        ({"2025-01": 0.0, "2025-02": 0.0}, [0.0, 0.0], 0.02),
    ],
)
def test_a_window_period_without_a_source_does_not_widen_its_range(
    trained: dict[str, float], training: list[float], move: float
) -> None:
    """The range is taken over the periods in which the source matched any row, so a fall to 2%
    shows as a move; a source that matched none in the whole window keeps `[0, 0]`."""
    batch = {**BATCH, "matched_share": {"accounts": 0.02}}
    reference = {**REFERENCE, "matched_share": {"accounts": trained}}
    rows = compare_with_training(batch, {"scoring_reference": reference})
    (matched,) = [row for row in rows if row["measure"] == "matched_share"]
    assert matched["training"] == training and matched["move"] == pytest.approx(move)


@pytest.mark.parametrize(
    ("section", "name", "value", "message"),
    [
        ("features", "extra", {"null_share": 0.0, "unseen_share": None}, "only the batch"),
        ("matched_share", "extra", 0.9, "only the batch"),
        ("features", "income", {"null_share": 0.30, "unseen_share": 0.01}, "null in the reference"),
    ],
)
def test_compare_with_training_refuses(
    section: str, name: str, value: object, message: str
) -> None:
    """A feature or source only the batch names, a share null on one side only, and a source
    with no period in the reference are refused."""
    batch = {**BATCH, section: {**BATCH[section], name: value}}
    with pytest.raises(ValueError, match=message):
        compare_with_training(batch, {"scoring_reference": REFERENCE})
    empty = {**REFERENCE, "matched_share": {"accounts": {}}}
    with pytest.raises(ValueError, match="holds no period's matched_share of accounts"):
        compare_with_training(BATCH, {"scoring_reference": empty})
