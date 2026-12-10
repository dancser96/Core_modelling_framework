"""Training's automated feature selection: four rules in a fixed order, on the train split only
(`docs/components/training.md` → Selection, D-140 (e), `CLAUDE.md` §4.4).

Selection runs in three parts. `screen_features`, the model-free part, reads `train_statistics`
and runs the floor, then the cluster rule on what the floor left; Training calls it before it
takes a run number, so a screen that leaves no feature refuses without one. `prune_features`
runs importance pruning after it: in each of `PRUNE_DRAWS` draws, LightGBM fold models beside
five fresh noise columns, whatever families are searched, sized to the frame so every column is
offered to about ten trees; a feature that beats the draw's best noise column in fewer than
`PRUNE_HITS` draws is dropped; no noise column leaves it. `apply_unused_rule`, pruning's second
half, judges the final model after the search: a feature it never splits on is dropped, and
`train_data.drop_unused_features` refits until every feature left has a split or is protected.
The floor, the cluster rule and pruning are switched by `training.selection` (the `unused` rule
runs with pruning), and a feature one rule drops is not judged by the later ones. Each rule
returns one row per feature it judged (`RULE_COLUMNS`); the rows stacked are Training's
`selection` table, and the per-run ledger reads them: the one record of a drop
(D-125). A protected feature (`protected_features`: a person's `keep` or a name in
`training.selection.protect`) is measured by every rule and dropped by none (`protected`).
"""

import math

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.model.encoder import select_encoder
from core_modelling.model.families import FAMILIES
from core_modelling.model.family_inputs import check_order
from core_modelling.run_artifacts import PRUNE_DRAWS, PRUNE_HITS
from core_modelling.training.features.train_statistics import train_statistics
from core_modelling.training.fitting.fold_models import (
    FOLD_COLUMN,
    features_in_model,
    fit_fold_models,
)

# `cleared_by`: on a floor row that passed, the statistic that cleared the threshold; `hits` and
# `client_hits`: on a prune row, the draws the feature beat the best noise column in, with the
# noise drawn per row and per client
RULE_COLUMNS = ["feature", "rule", "value", "threshold", "outcome", "represented_by", "cleared_by",
                "hits", "client_hits"]  # fmt: skip
NOISE_COLUMNS = [f"__noise_{i}" for i in range(5)]  # the pruning's yardstick, never a feature
# The pruning's LightGBM: the search's smallest trees (4 leaves, so three splits a tree) at
# LightGBM's default rate and leaf size. Each tree is offered `COLUMNS_PER_TREE` columns, one
# per split, so every offered column can get a split, and there are enough trees that each
# column is offered to about `OFFERS_PER_COLUMN` of them, whatever the frame's width.
PRUNING_MODEL = {"learning_rate": 0.1, "num_leaves": 4, "min_child_samples": 20}
COLUMNS_PER_TREE = 3
OFFERS_PER_COLUMN = 10
NULL_COLUMNS = ["null_pattern", "null_concordance", "null_se"]  # a null pattern's statistics


def screen_features(
    train: pd.DataFrame, X: pd.DataFrame, encoder: dict, analysis: pd.DataFrame, cfg: UseCaseConfig
) -> tuple[list[str], pd.DataFrame, pd.DataFrame]:
    """`(the features left in the encoder's order, the screen's rows stacked, the train
    statistics)`: the floor, then the cluster rule, the rules that fit no model.

    Receives Training's collected train frame `train`, its encoded frame `X` (the encoder's
    features in order) and the feature ledger rows. The rules switched on by
    `cfg.training.selection` run in that order on what the previous one left, so a cluster is
    represented by a member that passed the floor, and a null pattern the floor acted on keeps a
    member through the cluster rule (`_promised_patterns`); `protected_features` are protected by
    each. A rule
    that leaves no feature fails loud, naming itself. The frame's order is checked before the
    rules and after each one.
    """
    check_order(X, encoder)
    statistics = train_statistics(train, X, encoder, cfg)
    rules, protected = cfg.training.selection, protected_features(cfg)
    features, tables, patterns = list(X.columns), [], []
    if rules.floor_z is not None:
        tables.append(apply_floor(statistics, features, protected, rules.floor_z))
        features = _remaining(X, encoder, features, tables[-1])
        nulls = _by_feature(statistics, NULL_COLUMNS, features, "the train statistics")
        patterns = _promised_patterns(tables[-1], _cleared_patterns(nulls, features, rules.floor_z))
    if rules.cluster:
        tables.append(apply_cluster_rule(statistics, analysis, features, protected, patterns))
        features = _remaining(X, encoder, features, tables[-1])
    return features, stack_rows(tables), statistics


