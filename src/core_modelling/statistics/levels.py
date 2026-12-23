"""The level labels of a categorical (N2, N3, N16): the reserved bins, the level caps and the
pandas side of the names. EDA's counts passes (`eda/counts.py`) give a level the same label in
Spark; Evaluation and the drift reference read them.
"""

import pandas as pd

from core_modelling.statistics.distributions import level_text

LEVEL_CAP = 50  # categorical levels kept per feature, by window frequency; the rest pooled
POOLED_LEVEL_CAP = 10_000  # window levels listed per feature; past it, every level not kept pools
OTHER = "__other__"  # a window level beyond the cap
NEW = "__new__"  # a level unseen in the window
NULL_BIN = "null"  # a Spark null or a NaN (N2)
RESERVED_BINS = (NULL_BIN, OTHER, NEW)  # a real level of these names is quoted: `'null'`
# … and so is a blank one, `''` or `' '` (N3: never trimmed); Java's `\s`, ASCII only
BLANK_LEVEL = r"^[ \t\n\x0B\f\r]*$"


def cap_levels(values: pd.Series, max_levels: int) -> pd.Series:
    """Each value as a level label, an ordered categorical on the same index: the `max_levels`
    levels with the most rows (ties by label) as their text (`level_text`, so a snapshot table
    names a level as the counts table's cells do), a real level named
    like a reserved bin or blank quoted (`'null'`, `''`, `' '`), the rest `__other__`, null (a
    NaN too) its own level `null` (N16); ordered by rows, then `__other__`, then `null`."""
    text = values.dropna().map(level_text).astype(str)  # str: an empty map keeps a float dtype
    quoted = text.isin(RESERVED_BINS) | text.str.match(BLANK_LEVEL)
    text = text.where(~quoted, "'" + text + "'")
    counts = text.value_counts().sort_index().sort_values(ascending=False, kind="stable")
    kept = list(counts.index[:max_levels])
    order = kept + ([OTHER] if len(counts) > max_levels else [])
    order += [NULL_BIN] if values.isna().any() else []
    labels = text.where(text.isin(kept), OTHER).reindex(values.index).fillna(NULL_BIN)
    return pd.Series(pd.Categorical(labels, categories=order, ordered=True), index=values.index)
