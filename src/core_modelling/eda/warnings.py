"""EDA's warnings (docs/components/eda.md): the rules `run.py` applies to the stage's tables and
the frames' log, before any view exists.
"""

import pandas as pd

from core_modelling.config.schema import UseCaseConfig
from core_modelling.dataset.collect import GB, SNAPSHOT_CALLOUT
from core_modelling.tasks import TASK_SPECS

ALL_CLIENTS = (
    "EDA reads every client of the observation window: feature decisions taken from this report "
    "have seen the labels of the clients that later form the test split."
)


def eda_warnings(
    tables: dict[str, pd.DataFrame], log: list[dict], resolved: UseCaseConfig, snapshot: str
) -> list[str]:
    """The warnings, one per rule that applies, in eda.md's order: few events (the snapshot's,
    and the window's converting clients and positive rows), a thin window period, a thin stratum
    level, the contract's null callout, a source with periods that matched no spine row and an
    upstream target whose last labels look early, late or uncheckable (the features' and the use
    case's own target's join entries), the snapshot collect above its budget, and always the
    all-client warning (D-030)."""
    spec, min_events = TASK_SPECS[resolved.task], resolved.strata.min_events
    support = spec["support_name"]
    events = tables["population"].set_index("period").loc[snapshot, "positive_rows"]
    per_period = tables["target_per_period"]
    window = per_period.set_index("period").loc["all"]  # `support`: the distinct clients
    items = [spec["events_warning"](int(events), int(window["support"]),
                                    int(window["positive_rows"]))]  # fmt: skip
    thin = per_period.loc[per_period["insufficient"] & (per_period["period"] != "all"), "period"]
    if not thin.empty:
        items.append(
            f"The window periods {', '.join(thin)} hold fewer than strata.min_events = "
            f"{min_events} {support}: their per-period statistics are insufficient."
        )
    strata = tables["strata"]
    rare = strata.loc[strata["feature"].isna() & strata["insufficient"]]
    if not rare.empty:
        levels = ", ".join(rare["variable"] + " = " + rare["level"].astype(str))
        items.append(f"Stratum levels below strata.min_events = {min_events} {support}: {levels}.")
    items += [entry["callout"] for entry in log if entry.get("check") == "null_in_window"]
    for entry in log:
        # a shared model input's join log names the other use cases' targets too
        if entry["step"] == "join" and entry.get("use_case") in (None, resolved.use_case):
            items += _join_warnings(entry)
        if entry["step"] == "collect" and entry["estimate_bytes"] > entry["budget_bytes"]:
            items.append(
                f"The snapshot collect, about {entry['estimate_bytes'] / GB:.2f} GB at "
                f"the conversion peak, is above the collect budget of "
                f"{entry['budget_bytes'] / GB:.2f} GB: {SNAPSHOT_CALLOUT}."
            )
    # The events rule and a contract entry without a callout give None: that rule does not apply.
    return [item for item in items if item] + [ALL_CLIENTS]


def _join_warnings(entry: dict) -> list[str]:
    """One source's join entry as warnings: its `unmatched_periods` and its `upstream_tail`."""
    items = []
    if "unmatched_periods" in entry:
        items.append(
            f"The source {entry['source']} has rows in {', '.join(entry['unmatched_periods'])} but "
            "none matched the spine: its columns are null there. Do its ids agree in those periods?"
        )
    if "upstream_tail" in entry:
        items.append(f"The {entry['upstream_tail']}.")
    return items
