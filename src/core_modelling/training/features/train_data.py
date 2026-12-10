"""The train rows as every fit after selection sees them (training.md → "The encoder and the
families", "Selection").

`fit_train_encoder` fits the encoder of the feature set in force on the train frame and refuses
a constraint on an unordered categorical. `encode_and_screen` applies the encoder once, before
any library sees a value, and runs selection's model-free screen on the encoded frame (the
floor and the cluster rule): Training calls both before it reserves a run number, so their
refusals take none. `finish_selection` prunes what the screen left and returns it as
`TrainData`, with selection's log entry and warning records. After the search,
`drop_unused_features` runs the `unused` rule on the final model and narrows `TrainData` to the
final list. Everything here reads the train split only (`CLAUDE.md` §4.4).
"""

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.dataset.folds import fold_columns
from core_modelling.model.encoder import encode_frame, fit_encoder, select_encoder
from core_modelling.model.family_inputs import check_order, monotone_directions
from core_modelling.run_artifacts import PRUNE_DRAWS, PRUNE_HITS
from core_modelling.stage_warnings import build_warning
from core_modelling.training.features.selection import (
    apply_unused_rule,
    protected_features,
    prune_features,
    screen_features,
    stack_rows,
)
from core_modelling.training.fitting.fold_models import FinalModel, fit_final_model
from core_modelling.training.fitting.search import Search, rebuild_parameters


@dataclass
class Screened:
    """The train frame after the screen, before the run number: the encoded frame of every
    feature in force (the encoder's order), the encoder's shares on it, the train statistics,
    the floor's and the cluster rule's rows, and the features they left."""

    X: pd.DataFrame
    shares: pd.DataFrame
    statistics: pd.DataFrame
    rows: pd.DataFrame
    features: list[str]


@dataclass
class TrainData:
    """The train rows after selection: the encoded frame of the features selection left (the
    encoder's order; the final list once `drop_unused_features` ran), the target, the fold
    columns, those features' encoder and constraints. For the per-run ledger: the encoder of
    every feature that entered selection with its shares on the train frame, the selection
    table and the train statistics."""

    X: pd.DataFrame
    y: np.ndarray
    folds: pd.DataFrame
    encoder: dict
    monotone: dict[str, str]
    entered_encoder: dict
    shares: pd.DataFrame
    selection: pd.DataFrame
    statistics: pd.DataFrame


def fit_train_encoder(
    train: pd.DataFrame, features: list[str], ledger: pd.DataFrame, resolved: UseCaseConfig
) -> dict:
    """The encoder of the feature set in force, fitted on the train frame: each feature's kind
    is the ledger's, a categorical named in `features.order` is ordered. A constraint on an
    unordered categorical is refused here, before any fit (the libraries fail in three ways),
    and so is a train level that `features.order` does not list."""
    kinds = ledger.set_index("feature")["kind"].loc[features].to_dict()
    order = {name: levels for name, levels in resolved.features.order.items() if name in features}
    categoricals = resolved.training.categoricals
    encoder = fit_encoder(
        train, features, kinds, order, categoricals.min_level_client_count, categoricals.unordered
    )
    declared = {n: d for n, d in resolved.training.monotone.items() if n in features}
    monotone_directions("training.monotone", encoder, declared)
    return encoder


def encode_and_screen(
    train: pd.DataFrame, encoder: dict, ledger: pd.DataFrame, resolved: UseCaseConfig
) -> tuple[Screened, dict, list[dict]]:
    """`(the screened frame, the encoder's log entry, its warning records)`, before the run
    number.

    Receives Training's collected train frame (one row per client and period, with `target`
    and the fold columns), the encoder fitted on it, the feature ledger rows and the resolved
    config. The frame is encoded once and screened by the rules that fit no model
    (`screen_features`), which refuse when they leave no feature; a warning never changes what
    the run does.
    """
    X, shares = encode_frame(train, encoder)
    entry, notes = _encoder_warnings(X, encoder, shares)
    features, rows, statistics = screen_features(train, X, encoder, ledger, resolved)
    return Screened(X, shares, statistics, rows, features), entry, notes


