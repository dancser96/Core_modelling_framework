"""Training's search: one FLAML search per family on the dataset's client folds (D-140;
training.md → "The search").

FLAML only searches. This module holds the search's contract and `automl.py` FLAML's side of
it. `search_families` gives each listed family its trial budget (`split_budget`), the run's
fixed parameters and its bounded space with a start per ranged leaf (`search_space.py`), and
has FLAML search it with our folds as the splitter: every trial is fitted once per dealing and
fold and judged by the decision's metric. `check_search` refuses a search whose result cannot
be trusted and warns about one that ran weaker than declared. The best family is the one whose
best trial has the lowest mean fold loss. Its configuration, merged over the fixed parameters,
is what every later fit of the run uses through `model.FAMILIES`; no model FLAML fitted is
kept (D-140 (a)), and `check_judged_model` compares the framework's own fold models, at every
dealing, with the loss FLAML reported for that trial.
"""

import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.config.schema import asked_budget, split_budget
from core_modelling.model.bundle import THREAD_PARAMS
from core_modelling.model.families import FAMILIES, check_params, check_searched
from core_modelling.stage_warnings import build_warning
from core_modelling.statistics.losses import metric_value
from core_modelling.training.automl import (
    NOT_CONSTANTS,
    SEARCH_FRAMES,
    ClientFolds,
    flaml_settings,
    fold_splitter,
    read_trials,
    search_family,
)
from core_modelling.training.search_space import family_space, fit_parameters, start_configuration

# XGBoost's float32 margins move a fold loss by about 1e-10; a trial FLAML cut short by far more
LOSS_TOLERANCE = 1e-6


@dataclass
class Search:
    """A run's search: the best family, its parameters for every later fit (the fixed ones, the
    space's constants and the best trial's searched values; python scalars, the thread count
    included), the trials of every family (`automl.TRIAL_COLUMNS`), the space each family
    searched (`family_space`), FLAML's log text per family, by file name, and the best trial's
    searched values alone (`configuration`): a fit on fewer columns rebuilds its parameters
    from them over its own fixed ones (`rebuild_parameters`), so no constraint or categorical
    list of the full frame survives. `warnings` are `check_search`'s records of every family."""

    family: str
    parameters: dict
    trials: pd.DataFrame
    spaces: dict[str, dict]
    logs: dict[str, str]
    configuration: dict
    warnings: list[dict] = field(default_factory=list)

    @property
    def recorded_parameters(self) -> dict:
        """The best parameters as the bundle's recipe and `training.json` record them: without
        the thread count, a run setting no model depends on."""
        return {k: v for k, v in self.parameters.items() if k not in THREAD_PARAMS}


def rebuild_parameters(
    search: Search, encoder: dict, monotone: dict[str, str], cfg: UseCaseConfig, threads: int
) -> dict:
    """The kept configuration's parameters for a frame of fewer columns than the searched one:
    the family's fixed parameters recomputed for that frame's `encoder` and `monotone`
    constraints, so no constraint or categorical list of the searched frame survives, with the
    space and the best trial's searched values over them (`fit_parameters`, as the search built
    the kept ones). A column-indexed parameter a config sets in `training.search_space`
    (XGBoost's `interaction_constraints`, CatBoost's `ignored_features`) is passed as written."""
    training = cfg.training
    fixed = FAMILIES[search.family].fixed_params(
        cfg.task, training.objective, encoder, monotone, training.seed, threads,
        training.tweedie_variance_power,
    )  # fmt: skip
    return fit_parameters(fixed, search.spaces[search.family], search.configuration)


def checked_space(family: str, cfg: UseCaseConfig) -> dict[str, dict]:
    """The family's space (`family_space` under the config's `training.search_space`), its
    names checked: none that the framework sets itself, none the family's `fit` refuses."""
    space = family_space(family, cfg.training.search_space.get(family, {}))
    check_searched(family, space)
    check_params(family, start_configuration(space))
    return space


def check_spaces(cfg: UseCaseConfig) -> None:
    """Fail loud on what would otherwise stop the search after the work before it: a name in a
    family's space that is misspelt or the framework's own. Training runs it first, so a run
    refused for it takes no run number."""
    for family in cfg.training.estimator_list:
        checked_space(family, cfg)


