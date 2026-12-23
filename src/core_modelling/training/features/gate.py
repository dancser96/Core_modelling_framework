"""Training's gate: no model without data knowledge (`CLAUDE.md` §4.13; training.md → "The
gate").

`read_analysis` refuses to go on unless EDA and Feature Checks artifacts exist for the config's
data definition, with the settings and sources the resolved config has now, and the ledger is
the one those two runs wrote. `feature_set` gives the feature set in force and what Training
opens its log with: the held and protected features, the excluded and the kept ones with the
entries that set them. A flag in Feature Checks' stored findings that no decision settles holds its
feature out (`features.held`, D-134): no audit-log entry can release it but a `keep`.
`check_panel` compares the panel Training reads with what EDA saw (D-088): the per-period counts
on every client of the window, and each feature's type; `check_target_range`
refuses a target the objective cannot fit. `save_analysis` writes the run's own copy of what it
read, exactly the copy's frozen columns (`run_artifacts.ANALYSIS_COLUMNS`, which `read_analysis`
checks are there before the run number), the findings it trained under among them, and the two
stages' reports, as `read_analysis` read them, and `run_artifacts.read_analysis_copy` reads it back
after checking the copy's own version. Nothing here runs an upstream stage: at `autonomous`
that is `run`'s job (D-132), so the refusals name `run`.
"""

from dataclasses import dataclass

import pandas as pd

from core_modelling.artifacts import local_path, read_upstream, write_json, write_parquet
from core_modelling.config import UseCaseConfig
from core_modelling.config.replay import Entry
from core_modelling.config.schema import column_baselines
from core_modelling.environment import EnvironmentConfig, feature_dir
from core_modelling.ledger import (
    LEDGER_SCHEMA_VERSION,
    STAGES,
    missing_analysis,
    read_ledger,
    render_decisions,
    resolve_features,
)
from core_modelling.run_artifacts import (
    ANALYSIS_COLUMNS,
    ANALYSIS_COPY_SCHEMA_VERSION,
    ANALYSIS_FILE,
    ANALYSIS_REPORTS,
    ANALYSIS_TABLES,
    BASE_COLUMN,
    CONTRIBUTION_SUFFIX,
)
from core_modelling.stage_warnings import build_warning
from core_modelling.training.features.selection import NOISE_COLUMNS, protected_features

COUNT_COLUMNS = ["eligible_rows", "known_target", "positive_rows"]  # D-088's, per window period
SHOWN_DIFFERENCES = 6  # the panel differences an error names; the rest are counted
# The objectives whose deviance is defined on targets of 0 and above only (a log link)
NON_NEGATIVE_OBJECTIVES = ("tweedie", "poisson")


@dataclass
class Analysis:
    """What the gate read: EDA's json and tables, Feature Checks' json and `findings` table, the
    ledger of the data definition (every candidate's row), the two runs' tokens, `{stage:
    run_token}`, and their `report.html` bytes, `{stage: bytes}`, read with the rest so the run
    keeps the reports of the runs it read."""

    eda_meta: dict
    eda_tables: dict[str, pd.DataFrame]
    feature_checks_meta: dict
    findings: pd.DataFrame
    ledger: pd.DataFrame
    tokens: dict[str, str]
    reports: dict[str, bytes]


def read_analysis(resolved: UseCaseConfig, env: EnvironmentConfig) -> Analysis:
    """EDA's and Feature Checks' artifacts of the resolved config's data definition. A stage
    that has not run is refused naming `run`; a stale one (other settings, other sources, another
    data definition) by `read_upstream`; a ledger from other runs than the two folders by
    `read_ledger`; a table without the columns the run's copy keeps by `check_analysis_columns`;
    a stage folder without its `report.html` by `_read_reports`."""
    missing = missing_analysis(resolved, env)
    if missing:
        raise FileNotFoundError(
            f"Training needs the artifacts of {' and '.join(missing)} for this data definition "
            f"and {feature_dir(env, resolved)} holds none (no model without data "
            f"knowledge): run the stages in order with `run --stages {' '.join(STAGES)} "
            "training`, or notebooks 02 and 03 first"
        )
    eda_meta, eda_tables = read_upstream(env, resolved, "eda")
    feature_checks_meta, checks_tables = read_upstream(env, resolved, "feature_checks")
    tokens = {"eda": eda_meta["run_token"], "feature_checks": feature_checks_meta["run_token"]}
    ddh = resolved.housekeeping["data_definition_hash"]
    ledger = read_ledger(feature_dir(env, resolved), ddh, tokens)
    reports = _read_reports(resolved, env)
    analysis = Analysis(eda_meta, eda_tables, feature_checks_meta, checks_tables["findings"],
                        ledger, tokens, reports)  # fmt: skip
    check_analysis_columns(analysis)
    return analysis