def protected_features(cfg: UseCaseConfig) -> list[str]:
    """The features every rule measures and none drops: `features.kept` (the audit log's
    `keep`), then `training.selection.protect`, each name once."""
    return list(dict.fromkeys([*cfg.features.kept, *cfg.training.selection.protect]))


def prune_features(
    train: pd.DataFrame,
    X: pd.DataFrame,
    encoder: dict,
    features: list[str],
    cfg: UseCaseConfig,
    threads: int,
) -> tuple[list[str], pd.DataFrame, dict[str, int]]:
    """`(the final features in the encoder's order, the pruning's rows, its empty draws)`:
    importance pruning on the `features` the screen left when `training.selection.prune` is on,
    else those features, no row and no empty draw. The empty draws are the ones whose best noise
    share was 0, `{"row": …, "client": …}` for the noise drawn per row and per client. `train`
    and `X` are `screen_features`' frames; the clients are `train`'s `unit_id`, by which the
    folds are dealt."""
    if not cfg.training.selection.prune:
        return features, stack_rows([]), {"row": 0, "client": 0}
    y, folds, clients = train["target"].to_numpy(), train[[FOLD_COLUMN]], train["unit_id"]
    rows, empty_draws = prune_by_importance(
        X[features], y, folds, clients.to_numpy(), select_encoder(encoder, features),
        protected_features(cfg), cfg, threads,
    )  # fmt: skip
    return _remaining(X, encoder, features, rows), rows, empty_draws


def stack_rows(tables: list[pd.DataFrame]) -> pd.DataFrame:
    """The rules' rows stacked in order (`RULE_COLUMNS`, the hit counts as nullable integers),
    an empty table when no rule ran."""
    rows = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame(columns=RULE_COLUMNS)
    return rows.astype({"hits": "Int64", "client_hits": "Int64"})


def apply_cluster_rule(
    statistics: pd.DataFrame,
    analysis: pd.DataFrame,
    features: list[str],
    protected: list[str],
    patterns: list[list[str]],
) -> pd.DataFrame:
    """One row per feature of `features` (`RULE_COLUMNS`, rule `cluster`).

    Within each redundancy cluster of the feature ledger among `features`, the representative
    passes, `threshold` its own value: the member with the highest train `value`, protected or
    not (a tie to the first in `features`' order, an unavailable value lowest). Every other member
    has `threshold` the representative's value and is `protected` when protected, else dropped
    with `represented_by` its name: a protected member never costs the cluster its strongest. A
    feature alone in its cluster passes with a null threshold. `patterns` are the null patterns
    the floor acted on among `features` (`_promised_patterns`; none when the floor is off): a
    pattern none of whose members would survive (alone, representative or protected) keeps its
    member with the highest value, `passed` with the representative's value as `threshold` and
    `cleared_by` `null_pattern`. The floor dropped members on the promise that the carrier brings
    the pattern into the model, so the cluster rule must not drop that promise.
    """
    value = _by_feature(statistics, ["value"], features, "the train statistics")["value"]
    cluster = _by_feature(analysis, ["cluster"], features, "the feature ledger rows")["cluster"]
    members: dict[int, list[str]] = {}
    for name in features:
        if pd.notna(cluster[name]):
            members.setdefault(int(cluster[name]), []).append(name)
    representative = {}
    for group in members.values():
        if len(group) > 1:
            best = max(group, key=lambda n: -np.inf if np.isnan(value[n]) else value[n])
            representative.update({name: best for name in group})
    survivors = {n for n in features if representative.get(n) in (None, n) or n in protected}
    kept_for_pattern = {
        max(group, key=lambda n: -np.inf if np.isnan(value[n]) else value[n])
        for group in patterns
        if not survivors & set(group)
    }
    rows = []
    for name in features:
        best = representative.get(name)
        if best is None:
            rows.append(_row(name, "cluster", value[name], np.nan, "passed"))
        elif best == name:
            rows.append(_row(name, "cluster", value[name], value[name], "passed"))
        elif name in protected:
            rows.append(_row(name, "cluster", value[name], value[best], "protected"))
        elif name in kept_for_pattern:
            rows.append(_row(name, "cluster", value[name], value[best], "passed",
                             cleared_by="null_pattern"))  # fmt: skip
        else:
            rows.append(_row(name, "cluster", value[name], value[best], "dropped", best))
    return pd.DataFrame(rows, columns=RULE_COLUMNS)