def finish_selection(
    train: pd.DataFrame,
    encoder: dict,
    screened: Screened,
    resolved: UseCaseConfig,
    threads: int,
) -> tuple[TrainData, dict, list[dict]]:
    """`(the train data after selection, selection's log entry, the warning records)`:
    importance pruning on what the screen left (`prune_features`), then the frame of the final
    features. `train` and `encoder` are the ones `encode_and_screen` received. The warnings name
    pruning draws that compared nothing with noise, and constrained final features with nulls
    while `catboost` is searched."""
    X = screened.X
    final, pruned, empty_draws = prune_features(
        train, X, encoder, screened.features, resolved, threads
    )
    selection = stack_rows([table for table in (screened.rows, pruned) if len(table)])
    dropped = selection.loc[selection["outcome"] == "dropped", "rule"].value_counts().to_dict()
    entry = {"step": "selection", "entered": len(X.columns), "final": len(final),
             "dropped": dropped}  # fmt: skip
    print(f"selection: {len(final)} of {len(X.columns)} features left ({dropped or 'no drop'})")
    notes = [
        *_pruning_warnings(empty_draws, len(pruned)),
        *_catboost_warnings(final, screened.shares, resolved),
    ]
    data = TrainData(
        X=X[final],
        y=train["target"].to_numpy(),
        folds=train[fold_columns(resolved.training.fold_repeats)],
        encoder=select_encoder(encoder, final),
        monotone={n: d for n, d in resolved.training.monotone.items() if n in final},
        entered_encoder=encoder,
        shares=screened.shares,
        selection=selection,
        statistics=screened.statistics,
    )
    return data, entry, notes


def drop_unused_features(
    data: TrainData, search: Search, final: FinalModel, resolved: UseCaseConfig, threads: int
) -> tuple[TrainData, Search, FinalModel, dict]:
    """`(the train data, the search and the final model on the final list, the rule's log
    entry)`: the `unused` rule, the second half of importance pruning.

    `final` is fitted on every row of `data` at `search.parameters`. While it leaves features
    without a split that are not protected (`apply_unused_rule`), they are dropped, the train
    data narrowed (`narrow_features`), the parameters rebuilt for the narrower frame
    (`rebuild_parameters`) and the final model fitted again. The rule's rows (a dropped
    feature's from the fit that dropped it, the others' from the final model) join the
    selection table in the order the features entered the rule. Prints what it dropped."""
    entered, protected = list(data.X.columns), protected_features(resolved)
    rows = [apply_unused_rule(final.description, protected)]
    while rows[-1]["outcome"].eq("dropped").any():
        left = rows[-1].loc[rows[-1]["outcome"] != "dropped", "feature"].tolist()
        data = narrow_features(data, left)
        parameters = rebuild_parameters(search, data.encoder, data.monotone, resolved, threads)
        search = replace(search, parameters=parameters)
        final = fit_final_model(
            data.X, data.y, search.family, search.parameters, resolved.task, threads
        )
        rows.append(apply_unused_rule(final.description, protected))
    drops = [table.loc[table["outcome"] == "dropped"] for table in rows[:-1]]
    dropped = [name for table in drops for name in table["feature"]]
    judged = stack_rows([*drops, rows[-1]]).set_index("feature").loc[entered].reset_index()
    data = replace(data, selection=stack_rows([t for t in (data.selection, judged) if len(t)]))
    entry = {"step": "selection_unused", "entered": len(entered), "final": len(data.X.columns),
             "dropped": dropped, "fits": len(rows)}  # fmt: skip
    print(
        f"selection, unused: {len(dropped)} features without a split dropped in {len(rows)} "
        f"fits of the final model; {len(data.X.columns)} of {len(entered)} left"
    )
    return data, search, final, entry