def _read_reports(resolved: UseCaseConfig, env: EnvironmentConfig) -> dict[str, bytes]:
    """EDA's and Feature Checks' `report.html` bytes by stage, from their folders of the data
    definition; a folder without its report (an unfinished write) fails naming the rerun."""
    reports = {}
    for stage in ANALYSIS_REPORTS:
        path = local_path(feature_dir(env, resolved, stage)) / "report.html"
        if not path.is_file():
            raise FileNotFoundError(f"{path} is missing: rerun {stage} with this config")
        reports[stage] = path.read_bytes()
    return reports


def _copied_tables(analysis: Analysis) -> dict[str, pd.DataFrame]:
    """The tables the run's copy is taken from, by `ANALYSIS_COLUMNS`' names: the ledger, Feature
    Checks' findings and EDA's `ANALYSIS_TABLES`, whole."""
    return {
        "ledger": analysis.ledger,
        "findings": analysis.findings,
        **{name: analysis.eda_tables[name] for name in ANALYSIS_TABLES},
    }


def check_analysis_columns(analysis: Analysis) -> None:
    """Fail loud, naming the table and the columns, when a table the copy is taken from lacks a
    column of `ANALYSIS_COLUMNS`, the run's copy's frozen columns."""
    for name, table in _copied_tables(analysis).items():
        missing = [column for column in ANALYSIS_COLUMNS[name] if column not in table]
        if missing:
            raise ValueError(
                f"the {name} table lacks the columns {missing} the run's analysis/ copy "
                f"keeps (analysis_copy_schema_version {ANALYSIS_COPY_SCHEMA_VERSION}): rerun eda, "
                "then feature_checks, with this framework version"
            )


def feature_set(
    analysis: Analysis, resolved: UseCaseConfig, entries: list[Entry]
) -> tuple[list[str], dict, list[dict]]:
    """`(the feature set in force, its log entry, the warning records)`.

    The features are `resolve_features`' (candidates − lineage − unsupported − declared baseline
    columns − excluded − held). The entry names those baseline columns, the held features, the
    excluded and kept ones with the numbers of the audit-log entries that set them,
    `training.selection.protect`, and the count Feature Checks' run held. A protected feature out of
    the feature set is a warning (`protected_feature_not_in_force`), never a refusal. A constraint,
    a level order or a `protect` on a name that is no candidate fails loud, and so does a feature
    named like a column Training adds (`check_reserved_names`)."""
    ledger = analysis.ledger
    selection = resolved.training.selection
    features = resolve_features(ledger, resolved)
    check_reserved_names(features, selection.prune)
    named = {*resolved.training.monotone, *resolved.features.order, *selection.protect}
    unknown = sorted(named - set(ledger["feature"]))
    if unknown:
        raise ValueError(
            f"training.monotone, features.order or training.selection.protect names {unknown}, "
            "which are no candidates of this data definition; name candidates only"
        )
    decided = render_decisions(ledger, resolved, entries).set_index("feature")
    by_verdict = {
        verdict: decided.index[decided["verdict"] == verdict].tolist()
        for verdict in ("held", "excluded", "kept")
    }
    entry = {
        "step": "feature_set",
        "features": len(features),
        "baselines": list(column_baselines(resolved).values()),
        "held": by_verdict["held"],
        "excluded": {name: int(decided.loc[name, "excluded"]) for name in by_verdict["excluded"]},
        "kept": {name: list(decided.loc[name, "kept"]) for name in by_verdict["kept"]},
        "protect": list(selection.protect),
        "held_by_feature_checks": len(analysis.feature_checks_meta["held"]),
    }
    warnings = _protected_out_warnings(decided, features, protected_features(resolved))
    for setting, names in (
        ("training.monotone", resolved.training.monotone),
        ("features.order", resolved.features.order),
    ):
        warnings += _setting_out_warnings(setting, decided, features, list(names))
    return features, entry, warnings


def _out_of_force(
    decided: pd.DataFrame, features: list[str], named: list[str]
) -> tuple[dict[str, str], str]:
    """`(verdict by feature, the same as one line)` of the `named` features outside the feature
    set in force (`features`); `decided` is `render_decisions`' rows by feature."""
    out = {name: str(decided.loc[name, "verdict"]) for name in named if name not in features}
    return out, "; ".join(f"{name}: {verdict}" for name, verdict in out.items())


