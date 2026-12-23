"""EDA's three chart builders, drawn by the report's views (`report.py`) and by `explore.py`:
lift by group, lift per stratum level and box plots from quartiles.
"""

import pandas as pd
import plotly.graph_objects as go

from core_modelling.reporting import charts
from core_modelling.tasks import TASK_SPECS, lift_available


def group_chart(groups: pd.DataFrame, name: str, base: float, task: str) -> go.Figure:
    """Lift by group of a group table with its interval in lift units, or the estimate when no
    lift exists over `base` (decided before drawing, D-035)."""
    spec = TASK_SPECS[task]
    if lift_available(base):
        data = groups.assign(lift_low=groups["low"] / base, lift_high=groups["high"] / base)
        return charts.lift_chart(data, "group", title=f"Lift by {name}", x_title=name)
    noun = spec["estimate_noun"]
    title = f"Target {noun} by {name}<br><sup>no lift: the base is not positive</sup>"
    return charts.bar_with_intervals(groups, "group", title=title, x_title=name,
                                     y_title=f"Target {noun}",
                                     y_format=spec["axis_format"])  # fmt: skip


def strata_chart(
    part: pd.DataFrame,
    name: str,
    variable: str,
    base: float,
    task: str,
    level_order: list | None = None,
) -> go.Figure:
    """One line per level of `variable` over a feature's groups (`part`: strata rows), in
    `level_order` (its colours; default the table's order): the lift, or the estimate when no
    lift exists over `base` (D-035); insufficient points greyed."""
    spec = TASK_SPECS[task]
    lift = lift_available(base)
    return charts.grouped_lines(
        part, "feature_group", "lift" if lift else "estimate", group="level",
        reference=1.0 if lift else None, title=f"{name} by {variable}", x_title=name,
        y_title=charts.LIFT_TITLE if lift else f"Target {spec['estimate_noun']}",
        legend_title=variable, group_order=level_order,
        y_format=None if lift else spec["axis_format"],
    )  # fmt: skip


def boxes(
    quartiles: pd.DataFrame,
    group: str,
    title: str,
    x_title: str,
    y_title: str,
    by_target_class: bool = False,
) -> go.Figure:
    """Box plots from quartiles, on a log axis only when skewed above 2 with every whisker
    positive (decided before drawing: a zero would be clamped silently, T30); with
    `by_target_class` the groups take the target classes' colours. An empty table fails naming
    the chart."""
    if quartiles.empty:
        raise ValueError(f"boxes: no quartiles to draw for {title!r}")
    log = bool(quartiles["skew"].iloc[0] > 2 and (quartiles["lower_whisker"] > 0).all())
    return charts.box_from_quartiles(
        quartiles, group, lower="lower_whisker", upper="upper_whisker", title=title,
        x_title=x_title, y_title=y_title + (" (log axis)" if log else ""), log=log,
        by_target_class=by_target_class,
    )  # fmt: skip