def apply_floor(
    statistics: pd.DataFrame, features: list[str], protected: list[str], floor_z: float
) -> pd.DataFrame:
    """One row per feature of `features` (`RULE_COLUMNS`, rule `floor`).

    A feature passes on its train `value` when it is at least `0.5 + floor_z · se`, named in
    `cleared_by` (`concordance` or `concordance_best_order`). The features null on the same
    rows (`null_pattern`) share one null indicator, so one pattern clears at most one of them:
    when its `null_concordance` reaches `0.5 + floor_z · null_se` and no member passes on its
    value, the member with the highest value passes on it (`cleared_by` `null_concordance`,
    the row holding the null indicator's numbers). Every other member that fails on its value
    is dropped with `represented_by` naming the member that carries the pattern: the
    null-clearing one, or the value-passing one with the highest value. A failing feature is
    dropped, `protected` instead when protected, with the value's numbers: a null value when its
    concordance is unavailable on train. A null statistic never clears, nor does a null
    threshold; a tie goes to the first in `features`' order.
    """
    columns = ["value", "se", "unavailable", "non_monotone", "null_concordance", "null_se",
               "null_pattern"]  # fmt: skip
    table = _by_feature(statistics, columns, features, "the train statistics")
    value = {n: np.nan if table.at[n, "unavailable"] else float(table.at[n, "value"])
             for n in features}  # fmt: skip
    value_threshold = 0.5 + floor_z * table["se"]
    passes = {name: bool(value[name] >= value_threshold[name]) for name in features}
    carriers = _null_carriers(table, features, value, passes, floor_z)
    rows = []
    for name in features:
        row = table.loc[name]
        if passes[name]:
            named = "concordance_best_order" if row["non_monotone"] else "concordance"
            rows.append(_row(name, "floor", value[name], value_threshold[name], "passed",
                             cleared_by=named))  # fmt: skip
        elif carriers.get(name) == name:
            threshold = 0.5 + floor_z * row["null_se"]
            rows.append(_row(name, "floor", row["null_concordance"], threshold, "passed",
                             cleared_by="null_concordance"))  # fmt: skip
        elif name in protected:
            rows.append(_row(name, "floor", value[name], value_threshold[name], "protected"))
        else:
            rows.append(_row(name, "floor", value[name], value_threshold[name], "dropped",
                             carriers.get(name)))  # fmt: skip
    return pd.DataFrame(rows, columns=RULE_COLUMNS)


def _null_carriers(
    table: pd.DataFrame,
    features: list[str],
    value: dict[str, float],
    passes: dict[str, bool],
    floor_z: float,
) -> dict[str, str]:
    """Each member of a null pattern whose null concordance clears the floor, mapped to the one
    member that carries the pattern: the value-passing member with the highest value, else the
    member with the highest value (an unavailable value lowest, a tie to the first). `table`
    is the floor's statistics by feature; the members of a pattern share its null numbers."""
    carriers = {}
    for group in _cleared_patterns(table, features, floor_z):
        passers = [name for name in group if passes[name]]
        carrier = max(passers or group, key=lambda n: -np.inf if np.isnan(value[n]) else value[n])
        carriers.update(dict.fromkeys(group, carrier))
    return carriers


