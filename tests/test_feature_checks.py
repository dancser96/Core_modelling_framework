"""The Feature Checks stage end to end on the unit preset (D-134, D-136, D-137): Feature Checks on
the card config (every candidate) and on a regression variant (a narrow candidate list, with the
spend leak: the rare-value leak by Cohen's d), each run once in a module fixture after the
session's EDA runs (`conftest.py`), on a copy of their data root, so its audit-log entries reach
no other test module. What a run must leave: every file and table of `feature_checks/`,
`feature_checks.json` with the keys Training and the report read, the ledger with every Feature
Checks column, the flagged features held with no audit-log entry written, the compared periods
recorded and never the validation period among them, a held feature released by a `keep`, the
refusals of a missing or stale EDA and of a ledger from another EDA run, a report with plotly.js
once and every section, and a skipped step's null columns. EDA then Feature Checks in one root,
through `run`, is `test_run.py`'s.
"""

import json
import re
import shutil
from collections.abc import Callable
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml
from plotly.offline import get_plotlyjs
from pyspark.sql import SparkSession

from core_modelling.artifacts import StageResult, check_upstream, read_stage
from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import read_entries, record_decision, resolve_config
from core_modelling.config.identities import data_definition_hash
from core_modelling.config.replay import open_flags
from core_modelling.environment import EnvironmentConfig, audit_log_dir, feature_dir
from core_modelling.feature_checks import run_feature_checks
from core_modelling.feature_checks.findings import STEP_ORDER
from core_modelling.ledger import COLUMNS_BY_STAGE, read_ledger, resolve_features
from core_modelling.periods import period_spec

TABLES = {"findings", "unavailable", "clusters", "proposed_decisions"}
META_KEYS = {"config_hash", "data_definition_hash", "resolved_input_hash", "replayed_to",
             "run_token", "settings_digest", "settings", "compared_periods", "steps_run",
             "steps_skipped", "findings", "held", "eda_headline",
             "timings"}  # fmt: skip
HEADINGS = ["Summary", "Choices", "How to read", "EDA headline", "Warnings", "Flags and notes",
            "Held features", "Core", "Findings per step", "Quality", "Leakage", "Time alignment",
            "Stability", "Redundancy", "Proposed decisions", "Ledger with decisions", "Extended",
            "Per period", "Appendix",
            "Resolved config", "Decisions", "Timings"]  # fmt: skip


@pytest.fixture(scope="module")
def env(
    eda_env: EnvironmentConfig,
    eda_card: StageResult,
    eda_regression: StageResult,
    tmp_path_factory: pytest.TempPathFactory,
) -> EnvironmentConfig:
    """The shared EDA runs' environment on a copy of their data root (each `eda/` with its
    ledger and sidecar), this module's own."""
    root = tmp_path_factory.mktemp("fc_data")
    shutil.copytree(eda_env.roots.data, root, dirs_exist_ok=True)
    return eda_env.model_copy(
        update={"roots": eda_env.roots.model_copy(update={"data": str(root)})}
    )


@pytest.fixture(scope="module")
def card(spark: SparkSession, env: EnvironmentConfig, in_memory: UseCaseConfig) -> StageResult:
    """The card config's first Feature Checks run."""
    return run_feature_checks(in_memory, env, spark)


@pytest.fixture(scope="module")
def regression(
    spark: SparkSession, env: EnvironmentConfig, regression_cfg: UseCaseConfig
) -> StageResult:
    """The regression variant's first Feature Checks run."""
    return run_feature_checks(regression_cfg, env, spark)


@pytest.fixture(params=["card", "regression"])
def result(request: pytest.FixtureRequest) -> StageResult:
    """Each config's first run in turn."""
    return request.getfixturevalue(request.param)


def _files(cfg: UseCaseConfig, env: EnvironmentConfig, folder: Path) -> tuple[str, str]:
    """The config (without housekeeping: a file carries intent only) and the environment written
    as files in `folder`, for `record_decision`; the data definition is kept, so the
    file shares the audit log."""
    config_path, env_path = folder / "config.yml", folder / "environment.yml"
    config_path.write_text(
        yaml.safe_dump(cfg.model_dump(mode="json", exclude={"housekeeping"}), sort_keys=False)
    )
    env_path.write_text(yaml.safe_dump(env.model_dump(mode="json")))
    return str(config_path), str(env_path)