def raised_trials_warning(cfg: UseCaseConfig) -> list[dict]:
    """The warning that `split_budget` raised families from fewer than two trials to two, with
    the families, the budget asked and the trials that run in all; none when no family was."""
    asked, budgets = asked_budget(cfg), split_budget(cfg)
    raised = [family for family, trials in asked.items() if trials < 2]
    if not raised:
        return []
    training = cfg.training
    source = (
        "training.trials" if training.trials is not None
        else f"training.max_iter {training.max_iter} over {len(asked)} families"
    )  # fmt: skip
    total = sum(budgets.values())
    return [build_warning(
        "trials_raised_to_two",
        f"{source} leaves {raised} with one trial or none, so each runs two: {total} trials in "
        f"all against {sum(asked.values())} asked",
        "on one trial FLAML fits the start configuration and judges nothing, so the family "
        "could not be compared with the others",
        "raise training.max_iter, list fewer families in training.estimator_list, or set "
        "training.trials",
        families=raised, asked=sum(asked.values()), total=total, trials=budgets,
    )]  # fmt: skip


def check_search(family: str, trials: pd.DataFrame, starts: dict, budget: int | None) -> list[dict]:
    """Fail loud unless one family's search can be trusted: it logged a trial, every fold loss
    is finite (FLAML goes on past a NaN or an infinity without a word) and a trial budget ran
    that many trials (`budget` is None under a time budget). Return the warnings of a search
    that ran weaker than declared (T39): trial 1 away from the `starts`
    (`search_not_at_starts`), or, with more than one trial and a ranged parameter, a single
    configuration tried (`search_tried_one_configuration`). `family_space` gives every ranged
    parameter a start, so empty `starts` mean every parameter is a constant."""
    if trials.empty:
        raise ValueError(
            f"the search of {family} logged no trial, so there is no configuration to fit; "
            "FLAML's own messages above say why"
        )
    bad = int((~np.isfinite(trials["fold_loss"])).sum())
    if bad:
        raise ValueError(
            f"{bad} of {len(trials)} trials of {family} have a non-finite fold loss: the "
            "metric is not defined on a validation fold (one without a positive, under roc_auc "
            "or ap); FLAML searches on past it without a word, so the search is not trusted"
        )
    if budget is not None and len(trials) != budget:
        raise ValueError(
            f"the search of {family} ran {len(trials)} trials on a budget of {budget}: a trial "
            "budget means that many trials"
        )
    first = json.loads(trials["configuration"].iloc[0])
    moved = {
        name: first[name] for name, start in starts.items() if not np.isclose(first[name], start)
    }
    warnings = []
    if moved:
        warnings.append(build_warning(
            "search_not_at_starts",
            f"trial 1 of {family} is not at the starts: {moved} against {starts}",
            "FLAML dropped the declared starts, so the space was searched from elsewhere and "
            "the family's best trial may be weaker than a search from the starts would find",
            f"read FLAML's log of {family} saved with the run and check every start in "
            "training.search_space lies inside its range",
            family=family, moved=moved, starts=starts,
        ))  # fmt: skip
    if starts and len(trials) > 1 and trials["configuration"].nunique() == 1:
        warnings.append(build_warning(
            "search_tried_one_configuration",
            f"the {len(trials)} trials of {family} ran one configuration",
            "the search did not move, so the family was judged at a single configuration and "
            "compared with the others on that one point",
            f"read FLAML's log of {family} saved with the run",
            family=family, trials=len(trials),
        ))  # fmt: skip
    return warnings


def search_families(
    X: pd.DataFrame,
    y: np.ndarray,
    folds: pd.DataFrame,
    encoder: dict,
    monotone: dict[str, str],
    cfg: UseCaseConfig,
    threads: int,
) -> Search:
    """Search every listed family on its budget and pick the best.

    Receives the encoded train frame of the final features (one row per client and period, the
    columns in the encoder's order, checked by the caller with `check_order`), its target, its
    fold columns (one per dealing), the final features' encoder and constraints, the resolved
    config and the thread count. Every parameter name is checked before a family's first trial.
    The best family is the one with the lowest mean fold loss over every family's trials, the
    list's order deciding a tie.
    """
    if not folds.index.equals(X.index) or len(y) != len(X):
        raise ValueError(
            f"the frame ({len(X):,} rows), its target ({len(y):,}) and its folds "
            f"({len(folds):,}) must hold the same rows in the same order: the folds are read by "
            "position"
        )
    splitter = fold_splitter(folds)
    tables, spaces, logs, parameters, warnings = [], {}, {}, {}, []
    for family, budget in split_budget(cfg).items():
        trials, parameters[family], spaces[family], logs[f"flaml_{family}.log"], notes = (
            _search_one(family, budget, X, y, splitter, encoder, monotone, cfg, threads)
        )
        tables.append(trials)
        warnings += notes
    trials = pd.concat(tables, ignore_index=True)
    best = trials.loc[trials["fold_loss"].idxmin()]  # the first lowest: the list's order
    family, configuration = best["family"], json.loads(best["configuration"])
    return Search(family, parameters[family], trials, spaces, logs, configuration, warnings)