def _promised_patterns(floor: pd.DataFrame, patterns: list[list[str]]) -> list[list[str]]:
    """The `patterns` the floor acted on: those holding a carrier, a feature some floor row names
    in `represented_by` or one that passed on its nulls (`cleared_by` `null_concordance`).
    `floor` is the floor's rows. The floor dropped members on the promise that the carrier brings
    the pattern into the model; a pattern whose members all passed on their own values was
    promised nothing, and its cluster mates are judged by the cluster rule as usual."""
    on_nulls = floor.loc[floor["cleared_by"] == "null_concordance", "feature"]
    carriers = set(floor["represented_by"].dropna()) | set(on_nulls)
    return [group for group in patterns if carriers & set(group)]


def _cleared_patterns(table: pd.DataFrame, features: list[str], floor_z: float) -> list[list[str]]:
    """The groups of `features` that share a `null_pattern` whose `null_concordance` reaches
    `0.5 + floor_z · null_se`, each in `features`' order; a NaN never clears. `table` holds
    `NULL_COLUMNS` by feature; the members of a pattern share its null numbers."""
    groups: dict[str, list[str]] = {}
    for name in features:
        groups.setdefault(table.at[name, "null_pattern"], []).append(name)
    cleared = []
    for group in groups.values():
        first = table.loc[group[0]]
        if first["null_concordance"] >= 0.5 + floor_z * first["null_se"]:  # NaN: False
            cleared.append(group)
    return cleared