def _way_back(setting: str) -> str:
    """The action of a warning on features a `setting` names outside the feature set in force,
    per `render_decisions` verdict: a `keep` does nothing on an excluded or an automatically
    excluded feature, so each verdict gets its own way out."""
    return (
        "per verdict: held, decide its open flag with a `keep` or an `exclude` in the audit log; "
        "excluded, an `include` in the audit log brings it back, or leave it out; auto_excluded "
        f"(a lineage, unsupported or declared baseline column), remove the name from {setting}"
    )


def _protected_out_warnings(
    decided: pd.DataFrame, features: list[str], protected: list[str]
) -> list[dict]:
    """The warning for protected features (`protected`) outside the feature set in force
    (`features`), each with its verdict in `decided` (`render_decisions`' rows by feature)."""
    out, listed = _out_of_force(decided, features, protected)
    if not out:
        return []
    return [build_warning(
        "protected_feature_not_in_force",
        f"the protected features {listed} are not in the feature set in force, so they stay "
        "out of training",
        "a `keep` or training.selection.protect holds a feature against selection's rules "
        "only, never against an open flag, an exclude or an automatic exclusion",
        _way_back("training.selection.protect"),
        verdicts=out,
    )]  # fmt: skip


def _setting_out_warnings(
    setting: str, decided: pd.DataFrame, features: list[str], named: list[str]
) -> list[dict]:
    """The warning for the features a `setting` (`training.monotone` or `features.order`) names
    that are outside the feature set in force (`features`), each with its verdict in
    `decided`: the setting is not applied to them, and no refusal, since a decision may bring
    the feature back."""
    out, listed = _out_of_force(decided, features, named)
    if not out:
        return []
    return [build_warning(
        "setting_feature_not_in_force",
        f"{setting} names the features {listed}, which are not in the feature set in force, "
        "so the setting is not applied to them",
        "a feature held, excluded, unsupported or declared a baseline stays out of training, and a "
        "setting on it does nothing while it is out",
        _way_back(setting),
        setting=setting,
        verdicts=out,
    )]  # fmt: skip


def skipped_steps_warning(skipped: list[str]) -> list[dict]:
    """The warning naming the Feature Checks steps switched off (`steps_skipped`) in the result
    Training runs under: a step that is off raises no finding, so it holds no feature."""
    if not skipped:
        return []
    return [build_warning(
        "feature_checks_steps_off",
        f"Feature Checks ran without its steps {', '.join(skipped)}",
        "a step that is off flags nothing, so any feature it would have flagged is in training "
        "without a person's decision",
        "give the reason at the sign-off, or remove the null of `feature_checks.<step>` from the "
        "config, rerun feature_checks and train again",
        steps=skipped,
    )]  # fmt: skip


def check_reserved_names(features: list[str], prune: bool) -> None:
    """Fail loud, before the run number, on a feature in force named like a column Training
    adds: one of importance pruning's noise columns (`selection.NOISE_COLUMNS`) when pruning is
    on (`prune`), or a column Training derives from the feature names, the contributions' base
    value (`BASE_COLUMN`) or any name ending in `CONTRIBUTION_SUFFIX`, which would collide in
    the explanation sample at the end of the run."""
    noise = sorted(set(NOISE_COLUMNS) & set(features))
    if prune and noise:
        raise ValueError(
            f"the features {noise} carry the reserved names of importance pruning's noise "
            "columns: rename the source columns, or switch training.selection.prune off"
        )
    clash = sorted(
        name for name in features if name == BASE_COLUMN or name.endswith(CONTRIBUTION_SUFFIX)
    )
    if clash:
        raise ValueError(
            f"the features {clash} are named like the columns Training derives from feature "
            f"names ({BASE_COLUMN!r}, or a name ending in {CONTRIBUTION_SUFFIX!r}): rename the "
            "source columns"
        )


def check_target_range(train: pd.DataFrame, objective: str) -> None:
    """Fail loud on a negative train `target` under an objective in `NON_NEGATIVE_OBJECTIVES`:
    its deviance is not defined there and every library's first fit would fail. A `forward_sum`
    of net amounts can be negative; such a target needs another objective."""
    lowest = float(train["target"].min())
    if objective in NON_NEGATIVE_OBJECTIVES and lowest < 0:
        raise ValueError(
            f"training.objective is {objective}, which needs a target of 0 or above, and the "
            f"train target's minimum is {lowest:g}: choose squared_error, absolute_error or "
            "huber, or build a non-negative target"
        )