def _search_one(
    family: str,
    budget: int,
    X: pd.DataFrame,
    y: np.ndarray,
    splitter: ClientFolds,
    encoder: dict,
    monotone: dict[str, str],
    cfg: UseCaseConfig,
    threads: int,
) -> tuple[pd.DataFrame, dict, dict, str, list[dict]]:
    """One family's search on its trial `budget`: `(its trials, the parameters of its best
    trial merged over the fixed ones, its space, FLAML's log text, `check_search`'s warnings)`.
    `splitter` is the run's `fold_splitter`; the other arguments are `search_families`'."""
    training = cfg.training
    fixed = FAMILIES[family].fixed_params(
        cfg.task, training.objective, encoder, monotone, training.seed, threads,
        training.tweedie_variance_power,
    )  # fmt: skip
    space = checked_space(family, cfg)
    starts = {name: leaf["start"] for name, leaf in space.items() if "start" in leaf}
    at_start = fit_parameters(fixed, space)
    check_params(family, at_start)
    settings = flaml_settings(family, space, fixed, cfg, budget, threads)
    log = search_family(SEARCH_FRAMES[family](X, encoder), y, splitter, settings)
    constants = {
        name: value
        for name, value in at_start.items()
        if name not in starts and name not in NOT_CONSTANTS
    }
    trials = read_trials(family, log, list(starts), constants)
    warnings = check_search(
        family, trials, starts, budget if training.time_budget_s is None else None
    )
    best = trials.loc[trials["fold_loss"].idxmin()]
    print(
        f"search {family}: {len(trials)} trials in {trials['seconds'].sum():.0f} s, best "
        f"fold {cfg.decision.metric} "
        f"{metric_value(cfg.decision.metric, best['fold_loss']):.6f} at trial {best['trial']}"
    )
    configuration = json.loads(best["configuration"])
    return trials, fit_parameters(fixed, space, configuration), space, log, warnings


def check_judged_model(
    search: Search, own_loss: float, timed: bool, dealings: int
) -> tuple[dict, list[dict]]:
    """Whether the framework's own fold models reproduce the loss FLAML reported for the best
    trial: `own_loss` is their mean fold loss on the uncalibrated score over the same `dealings`
    of folds, as FLAML averages a trial. Returns `training.json`'s `judged_model` record (the
    dealings, both losses, whether they agree) and the warnings, on the searched list (the
    `unused` rule may narrow it afterwards). A different loss means the search judged another
    model than the framework fits at that configuration, which fails loud under a trial
    budget. Under a time budget (`timed`) FLAML stops adding LightGBM's and XGBoost's trees at
    its deadline while its log keeps the configured count, so there it is a warning record
    (`judged_model_differs`) with both numbers."""
    family = search.family
    judged = float(search.trials.loc[search.trials["family"] == family, "fold_loss"].min())
    agrees = abs(own_loss - judged) <= LOSS_TOLERANCE * max(1.0, abs(judged))
    record = {"dealings": dealings, "search_loss": judged, "fold_models_loss": own_loss,
              "agrees": bool(agrees)}  # fmt: skip
    if agrees:
        return record, []
    difference = (
        f"the search judged the best trial of {family} at a fold loss of {judged:.6f}; the "
        f"framework's own fold models at that configuration give {own_loss:.6f} over the same "
        f"{dealings} dealings"
    )
    if not timed:
        raise ValueError(
            f"{difference}: the search judged another model than the framework fits at that "
            "configuration"
        )
    warning = build_warning(
        "judged_model_differs",
        difference,
        "under training.time_budget_s FLAML stops adding trees at its deadline, so this "
        "configuration may have been chosen on fewer trees than it names; every number of this "
        "run is the framework's own fit",
        "leave training.time_budget_s unset; training.max_iter (or training.trials) is then "
        "the only budget",
        family=family, search_loss=judged, fold_models_loss=own_loss, dealings=dealings,
    )  # fmt: skip
    return record, [warning]
