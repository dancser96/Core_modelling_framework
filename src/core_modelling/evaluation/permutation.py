"""Permutation importance per redundancy cluster and per family of associated features
(evaluation.md → "The explanation tables").

It runs on its own seeded sample of the test part, `PERMUTATION_ROWS` rows of the features and
the target drawn by the hash the explanation sample is drawn by (`explain.py` collects both in
one pass), since every unit is scored again `PERMUTATIONS` times on the driver and the
explanation sample's 5,000 rows hold too few events at a rare rate. Whether it can run is
decided before it runs (`permutation_unavailable`, D-035), so nothing fails mid-permutation.
A unit is read at the two levels of Training's drop and refit (`LOSS_LEVELS`): the ledger's
redundancy clusters, and the families Training refitted, so the two set side by side; a member
set both levels hold is permuted once. Each unit carries the base loss and the explanation
sample's contribution share, so the importance view sets the loss rise beside the contribution
share and Training's drop and refit. Nothing is fitted and nothing is chosen on these numbers
(`CLAUDE.md` §4.4).
"""

from collections.abc import Callable

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.config.schema import DEVIANCE_METRICS, LOG_LINK_OBJECTIVES
from core_modelling.ledger import cluster_members
from core_modelling.model.bundle import Bundle
from core_modelling.model.scoring import score_frame
from core_modelling.run_artifacts import LOSS_LEVELS
from core_modelling.tasks import TASK_SPECS

PERMUTATION_ROWS = 50_000  # the permutation sample: this many seeded test rows, or every row
PERMUTATIONS = 5  # seeded permutations per unit: the loss change is their mean
PERMUTATION_COLUMNS = ["level", "cluster", "members", "loss", "loss_change", "loss_change_sd",
                       "contribution_share"]  # fmt: skip
ONE_TARGET_VALUE = "one target value in the permutation sample"


def permutation_unavailable(sample: pd.DataFrame, cfg: UseCaseConfig, objective: str) -> str | None:
    """Why permutation importance cannot be computed on the permutation sample (its `target`),
    decided before it runs (D-035); None when it can. The reason is bare: the view adds "Not
    available: ".

    - fewer events (the task's `events_noun`: positive rows, or rows with a non-zero target)
      than `strata.min_events`, the count named: a handful of rows would drive every change.
      A regression target without zeros makes every row an event, so the minimum is then
      vacuous;
    - a target of one value gives no loss to compare;
    - a deviance metric under the run's `objective` without a log link: a permuted row's
      prediction can be zero or negative, where the deviance is undefined.
    """
    target = sample["target"]
    events, floor = int((target != 0).sum()), cfg.strata.min_events
    if events < floor:
        noun = TASK_SPECS[cfg.task]["events_noun"]
        return (f"{events} {noun} in the permutation sample of {len(sample):,} rows, fewer "
                f"than strata.min_events ({floor})")  # fmt: skip
    if target.nunique() < 2:
        return ONE_TARGET_VALUE
    metric = cfg.decision.metric
    if metric in DEVIANCE_METRICS and objective not in LOG_LINK_OBJECTIVES:
        return (f"the {metric} needs positive predictions, which the run's {objective!r} "
                "objective does not guarantee on permuted rows")  # fmt: skip
    return None


def permutation_importance(
    bundle: Bundle,
    sample: pd.DataFrame,
    clusters: pd.DataFrame,
    families: list[list[str]],
    shares: pd.Series,
    metric: Callable[[np.ndarray, np.ndarray], float],
    seed: int,
) -> pd.DataFrame:
    """Per unit, the loss change when its members are permuted together, the mean over
    `PERMUTATIONS` seeded permutations of the sample's rows. Run it only when
    `permutation_unavailable` gives no reason.

    `sample` is the permutation sample (the bundle's features and `target`), `clusters` holds
    `feature, cluster` (the feature ledger's; a null cluster is the feature alone), `families`
    the member lists of Training's family rows, `shares` each feature's contribution share (the
    feature table's, on the explanation sample) and `metric(y, score)` a loss (lower is
    better). Returns in `PERMUTATION_COLUMNS` one row per cluster (`level` cluster), then one
    per family (`level` family, `cluster` null), each level largest mean loss change first:
    `loss` the base loss on the sample (the same on every row), `loss_change` the mean and
    `loss_change_sd` the standard deviation (ddof 1) over the permutations, and the unit's
    summed `contribution_share`. A member set both levels hold is permuted once.
    """
    unknown = sorted({name for members in families for name in members} - set(bundle.features))
    if unknown:
        raise ValueError(f"the families hold {unknown}, which are not the bundle's features")
    units = [("cluster", cluster, members)
             for cluster, members in cluster_members(bundle.features, clusters)]  # fmt: skip
    units += [("family", None, list(members)) for members in families]
    y = sample["target"].to_numpy()
    frame = sample[bundle.features]
    base = metric(y, score_frame(bundle, frame)["score"].to_numpy())
    rng = np.random.default_rng(seed)
    changes: dict[tuple[str, ...], list[float]] = {}
    rows = []
    for level, cluster, members in units:
        key = tuple(sorted(members))
        if key not in changes:
            changes[key] = [
                _permuted_loss(bundle, frame, members, rng.permutation(len(frame)), y, metric)
                - base
                for _ in range(PERMUTATIONS)
            ]
        rows.append({"level": level, "cluster": cluster, "members": members, "loss": float(base),
                     "loss_change": float(np.mean(changes[key])),
                     "loss_change_sd": float(np.std(changes[key], ddof=1)),
                     "contribution_share": float(shares[members].sum())})  # fmt: skip
    return _by_level(pd.DataFrame(rows, columns=PERMUTATION_COLUMNS).astype({"cluster": "Int64"}))


def _by_level(table: pd.DataFrame) -> pd.DataFrame:
    """The rows in `LOSS_LEVELS`' order, each level's largest `loss_change` first."""
    parts = [table.loc[table["level"] == level].sort_values("loss_change", ascending=False,
                                                            kind="stable")
             for level in LOSS_LEVELS]  # fmt: skip
    return pd.concat(parts, ignore_index=True)


def _permuted_loss(
    bundle: Bundle,
    frame: pd.DataFrame,
    members: list[str],
    order: np.ndarray,
    y: np.ndarray,
    metric: Callable[[np.ndarray, np.ndarray], float],
) -> float:
    """The loss with `members`' values reordered by `order`, one order for every member, so
    their rows move together and the other features stay in place."""
    permuted = frame.copy()
    for name in members:
        permuted[name] = frame[name].to_numpy()[order]
    return metric(y, score_frame(bundle, permuted)["score"].to_numpy())
