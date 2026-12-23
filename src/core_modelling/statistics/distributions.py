"""How a numeric is binned and how two distributions are compared (T25, D-135).

`quantile_edges` gives the split points the counts table bins a numeric on, a mass point (such
as 0) its own singleton bin: plain quantile edges collapse on a zero-inflated or discrete column
and fixed-width edges put a skewed one into its first bin (T25). `bin_labels` names the bins
(the counts table's `bin`), `bin_orders` puts values in them and `range_label` names a run of
them; `merge_bins` merges cells into a chart's groups (chart rule 4). `level_text` names a
categorical value's level, for EDA's tables
and the model's encoder alike. `psi`, `new_level_share` and `standardised_difference` compare
two periods for Feature Checks; `cohens_h` and `cohens_d` are the per-task rare effect, with
`variance_from_sums` the one-pass variance the cells' sums allow. Pure numpy and pandas.

A bin is `(-inf, e_1)`, `[e_i, e_{i+1})` or `[e_m, +inf)` over the interior edges `e_1 < … <
e_m`, exactly what `pyspark.ml.feature.Bucketizer` does with `splits = [-inf, *edges, +inf]`
and what `numpy.digitize(values, edges)` returns. A singleton bin for `v` is `[v, next)` with
`next = np.nextafter(v, np.inf)`, so the edges alone say which bins are singletons.
"""

from decimal import Decimal

import numpy as np
import pandas as pd
from scipy import stats

PSI_FLOOR = 1e-4  # a share below this is raised to it before the log, so an empty bin stays finite


def quantile_edges(values: np.ndarray, bins: int) -> np.ndarray:
    """The interior split points that cut the non-null `values` into about `bins` bins: a
    singleton bin per mass point (a value holding at least `1 / bins` of the values), the rest
    cut into `bins - n_mass` equal-share bins by quantiles.

    With at most `bins` distinct values every value is a singleton. ±inf take no edge and land
    in the outer bins. Refused for NaN values: drop the nulls first.
    """
    if bins < 1:
        raise ValueError(f"quantile_edges: bins must be at least 1, got {bins}")
    values = np.asarray(values, dtype=float)
    if np.isnan(values).any():
        raise ValueError("quantile_edges: values hold NaN; drop the nulls first")
    values = values[np.isfinite(values)] + 0.0  # -0.0 becomes 0.0, so no bin reads "= -0"
    if values.size == 0:
        return np.array([], dtype=float)
    distinct, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    if distinct.size <= bins:
        return np.unique(_singleton_edges(distinct))
    is_mass = counts >= values.size / bins
    mass = distinct[is_mass]
    quantiles = _interior_quantiles(values[~is_mass[inverse]], bins - mass.size)
    return np.unique(np.concatenate([_singleton_edges(mass), quantiles]))


def _singleton_edges(points: np.ndarray) -> np.ndarray:
    """Two edges per point, `v` and the next float up, so `[v, next)` holds exactly `v`."""
    return np.concatenate([points, np.nextafter(points, np.inf)])


def _interior_quantiles(values: np.ndarray, bins: int) -> np.ndarray:
    """The `bins - 1` quantile edges that cut `values` into `bins` equal-share bins; none when
    fewer than two bins are asked or there are no values."""
    if bins < 2 or values.size == 0:
        return np.array([], dtype=float)
    return np.quantile(values, np.arange(1, bins) / bins)


def bin_labels(edges: np.ndarray) -> list[str]:
    """One label per bin, `len(edges) + 1` of them in bin order: `< e_1`, `[e_i, e_{i+1})` and
    `≥ e_m`; a singleton reads `= v` and the bin above it `(v, e)` or `> v` (`range_label`)."""
    edges = np.asarray(edges, dtype=float)
    closes, text = _edge_text(edges)  # formatted once, not per bin
    return [_range_text(closes, text, i, i) for i in range(edges.size + 1)]


def bin_orders(values: pd.Series, edges: np.ndarray | None) -> np.ndarray:
    """Each value's bucket on the interior `edges` as the counts table's `Bucketizer` gives it,
    `np.digitize`'s index (`[e_i, e_{i+1})`, -0.0 as 0.0); -1 for a null or NaN; 0 without
    edges."""
    numbers = values.to_numpy(dtype=float, na_value=np.nan) + 0.0
    orders = np.zeros(numbers.size, dtype=int) if edges is None else np.digitize(numbers, edges)
    return np.where(np.isnan(numbers), -1, orders)


