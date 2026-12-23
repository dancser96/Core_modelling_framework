"""`run_feature_checks`: the Feature Checks stage, in the order of
docs/components/feature_checks.md "How one run flows".

1. Resolve the config (the audit log replayed, D-125), check its column names (`config.names`) and
   that no unfinished write is left beside `feature_checks/`; read EDA's artifacts and the ledger
   of the data definition, refusing a missing or stale EDA (its settings digest no longer matches)
   and a ledger whose EDA run token is not `eda.json`'s.
2. Run the five steps of `steps.py` in their fixed order, a step set to null in
   `feature_checks` skipped, and stack their findings.
3. Resolve the config again on these findings: the flags no `keep` settles hold their features
   (`replay.open_flags`). The stage writes no audit-log entry: `feature_checks.json` holds the
   findings, and `resolve_config` reads them there from then on (D-134).
4. Append Feature Checks' ledger columns (a skipped step's as null, so readers always find the
   column set); build the views and render the report (`report.py`) before anything is saved.
5. Record the compared periods (D-088), save the ledger, then write `feature_checks/` with
   `report.html` in it, `feature_checks.json` being the commit marker (D-136).

It orchestrates only: every statistic is in `steps.py` and `measures.py`, and it reads EDA's
artifacts alone, so `spark` is never used. A flag holds a feature out of training at both
automation levels until a person keeps or excludes it; a note never does (D-134).
"""

import time

import numpy as np
import pandas as pd
from pyspark.sql import SparkSession

from core_modelling.artifacts import (
    StageResult,
    check_siblings,
    lap,
    local_path,
    new_run_token,
    read_upstream,
    stage_identity,
    write_stage,
)
from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import (
    load_entries,
    record_compared_periods,
    resolve_config,
    resolve_entries,
    show_decisions,
)
from core_modelling.config.names import check_known_names
from core_modelling.config.replay import Entry, open_flags
from core_modelling.config.schema import column_baselines
from core_modelling.environment import EnvironmentConfig, feature_dir
from core_modelling.feature_checks.decisions import held_summary, proposed_decisions
from core_modelling.feature_checks.findings import (
    FINDING_COLUMNS,
    FINDINGS,
    UNAVAILABLE_COLUMNS,
    stack_parts,
    step_findings,
)
from core_modelling.feature_checks.inputs import CheckInputs, check_inputs
from core_modelling.feature_checks.measures import PERIOD_GROUPS
from core_modelling.feature_checks.report import build_views, report_sections
from core_modelling.feature_checks.steps import CLUSTER_COLUMNS, STEP_COLUMNS, STEPS, StepResult
from core_modelling.ledger import (
    COLUMNS_BY_STAGE,
    add_columns,
    read_ledger,
    render_decisions,
    save_ledger,
)
from core_modelling.reporting.html import render_report

# A skipped step's ledger columns are null, typed as the step writes them (float otherwise).
NULL_DTYPES = {"cluster": "Int64"}


