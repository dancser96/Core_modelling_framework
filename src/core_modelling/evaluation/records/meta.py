"""`evaluation.json`'s content and the stage result, assembled from what `run_evaluation` found,
scored and computed (evaluation.md → "What Evaluation writes").

`Opened` is the run as `run.py` found and read it; `build_result` turns it, the frames, the
tables and the choices made into the `StageResult` whose meta is `evaluation.json`, with the
run's warnings (`_warnings`, the only place they are written) and the report's views built
once. Nothing here reads data or runs Spark.
"""

from dataclasses import dataclass

import pandas as pd

from core_modelling.artifacts import StageResult, stage_identity
from core_modelling.config import UseCaseConfig
from core_modelling.dataset import Frames
from core_modelling.environment import EnvironmentConfig
from core_modelling.evaluation.explanation.effects import EFFECTS
from core_modelling.evaluation.metrics.baselines import (
    ResolvedBaseline,
    column_baseline_warnings,
    single_feature_warnings,
)
from core_modelling.evaluation.metrics.cells import loss_unavailable, scorer_loss
from core_modelling.evaluation.metrics.slices import decision_slice, slice_wording
from core_modelling.evaluation.metrics.tables import headline_names, metric_key, pooled_metrics
from core_modelling.evaluation.records.drift_reference import DRIFT_REFERENCE_SCHEMA_VERSION
from core_modelling.evaluation.views.report import report_views
from core_modelling.periods import period_spec
from core_modelling.run_artifacts import RunFolder
from core_modelling.stage_warnings import build_warning, print_warnings
from core_modelling.statistics.score_cells import PARTS


@dataclass
class Opened:
    """A run found and read: the resolved config, the validation periods scored before this run
    of Evaluation (`runs.scored_validations`), the run number, the newer runs
    `find_run` passed over (`"r007: reason, reason"`, empty for the newest or a named run), the
    run folder as `open_run_folder` read it (`read`), Training's tables the report draws
    (`REPORT_TABLES`), the run's `training.objective` (from `run.json`: a named run may have
    been trained under another config than the evaluating one), the unsampled train level
    (`base`), what the baselines read (`choice`: the bundle's `features` and the chosen
    `single_feature`), the declared baselines (`resolve_baselines`), the `decision` section of
    Training's resolved config (`trained_decision`, dumped as JSON), for the same reason, and
    those of the runs of this data definition trained before it (`runs.earlier_decisions`)."""

    resolved: UseCaseConfig
    earlier_validations: list[dict]
    run: str
    passed_over: list[str]
    read: RunFolder
    trained: dict[str, pd.DataFrame]
    objective: str
    base: float
    choice: dict
    baselines: list[ResolvedBaseline]
    trained_decision: dict
    earlier_decisions: list[dict]


def build_result(
    opened: Opened,
    frames: Frames,
    tables: dict[str, pd.DataFrame],
    decided: dict,
    in_sample: float | None,
    env: EnvironmentConfig,
    seconds: dict[str, float],
) -> StageResult:
    """The stage result, writing nothing: `evaluation.json`'s content, its keys as evaluation.md
    → "What Evaluation writes" lists them, and the report's views, built once here from `tables`
    and Training's (`opened.trained`), which the result leaves out. `decided`
    holds the explanation's `choices` and `unavailable`, which gains the decision's metric when
    the run's objective cannot give it (`loss_unavailable`); `in_sample` is train's in-sample
    concordance on test's cells (None for a 0/1 target); `seconds` the stage's laps, which the
    caller goes on filling."""
    resolved, training = opened.resolved, opened.read.training
    label = period_spec(resolved).label(resolved.time.validation_period)
    no_loss = loss_unavailable(resolved, opened.objective)
    no_metric = {} if no_loss is None else {resolved.decision.metric: no_loss}
    meta = {
        **stage_identity(resolved, "evaluation", env),
        "run_id": opened.run,
        "training_config_hash": opened.read.run["config_hash"],
        "model_hash": opened.read.bundle.model_hash,
        "row_loss": scorer_loss(resolved, opened.objective),
        "validation_period": label,
        "summary": _summary(tables["metrics"], resolved, label),
        "train_level": opened.base,
        "eligible_rows": frames.meta["eligible_rows"],
        "choices": {
            "headline": headline_names(resolved),
            "objective": opened.objective,
            "single_feature": opened.choice["single_feature"],
            **decided["choices"],
        },
        "unavailable": {**no_metric, **decided["unavailable"]},
        "in_sample_concordance_cells": in_sample,
        "training": training["metrics"],
        "training_keep_fraction": training["sampling"].get("keep_fraction"),  # train_out_of_fold
        "training_warnings": training["warnings"],
        "trained_at": opened.read.manifest["written_at"],  # the one time a model was trained
        "training_seconds": training["timings"]["seconds"],
        "earlier_validations": opened.earlier_validations,
        "drift_reference_schema_version": DRIFT_REFERENCE_SCHEMA_VERSION,
        "warnings": _warnings(opened, tables, decided["choices"]["explanation_cut"], frames.log),
        "python_on": env.spark.python_on,  # where scoring ran; the scores are the same in both
        "timings": {"seconds": seconds},
    }
    views = report_views({**tables, **opened.trained}, meta, resolved)
    return StageResult(tables=tables, ledger=opened.read.run_ledger, log=frames.log, meta=meta,
                       paths={}, views=views, frame=None, config=resolved)  # fmt: skip