def range_label(edges: np.ndarray, first: int, last: int) -> str:
    """The label of buckets `first..last` (0-based over `[-inf, *edges, inf]`): their outer
    range, `= v` for one singleton, `≤ v` / `[u, v]` when the last bucket is `v`'s singleton,
    `> v` / `(v, u)` when the first bucket is the one just above it; `all` for every bucket."""
    edges = np.asarray(edges, dtype=float)
    if not 0 <= first <= last <= edges.size:
        raise ValueError(
            f"range_label: buckets {first}..{last} are not within 0..{edges.size} in order"
        )
    return _range_text(*_edge_text(edges), first, last)


def _edge_text(edges: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Which edges close a singleton (edge i closes the one edge i-1 opens), and each edge's
    text, a closing edge written as the singleton's value."""
    closes = np.zeros(edges.size, dtype=bool)
    closes[1:] = edges[1:] == np.nextafter(edges[:-1], np.inf)
    return closes, _format_numbers(np.where(closes, np.roll(edges, 1), edges))


def _range_text(closes: np.ndarray, text: list[str], first: int, last: int) -> str:
    """`range_label`'s text from `_edge_text`: bucket i spans edges i-1 and i, and is a
    singleton when edge i closes one."""
    lower_open = first >= 1 and closes[first - 1]  # the first bucket follows a singleton
    upper_closed = last < closes.size and closes[last]  # the last bucket is a singleton
    if first == 0 and last == closes.size:
        return "all"
    if first == last and upper_closed:
        return f"= {text[first - 1]}"
    if first == 0:
        return f"≤ {text[last]}" if upper_closed else f"< {text[last]}"
    if last == closes.size:
        return f"> {text[first - 1]}" if lower_open else f"≥ {text[first - 1]}"
    lower = f"({text[first - 1]}" if lower_open else f"[{text[first - 1]}"
    return f"{lower}, {text[last]}]" if upper_closed else f"{lower}, {text[last]})"


def _format_numbers(numbers: np.ndarray) -> list[str]:
    """An integral value below 1e15 whole, any other to six significant digits, or every one as
    the shortest exact text when the short texts would not keep the numbers' order and ties
    (1000000.001 and 1000000.002 reading alike, 1000005.5 reading 1.00001e+06 above 1000007)."""
    # No thousands separator: inside a range label it would read like the comma between the bounds
    short = [
        str(int(x)) if float(x).is_integer() and abs(x) < 1e15 else f"{x:.6g}" for x in numbers
    ]
    ranks = stats.rankdata([float(text) for text in short], method="dense")
    if np.array_equal(ranks, stats.rankdata(numbers, method="dense")):
        return short
    return [repr(float(x)) for x in numbers]


def merge_bins(cells: pd.DataFrame, groups: int, edges: np.ndarray | None) -> pd.DataFrame:
    """One feature's pooled non-null cells merged in `bin_order` into about `groups` groups.

    The cells hold one row per `bin_order` with `n` and optionally `sum_y`, the only columns
    that add up; any other numeric column is refused. A bin holding at least `1 / groups` of the
    rows (a mass point) is its own group and the other bins are cut by cumulative row share into
    the groups left; with at most `groups` bins each bin is a group. A mass point inside a run of
    other bins splits that run, which can add a group. A group's label is its outer range on the
    feature's `edges` (`range_label`; `all` without edges): the occupied bins it spans, so a
    bin empty here lies in no label. Columns: `group`, `bin_order_first`,
    `bin_order_last`, `label`, `n` and `sum_y` when given.
    """
    if groups < 1:
        raise ValueError(f"merge_bins: groups must be at least 1, got {groups}")
    if cells["bin_order"].duplicated().any():
        raise ValueError(
            "merge_bins: one row per bin_order expected: sum over periods and target bins first"
        )
    summed = ["n", "sum_y"] if "sum_y" in cells else ["n"]
    stray = [c for c in cells.select_dtypes("number").columns if c not in ["bin_order", *summed]]
    if stray:
        raise ValueError(
            f"merge_bins: numeric column(s) {stray} cannot be summed; only n and sum_y add up, "
            "drop the others first"
        )
    ordered = cells.sort_values("bin_order").reset_index(drop=True)
    if len(ordered) <= groups:
        ordered["group"] = np.arange(len(ordered))
    else:
        ordered["group"] = _group_keys(ordered["n"].to_numpy(dtype=float), groups)
    by = ordered.groupby("group")
    merged = by.agg(bin_order_first=("bin_order", "min"), bin_order_last=("bin_order", "max"))
    merged["label"] = [
        "all" if edges is None or edges.size == 0 else range_label(edges, first, last)
        for first, last in merged[["bin_order_first", "bin_order_last"]].itertuples(index=False)
    ]
    merged = merged.join(by[summed].sum()).reset_index()
    return merged[["group", "bin_order_first", "bin_order_last", "label", *summed]]


def _group_keys(n: np.ndarray, groups: int) -> np.ndarray:
    """The 0-based group of every bin, in bin order: a mass point alone, the other bins cut by
    the cumulative share of their own total (taken at each bin's middle) into the groups the
    mass points leave."""
    is_mass = n >= n.sum() / groups
    rest = np.where(is_mass, 0.0, n)
    rest_groups = max(groups - int(is_mass.sum()), 1)
    target = rest.sum() / rest_groups
    middle = np.cumsum(rest) - rest / 2  # a bin joins the group most of its rows fall in
    if target > 0:
        key = np.minimum(np.floor(middle / target), rest_groups - 1)
    else:  # every non-mass bin is empty: no share to cut by, so only the mass points split
        key = np.zeros_like(middle)
    starts = np.ones(n.size, dtype=bool)
    starts[1:] = is_mass[1:] | is_mass[:-1] | (key[1:] != key[:-1])
    return np.cumsum(starts) - 1


def psi(expected_shares: np.ndarray, actual_shares: np.ndarray) -> float:
    """The population stability index over aligned bins, `Σ (a − e) · ln(a / e)`, each share
    floored at `PSI_FLOOR` first and not renormalised."""
    expected = np.asarray(expected_shares, dtype=float)
    actual = np.asarray(actual_shares, dtype=float)
    if expected.shape != actual.shape:
        raise ValueError(
            f"psi: expected has shape {expected.shape} and actual {actual.shape}; align the bins"
        )
    shares = np.concatenate([expected, actual])
    if not np.isfinite(shares).all():
        raise ValueError("psi: every share must be finite")
    if ((shares < 0) | (shares > 1)).any():
        raise ValueError("psi: every share must lie in [0, 1]; pass shares, not counts")
    expected = np.maximum(expected, PSI_FLOOR)
    actual = np.maximum(actual, PSI_FLOOR)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


# EDA's snapshot tables and the model's encoder both name a level by this text, and the encoder
# stores it, so changing the rule changes every code's meaning: from release 1.0 bump the
# encoder's `schema_version` with it.
def level_text(value: object) -> str:
    """A categorical value's level text, as Spark's cast to string gives it for a boolean and an
    integer: a boolean lower case, an integral float or decimal without its decimals (pandas
    holds an integer column with nulls as floats; `3.00` and `3` are one level), anything else its
    `str`. `eda/counts._level` is the same rule in Spark."""
    if isinstance(value, bool | np.bool_):
        return str(value).lower()
    if isinstance(value, float | np.floating) and float(value).is_integer():
        return str(int(value))
    if isinstance(value, Decimal) and value == int(value):
        return str(int(value))
    return str(value)


def new_level_share(cells: pd.DataFrame, window_levels: list[str], period: str) -> float:
    """The share of `period`'s rows, null rows included, whose `bin` is not among `window_levels`.

    The cells are one feature's; only the period's current-period cells count (`lagged == False`
    when the column is there), summed over target bins. A `__new__` bin is unseen by definition.
    """
    rows = cells.loc[cells["period"] == period]
    if "lagged" in rows:
        rows = rows.loc[~rows["lagged"]]
    total = rows["n"].sum()
    if total == 0:
        raise ValueError(
            f"new_level_share: period {period!r} has no rows (no current cells, or n sums to 0)"
        )
    unseen = rows.loc[~rows["bin"].isin(window_levels), "n"].sum()
    return float(unseen / total)


def standardised_difference(a: np.ndarray, b: np.ndarray) -> float:
    """The standardised difference of `a` and `b`'s non-null values,
    `(mean_a − mean_b) / sqrt((sd_a² + sd_b²) / 2)` with sample SDs averaged unweighted, as a
    balance check does (`cohens_d` pools by degrees of freedom). Never NaN: two constant sides
    read 0 when equal, else ±inf, so a report can say "differs"."""
    a, b = _validated_sample(a, "a"), _validated_sample(b, "b")
    if a.min() == a.max() and b.min() == b.max():
        return 0.0 if a[0] == b[0] else float(np.copysign(np.inf, a[0] - b[0]))
    spread = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return float((a.mean() - b.mean()) / spread)


def _validated_sample(values: np.ndarray, name: str) -> np.ndarray:
    """`values` as floats without NaN: at least two of them, all finite, or a ValueError."""
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    if values.size < 2:
        raise ValueError(
            f"standardised_difference: {name} needs at least two non-null values, got {values.size}"
        )
    if not np.isfinite(values).all():
        raise ValueError(f"standardised_difference: {name} holds infinite values")
    return values


def cohens_h(
    minority: pd.DataFrame, dominant: pd.DataFrame, sizes: tuple[float, float]
) -> tuple[float, float]:
    """The rare effect on rates: Cohen's h of the minority against the dominant value,
    `2·asin√p₁ − 2·asin√p₂` (signed) from both sides' labelled cells, and its SE
    `√(1/n₁ + 1/n₂)`, `sizes` the sides' rows in effective clients. Call only when
    `h_unavailable` says '' (D-035)."""
    reason = h_unavailable(minority, dominant)
    if reason:
        raise ValueError(f'rare_effect: {reason}; decide "not available" before calling')
    h = 2 * np.arcsin(np.sqrt(_mean(minority))) - 2 * np.arcsin(np.sqrt(_mean(dominant)))
    return float(h), float(np.sqrt(1 / sizes[0] + 1 / sizes[1]))


def cohens_d(
    minority: pd.DataFrame, dominant: pd.DataFrame, sizes: tuple[float, float]
) -> tuple[float, float]:
    """The rare effect on means: Cohen's d of the minority against the dominant value,
    `(mean₁ − mean₂) / s` with `s` pooled by degrees of freedom from the cells' sums (on the
    rows), and its SE `√((n₁ + n₂)/(n₁n₂) + d²/(2(n₁ + n₂)))`, `sizes` the sides' rows in
    effective clients. Call only when `d_unavailable` says '' (D-035)."""
    reason = d_unavailable(minority, dominant)
    if reason:
        raise ValueError(f'rare_effect: {reason}; decide "not available" before calling')
    n1, n2 = sizes
    d = (_mean(minority) - _mean(dominant)) / np.sqrt(_pooled_variance(minority, dominant))
    return float(d), float(np.sqrt((n1 + n2) / (n1 * n2) + d**2 / (2 * (n1 + n2))))


def _mean(side: pd.DataFrame) -> float:
    """The mean target (a rate or a mean) of one side's labelled cells."""
    return side["sum_y"].sum() / side["n"].sum()


def _pooled_variance(minority: pd.DataFrame, dominant: pd.DataFrame) -> float:
    """The two sides' pooled variance from their cells' sums (`variance_from_sums`)."""
    sums = {c: np.array([minority[c].sum(), dominant[c].sum()]) for c in ("n", "sum_y", "sum_y2")}
    return float(variance_from_sums(sums["n"], sums["sum_y"], sums["sum_y2"]))


def variance_from_sums(n: np.ndarray, sum_y: np.ndarray, sum_y2: np.ndarray) -> np.ndarray:
    """The pooled variance of the k samples along the first axis from their sums,
    `Σ(Σy² − (Σy)²/n) / (Σn − k)` (one sample: its variance), floored at 0, which this
    one-pass formula's rounding can cross."""
    squares = (sum_y2 - sum_y**2 / n).sum(axis=0)
    return np.maximum(squares / (n.sum(axis=0) - n.shape[0]), 0)


def h_unavailable(minority: pd.DataFrame, dominant: pd.DataFrame) -> str:
    """Why Cohen's h cannot exist ('' when it can): a side without labelled rows."""
    if minority["n"].sum() == 0 or dominant["n"].sum() == 0:
        return "a side without labelled rows"
    return ""


def d_unavailable(minority: pd.DataFrame, dominant: pd.DataFrame) -> str:
    """Why Cohen's d cannot exist ('' when it can): fewer than two labelled rows a side, or no
    spread (the pooled variance at the one-pass formula's rounding, relative to the mean
    square)."""
    if minority["n"].sum() < 2 or dominant["n"].sum() < 2:
        return "fewer than two labelled rows a side"
    mean_square = (minority["sum_y2"].sum() + dominant["sum_y2"].sum()) / (
        minority["n"].sum() + dominant["n"].sum()
    )
    if _pooled_variance(minority, dominant) <= 1e-12 * max(mean_square, 1.0):
        return "no spread in the target on both sides"
    return ""
