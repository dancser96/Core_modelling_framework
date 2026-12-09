"""Drop and refit: how much out-of-fold loss the kept model loses without one redundancy cluster
(training.md → "What Training writes"; Evaluation's importance view draws it).

The kept model's fold models (the first dealing, already fitted for the out-of-fold margins and
contributions) are refitted once per cluster without its members, at the kept family and
configuration, and the loss is compared fold by fold. It measures what the other features
cannot replace: a feature whose signal a redundant partner carries loses little, which the
contribution share and permutation importance do not show. A cluster is the unit because the
members of one stand in for each other. The table is evidence for a person only: nothing is
chosen on it, so it is no selection on test or validation data and no second pruning
(`CLAUDE.md` §4.4). Everything here reads the train split only.
"""

import time

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.ledger import cluster_members
from core_modelling.model.calibration import apply_calibration, uncalibrated
from core_modelling.model.encoder import select_encoder
from core_modelling.model.families import FAMILIES
from core_modelling.model.family_inputs import check_order
from core_modelling.run_artifacts import DROP_REFIT_COLUMNS
from core_modelling.statistics.losses import fold_losses
from core_modelling.training.fold_models import FOLD_COLUMN, fit_fold_models
from core_modelling.training.search import Search
from core_modelling.training.search_space import fit_parameters
from core_modelling.training.train_data import TrainData

# One refit costs K fits of the kept model, so only the clusters with the largest contribution
# share are refitted: past the first twenty the share, and what dropping one could lose, is small
DROP_REFIT_TOP = 20
DROP_REFIT_TYPES = {
    "cluster": "Int64",
    "contribution_share": "float64",
    "loss": "float64",
    "loss_change": "float64",
    "loss_change_sd": "float64",
    "folds": "int64",
}


def drop_and_refit(
    data: TrainData,
    search: Search,
    margins: np.ndarray,
    contributions: pd.DataFrame,
    ledger: pd.DataFrame,
    cfg: UseCaseConfig,
    threads: int,
) -> pd.DataFrame:
    """One row per refitted cluster (`DROP_REFIT_COLUMNS`), the largest `contribution_share`
    first.

    Receives the train data after selection, the search (its family, its space and the best
    trial's searched values), the kept model's out-of-fold `margins` and `contributions` on the
    train rows (a column per final feature, then `base_value`) and the feature ledger rows,
    whose `cluster` groups the final features (`cluster_members`). The `DROP_REFIT_TOP` clusters
    with the largest summed share of the mean absolute contribution are refitted. `loss` is the
    kept model's out-of-fold loss on the uncalibrated score, the mean over the folds;
    `loss_change` the mean over the folds of the loss without the cluster minus with it, paired
    by fold, `loss_change_sd` their standard deviation (ddof 1), `folds` K. A model of one
    cluster gives the empty table: dropping it would leave no feature. Prints what it refitted.
    """
    start = time.perf_counter()
    final = list(data.X.columns)
    groups = cluster_members(final, ledger)
    if len(groups) < 2:
        return pd.DataFrame(columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)
    absolute = contributions[final].abs().mean()
    share = absolute / absolute.sum()
    ranked = sorted(groups, key=lambda group: -share[group[1]].sum())[:DROP_REFIT_TOP]
    fold = data.folds[FOLD_COLUMN].to_numpy()
    with_all = _fold_losses(margins, data.y, fold, cfg)
    rows = []
    for cluster, members in ranked:
        rest = [name for name in final if name not in members]
        params = _parameters(data, search, rest, cfg, threads)
        without, _ = fit_fold_models(
            data.X[rest], data.y, data.folds, search.family, params, cfg.task, threads,
            explain=False,
        )  # fmt: skip
        change = _fold_losses(without, data.y, fold, cfg) - with_all
        rows.append({
            "cluster": cluster, "members": members,
            "contribution_share": float(share[members].sum()),
            "loss": float(with_all.mean()), "loss_change": float(change.mean()),
            "loss_change_sd": float(change.std(ddof=1)), "folds": len(change),
        })  # fmt: skip
    print(f"drop and refit: {len(rows)} clusters refitted on {len(np.unique(fold))} folds in "
          f"{time.perf_counter() - start:.0f} s")  # fmt: skip
    return pd.DataFrame(rows, columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)


def _parameters(
    data: TrainData, search: Search, rest: list[str], cfg: UseCaseConfig, threads: int
) -> dict:
    """The kept configuration's parameters for the frame of the `rest` features: the family's
    fixed parameters recomputed for that frame's encoder and constraints, so no constraint or
    categorical list of the full frame survives, with the space and the best trial's searched
    values over them (`fit_parameters`, as the search built the kept ones). A column-indexed
    parameter a config sets in `training.search_space` (XGBoost's `interaction_constraints`,
    CatBoost's `ignored_features`) is passed as written, still naming the full frame."""
    encoder = select_encoder(data.encoder, rest)
    check_order(data.X[rest], encoder)
    monotone = {name: d for name, d in data.monotone.items() if name in rest}
    training = cfg.training
    fixed = FAMILIES[search.family].fixed_params(
        cfg.task, training.objective, encoder, monotone, training.seed, threads,
        training.tweedie_variance_power,
    )  # fmt: skip
    return fit_parameters(fixed, search.spaces[search.family], search.configuration)


def _fold_losses(
    margins: np.ndarray, y: np.ndarray, fold: np.ndarray, cfg: UseCaseConfig
) -> np.ndarray:
    """The decision's metric as a loss per fold on the uncalibrated score of out-of-fold
    `margins`, the score the search judged a trial on."""
    _, score = apply_calibration(margins, uncalibrated(cfg.training.objective), cfg.task)
    return fold_losses(cfg.decision.metric, y, score, fold)