def narrow_features(data: TrainData, left: list[str]) -> TrainData:
    """`data` on the features `left` (in the frame's order): the frame, the encoder and the
    constraints narrowed, its order checked; the encoder of what entered selection, its shares,
    the selection table and the train statistics unchanged."""
    encoder = select_encoder(data.encoder, left)
    check_order(data.X[left], encoder)
    monotone = {name: d for name, d in data.monotone.items() if name in left}
    return replace(data, X=data.X[left], encoder=encoder, monotone=monotone)


def _pruning_warnings(empty_draws: dict[str, int], features: int) -> list[dict]:
    """The pruning's warning when some of its draws were empty (`empty_draws`, per row and per
    client, `prune_features`'): no noise column got a split there, so the draw compared none of
    the `features` with noise and counted a hit for each."""
    row, client = empty_draws["row"], empty_draws["client"]
    if not (row or client):
        return []
    return [build_warning(
        "pruning_without_yardstick",
        f"in {row} of the {PRUNE_DRAWS} pruning draws with the noise drawn per row, and {client} "
        f"of the {PRUNE_DRAWS} with the noise drawn per client, no noise column got a split, so "
        f"those draws compared none of the {features} features with noise and counted a hit for "
        "each",
        "a feature that does no better than noise passes pruning more easily, and from "
        f"{PRUNE_HITS} such draws per row on pruning drops nothing",
        "read the contribution shares in the sign-off table and record an `exclude` in the "
        "audit log for each feature the model does not need",
        empty_draws=empty_draws, draws=PRUNE_DRAWS, features=features,
    )]  # fmt: skip


def _catboost_warnings(
    final: list[str], shares: pd.DataFrame, resolved: UseCaseConfig
) -> list[dict]:
    """The warning for final features under a constraint with nulls in train while `catboost`
    is searched: CatBoost counts a null as the smallest value, inside the constraint. `shares`
    is `encode_frame`'s on train."""
    null_share = shares.set_index("feature")["null_share"]
    monotone = resolved.training.monotone
    constrained = [name for name in final if name in monotone and null_share[name] > 0]
    if not (constrained and "catboost" in resolved.training.estimator_list):
        return []
    return [build_warning(
        "constrained_nulls_in_catboost",
        f"the constrained features {', '.join(constrained)} have nulls in train and catboost is "
        "searched",
        "CatBoost counts a null as the smallest value, inside the constraint, so its fits pay "
        "for the constraint in their fold loss",
        "compare catboost's best fold metric with the other families' in the search table, or "
        "take catboost out of training.estimator_list",
        features=constrained,
    )]  # fmt: skip


def _encoder_warnings(
    X: pd.DataFrame, encoder: dict, shares: pd.DataFrame
) -> tuple[dict, list[dict]]:
    """The encoder's log entry (per ordered feature, the declared levels no train row holds:
    each keeps its position and is allowed) and its warning: the ordered features without a
    train null, for which a null or an unseen level at scoring is a value the model never saw.
    `X` and `shares` are `encode_frame`'s on train."""
    null_share = shares.set_index("feature")["null_share"]
    unseen, without_null = {}, []
    for entry in encoder["features"]:
        name = entry["name"]
        if entry["kind"] != "ordered":
            continue
        seen = set(X[name].dropna().astype(int))
        missing = [level for position, level in enumerate(entry["levels"]) if position not in seen]
        if missing:
            unseen[name] = missing
        if null_share[name] == 0:
            without_null.append(name)
    entry = {"step": "encoder", "features": len(encoder["features"]),
             "levels_without_train_rows": unseen}  # fmt: skip
    if not without_null:
        return entry, []
    return entry, [build_warning(
        "ordered_without_train_null",
        f"the ordered features {', '.join(without_null)} have no null in train",
        "a null or an unseen level at scoring is a value the model never saw, scored as an "
        "extreme",
        "list every level the source can deliver in features.order, and check upstream that "
        "these features cannot arrive null at scoring",
        features=without_null,
    )]  # fmt: skip