def _summary(metrics: pd.DataFrame, cfg: UseCaseConfig, label: str) -> dict:
    """`evaluation.json`'s flat `summary`, which `list_runs` and `show_run` display: the scored
    validation period and each headline metric pooled per part (`<part>_<metric>`), rounded; a
    metric undefined on a part is None."""
    values = pooled_metrics(metrics).set_index(["part", "metric"])["value"]
    summary: dict[str, object] = {"validation_period": label}
    for part in PARTS:
        for name in headline_names(cfg):
            value = values.loc[(part, metric_key(cfg, name))]
            summary[f"{part}_{name}"] = None if pd.isna(value) else round(float(value), 6)
    return summary


def _warnings(
    opened: Opened, tables: dict[str, pd.DataFrame], cut: dict, log: list[dict]
) -> list[dict]:
    """The run's warnings, the only place they are written, each a `build_warning` record
    printed here (`print_warnings`): a `decision` changed since Training or between an earlier run's
    Training and this one's, newer runs `find_run` passed over, the single-feature baseline's
    (`single_feature_warnings`), a column baseline with nulls (`column_baseline_warnings`), final
    features with nulls at scoring and none in train, an explanation cut that fell back from its
    slice (`explanation_cut`), effects against EDA's lift and, from the frames' `log`, an upstream
    target whose labels may be immature or of another window. The report shows them; the card
    copies each code and its values. A warning never changes what the run does."""
    current = opened.resolved.decision.model_dump(mode="json")
    notes = _decision_warnings(current, opened.trained_decision)
    notes += _earlier_decision_warnings(opened.trained_decision, opened.earlier_decisions)
    notes += _passed_over_warnings(opened.passed_over)
    notes += single_feature_warnings(opened.resolved, opened.choice["single_feature"],
                                     opened.read.run_ledger)  # fmt: skip
    notes += column_baseline_warnings(opened.resolved, tables["baselines"])
    notes += _unseen_null_warnings(tables["features"])
    notes += _cut_warnings(cut, opened.resolved)
    notes += _against_eda_warnings(tables[EFFECTS])
    notes += _upstream_tail_warnings(log, opened.resolved.use_case)
    print_warnings(notes)
    return notes


def _decision_warnings(current: dict, trained: dict) -> list[dict]:
    """The warning that the evaluating config's `decision` differs from the one the run was
    trained under, naming the changed top-level fields in the schema's order. Both are dumped
    resolved configs' `decision` sections, so equal settings dump equal."""
    changed = [name for name, value in current.items() if value != trained[name]]
    if not changed:
        return []
    return [build_warning(
        "decision_changed_after_training",
        f"the config's `decision` differs from the one this run was trained under: "
        f"{', '.join(changed)}",
        "the decision, its metric and its baselines are declared before any result is seen, and "
        "this run's training results existed when these changed",
        "give the reason at the sign-off, or train again under the current config",
        fields=changed,
    )]  # fmt: skip


def _earlier_decision_warnings(trained: dict, earlier: list[dict]) -> list[dict]:
    """The warning that earlier runs of this data definition (`earlier`, their stored `decision`
    sections) were trained under another `decision` than this run (`trained`), naming every
    top-level field that changed, in the schema's order, and counting those runs: it reaches the
    report and the card, which travel into a registered version, so it names no run. A field an
    older version's run does not store is no change."""
    changes = [{name for name, value in trained.items() if decision.get(name, value) != value}
               for decision in earlier]  # fmt: skip
    differing = [names for names in changes if names]
    if not differing:
        return []
    fields = [name for name in trained if any(name in names for names in differing)]
    return [build_warning(
        "decision_changed_between_runs",
        f"the `decision` this run was trained under differs from that of {len(differing)} earlier "
        f"trained runs of this data definition: {', '.join(fields)}",
        "the decision, its metric and its baselines are declared before any result is seen, and "
        "the earlier runs' results existed when these changed",
        "give the reason at the sign-off; `list_runs` shows the earlier runs",
        fields=fields, earlier_runs=len(differing),
    )]  # fmt: skip


