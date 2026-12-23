"""The feature kinds: numeric, categorical or unsupported, read from the Spark schema with the
`features.kinds` overrides (N13), and the check of `features.order` against them.
"""

from pyspark.sql.types import BooleanType, NumericType, StringType, StructType

from core_modelling.config.replay import NAME_FIX


def detect_kinds(
    schema: StructType, candidates: list[str], overrides: dict[str, str]
) -> dict[str, str]:
    """Each candidate's kind from the Spark schema, never from a pandas dtype (N13): `numeric`
    for a numeric type (decimals included), `categorical` for a string or a boolean,
    `unsupported` for the rest (date, timestamp, array, map, struct, binary); then the
    `features.kinds` overrides, which may name candidates only and may not turn a non-numeric
    column numeric (nothing is cast)."""
    unknown = sorted(set(overrides) - set(candidates))
    if unknown:
        raise ValueError(
            f"features.kinds names {unknown}, which are not candidates (features.candidates "
            "resolved over the sources' columns, minus the lineage and the framework's columns). "
            f"{NAME_FIX}"
        )
    kinds = {}
    for name in candidates:
        column_type = schema[name].dataType
        if isinstance(column_type, NumericType):
            kinds[name] = "numeric"
        elif isinstance(column_type, StringType | BooleanType):
            kinds[name] = "categorical"
        else:
            kinds[name] = "unsupported"
    for name, kind in overrides.items():
        column_type = schema[name].dataType.simpleString()
        if kinds[name] == "unsupported":
            raise ValueError(
                f"features.kinds sets {name!r} to {kind!r}, but its type {column_type} is "
                "unsupported; derive a numeric or string column upstream"
            )
        if kind == "numeric" and kinds[name] != "numeric":
            raise ValueError(
                f"features.kinds sets {name!r} to numeric, but it is a {column_type} column and "
                "nothing is cast; convert it upstream"
            )
        kinds[name] = kind
    return kinds


def check_level_orders(order: dict[str, list[str]], kinds: dict[str, str]) -> None:
    """Fail loud when `features.order` names a column that is no categorical candidate: Training
    filters the order to the features it encodes, so a misspelt name would be dropped without a
    word and the feature coded as unordered."""
    wrong = sorted(name for name in order if kinds.get(name) != "categorical")
    if wrong:
        raise ValueError(
            f"features.order names {wrong}, which are not categorical candidates; an order "
            "belongs to a categorical candidate (features.kinds can make a column categorical). "
            f"{NAME_FIX}"
        )