def test_the_folder_holds_every_file_and_table(result: StageResult, env: EnvironmentConfig) -> None:
    """`feature_checks/` holds the json, the log, the resolved config, the report and every
    table, and reads back whole; its digest passes the check Training runs, and every step ran."""
    folder = Path(result.paths["folder"])
    for name in ("feature_checks.json", "log.json", "resolved_config.yml", "report.html"):
        assert (folder / name).is_file(), name
    meta, tables = read_stage(str(folder), "feature_checks")
    assert set(tables) == TABLES and META_KEYS <= set(meta) and meta["stage"] == "feature_checks"
    check_upstream(meta, result.config, env)
    assert meta["steps_run"] == STEP_ORDER and meta["steps_skipped"] == []
    assert meta["held"] == result.config.features.held


def test_the_ledger_holds_every_feature_checks_column(result: StageResult) -> None:
    """The saved ledger holds the identity, EDA and Feature Checks columns, its sidecar the run
    tokens of the EDA run read and of this run; `flags` and `notes` are the findings each feature
    raised."""
    folder = Path(result.paths["folder"]).parent
    eda_token = json.loads((folder / "eda" / "eda.json").read_text())["run_token"]
    runs = {"eda": eda_token, "feature_checks": result.meta["run_token"]}
    ledger = read_ledger(str(folder), result.meta["data_definition_hash"], runs)
    stages = ("identity", "eda", "feature_checks")
    assert ledger.columns.tolist() == [c for stage in stages for c in COLUMNS_BY_STAGE[stage]]
    assert json.loads((folder / "_ledger.json").read_text())["runs"] == runs
    findings, read = (
        result.tables["findings"],
        ledger.loc[~(ledger["lineage"] | ledger["unsupported"])],
    )
    for kind, column in (("flag", "flags"), ("note", "notes")):
        raised = findings.loc[findings["kind"] == kind].groupby("feature")["finding"].agg(set)
        stored = {
            name: set(found) for name, found in zip(read["feature"], read[column], strict=True)
        }
        assert stored == {name: raised.get(name, set()) for name in read["feature"]}, column


def test_a_rare_spend_marker_is_a_rare_value_leak_by_cohens_d(
    regression: StageResult, unit_output: tuple[str, dict]
) -> None:
    """The spend leak (1 for the holders who spend most over the next months) raises the
    rare-value leak on the regression variant through Cohen's d, at or above its threshold."""
    traps = unit_output[1]["spec"]["traps"]
    column = next(t["column"] for t in traps if t["kind"] == "spend_leak")
    findings = regression.tables["findings"]
    leak = findings.loc[
        (findings["feature"] == column) & (findings["finding"] == "leakage.rare_value_leak")
    ]
    assert len(leak) == 1, findings.loc[findings["feature"] == column].to_string()
    assert "Cohen's d" in leak["detail"].iloc[0]
    assert leak["threshold"].iloc[0] == 0.8
    assert leak["value"].iloc[0] >= leak["threshold"].iloc[0]