def _passed_over_warnings(passed_over: list[str]) -> list[dict]:
    """The warning that `find_run` passed over newer runs to reach this one, counting them: it
    reaches the report and the card, which travel into a registered version, so it names no
    run (`find_run` printed their numbers and why)."""
    if not passed_over:
        return []
    return [build_warning(
        "newer_runs_passed_over",
        f"the evaluated run is not the newest of this data definition: {len(passed_over)} newer "
        "runs were passed over",
        "the newer runs differ from the current config, so the newest model is not the one "
        "evaluated here",
        "if a newer run is the one meant, name it in `run_evaluation`'s `run`; `list_runs` shows "
        "every run",
        newer_runs=len(passed_over),
    )]  # fmt: skip


def _unseen_null_warnings(features: pd.DataFrame) -> list[dict]:
    """The warning for final features null at scoring and never in train (the feature table's
    `null_not_in_train`), naming them."""
    unseen = features.loc[features["null_not_in_train"], "feature"].tolist()
    if not unseen:
        return []
    return [build_warning(
        "nulls_not_in_train",
        f"{unseen} hold nulls at scoring and none in train",
        "the model never learnt where their nulls go, so their scores on those rows follow the "
        "library's default branch",
        "read their contributions in the report's feature table with care, and point the nulls "
        "upstream if they should not occur",
        features=unseen,
    )]  # fmt: skip


def _cut_warnings(cut: dict, cfg: UseCaseConfig) -> list[dict]:
    """The warning for an explanation cut that fell back (`explanation_cut`'s `available`
    False), with its `slice` and `reason` as they arrive and its `case`: `none_configured`, or
    `unavailable_on_test` when the slice is configured (`decision.n` for a `top_n` decision,
    else the first of `evaluation.slices`) but the test part cannot fill it. The cut picks only
    the waterfall's cut row; the explanation and permutation samples are hashed over all of
    test (`collect_explanation_sample`)."""
    if cut["available"]:
        return []
    taken = f"the waterfall's cut row is taken at the {cut['slice']}"
    if decision_slice(cfg) is None:
        case, why = "none_configured", f"{taken}, since no slice is configured"
        what_to_do = "set a slice in `evaluation.slices` to take it there; the first one is used"
    else:
        case, why = "unavailable_on_test", f"{taken}, not at {slice_wording(cfg)}"
        field = ("`decision.n`" if cfg.decision.type == "top_n"
                 else "the first slice in `evaluation.slices`")  # fmt: skip
        what_to_do = (f"set {field} to a list inside the test part's eligible rows and no "
                      "narrower than its finest score bin")  # fmt: skip
    return [build_warning(
        "explanation_cut_not_at_decision_slice",
        f"{cut['reason']} on test",
        why,
        what_to_do,
        slice=cut["slice"], reason=cut["reason"], case=case,
    )]  # fmt: skip


def _against_eda_warnings(effects: pd.DataFrame) -> list[dict]:
    """One warning naming the effect features that run against EDA's lift (`against_eda`), each
    with its `opposing_share` (the sample's rows in EDA groups where the model's mean
    contribution and EDA's lift oppose). `effects` is the effects table, one row per feature
    and EDA group, both columns the same on each of a feature's rows."""
    against = effects.loc[effects["against_eda"].eq(True)].drop_duplicates("feature")
    if against.empty:
        return []
    opposing = dict(zip(against["feature"], against["opposing_share"].astype(float), strict=True))
    named = ", ".join(f"{name} ({share:.0%})" for name, share in opposing.items())
    return [build_warning(
        "effects_against_eda",
        f"in the model, {named} run against EDA's lift (the share of sample rows in opposing "
        "groups in brackets)",
        "the model uses these features against the relation EDA measured in the groups named in "
        "the view",
        "read their effects in \"Effects against EDA\"; give a reason for each at the sign-off, "
        "or exclude it",
        features=list(opposing), opposing_share=opposing,
    )]  # fmt: skip


def _upstream_tail_warnings(log: list[dict], use_case: str) -> list[dict]:
    """The warning that the use case's upstream target has labels that may be immature or of
    another window than the config's: its join entry's `upstream_tail` note in the frames' `log`,
    which EDA's warnings carry too (a shared model input's log names other targets as well)."""
    return [build_warning(
        "upstream_labels_unchecked",
        entry["upstream_tail"],
        "a validation label filled too early understates the events, and one of a longer window "
        "than time.target_window shares periods with training's, so these metrics may be off",
        "ask the source's owner when a label is final and which window it covers, then correct "
        "time.target_window or validate on an earlier period (a saved model input keeps this "
        "note until it is saved again)",
        source=entry["source"],
    ) for entry in log
        if entry["step"] == "join" and entry.get("use_case") == use_case
        and "upstream_tail" in entry]  # fmt: skip