def run_feature_checks(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> StageResult:
    """Feature Checks: the findings, the ledger's columns, the data definition's list of compared
    periods and `feature_checks/` with `report.html` written under its folder; the result carries
    the config resolved on this run's findings (the held set in `features.held`, D-134). `spark`
    is never used: it keeps the one shape `run` loops over. A render failure raises before
    anything is written.
    """
    seconds: dict[str, float] = {}
    start = time.perf_counter()
    resolved = resolve_config(cfg, env)
    check_known_names(resolved, env)
    check_siblings(local_path(feature_dir(env, resolved, "feature_checks")), "feature_checks", {})
    entries = load_entries(resolved, env, warn_if_missing=False)  # resolve_config has warned
    eda_meta, eda_tables, ledger = _read_eda(resolved, env)
    seconds["read"], start = lap(start)
    inputs = check_inputs(ledger, eda_tables, eda_meta, resolved)
    seconds["inputs"], start = lap(start)
    outputs = _run_steps(inputs, resolved, seconds)
    start = time.perf_counter()
    findings = stack_parts([out.findings for out in outputs.values()], FINDING_COLUMNS)
    raised = _raised_summary(findings, list(outputs))
    after = resolve_entries(cfg, env, entries, raised)
    flags = _flags_to_decide(after, entries, raised)
    tables = {
        "findings": findings,
        "unavailable": stack_parts(
            [out.unavailable for out in outputs.values()], UNAVAILABLE_COLUMNS
        ),
        "clusters": _clusters(outputs),
        "proposed_decisions": proposed_decisions(findings, flags),
    }
    columns = _ledger_columns(inputs.ledger, outputs, findings)
    ledger = add_columns(ledger, columns, "feature_checks")
    held = held_summary(ledger, flags, findings)
    meta = _stage_meta(after, env, eda_meta, list(outputs), raised, held)
    meta["timings"] = {"seconds": seconds}
    decided = render_decisions(ledger, after, entries)
    views = build_views(tables, eda_tables["concordance_per_period"], meta, after, decided,
                        held, show_decisions(cfg, env))  # fmt: skip
    result = StageResult(tables=tables, ledger=ledger, log=[], meta=meta, paths={}, views=views,
                         frame=None, config=after)  # fmt: skip
    _write(result, env, eda_meta["run_token"])
    return result


def _flags_to_decide(
    after: UseCaseConfig, entries: list[Entry], raised: dict[str, dict]
) -> dict[str, list[str]]:
    """The open flags (`open_flags`) a person has to settle: none on a column `decision.baselines`
    declares, which is out of the feature set whatever is decided on it."""
    baselines = column_baselines(after).values()
    flags = open_flags(entries, raised)
    return {name: found for name, found in flags.items() if name not in baselines}


def _read_eda(
    resolved: UseCaseConfig, env: EnvironmentConfig
) -> tuple[dict, dict[str, pd.DataFrame], pd.DataFrame]:
    """EDA's json, tables and the ledger of the data definition; a missing artifact is refused
    by its reader ("run the eda stage first", "run EDA first"), an EDA run with other settings
    than the resolved config's by `read_upstream`, naming the changed path, and a ledger from
    another EDA run than `eda/` by `read_ledger` (the run tokens differ)."""
    meta, tables = read_upstream(env, resolved, "eda")
    ddh = resolved.housekeeping["data_definition_hash"]
    ledger = read_ledger(feature_dir(env, resolved), ddh, {"eda": meta["run_token"]})
    return meta, tables, ledger


def _run_steps(
    inputs: CheckInputs, resolved: UseCaseConfig, seconds: dict[str, float]
) -> dict[str, StepResult]:
    """Each step whose `feature_checks` entry is not null, in the run order, by name; a step's
    seconds go into `seconds`."""
    outputs = {}
    for name, step in STEPS.items():
        params = getattr(resolved.feature_checks, name)
        if params is None:  # turned off in the config: skipped, stated in the report
            continue
        start = time.perf_counter()
        outputs[name] = step(inputs, params)
        seconds[name], _ = lap(start)
    return outputs


def _clusters(outputs: dict[str, StepResult]) -> pd.DataFrame:
    """The redundancy step's clusters; an empty table of `CLUSTER_COLUMNS` when it was skipped."""
    if "redundancy" in outputs:
        return outputs["redundancy"].tables["clusters"]
    return pd.DataFrame(columns=CLUSTER_COLUMNS).astype({"cluster": "Int64"})


def _ledger_columns(
    read: pd.DataFrame, outputs: dict[str, StepResult], findings: pd.DataFrame
) -> pd.DataFrame:
    """One row per read candidate (`read`: `CheckInputs.ledger`): `feature` and Feature Checks'
    ledger columns in `COLUMNS_BY_STAGE` order: `flags` and `notes` (the full names this run
    raised, in table order, empty lists when none), the columns of each step that ran, and a
    skipped step's as null (typed by `NULL_DTYPES`, else float)."""
    columns = read[["feature"]].copy()
    position = {name: i for i, name in enumerate(FINDINGS)}
    raised = findings.assign(position=findings["finding"].map(position))
    raised = raised.sort_values("position", kind="stable")
    for kind, column in (("flag", "flags"), ("note", "notes")):
        names = raised.loc[raised["kind"] == kind].groupby("feature")["finding"]
        by_feature = names.agg(lambda found: list(dict.fromkeys(found))).to_dict()
        columns[column] = [by_feature.get(feature, []) for feature in columns["feature"]]
    for out in outputs.values():
        columns = columns.merge(out.columns, on="feature", how="left", validate="one_to_one")
    skipped = [column for step in STEPS if step not in outputs for column in STEP_COLUMNS[step]]
    for column in skipped:
        columns[column] = pd.Series(np.nan, index=columns.index,
                                    dtype=NULL_DTYPES.get(column, float))  # fmt: skip
    return columns[["feature", *COLUMNS_BY_STAGE["feature_checks"]]]


def _raised_summary(findings: pd.DataFrame, ran: list[str]) -> dict[str, dict]:
    """Finding → `{kind, count, features}` for every finding of the steps that ran, in table
    order, a finding nobody raised with count 0 (the values stay in `tables/findings`). It
    covers excluded features too, so an `include` finds their flags still open."""
    summary = {}
    for step in ran:
        for name in step_findings(step):
            features = findings.loc[findings["finding"] == name, "feature"].tolist()
            summary[name] = {"kind": FINDINGS[name]["kind"], "count": len(features),
                             "features": features}  # fmt: skip
    return summary


def _stage_meta(
    resolved: UseCaseConfig,
    env: EnvironmentConfig,
    eda_meta: dict,
    ran: list[str],
    raised: dict[str, dict],
    held: pd.DataFrame,
) -> dict:
    """`feature_checks.json` without the timings: the hashes, `replayed_to` and the settings
    digest Training checks of the run's input (`stage_identity`: the thresholds the steps ran
    with, and the sources' entries), the run token, the compared periods, the steps run and
    skipped, the findings raised, the held features and EDA's headline. `resolved` is the config
    on this run's findings, the one the folder stores."""
    return {
        **stage_identity(resolved, "feature_checks", env),
        "run_token": new_run_token(),
        "snapshot_period": eda_meta["snapshot_period"],
        "compared_periods": eda_meta["compared_periods"],
        "steps_run": ran,
        "steps_skipped": [step for step in STEPS if step not in ran],
        "findings": raised,
        "held": held["feature"].tolist(),
        "eda_headline": eda_meta["headline"],
    }


def _write(result: StageResult, env: EnvironmentConfig, eda_token: str) -> None:
    """Render the report, then write in the commit order: the compared periods, the ledger saved
    with the run tokens of the EDA run it read (`eda_token`) and of this run, and
    `feature_checks/` with `report.html` in it (`feature_checks.json` is the commit marker). A
    render error leaves everything as it was."""
    resolved, meta = result.config, result.meta
    title = f"Feature Checks: {resolved.use_case} ({resolved.entity})"
    page = render_report(title, report_sections(result.views))
    runs = {"eda": eda_token, "feature_checks": meta["run_token"]}
    sidecar = {"data_definition_hash": meta["data_definition_hash"], "runs": runs}
    compared = [label for group in PERIOD_GROUPS for label in meta["compared_periods"][group]]
    record_compared_periods(resolved, env, compared)
    save_ledger(result.ledger, feature_dir(env, resolved), sidecar)
    folder = feature_dir(env, resolved, "feature_checks")
    result.paths = write_stage(result, folder, "feature_checks", texts={"report.html": page})
