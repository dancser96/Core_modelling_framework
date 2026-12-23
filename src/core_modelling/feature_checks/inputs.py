"""Feature Checks' inputs: EDA's artifacts gathered and checked into one `CheckInputs`.

`check_inputs` gathers what every step reads: the read candidates' ledger rows (neither lineage nor
unsupported, which are automatic exclusions and never reach a step), EDA's cells, client-constant,
correlation, ranking and per-period concordance tables, the compared periods and the level
encoding's prior on the window. `read_stage` has checked their format version and that every table
is there; refused here is a read candidate without rows in one of them, which some steps would read
as nothing to flag. The steps themselves are in `steps.py`.
"""

from dataclasses import dataclass

import pandas as pd

from core_modelling.config.schema import Leakage, UseCaseConfig
from core_modelling.feature_checks.measures import PERIOD_GROUPS
from core_modelling.ledger import read_candidates
from core_modelling.statistics.scope import encoding_prior_rows


@dataclass(frozen=True, eq=False)  # DataFrame fields: no field-wise ==
class CheckInputs:
    """What every step reads: the read candidates' ledger rows (identity and EDA columns), EDA's
    tables (`concordance_per_period` its window concordance per period), `eda.json`'s compared
    periods and level ceiling list, and the run's settings (`clients` `eda.json`'s window clients
    that scale a support to effective clients, `prior_rows` the level encoding's prior on the
    window; the leakage step's `null_concordance_max`, the `nulls_informative` note's upper bound,
    and `dominant_share_min`, which `near_constant`'s detail reads too)."""

    ledger: pd.DataFrame
    cells: pd.DataFrame
    client_constant: pd.DataFrame
    correlation: pd.DataFrame
    ranking: pd.DataFrame
    concordance_per_period: pd.DataFrame
    periods: dict[str, list[str]]
    over_ceiling: list[str]
    task: str
    clients: dict[str, float]
    prior_rows: float
    null_concordance_max: float
    dominant_share_min: float


def check_inputs(
    ledger: pd.DataFrame,
    eda_tables: dict[str, pd.DataFrame],
    eda_meta: dict,
    resolved: UseCaseConfig,
) -> CheckInputs:
    """The steps' inputs from EDA's ledger as read (`read_ledger`), the json and tables
    `read_stage` returns and the resolved config: the read candidates only, the encoding's
    prior on the window and the leakage settings."""
    read = _read_candidates(ledger, eda_tables)
    periods = {group: list(eda_meta["compared_periods"][group]) for group in PERIOD_GROUPS}
    cells, task = eda_tables["cells"], resolved.task
    prior_rows = encoding_prior_rows(cells, task, periods["window"])
    leakage = resolved.feature_checks.leakage or Leakage()
    return CheckInputs(
        ledger=read, cells=cells, client_constant=eda_tables["client_constant"],
        correlation=eda_tables["correlation"], ranking=eda_tables["ranking"],
        concordance_per_period=eda_tables["concordance_per_period"],
        periods=periods, over_ceiling=list(eda_meta["over_ceiling"]),
        task=task, clients=dict(eda_meta["clients"]), prior_rows=prior_rows,
        null_concordance_max=leakage.null_concordance_max,
        dominant_share_min=leakage.dominant_share_min,
    )  # fmt: skip


def _read_candidates(ledger: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """The ledger's read candidates (neither lineage nor unsupported: automatic exclusions),
    refused when there are none or EDA's tables hold no rows for one."""
    read = read_candidates(ledger).reset_index(drop=True)
    if read.empty:
        raise ValueError(
            "Feature Checks: no read candidates (every candidate is lineage or unsupported)"
        )
    features = set(read["feature"])
    uncovered = {
        name: sorted(features - set(tables[name]["feature"]))
        for name in ("cells", "client_constant", "ranking", "concordance_per_period")
    }
    uncovered = {name: names for name, names in uncovered.items() if names}
    if uncovered:
        raise ValueError(
            f"Feature Checks: EDA's tables hold no rows for the read candidates {uncovered}: "
            "rerun EDA (run_eda)"
        )
    return read