def prune_by_importance(
    X: pd.DataFrame,
    y: np.ndarray,
    folds: pd.DataFrame,
    clients: np.ndarray,
    encoder: dict,
    protected: list[str],
    cfg: UseCaseConfig,
    threads: int,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """`(one row per column of X, the empty draws)`: the draws whose best noise share was 0,
    `{"row": …, "client": …}` for the noise drawn per row and per client.

    `X` is the encoded train frame left by the earlier rules, `encoder` its encoder, `folds`
    the frame's `cv_fold` and `clients` its client keys, on the same rows. Each of
    `PRUNE_DRAWS` draws fits LightGBM's fold models beside fresh noise columns
    (`_noise_shares`). A feature scores a hit in a draw when its share is above that draw's
    best noise share, and in a draw whose best noise share is 0, which compared nothing with
    noise. It passes with at least `PRUNE_HITS` hits, else it is dropped (`protected` when
    protected); a pruning that would drop every feature fails loud. The rows (`RULE_COLUMNS`,
    rule `prune`): `value` the mean share over the draws, `threshold` the mean best noise share,
    `hits`, and `client_hits` the hits when the noise is drawn per client, which decide nothing.
    """
    shares, best = _noise_shares(X, y, folds, encoder, cfg, threads)
    hits = _hits(shares, best)
    # A measurement kept under review (roadmap backlog "pruning's per-client measurement")
    client_shares, client_best = _noise_shares(X, y, folds, encoder, cfg, threads, clients)
    client_hits = _hits(client_shares, client_best)
    failed = [name for name in X.columns if hits[name] < PRUNE_HITS]
    if len([name for name in failed if name not in protected]) == X.shape[1]:
        raise ValueError(
            f"pruning: no feature beats the best noise column in {PRUNE_HITS} of {PRUNE_DRAWS} "
            "draws, so every feature would be dropped; check the target and the candidates"
        )
    rows = []
    for name in X.columns:
        verdict = (
            "passed" if hits[name] >= PRUNE_HITS
            else ("protected" if name in protected else "dropped")
        )  # fmt: skip
        rows.append(_row(name, "prune", float(shares[name].mean()), float(best.mean()), verdict,
                         hits=int(hits[name]), client_hits=int(client_hits[name])))  # fmt: skip
    empty_draws = {"row": int((best == 0).sum()), "client": int((client_best == 0).sum())}
    return pd.DataFrame(rows, columns=RULE_COLUMNS), empty_draws


def apply_unused_rule(description: dict, protected: list[str]) -> pd.DataFrame:
    """One row per feature of a fitted model's `describe` (`RULE_COLUMNS`, rule `unused`), in
    its order: `value` the feature's gain share in that model, `threshold` 0. A feature the
    model never splits on (`features_in_model`) is dropped, `protected` when protected; every
    other passes. A model that would leave no feature fails loud."""
    features = list(description["features"])
    used = features_in_model(description)
    gain = pd.Series(description["gain"], dtype=float).reindex(features)
    share = gain / gain.sum()
    rows = []
    for name in features:
        outcome = "passed" if used[name] else ("protected" if name in protected else "dropped")
        rows.append(_row(name, "unused", float(share[name]), 0.0, outcome))
    if all(row["outcome"] == "dropped" for row in rows):
        raise ValueError(
            "selection: the final model splits on no feature, so the unused rule would drop "
            "every feature; check the target and the candidates"
        )
    return pd.DataFrame(rows, columns=RULE_COLUMNS)


def _noise_shares(
    X: pd.DataFrame,
    y: np.ndarray,
    folds: pd.DataFrame,
    encoder: dict,
    cfg: UseCaseConfig,
    threads: int,
    clients: np.ndarray | None = None,
) -> tuple[pd.DataFrame, pd.Series]:
    """`(each column of X's out-of-fold contribution share, one row per draw; each draw's best
    noise share)`. Draw d appends noise columns (`_with_noise`) drawn with the seed
    `[training.seed, d]`, or per client when `clients` is given with `[training.seed, d, 1]`,
    and fits LightGBM's fold models, sized to that frame (`_pruning_configuration`), at the seed
    `training.seed + d`. A draw with a share that is not finite fails loud: it would be a
    silent non-hit."""
    shares, best = [], []
    for draw in range(PRUNE_DRAWS):
        seed = [cfg.training.seed, draw] + ([] if clients is None else [1])
        noisy, noisy_encoder = _with_noise(X, encoder, seed, clients)
        configuration = _pruning_configuration(noisy.shape[1])
        contributions = _fold_contributions(
            noisy, y, folds, noisy_encoder, configuration, cfg, threads, cfg.training.seed + draw
        )
        share = _contribution_shares(contributions, list(noisy.columns))
        if not np.isfinite(share.to_numpy()).all():
            noise = "per row" if clients is None else "per client"
            raise ValueError(
                f"pruning: draw {draw} with the noise drawn {noise} gave a contribution share "
                "that is not finite, so it would count as no hit; check the train frame's values"
            )
        shares.append(share[list(X.columns)])
        best.append(float(share[NOISE_COLUMNS].max()))
    return pd.DataFrame(shares).reset_index(drop=True), pd.Series(best)


def _hits(shares: pd.DataFrame, best: pd.Series) -> pd.Series:
    """Per column of `shares` (one row per draw), the draws in which its share is above the
    draw's `best` noise share; a draw whose best noise share is 0 counts for every column."""
    beaten = shares.gt(best, axis=0)
    beaten.loc[best.eq(0)] = True
    return beaten.sum().astype(int)


def _pruning_configuration(columns: int) -> dict:
    """LightGBM's configuration for the pruning's fold models on a frame of `columns` columns:
    `PRUNING_MODEL` with ⌈`OFFERS_PER_COLUMN` · columns / `COLUMNS_PER_TREE`⌉ trees and a column
    share per tree of `COLUMNS_PER_TREE` / columns, below 1 since the five noise columns and a
    feature make six or more. LightGBM 4.6 rounds the share times a frame's columns to the
    nearest count, at least one, so each tree of that frame gets three."""
    return {
        **PRUNING_MODEL,
        "n_estimators": math.ceil(OFFERS_PER_COLUMN * columns / COLUMNS_PER_TREE),
        "colsample_bytree": COLUMNS_PER_TREE / columns,
    }


def _with_noise(
    X: pd.DataFrame, encoder: dict, seed: list[int], clients: np.ndarray | None = None
) -> tuple[pd.DataFrame, dict]:
    """`X` with the `NOISE_COLUMNS` appended (uniform random numbers drawn with `seed`, one per
    row, or one per client repeated on its rows when `clients`, the rows' client keys, is given)
    and the encoder extended by them as numeric entries, in the same order. The gate has refused
    a feature named like one (`gate.check_reserved_names`)."""
    rng = np.random.default_rng(seed)
    if clients is None:
        draws = rng.random((len(X), len(NOISE_COLUMNS)))
    else:
        codes, keys = pd.factorize(clients)
        draws = rng.random((len(keys), len(NOISE_COLUMNS)))[codes]
    noise = pd.DataFrame(draws, index=X.index, columns=NOISE_COLUMNS)
    entries = [{"name": name, "kind": "numeric"} for name in NOISE_COLUMNS]
    return pd.concat([X, noise], axis=1), {**encoder, "features": [*encoder["features"], *entries]}


def _fold_contributions(
    X: pd.DataFrame,
    y: np.ndarray,
    folds: pd.DataFrame,
    encoder: dict,
    configuration: dict,
    cfg: UseCaseConfig,
    threads: int,
    seed: int,
) -> np.ndarray:
    """The out-of-fold contributions (base value last) of LightGBM's fold models on `X` at
    `configuration` merged over its fixed parameters with `seed`, under the run's constraints
    on the features in the frame."""
    check_order(X, encoder)
    monotone = {name: d for name, d in cfg.training.monotone.items() if name in X.columns}
    fixed = FAMILIES["lgbm"].fixed_params(
        cfg.task, cfg.training.objective, encoder, monotone, seed, threads,
        cfg.training.tweedie_variance_power,
    )  # fmt: skip
    _, contributions = fit_fold_models(
        X, y, folds, "lgbm", {**fixed, **configuration}, cfg.task, threads
    )
    return contributions


def _contribution_shares(contributions: np.ndarray, columns: list[str]) -> pd.Series:
    """Each column's share of the mean absolute out-of-fold contribution over `columns`, the
    base value (the last column of `contributions`) left out."""
    mean_absolute = np.abs(contributions[:, :-1]).mean(axis=0)
    total = mean_absolute.sum()
    if total == 0:
        raise ValueError("pruning: the fold models made no split, so no feature has a share")
    return pd.Series(mean_absolute / total, index=columns)


def _remaining(
    X: pd.DataFrame, encoder: dict, features: list[str], rows: pd.DataFrame
) -> list[str]:
    """`features` without the ones `rows` (one rule's) dropped; fails loud when none is left,
    naming the rule. The frame they leave is checked against the encoder restricted to them
    (`check_order`): `training.md` requires it after each drop, though it passes by construction."""
    dropped = set(rows.loc[rows["outcome"] == "dropped", "feature"])
    left = [name for name in features if name not in dropped]
    if not left:
        rule = rows["rule"].iat[0]
        raise ValueError(
            f"selection: the {rule} rule left no feature to train on; protect a feature (a `keep` "
            "entry in the audit log, or training.selection.protect) or switch the rule off in "
            "training.selection"
        )
    check_order(X[left], select_encoder(encoder, left))
    return left


def _by_feature(
    table: pd.DataFrame, columns: list[str], features: list[str], what: str
) -> pd.DataFrame:
    """`table[columns]` indexed by feature; fails loud on a feature of `features` it lacks."""
    by_feature = table.set_index("feature")[columns]
    missing = [name for name in features if name not in by_feature.index]
    if missing:
        raise ValueError(f"selection: {what} hold no row for {missing}")
    return by_feature


def _row(
    feature: str,
    rule: str,
    value: float,
    threshold: float,
    outcome: str,
    represented_by: str | None = None,
    cleared_by: str | None = None,
    hits: int | None = None,
    client_hits: int | None = None,
) -> dict:
    """One rule's row for one feature."""
    return {
        "feature": feature, "rule": rule, "value": value, "threshold": threshold,
        "outcome": outcome, "represented_by": represented_by, "cleared_by": cleared_by,
        "hits": hits, "client_hits": client_hits,
    }  # fmt: skip
