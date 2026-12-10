"""Drop and refit: how much out-of-fold loss the kept model loses without a unit of its final
features (training.md → "What Training writes"; Evaluation's importance view draws it).

The kept model's fold models (the first dealing, already fitted for the out-of-fold margins and
contributions) are refitted once per unit without its members, at the kept family and
configuration, and the loss is compared fold by fold. It measures what the other features
cannot replace: a feature whose signal a redundant partner carries loses little, which the
contribution share and permutation importance do not show. A unit is read at two levels
(`LOSS_LEVELS`): a redundancy cluster of the ledger (after Training's cluster rule mostly one
feature), and a family of final features associated on the train rows (`feature_families`),
so a feature that reads as replaceable alone shows whether its family is. A member set both
levels hold is refitted once. The table is evidence for a person only: nothing is chosen on
it, so it is no selection on test or validation data and no second pruning (`CLAUDE.md` §4.4).
Everything here reads the train split only.
"""

import time

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.ledger import cluster_members
from core_modelling.model.calibration import apply_calibration, uncalibrated
from core_modelling.model.encoder import select_encoder
from core_modelling.run_artifacts import DROP_REFIT_COLUMNS, FAMILY_ASSOCIATION
from core_modelling.statistics.association import association_table, cluster_features
from core_modelling.statistics.losses import fold_losses
from core_modelling.training.features.train_data import TrainData, narrow_features
from core_modelling.training.fitting.fold_models import FOLD_COLUMN, fit_fold_models
from core_modelling.training.fitting.search import Search, rebuild_parameters

# One refit costs K fits of the kept model, so only the units with the largest contribution
# share are refitted, per level: past the first twenty the share, and what dropping one could
# lose, is small
DROP_REFIT_TOP = 20
DROP_REFIT_TYPES = {
    "level": "object",
    "cluster": "Int64",
    "contribution_share": "float64",
    "loss": "float64",
    "loss_change": "float64",
    "loss_change_sd": "float64",
    "folds": "int64",
}
Unit = tuple[int | None, list[str]]  # a ledger cluster number (None: none) and its members


def feature_families(X: pd.DataFrame, encoder: dict) -> list[list[str]]:
    """The final features of the encoded train frame `X` grouped into families, in the
    features' order: features whose association on the train rows reaches `FAMILY_ASSOCIATION`
    (`association_table` on its seeded sample, `cluster_features`' average linkage), a feature
    without a partner a family of one. An unordered categorical (integer codes, 0 for a null)
    is measured as categorical, a numeric or ordered one as numeric."""
    entries = select_encoder(encoder, list(X.columns))["features"]
    kinds = {e["name"]: "categorical" if e["kind"] == "unordered" else "numeric" for e in entries}
    numbers = cluster_features(association_table(X, kinds), FAMILY_ASSOCIATION)
    numbered = pd.DataFrame({"feature": list(X.columns),
                             "cluster": pd.array([numbers.get(n) for n in X.columns],
                                                 dtype="Int64")})  # fmt: skip
    return [members for _, members in cluster_members(list(X.columns), numbered)]


def drop_and_refit(
    data: TrainData,
    search: Search,
    margins: np.ndarray,
    contributions: pd.DataFrame,
    ledger: pd.DataFrame,
    cfg: UseCaseConfig,
    threads: int,
) -> pd.DataFrame:
    """One row per refitted unit (`DROP_REFIT_COLUMNS`): the cluster rows, then the family rows,
    each level's largest `contribution_share` first.

    Receives the train data after selection, the search (its family, its space and the best
    trial's searched values), the kept model's out-of-fold `margins` and `contributions` on the
    train rows (a column per final feature, then `base_value`) and the feature ledger rows,
    whose `cluster` groups the final features (`cluster_members`); the families are
    `feature_families`'. Per level the `DROP_REFIT_TOP` units with the largest summed share of
    the mean absolute contribution are refitted (`_largest`). `loss` is the kept model's
    out-of-fold loss on the uncalibrated score, the mean over the folds; `loss_change` the mean
    over the folds of the loss without the unit minus with it, paired by fold,
    `loss_change_sd` their standard deviation (ddof 1), `folds` K; `cluster` the ledger's
    number on a cluster row, null for a feature alone and on a family row. A model of one
    cluster gives the empty table (dropping it would leave no feature), its families not
    measured either. Prints what it refitted.
    """
    start = time.perf_counter()
    final = list(data.X.columns)
    clusters = cluster_members(final, ledger)
    if len(clusters) < 2:
        return pd.DataFrame(columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)
    absolute = contributions[final].abs().mean()
    share = absolute / absolute.sum()
    families = [(None, members) for members in feature_families(data.X, data.encoder)]
    units = [("cluster", unit) for unit in _largest(clusters, share, final)]
    units += [("family", unit) for unit in _largest(families, share, final)]
    fold = data.folds[FOLD_COLUMN].to_numpy()
    with_all = _fold_losses(margins, data.y, fold, cfg)
    changes: dict[tuple[str, ...], np.ndarray] = {}
    rows = []
    for level, (cluster, members) in units:
        key = tuple(sorted(members))
        if key not in changes:
            changes[key] = _loss_change(data, search, members, with_all, cfg, threads)
        change = changes[key]
        rows.append({
            "level": level, "cluster": cluster, "members": members,
            "contribution_share": float(share[members].sum()),
            "loss": float(with_all.mean()), "loss_change": float(change.mean()),
            "loss_change_sd": float(change.std(ddof=1)), "folds": len(change),
        })  # fmt: skip
    wide = sum(level == "family" and len(members) > 1 for level, (_, members) in units)
    print(f"drop and refit: {len(changes)} units refitted ({wide} families of two or more) on "
          f"{len(np.unique(fold))} folds in {time.perf_counter() - start:.0f} s")  # fmt: skip
    return pd.DataFrame(rows, columns=DROP_REFIT_COLUMNS).astype(DROP_REFIT_TYPES)


def _largest(units: list[Unit], share: pd.Series, final: list[str]) -> list[Unit]:
    """The `DROP_REFIT_TOP` units with the largest summed contribution `share`, largest first;
    a unit holding every `final` feature is left out, since dropping it leaves no feature."""
    droppable = [unit for unit in units if len(unit[1]) < len(final)]
    return sorted(droppable, key=lambda unit: -share[unit[1]].sum())[:DROP_REFIT_TOP]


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
