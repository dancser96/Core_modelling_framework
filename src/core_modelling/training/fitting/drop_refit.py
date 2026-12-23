"""Drop and refit: how much out-of-fold loss the kept model loses without a redundancy cluster
of its final features (training.md → "What Training writes"; Evaluation's importance view draws
it).

The kept model's fold models (the first dealing, already fitted for the out-of-fold margins and
contributions) are refitted once per cluster without its members, at the kept family and
configuration, and the loss is compared fold by fold. It measures what the other features
cannot replace: a feature whose signal a redundant partner carries loses little, which the
contribution share and permutation importance do not show. After Training's cluster rule a
cluster of the ledger is mostly one feature. `training.drop_refit_clusters` caps the refits and
switches the step off. The table is evidence for a person only: nothing is chosen on
it, so it is no selection on test or validation data and no second pruning (`CLAUDE.md` §4.4).
Everything here reads the train split only.
"""

import time

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.ledger import cluster_members
from core_modelling.model.calibration import apply_calibration, uncalibrated
from core_modelling.run_artifacts import DROP_REFIT_COLUMNS
from core_modelling.statistics.losses import fold_losses
from core_modelling.training.features.train_data import TrainData, narrow_features
from core_modelling.training.fitting.fold_models import FOLD_COLUMN, fit_fold_models
from core_modelling.training.fitting.search import Search, rebuild_parameters

# A cluster below this contribution share is not refitted: what dropping it could lose is small
SIGNIFICANT_SHARE = 0.01
# Why the table is empty, stored in `training.json`
SWITCHED_OFF = "not run, because training.drop_refit_clusters is 0 or null"
ONE_CLUSTER = "not run, because the model has one feature cluster"
DROP_REFIT_TYPES = {
    "cluster": "Int64",
    "contribution_share": "float64",
    "loss": "float64",
    "loss_change": "float64",
    "loss_change_sd": "float64",
    "folds": "int64",
}
Cluster = tuple[int | None, list[str]]  # its ledger number (None: a feature alone), its members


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
    whose `cluster` groups the final features (`cluster_members`). Refitted are the clusters
    `_significant_clusters` gives, at most `training.drop_refit_clusters`. `loss` is the kept
    model's out-of-fold loss on the uncalibrated score, the mean over the folds; `loss_change`
    the mean over the folds of the loss without the cluster minus with it, paired by fold,
    `loss_change_sd` their standard deviation (ddof 1), `folds` K; `cluster` the ledger's
    number, null for a feature alone. The table is empty when the setting is 0 or null and for a
    model of one cluster, where dropping it would leave no feature (`not_run_reason`).
    Prints what it refitted.
    """
    start = time.perf_counter()
    final = list(data.X.columns)
    clusters = cluster_members(final, ledger)
    most = cfg.training.drop_refit_clusters
    if not most or len(clusters) < 2:
        return pd.DataFrame(columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)
    absolute = contributions[final].abs().mean()
    share = absolute / absolute.sum()
    fold = data.folds[FOLD_COLUMN].to_numpy()
    with_all = _fold_losses(margins, data.y, fold, cfg)
    rows = []
    for cluster, members in _significant_clusters(clusters, share, most):
        change = _loss_change(data, search, members, with_all, cfg, threads)
        rows.append({
            "cluster": cluster, "members": members,
            "contribution_share": float(share[members].sum()),
            "loss": float(with_all.mean()), "loss_change": float(change.mean()),
            "loss_change_sd": float(change.std(ddof=1)), "folds": len(change),
        })  # fmt: skip
    print(f"drop and refit: {len(rows)} of {len(clusters)} clusters refitted on "
          f"{len(np.unique(fold))} folds in {time.perf_counter() - start:.0f} s")  # fmt: skip
    return pd.DataFrame(rows, columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)


def not_run_reason(cfg: UseCaseConfig) -> str:
    """Why `drop_and_refit` gave the empty table: the setting, else the model's one cluster."""
    return ONE_CLUSTER if cfg.training.drop_refit_clusters else SWITCHED_OFF


def _significant_clusters(clusters: list[Cluster], share: pd.Series, most: int) -> list[Cluster]:
    """The clusters whose summed contribution `share` is at least `SIGNIFICANT_SHARE`, the
    largest first, at most `most`."""
    significant = [c for c in clusters if share[c[1]].sum() >= SIGNIFICANT_SHARE]
    return sorted(significant, key=lambda c: -share[c[1]].sum())[:most]


def _loss_change(
    data: TrainData,
    search: Search,
    members: list[str],
    with_all: np.ndarray,
    cfg: UseCaseConfig,
    threads: int,
) -> np.ndarray:
    """Per fold, the out-of-fold loss of the fold models refitted without `members` less the
    kept model's (`with_all`)."""
    rest = narrow_features(data, [name for name in data.X.columns if name not in members])
    params = rebuild_parameters(search, rest.encoder, rest.monotone, cfg, threads)
    without, _ = fit_fold_models(
        rest.X, data.y, data.folds, search.family, params, cfg.task, threads, explain=False
    )
    return _fold_losses(without, data.y, data.folds[FOLD_COLUMN].to_numpy(), cfg) - with_all


def _fold_losses(
    margins: np.ndarray, y: np.ndarray, fold: np.ndarray, cfg: UseCaseConfig
) -> np.ndarray:
    """The decision's metric as a loss per fold on the uncalibrated score of out-of-fold
    `margins`, the score the search judged a trial on."""
    _, score = apply_calibration(margins, uncalibrated(cfg.training.objective), cfg.task)
    return fold_losses(cfg.decision.metric, y, score, fold)