def save_analysis(folder: str, analysis: Analysis, final: list[str]) -> None:
    """Write a run's own copy of what it needs from EDA and Feature Checks into `folder` (its
    `analysis/`, which must not exist), so an EDA rerun never changes the run (D-139 (b)): the
    ledger rows of every candidate (the sign-off table lists the held and the excluded ones too),
    every finding Feature Checks raised (why a feature was held) and, for the `final` features,
    EDA's cells (the shares per period), its numeric bin edges and
    its lift tables (`bins`, `levels`), each with exactly its `ANALYSIS_COLUMNS`
    (`read_analysis` checked they are there), and the two stages' reports byte for byte
    (`ANALYSIS_REPORTS`), which a registered version ships. `ANALYSIS_FILE` records the copy's
    own `analysis_copy_schema_version`, which a later reader checks, and as provenance the
    versions it is a copy of (EDA's stage version and the ledger's, as read) and the two
    runs' tokens."""
    target = local_path(folder)
    target.mkdir()
    for name, table in _copied_tables(analysis).items():
        rows = table.loc[table["feature"].isin(final)] if name in ANALYSIS_TABLES else table
        write_parquet(rows[list(ANALYSIS_COLUMNS[name])], target / f"{name}.parquet")
    for stage, name in ANALYSIS_REPORTS.items():
        (target / name).write_bytes(analysis.reports[stage])
    stamp = {
        "analysis_copy_schema_version": ANALYSIS_COPY_SCHEMA_VERSION,
        "eda_schema_version": analysis.eda_meta["schema_version"],
        "ledger_schema_version": LEDGER_SCHEMA_VERSION,
        "runs": analysis.tokens,
    }
    write_json(stamp, target / ANALYSIS_FILE)


def check_panel(
    population: pd.DataFrame,
    eda_population: list[dict],
    ledger: pd.DataFrame,
    kinds: dict[str, str],
) -> None:
    """Fail loud, in one error naming the first `SHOWN_DIFFERENCES` differences and counting the
    rest, unless the panel Training read is the one EDA described (D-088): the same
    `COUNT_COLUMNS` per window period and the same kind per feature. A panel that changed under an
    unchanged data definition is other data than EDA saw."""
    differing = _count_differences(population, eda_population) + _kind_differences(ledger, kinds)
    if differing:
        more = len(differing) - SHOWN_DIFFERENCES
        listed = "; ".join(differing[:SHOWN_DIFFERENCES]) + (
            f"; and {more} more" if more > 0 else ""
        )
        raise ValueError(
            "the panel is not the one EDA described, although the data definition is the same "
            f"({listed}): a source changed after it was read; rerun eda, then feature_checks, "
            "before training"
        )


def _count_differences(population: pd.DataFrame, eda_population: list[dict]) -> list[str]:
    """Each window period's `COUNT_COLUMNS` that differ from the ones EDA stored. `population` is
    the frames' (one row per window period, every client, before the split and any sampling);
    `eda_population` is `eda.json`'s, whose window periods are the ones with a `known_target` (its
    other compared periods have none). A window period EDA counted and the panel no longer holds
    differs too."""
    stored = pd.DataFrame(eda_population).set_index("period")
    counted = stored.index[stored["known_target"].notna()]
    differing = [
        f"{period}: EDA counted it, the panel holds no row of it now"
        for period in counted
        if period not in set(population["period"])
    ]
    for row in population.itertuples():
        if row.period not in stored.index:
            differing.append(f"{row.period}: not among EDA's periods")
            continue
        for column in COUNT_COLUMNS:
            then, now = stored.loc[row.period, column], getattr(row, column)
            if pd.isna(then) or int(then) != int(now):
                stored_count = "none" if pd.isna(then) else int(then)
                differing.append(f"{row.period} {column}: EDA {stored_count}, now {int(now)}")
    return differing


def _kind_differences(ledger: pd.DataFrame, kinds: dict[str, str]) -> list[str]:
    """Each feature whose kind on the panel (`kinds`, from the Spark schema with the config's
    overrides) is not the ledger's: a column changed type since EDA ran."""
    stored = ledger.set_index("feature")["kind"]
    return [
        f"{name}: {stored[name]} in the ledger, {kind} now"
        for name, kind in kinds.items()
        if stored[name] != kind
    ]