def test_a_run_holds_its_flags_and_writes_no_audit_log_entry(
    card: StageResult, in_memory: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The json's findings are the raised ones, and the features they flag are held, by the run
    and by `resolve_config` after it, with no audit-log entry written; the data definition's list
    of compared periods holds the window, gap and latest periods, never the validation period."""
    findings = card.tables["findings"]
    flags = findings.loc[findings["kind"] == "flag"].groupby("finding")["feature"].agg(sorted)
    raised = card.meta["findings"]
    stored = {name: sorted(found["features"]) for name, found in raised.items()
              if found["kind"] == "flag" and found["features"]}  # fmt: skip
    assert stored == flags.to_dict()
    assert card.config.features.held == sorted(open_flags([], raised))
    assert read_entries(audit_log_dir(env, in_memory)) == []
    assert resolve_config(in_memory, env).features.held == card.config.features.held
    path = Path(feature_dir(env, in_memory), "compared_periods.json")
    compared, periods = json.loads(path.read_text())["periods"], card.meta["compared_periods"]
    assert compared == sorted([*periods["window"], *periods["gap"], *periods["latest"]])
    assert period_spec(in_memory).label(in_memory.time.validation_period) not in compared


def test_a_keep_releases_the_held_feature(
    card: StageResult,
    in_memory: UseCaseConfig,
    env: EnvironmentConfig,
    spark: SparkSession,
    tmp_path: Path,
) -> None:
    """A `keep` recorded on a held feature (every flag open on it) takes it out of the next run's
    held set and proposed decisions, and `resolve_features` gives it back to Training; the run
    writes no entry."""
    config_path, env_path = _files(in_memory, env, tmp_path)
    assert data_definition_hash(in_memory) == card.meta["data_definition_hash"]
    feature = card.config.features.held[0]
    record_decision(config_path, keep=[feature], reason="known", env_path=env_path)
    after = run_feature_checks(in_memory, env, spark)
    assert feature in card.config.features.held and feature not in after.config.features.held
    assert feature in after.config.features.kept
    proposed = after.tables["proposed_decisions"]
    assert not any(feature in features for features in proposed["features"])
    assert feature in resolve_features(after.ledger, after.config)
    assert feature not in resolve_features(card.ledger, card.config)
    assert [entry.op for entry in read_entries(audit_log_dir(env, in_memory))] == ["keep"]


def test_a_missing_or_stale_eda_is_refused(
    card: StageResult,
    in_memory: UseCaseConfig,
    variant: Callable[..., UseCaseConfig],
    env: EnvironmentConfig,
    tmp_path: Path,
) -> None:
    """Without EDA's artifact the stage asks for an EDA run; with EDA run under another `eda.bins`
    it is refused naming the changed setting, before anything is written to the audit log."""
    empty = env.model_copy(update={"roots": env.roots.model_copy(update={"data": str(tmp_path)})})
    with pytest.raises(FileNotFoundError, match="run the eda stage first"):
        run_feature_checks(in_memory, empty, None)
    other = variant(data={"model_input": None}, eda={"bins": 20})
    log = audit_log_dir(env, other)
    before = len(read_entries(log))
    with pytest.raises(ValueError, match=r"eda ran with eda = "):
        run_feature_checks(other, env, None)
    assert len(read_entries(log)) == before


def test_a_leftover_of_an_interrupted_write_is_refused_first(
    in_memory: UseCaseConfig, unit_env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A `feature_checks.old-*` folder of a write that stopped half-way is refused before EDA's
    artifacts are read (there are none here)."""
    env = unit_env.model_copy(
        update={"roots": unit_env.roots.model_copy(update={"data": str(tmp_path)})}
    )
    folder = Path(feature_dir(env, in_memory, "feature_checks"))
    (folder.parent / "feature_checks.old-123").mkdir(parents=True)
    with pytest.raises(ValueError, match=r"feature_checks\.old-123.*rename it back"):
        run_feature_checks(in_memory, env, None)


def test_a_ledger_from_another_eda_run_is_refused(
    card: StageResult, in_memory: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A ledger whose EDA run token is not `eda.json`'s (a crash between EDA's ledger save and its
    folder write) is refused, asking for EDA."""
    copy = env.model_copy(update={"roots": env.roots.model_copy(update={"data": str(tmp_path)})})
    shutil.copytree(env.roots.data, tmp_path, dirs_exist_ok=True)
    path = Path(feature_dir(copy, in_memory), "_ledger.json")
    sidecar = json.loads(path.read_text())
    sidecar["runs"]["eda"] = "0" * 12
    path.write_text(json.dumps(sidecar))
    with pytest.raises(ValueError, match="ledger .* and eda/ come from different runs.*rerun eda"):
        run_feature_checks(in_memory, copy, None)


def test_the_report_has_plotly_once_and_every_section(result: StageResult) -> None:
    """The report parses, embeds plotly.js once and carries every heading in order, with the
    hold-out sentence and the all-client warning."""
    text = Path(result.paths["report.html"]).read_text(encoding="utf-8")
    HTMLParser().feed(text)
    assert text.count(get_plotlyjs()[:300]) == 1
    headings = [unescape(h) for h in re.findall(r'<h[2-6] id="[^"]+">([^<]+)</h', text)]
    assert headings == HEADINGS
    plain = unescape(text)
    assert "acts as an excluded feature without a final decision" in plain
    assert "have seen the labels of the clients that later form the test split" in plain
    size = Path(result.paths["report.html"]).stat().st_size
    print(f"{result.config.task} report: {size:,} B")


def test_a_step_left_out_is_skipped_with_null_columns(
    regression: StageResult,
    regression_cfg: UseCaseConfig,
    env: EnvironmentConfig,
    spark: SparkSession,
) -> None:
    """A step set to null is not run: no finding of it, its ledger columns null
    (the column set stays), no clusters, no feature held by it, and the report says so."""
    raw = regression_cfg.model_dump()
    raw["feature_checks"]["redundancy"] = None
    out = run_feature_checks(UseCaseConfig.model_validate(raw), env, spark)
    assert out.meta["steps_skipped"] == ["redundancy"] and "redundancy" not in out.meta["steps_run"]
    assert "redundancy" not in set(out.tables["findings"]["step"]) and out.tables["clusters"].empty
    ledger = read_ledger(str(Path(out.paths["folder"]).parent))
    assert (
        ledger.columns.tolist()[-len(COLUMNS_BY_STAGE["feature_checks"]) :]
        == (COLUMNS_BY_STAGE["feature_checks"])
    )
    assert ledger[["cluster", "explained_by_others"]].isna().all().all()
    assert "Not run" in out.views["steps"]["redundancy"][0]
    assert not any(name.startswith("redundancy.") for name in out.meta["findings"])
