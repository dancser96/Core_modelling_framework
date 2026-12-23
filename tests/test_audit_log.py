"""The decision audit log: the worked example of `docs/components/config.md` replayed, a revert,
the held set, every refusal of `record_decision`, the storage rules and the `decide` command."""

import hashlib
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import get_args

import pytest
import yaml
from conftest import build_entry
from pydantic import BaseModel, ValidationError

from core_modelling.__main__ import main
from core_modelling.artifacts import STAGE_SCHEMA_VERSIONS, remove_stage
from core_modelling.config import UseCaseConfig, audit_log, load_config
from core_modelling.config.audit_log import (
    LOG_SCHEMA_VERSION,
    LOGGABLE_SETTINGS,
    REGISTER_ATTEMPTS,
    Entry,
    _write_entry,
    copy_decisions,
    export_log,
    read_entries,
    read_registered_versions,
    read_resolved_config,
    record_compared_periods,
    record_decision,
    record_register,
    record_sign_off,
    resolve_config,
    show_decisions,
    stored_findings,
    update_reason,
)
from core_modelling.config.identities import (
    HASH_VERSION,
    canonical_json,
    data_definition_hash,
    feature_signature,
    resolved_input_hash,
    short,
)
from core_modelling.config.migrations import MIGRATIONS
from core_modelling.config.replay import (
    STAGE_NAMES,
    effective_entries,
    open_flags,
    replay,
    signed_off,
    validate_raw,
)
from core_modelling.config.schema import TASK_CHOICES, FeatureChecks
from core_modelling.environment import (
    EnvironmentConfig,
    Roots,
    audit_log_dir,
    feature_dir,
)
from core_modelling.ledger import create_ledger, save_ledger
from core_modelling.run import STAGES

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "tests/conf/cc_acquisition.yml"
ENTITY = "entity_a"
LEAKS = ["cc_preapproval_score_trap_leak", "cc_campaign_response_score_trap_leak"]
QUALITY = ["legacy_risk_grade_trap_all_null", "paper_statement_flag_trap_near_constant"]
# Feature Checks' run of the worked example: the six window periods, the gap, the latest period.
COMPARED = [f"2025-{month:02d}" for month in range(3, 11)] + ["2026-02"]
LEAK, UNSTABLE_FINDING = "leakage.too_strong", "stability.concordance_unstable"
UNSTABLE = [
    "login_digital_mobile_cnt",
    "login_digital_mobile_cnt_0_2_months_avg",
    "login_digital_mobile_cnt_0_5_months_avg",
    "login_digital_mobile_cnt_0_5_months_max",
    "login_digital_mobile_cnt_0_5_months_std",
]
NEVER_LOGGABLE = (
    "data.",
    "time.observation_window",
    "time.target_window",
    "entity",
    "features.candidates",
    "decision",
    "training.seed",
    "training.path",
    "monitoring",
)


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    """The example config copied next to the test's data root."""
    return Path(shutil.copy(EXAMPLE, tmp_path / "cc_acquisition.yml"))


@pytest.fixture
def env_path(tmp_path: Path) -> Path:
    """An environment file whose data root is the test folder."""
    path = tmp_path / "environment.yml"
    # The example config names a model input; mapped but never saved here, so feature decisions
    # are checked against the candidate patterns.
    model_input = {"format": "parquet", "path": str(tmp_path / "model_input")}
    sources = {"retail_acquisition_input": model_input}
    content = {
        "schema_version": 1,
        "entity": ENTITY,
        "roots": {"data": str(tmp_path)},
        "sources": sources,
    }
    path.write_text(yaml.safe_dump(content))
    return path


@pytest.fixture
def env(tmp_path: Path) -> EnvironmentConfig:
    """The same environment as `env_path`, as a model."""
    return EnvironmentConfig(schema_version=1, entity=ENTITY, roots=Roots(data=str(tmp_path)))


@pytest.fixture
def cfg(config_path: Path) -> UseCaseConfig:
    """The copied example config, loaded."""
    return load_config(config_path)


def _write_json(cfg: UseCaseConfig, env: EnvironmentConfig, seq: int, **fields: object) -> Path:
    """Write one entry file by hand (rules have no writer yet)."""
    log_dir = Path(audit_log_dir(env, cfg))
    log_dir.mkdir(parents=True, exist_ok=True)
    entry = {
        "seq": seq,
        "time": f"2026-10-27T10:{seq:02d}:00",
        "reason": "rule outcome",
        "evidence": [],
        "data_definition_hash": data_definition_hash(cfg),
        "hash_version": HASH_VERSION,
        "log_schema_version": LOG_SCHEMA_VERSION,
        **fields,
    }
    path = log_dir / f"{seq:04d}.json"
    path.write_text(json.dumps(entry))
    return path


def _rule(name: str) -> dict:
    """A rule as the writer."""
    return {"kind": "rule", "id": name}


def _entry(cfg: UseCaseConfig, seq: int = 1, **fields: object) -> Entry:
    """A person's entry built in code (entry 1 by default) on the config's data definition, with
    the given operands."""
    return build_entry(seq, data_definition_hash=data_definition_hash(cfg), **fields)


def _variant(config_path: Path, candidates: dict) -> Path:
    """A copy of the config with other candidate patterns (another data definition)."""
    raw = yaml.safe_load(config_path.read_text())
    raw["features"]["candidates"] = candidates
    path = config_path.with_name("variant.yml")
    path.write_text(yaml.safe_dump(raw))
    return path


def _raised(flags: dict[str, list[str]]) -> dict[str, dict]:
    """The `findings` block of Feature Checks' json for these flags, finding → its features."""
    return {
        finding: {"kind": "flag", "count": len(features), "features": features}
        for finding, features in flags.items()
    }


def _store_findings(cfg: UseCaseConfig, env: EnvironmentConfig, raised: dict[str, dict]) -> None:
    """Feature Checks' json as a run leaves it, holding the `raised` findings."""
    folder = Path(feature_dir(env, cfg, "feature_checks"))
    folder.mkdir(parents=True, exist_ok=True)
    content = {"schema_version": STAGE_SCHEMA_VERSIONS["feature_checks"], "findings": raised,
               "written_at": "2026-10-27T09:00:00+00:00"}  # fmt: skip
    (folder / "feature_checks.json").write_text(json.dumps(content))


def _held(cfg: UseCaseConfig, env: EnvironmentConfig) -> list[str]:
    """The held features of the resolved config."""
    return resolve_config(cfg, env).features.held


@pytest.fixture
def worked_example(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The worked example: Feature Checks' stored findings hold nine features, then a person
    writes entries 1–4."""
    decide = dict(env_path=str(env_path))
    flags = {"quality.all_null": QUALITY[:1], "quality.near_constant": QUALITY[1:],
             LEAK: LEAKS, UNSTABLE_FINDING: UNSTABLE}  # fmt: skip
    _store_findings(cfg, env, _raised(flags))
    record_decision(config_path, exclude=LEAKS, evidence=[f"feature_checks: {LEAK}"],
                    reason="Set after the offer, not known at scoring time", **decide)  # fmt: skip
    record_decision(config_path, keep=UNSTABLE, findings=[UNSTABLE_FINDING],
                    reason="Digital adoption trend; monitoring watches it", **decide)  # fmt: skip
    record_decision(config_path, set={"training.max_iter": 300},
                    reason="AUC still rising at the last trials", **decide)  # fmt: skip
    record_decision(config_path, exclude=["nationality"], stage="sign_off",
                    reason="Not used for product targeting", **decide)  # fmt: skip


@pytest.fixture
def revert_example(config_path: Path, env_path: Path) -> None:
    """Path A (entries 1–3), a revert to the state after entry 1 (entry 4), path B (entry 5)."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, exclude=LEAKS, reason="leak", **decide)
    record_decision(config_path, keep=UNSTABLE, reason="trend", **decide)
    record_decision(config_path, set={"training.max_iter": 300}, reason="A", **decide)
    record_decision(config_path, revert_to=1, reason="path A overfits", **decide)
    record_decision(config_path, set={"training.max_iter": 250}, reason="B", **decide)


def _sizes(cfg: UseCaseConfig, env: EnvironmentConfig, upto: int) -> tuple[int, int, int, int]:
    """Excluded, kept and held counts and `max_iter` after entry `upto`."""
    resolved = resolve_config(cfg, env, upto=upto)
    features = resolved.features
    return (
        len(features.excluded),
        len(features.kept),
        len(features.held),
        resolved.training.max_iter,
    )


def test_replay_states_follow_the_worked_example(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The excluded, kept and held lists and `max_iter` after each entry match the replay table
    (60 is the default); the lists are sorted."""
    states = {upto: _sizes(cfg, env, upto) for upto in range(5)}
    assert states == {
        0: (0, 0, 9, 60),
        1: (2, 0, 7, 60),
        2: (2, 5, 2, 60),
        3: (2, 5, 2, 300),
        4: (3, 5, 2, 300),
    }
    final = resolve_config(cfg, env)
    assert final.features.excluded == sorted([*LEAKS, "nationality"])
    assert final.features.kept == sorted(UNSTABLE) and final.features.held == sorted(QUALITY)
    assert final.housekeeping["replayed_to"] == 4


def test_revert_restarts_the_replay_from_the_earlier_state(
    revert_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The resolved config is the config plus entries 1 and 5; `upto=3` still reproduces path A, and
    entry 5 was written against the reverted state (its `from` is the default, not 300)."""
    entries = read_entries(audit_log_dir(env, cfg))
    final = resolve_config(cfg, env)
    one_and_five = validate_raw(replay(cfg, [entries[0], entries[4]], {}), "entries 1 and 5")
    assert resolved_input_hash(final) == resolved_input_hash(one_and_five)
    assert final.features.kept == [] and final.training.max_iter == 250
    assert final.housekeeping["replayed_to"] == 5
    path_a = resolve_config(cfg, env, upto=3)
    assert path_a.features.kept == UNSTABLE and path_a.training.max_iter == 300
    assert (entries[3].op, entries[3].to_seq, entries[3].stage) == ("revert", 1, "feature_checks")
    assert entries[4].from_value == 60


def test_revert_to_zero_gives_the_config_as_written(
    revert_example: None,
    config_path: Path,
    env_path: Path,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
) -> None:
    """Entry 6 reverts to 0: the resolved input is the config's own, the log keeps all six."""
    record_decision(config_path, revert_to=0, reason="start over", env_path=str(env_path))
    resolved = resolve_config(cfg, env)
    assert resolved_input_hash(resolved) == resolved_input_hash(resolve_config(cfg, env, upto=0))
    assert resolved.housekeeping["replayed_to"] == 6
    assert show_decisions(cfg, env)["what"].tolist()[3:] == [
        "to #1",
        "training.max_iter: 60 → 250",
        "to #0",
    ]


def test_revert_shows_in_the_resolved_file_and_the_table(
    revert_example: None, cfg: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """The YAML header names the revert; the origins are those of the surviving entries only; the
    table row says where it went back to."""
    saved = tmp_path / "resolved.yml"
    resolve_config(cfg, env, save_to=saved)
    lines = saved.read_text().splitlines()
    assert lines[0].startswith("# resolved: cc_acquisition + entries up to #5")
    assert lines[1] == "# entry 4 reverted to the state after #1"
    assert "# training.max_iter: #5" in lines and not [line for line in lines if ": #2" in line]
    table = show_decisions(cfg, env)
    assert (table.loc[3, "op"], table.loc[3, "what"], table.loc[3, "reason"]) == (
        "revert",
        "to #1",
        "path A overfits",
    )


def test_revert_refusals(
    revert_example: None, config_path: Path, env_path: Path, cfg: UseCaseConfig
) -> None:
    """A revert goes to an earlier state only (never the current one or beyond), carries no other
    operand, and a stored entry must point below its own `seq`."""
    decide = dict(env_path=str(env_path))
    for to_seq in (5, 7, -1):
        refused = f"revert_to={to_seq} is not an earlier state: the log's last entry is 5"
        with pytest.raises(ValueError, match=refused):
            record_decision(config_path, revert_to=to_seq, reason="r", **decide)
    with pytest.raises(ValueError, match="exactly one of"):
        record_decision(config_path, revert_to=0, exclude=["age"], reason="r", **decide)
    with pytest.raises(ValidationError, match="entry 1: op 'revert' needs `to_seq` below 1"):
        _entry(cfg, op="revert", to_seq=1)
    with pytest.raises(ValidationError, match="op 'revert' needs `to_seq` below 1"):
        _entry(cfg, op="revert")
    with pytest.raises(ValidationError, match="op 'revert' takes no `features`"):
        _entry(cfg, op="revert", to_seq=0, features=["age"])
    with pytest.raises(ValidationError, match="op 'set' takes no `to_seq`"):
        _entry(cfg, op="set", path="training.max_iter", to=300, to_seq=0)


def test_resolved_input_hash_moves_only_with_input_entries(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Exclude, keep and set entries change the run's input; a `register` entry (5) does not."""
    record_register(cfg, env, "r001", "v001", "a" * 64)
    hashes = [resolved_input_hash(resolve_config(cfg, env, upto=n)) for n in range(6)]
    assert {n for n in range(1, 6) if hashes[n] != hashes[n - 1]} == {1, 2, 3, 4}


def test_set_entry_records_from_to_and_stage(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Entry 3 carries the resolved value before, the new value and the setting's stage."""
    entry = read_entries(audit_log_dir(env, cfg))[2]
    assert (entry.path, entry.from_value, entry.to_value) == ("training.max_iter", 60, 300)
    assert entry.stage == "training" and entry.by.kind == "person" and entry.by.id
    assert entry.hash_version == HASH_VERSION and entry.time.endswith("+00:00")
    assert json.loads(Path(audit_log_dir(env, cfg), "0003.json").read_text())["to"] == 300


def test_mixed_case_use_case_writes_under_its_lower_case_folder(
    config_path: Path, env_path: Path, env: EnvironmentConfig
) -> None:
    """`CC_Acquisition` logs under `cc_acquisition`, so names differing only in case share one
    folder on a case-sensitive file system as on a case-insensitive one."""
    raw = yaml.safe_load(config_path.read_text())
    raw["use_case"] = "CC_Acquisition"
    config_path.write_text(yaml.safe_dump(raw))
    record_decision(config_path, exclude=LEAKS, reason="leak", env_path=str(env_path))
    definition = short(data_definition_hash(load_config(config_path)))
    folder = Path(env.roots.data, "cc_acquisition", "04_feature", definition, "decisions")
    assert [path.name for path in folder.glob("*.json")] == ["0001.json"]
    # The folder's own spelling, which a case-insensitive file system would not check above.
    assert [path.name for path in folder.parents[3].iterdir() if path.is_dir()] == [
        "cc_acquisition"
    ]


def test_set_to_null_switches_a_setting_off(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A `set` may write null (sampling off, no time budget): stored as `to: null`, replayed."""
    sampling = {"method": "client_sample", "share": 0.2}
    record_decision(
        config_path,
        set={"training.sampling": sampling},
        reason="budget",
        env_path=str(env_path),
    )
    entry = record_decision(
        config_path,
        set={"training.sampling": None},
        reason="the dev data fits",
        env_path=str(env_path),
    )
    assert entry.to_value is None and entry.from_value == sampling  # as set, not normalised
    stored = json.loads(Path(audit_log_dir(env, cfg), "0002.json").read_text())
    assert "to" in stored and stored["to"] is None
    assert resolve_config(cfg, env, upto=1).training.sampling is not None
    assert resolve_config(cfg, env).training.sampling is None


def test_resolved_housekeeping_records_the_environment(
    cfg: UseCaseConfig, env: EnvironmentConfig, caplog: pytest.LogCaptureFixture
) -> None:
    """Housekeeping carries the environment used; a missing data
    definition folder replays nothing and says so, a log without entries yet says nothing."""
    with caplog.at_level(logging.WARNING, logger="core_modelling.config.audit_log"):
        resolved = resolve_config(cfg, env)
        table = show_decisions(cfg, env)
    assert resolved.housekeeping["environment"] == env.model_dump(mode="json")
    assert table.empty
    assert [r.getMessage() for r in caplog.records] == [
        f"no audit log at {audit_log_dir(env, cfg)}: 0 entries replayed"
    ] * 2
    caplog.clear()
    Path(feature_dir(env, cfg)).mkdir(parents=True)
    resolve_config(cfg, env)
    assert not caplog.records


def test_definition_json_is_written_once_and_never_rewritten(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The first writer leaves `definition.json` beside the log folder: its format number, the
    full hash, its version, the config's schema version, the use case, the entity and the hashed
    fields, which hash to it; a later writer leaves the file as it is."""
    record_decision(config_path, exclude=LEAKS, reason="leak", env_path=str(env_path))
    path = Path(audit_log_dir(env, cfg)).parent / "definition.json"
    definition = json.loads(path.read_text())
    full = data_definition_hash(cfg)
    assert (definition["data_definition_hash"], definition["hash_version"]) == (full, HASH_VERSION)
    assert (definition["use_case"], definition["entity"]) == (cfg.use_case, cfg.entity)
    assert (definition["definition_schema_version"], definition["config_schema_version"]) == (
        1,
        cfg.schema_version,
    )
    hashed = canonical_json(definition["hashed_fields"]).encode("utf-8")
    assert hashlib.sha256(hashed).hexdigest() == full
    marked = json.dumps({**definition, "written": "first"})
    path.write_text(marked)
    record_register(cfg, env, "r001", "v001", "a" * 64)
    assert path.read_text() == marked


def test_an_exported_log_reads_back_as_its_entries(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """`export_log` is a list of entries as one document, unedited."""
    log_dir = audit_log_dir(env, cfg)
    document = json.loads(export_log(read_entries(log_dir)))
    assert document["log_export_schema_version"] == 1
    assert [Entry.model_validate(entry) for entry in document["entries"]] == read_entries(log_dir)


def test_a_register_entry_changes_nothing_in_the_resolved_config(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A `register` entry is the trail: the next entry, holding the run, the version and the model
    hash, and the resolved config is the same after it; the lenient reader names its version
    and reads `model_version` from `register` entries only."""
    before = resolve_config(cfg, env)
    entry = record_register(cfg, env, "r001", "v001", "a" * 64)
    after = resolve_config(cfg, env)
    assert (entry.seq, entry.op, entry.stage, entry.by.kind) == (
        5,
        "register",
        "register",
        "person",
    )
    assert (entry.run_id, entry.model_version, entry.model_hash) == ("r001", "v001", "a" * 64)
    assert after.model_dump(exclude={"housekeeping"}) == before.model_dump(exclude={"housekeeping"})
    assert after.housekeeping["resolved_input_hash"] == before.housekeeping["resolved_input_hash"]
    log_dir = audit_log_dir(env, cfg)
    (Path(log_dir) / "0006.json").write_text('{"op": "retire", "model_version": "old"}')
    assert read_registered_versions(log_dir) == ["v001"]
    (Path(log_dir) / "0007.json").write_text('{"op": "register", "model_version": "old"}')
    with pytest.raises(ValueError, match=r"model_version 'old' is not a version such as 'v003'"):
        read_registered_versions(log_dir)


def test_show_decisions_has_one_row_per_entry(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Four rows with the `what` column filled, a keep's features followed by the findings it
    settles; none of them has a run."""
    table = show_decisions(cfg, env)
    columns = ["seq", "time", "by", "stage", "op", "run", "what", "reason", "evidence"]
    assert list(table.columns) == columns
    assert table["seq"].tolist() == [1, 2, 3, 4] and set(table["run"]) == {""}
    assert table["what"].tolist() == [
        ", ".join(LEAKS),
        f"{', '.join(UNSTABLE)} (settles {UNSTABLE_FINDING})",
        "training.max_iter: 60 → 300",
        "nationality",
    ]
    assert table.loc[0, "evidence"] == f"feature_checks: {LEAK}"


def test_show_decisions_names_a_run_in_its_own_column_only(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A `sign_off` and a `register` entry hold their run's number in `run` and in no
    other cell, so a report can leave the column out; a sign-off on a log that predates
    `definition.json` leaves one, like every writer."""
    definition = Path(audit_log_dir(env, cfg)).parent / "definition.json"
    definition.unlink()
    signed = _numeric(["age"])
    record_sign_off(cfg, env, run_id="r003", signed_features=signed, reason="reviewed")
    assert definition.exists()
    record_register(cfg, env, "r003", "v001", "a" * 64)
    table = show_decisions(cfg, env).astype(str)
    assert table.loc[table["op"].isin(["sign_off", "register"]), "run"].tolist() == ["r003"] * 2
    assert not table.drop(columns="run").map(lambda cell: "r00" in cell).any().any()


def test_saved_resolved_config_names_its_entries_and_loads_back(
    worked_example: None, cfg: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """The YAML view carries the entry numbers as comments, a held feature its findings, and is
    a valid config again."""
    saved = tmp_path / "resolved.yml"
    resolved = resolve_config(cfg, env, save_to=saved)
    text = saved.read_text()
    assert text.startswith("# resolved: cc_acquisition + entries up to #4")
    assert "# training.max_iter: #3" in text and "# features.excluded.nationality: #4" in text
    assert f"# features.held.{QUALITY[1]}: quality.near_constant" in text
    assert f"features.held.{LEAKS[0]}" not in text
    assert resolved_input_hash(read_resolved_config(saved)) == resolved_input_hash(resolved)
    body = yaml.safe_dump(resolved.model_dump(mode="json"), sort_keys=False, allow_unicode=True)
    assert text.endswith("\n" + body)  # the body as the writers dumped it before `dump_resolved`
    with pytest.raises(ValueError, match="features.excluded is written by the audit log"):
        load_config(saved)


def test_a_stored_resolved_config_reads_back_as_written(
    cfg: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A resolved config carries no `housekeeping.task_filled`, so its values are explicit: a
    later change of a task default leaves an older run's stored metric and calibration alone."""
    saved = tmp_path / "resolved.yml"
    resolve_config(cfg, env, save_to=saved)
    assert "task_filled" not in yaml.safe_load(saved.read_text())["housekeeping"]
    binary = TASK_CHOICES["binary"]
    monkeypatch.setitem(binary["metric_by_decision"], "probability", "roc_auc")
    monkeypatch.setitem(binary["calibration_by_decision"], "probability", "none")
    stored = read_resolved_config(saved)
    assert (stored.decision.metric, stored.training.calibration.method) == ("log_loss", "platt")
    assert load_config(EXAMPLE).decision.metric == "roc_auc"  # a fresh load takes the new one


def test_a_damaged_resolved_config_or_feature_checks_json_fails_naming_the_file(
    cfg: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A truncated YAML or JSON file is named in the error, never a bare parser error."""
    saved = tmp_path / "resolved_config.yml"
    saved.write_text("use_case: [cc")
    with pytest.raises(ValueError, match=r"resolved_config.yml is not valid YAML"):
        read_resolved_config(saved)
    folder = Path(feature_dir(env, cfg, "feature_checks"))
    folder.mkdir(parents=True)
    (folder / "feature_checks.json").write_text('{"find')
    with pytest.raises(ValueError, match="feature_checks.json is not valid JSON .*: remove "):
        resolve_config(cfg, env)


def test_an_old_resolved_config_loads_through_its_migration(
    cfg: UseCaseConfig, env: EnvironmentConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A saved resolved config of an older `schema_version` runs the same migration as a config
    file, so it outlives the first schema bump (§2); without one it fails naming it, and an empty
    file is refused, both naming the file."""
    saved = tmp_path / "resolved.yml"
    resolved = resolve_config(cfg, env, save_to=saved)
    raw = yaml.safe_load(saved.read_text())
    raw["schema_version"] = 0
    raw["training"]["selection"]["z_floor"] = raw["training"]["selection"].pop("floor_z")
    saved.write_text(yaml.safe_dump(raw, sort_keys=False))

    def rename_floor(old: dict) -> dict:
        """The dummy 0 → 1 migration."""
        selection = old["training"]["selection"]
        selection["floor_z"] = selection.pop("z_floor")
        return {**old, "schema_version": 1}

    with pytest.raises(ValueError, match=r"no migration from resolved config .*resolved\.yml "):
        read_resolved_config(saved)
    monkeypatch.setitem(MIGRATIONS, 0, rename_floor)
    with pytest.warns(FutureWarning, match=r"resolved\.yml schema_version 0 is deprecated"):
        migrated = read_resolved_config(saved)
    assert migrated == resolved
    (tmp_path / "empty.yml").write_text("")
    with pytest.raises(ValueError, match=r"empty\.yml must be a YAML mapping, got NoneType"):
        read_resolved_config(tmp_path / "empty.yml")


def test_stale_entry_fails_naming_its_seq(config_path: Path, env: EnvironmentConfig) -> None:
    """An entry on a feature outside the candidates stops the replay at that entry."""
    cfg = load_config(_variant(config_path, {"include": ["*"], "exclude": ["not_a_*"]}))
    _write_json(cfg, env, 1, by=_rule("target_lineage"), stage="target_factory", op="exclude",
                features=["cc_flag"])  # fmt: skip
    _write_json(cfg, env, 2, by={"kind": "person", "id": "someone"}, stage="feature_checks",
                op="exclude", features=["not_a_column"])  # fmt: skip
    with pytest.raises(ValueError, match=r"entry 2 is stale.*'not_a_column'"):
        resolve_config(cfg, env)


@pytest.mark.parametrize("path, value", [("training.seed", 7), ("data.target.column", "age")])
def test_set_entry_outside_the_loggable_settings_is_stale(
    cfg: UseCaseConfig, env: EnvironmentConfig, path: str, value: object
) -> None:
    """A hand-written `set` on a path that is not loggable stops the replay, never applied."""
    _write_json(cfg, env, 1, by={"kind": "person", "id": "someone"}, stage="training", op="set",
                path=path, to=value)  # fmt: skip
    with pytest.raises(ValueError, match=f"entry 1 is stale: {path} is not a loggable setting"):
        resolve_config(cfg, env)


def test_refusals_of_record_decision(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Each write-time rule refuses with a message naming what to fix."""
    decide = dict(env_path=str(env_path))
    with pytest.raises(ValueError, match="non-empty reason"):
        record_decision(config_path, exclude=["age"], reason=" ", **decide)
    with pytest.raises(ValueError, match="the reason is still the placeholder '<why>'"):
        record_decision(config_path, exclude=["age"], reason="<why>", **decide)
    with pytest.raises(ValueError, match="exactly one of"):
        record_decision(config_path, exclude=["age"], include=["age"], reason="r", **decide)
    with pytest.raises(ValueError, match="`findings` goes with `keep` only"):
        record_decision(config_path, exclude=["age"], findings=[LEAK], reason="r", **decide)
    with pytest.raises(ValueError, match="'decision.n' is not a loggable setting"):
        record_decision(config_path, set={"decision.n": 10}, reason="r", **decide)
    with pytest.raises(ValueError, match="set training.max_iter = 0 is rejected"):
        record_decision(config_path, set={"training.max_iter": 0}, reason="r", **decide)
    with pytest.raises(ValueError, match="'age' is not excluded"):
        record_decision(config_path, include=["age"], reason="r", **decide)
    assert read_entries(audit_log_dir(env, cfg)) == []  # nothing was written


def test_an_exclude_in_force_is_not_recorded_again(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A person's exclude of a feature whose exclude is in force is refused, naming the entry and
    how to correct its reason; once included, the feature may be excluded again."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, exclude=LEAKS, reason="leak", **decide)
    refused = f"{LEAKS[1]!r} is excluded already, by entry 1: .*decide --update-reason 1"
    with pytest.raises(ValueError, match=refused):
        record_decision(config_path, exclude=["age", LEAKS[1]], reason="r", **decide)
    record_decision(config_path, include=LEAKS[1:], reason="not a leak", **decide)
    again = record_decision(config_path, exclude=LEAKS[1:], reason="a leak", **decide)
    assert again.seq == 3 == len(read_entries(audit_log_dir(env, cfg)))


def test_update_reason_rewrites_the_entry_in_place(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The reason of a person's decision is replaced in its file, the rest of the entry and the
    resolved input unchanged, and no entry appended."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, exclude=LEAKS, evidence=["#3"], reason="leek", **decide)
    log_dir = audit_log_dir(env, cfg)
    before, hashed = read_entries(log_dir)[0], resolved_input_hash(resolve_config(cfg, env))
    updated = update_reason(config_path, 1, "a leak", **decide)
    (stored,) = read_entries(log_dir)
    assert stored == updated == before.model_copy(update={"reason": "a leak"})
    assert [path.name for path in Path(log_dir).iterdir()] == ["0001.json"]  # no staged file
    assert resolved_input_hash(resolve_config(cfg, env)) == hashed


def test_update_reason_refusals(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """An empty reason, an entry the log does not hold, and an entry that is not a person's
    decision (a rule's exclude, a sign-off) are refused, the files unchanged."""
    decide = dict(env_path=str(env_path))
    _write_json(cfg, env, 1, by=_rule("target_lineage"), stage="target_factory", op="exclude",
                features=["cc_flag"])  # fmt: skip
    record_sign_off(cfg, env, run_id="r001", signed_features=_numeric(["age"]),
                    reason="signed")  # fmt: skip
    log_dir = audit_log_dir(env, cfg)
    before = read_entries(log_dir)
    with pytest.raises(ValueError, match="non-empty reason"):
        update_reason(config_path, 1, " ", **decide)
    with pytest.raises(ValueError, match="the audit log holds no entry 3"):
        update_reason(config_path, 3, "r", **decide)
    for seq, kind, op in ((1, "rule", "exclude"), (2, "person", "sign_off")):
        with pytest.raises(ValueError, match=f"entry {seq} is a {kind}'s '{op}': only"):
            update_reason(config_path, seq, "r", **decide)
    assert read_entries(log_dir) == before


def test_include_after_a_revert_undid_the_exclude_is_refused(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Entry 1 is a person's exclude, entry 2 reverts to 0: the feature is not excluded any more,
    so there is nothing to include."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, exclude=LEAKS, reason="leak", **decide)
    record_decision(config_path, revert_to=0, reason="start over", **decide)
    with pytest.raises(ValueError, match=f"{LEAKS[0]!r} is not excluded"):
        record_decision(config_path, include=LEAKS[:1], reason="r", **decide)
    assert len(read_entries(audit_log_dir(env, cfg))) == 2


def test_effective_entries_drop_what_a_revert_undid(
    revert_example: None, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Of entries 1–5, the revert (4) undoes 2 and 3 and is not itself effective: 1 and 5 remain;
    before the revert, entries 1–3 all count."""
    entries = read_entries(audit_log_dir(env, cfg))
    assert [e.seq for e in effective_entries(entries)] == [1, 5]
    assert [e.seq for e in effective_entries(entries[:3])] == [1, 2, 3]


def test_replay_starts_from_the_config_as_loaded(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A config with a replayed list filled is refused: the replay writes those lists from the
    entries alone, so the value would vanish. A resolved config is refused by `resolve_config`:
    replaying onto its replayed values would give another input than the file's."""
    filled = cfg.model_copy(deep=True)
    filled.features.excluded = ["income"]
    with pytest.raises(ValueError, match=r"sets features.excluded, which the audit log's replay"):
        replay(filled, [], {})
    resolved = resolve_config(cfg, env)
    with pytest.raises(ValueError, match="takes the config as loaded .* not a resolved one"):
        resolve_config(resolved, env)


def test_nested_reverts_take_the_stored_states(cfg: UseCaseConfig) -> None:
    """Reverts of reverts, and a revert to a state before an earlier revert: each takes the state
    after its entry, as (max_iter, excluded, kept)."""
    a, b, c = LEAKS[0], UNSTABLE[0], LEAKS[1]
    ops = [
        dict(op="set", path="training.max_iter", to=300),
        dict(op="exclude", features=[a]),
        dict(op="keep", features=[b], findings=[]),
        dict(op="revert", to_seq=1),
        dict(op="exclude", features=[c]),
        dict(op="set", path="training.max_iter", to=400),
        dict(op="revert", to_seq=3),  # before the revert of entry 4
        dict(op="include", features=[a]),
        dict(op="revert", to_seq=6),  # 6 is entry 4's restart plus 5 and 6
        dict(op="revert", to_seq=8),
        dict(op="revert", to_seq=9),  # a revert to a revert's state
    ]
    log = [_entry(cfg, seq=seq, **op) for seq, op in enumerate(ops, start=1)]

    def state(upto: int) -> tuple[int, list[str], list[str]]:
        """The replayed (max_iter, excluded, kept) after the first `upto` entries."""
        raw = replay(cfg, log[:upto], {})
        return raw["training"]["max_iter"], raw["features"]["excluded"], raw["features"]["kept"]

    assert {upto: state(upto) for upto in (4, 7, 8, 9, 10, 11)} == {
        4: (300, [], []),
        7: (300, [a], [b]),
        8: (300, [], [b]),
        9: (400, [c], []),
        10: (300, [], [b]),
        11: (400, [c], []),
    }
    assert [e.seq for e in effective_entries(log[:10])] == [1, 2, 3, 8]
    assert [e.seq for e in effective_entries(log)] == [1, 5, 6]


def test_twenty_chained_reverts_replay(cfg: UseCaseConfig) -> None:
    """A revert takes the stored state rather than replaying its prefix again, so 20 reverts each
    to the one before replay at once (restarting at each revert took over a minute)."""
    log = [_entry(cfg, op="set", path="training.max_iter", to=300)]
    log += [_entry(cfg, seq=seq, op="revert", to_seq=seq - 1) for seq in range(2, 22)]
    assert validate_raw(replay(cfg, log, {}), "20 reverts").training.max_iter == 300
    assert [e.seq for e in effective_entries(log)] == [1]


def test_feature_outside_the_candidate_patterns_is_refused(
    config_path: Path, env_path: Path
) -> None:
    """A name matching no include pattern, or an exclude pattern, is not a candidate."""
    variant = _variant(config_path, {"include": ["cc_*", "login_*"], "exclude": ["cc_flag"]})
    with pytest.raises(ValueError, match=r"'nationality' matches no candidate include pattern"):
        record_decision(variant, exclude=["nationality"], reason="r", env_path=str(env_path))
    with pytest.raises(ValueError, match=r"'cc_flag' matches candidate exclude pattern"):
        record_decision(variant, keep=["cc_flag"], reason="r", env_path=str(env_path))


def _after_eda(config_path: Path, env: EnvironmentConfig, candidates: list[str]) -> Path:
    """A copy of the config without a model input (so no Spark session starts), with the ledger
    and `eda.json` an EDA run on its data definition writes: its candidates become known."""
    raw = yaml.safe_load(config_path.read_text())
    raw["data"]["model_input"] = None
    path = config_path.with_name("after_eda.yml")
    path.write_text(yaml.safe_dump(raw))
    cfg = load_config(path)
    kinds = dict.fromkeys(candidates, "numeric")
    ledger = create_ledger(candidates, kinds, [], [], dict.fromkeys(candidates, "retail_mart"))
    meta = {"data_definition_hash": data_definition_hash(cfg), "runs": {}}
    save_ledger(ledger, feature_dir(env, cfg), meta)
    eda = Path(feature_dir(env, cfg, "eda"))
    eda.mkdir(parents=True)
    (eda / "eda.json").write_text("{}")
    return path


def test_a_placeholder_column_in_a_set_is_refused_once_the_candidates_are_known(
    config_path: Path, env_path: Path, env: EnvironmentConfig
) -> None:
    """The call a reviewer made with the template's placeholder left in is refused at record
    time, naming the close match and the revert, and nothing is written."""
    path = _after_eda(config_path, env, ["branch_code", "segment", "onboarding_channel"])
    with pytest.raises(
        ValueError, match=r"set features.kinds refused, nothing written(.|\n)*'<column>'"
    ):
        record_decision(path, set={"features.kinds": {"<column>": "categorical"}},
                        reason="A branch code: its numbers have no order",
                        env_path=str(env_path))  # fmt: skip
    with pytest.raises(ValueError, match=r"'brnch_code' \(closest: 'branch_code'\)"):
        record_decision(path, set={"features.kinds": {"brnch_code": "categorical"}},
                        reason="r", env_path=str(env_path))  # fmt: skip
    assert not Path(audit_log_dir(env, load_config(path))).exists()


def test_a_set_before_the_candidates_are_known_says_its_names_are_unchecked(
    config_path: Path, env_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Before EDA and without a model input, a name-carrying `set` is recorded with one line
    saying why its names wait for the stages' check."""
    raw = yaml.safe_load(config_path.read_text())
    raw["data"]["model_input"] = None
    config_path.write_text(yaml.safe_dump(raw))
    record_decision(config_path, set={"features.kinds": {"branch_code": "categorical"}},
                    reason="r", env_path=str(env_path))  # fmt: skip
    assert "set features.kinds: its names are not checked yet" in capsys.readouterr().out


def test_a_set_of_a_view_that_does_not_exist_is_refused(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """`evaluation.skip_views` is checked against the report's views when it is set."""
    with pytest.raises(ValueError, match=r"evaluation.skip_views names \['reliablity'\]"):
        record_decision(config_path, set={"evaluation.skip_views": ["reliablity"]}, reason="r",
                        env_path=str(env_path))  # fmt: skip
    assert not Path(audit_log_dir(env, cfg)).exists()


def test_the_printout_names_the_entry_and_the_call_that_undoes_it(
    config_path: Path, env_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A recorded entry prints its number and the revert to the entry before it."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, set={"training.max_iter": 300}, reason="A", **decide)
    record_decision(config_path, set={"training.max_iter": 250}, reason="B", **decide)
    lines = capsys.readouterr().out.splitlines()[-3:]
    assert lines[0].startswith("entry 2: set training.max_iter: 300 → 250 (by ")
    assert lines[1].startswith(f'  undo: record_decision("{config_path}", revert_to=1, ')
    assert f'decide {config_path} --revert-to 1 --reason "..."' in lines[2]


def test_a_persons_entry_names_a_stage_name_only(config_path: Path) -> None:
    """A `stage` that is no stage name is refused; every stage `run` runs is one."""
    with pytest.raises(ValueError, match=r"stage 'trainig' is no stage name"):
        record_decision(config_path, set={"training.max_iter": 300}, stage="trainig", reason="r")
    assert set(STAGES) <= set(STAGE_NAMES)


def test_write_clash_fails_and_leaves_the_log_alone(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """When `0001.json` appears between the read and the write, the write fails naming the seq."""
    log_dir = audit_log_dir(env, cfg)
    _write_json(cfg, env, 1, by=_rule("target_lineage"), stage="target_factory", op="exclude",
                features=["cc_flag"])  # fmt: skip
    with pytest.raises(RuntimeError, match="entry 1 was written by another writer meanwhile"):
        _write_entry(_entry(cfg, op="exclude", features=["age"]), log_dir)
    assert [e.features for e in read_entries(log_dir)] == [["cc_flag"]]


def test_a_register_entry_that_loses_the_race_takes_the_next_seq(
    cfg: UseCaseConfig, env: EnvironmentConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another session writes entry 1 between `register`'s read and its write: the `register`
    entry becomes entry 2. A number that stays taken fails after `REGISTER_ATTEMPTS`, saying the
    version stays published."""
    log_dir = audit_log_dir(env, cfg)
    real = audit_log.load_entries

    def raced(*args: object, **kwargs: object) -> list[Entry]:
        """The real read, after which another session appends its entry, once."""
        entries = real(*args, **kwargs)
        monkeypatch.setattr(audit_log, "load_entries", real)
        record_register(cfg, env, "r009", "v001", "a" * 64)
        return entries

    monkeypatch.setattr(audit_log, "load_entries", raced)
    assert record_register(cfg, env, "r001", "v002", "b" * 64).seq == 2
    assert [(e.seq, e.run_id) for e in read_entries(log_dir)] == [(1, "r009"), (2, "r001")]
    monkeypatch.setattr(audit_log, "load_entries", lambda *args, **kwargs: [])
    attempts = f"entry 1 was written by another writer meanwhile, {REGISTER_ATTEMPTS} times"
    with pytest.raises(RuntimeError, match=f"{attempts}.*The version is published and stays"):
        record_register(cfg, env, "r002", "v003", "c" * 64)
    assert len(read_entries(log_dir)) == 2


def test_entry_operands_belong_to_their_op(cfg: UseCaseConfig) -> None:
    """Features go with the feature ops, path / from / to with a `set`, a run's number with
    the trail ops only, which take none of the others."""
    with pytest.raises(ValidationError, match="op 'set' takes no `features`"):
        _entry(cfg, op="set", path="training.max_iter", to=300, features=["age"])
    with pytest.raises(ValidationError, match="op 'exclude' takes no `to`"):
        _entry(cfg, op="exclude", features=["age"], to=None)
    with pytest.raises(ValidationError, match="op 'register' takes no `features`"):
        _entry(cfg, op="register", features=["age"], run_id="r001")
    with pytest.raises(ValidationError, match="op 'sign_off' takes no `path`"):
        _entry(cfg, op="sign_off", path="training.max_iter")
    with pytest.raises(ValidationError, match="op 'exclude' takes no `run_id`"):
        _entry(cfg, op="exclude", features=["age"], run_id="r1")
    with pytest.raises(ValidationError, match="op 'set' needs `path` and `to`"):
        _entry(cfg, op="set", path="training.max_iter")
    assert _entry(cfg, op="set", path="training.sampling", to=None).to_value is None


def test_a_log_with_gaps_reads_and_a_revert_to_a_missing_entry_fails_loud(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A gap in the numbers reads; a revert to a number the log does not hold fails, naming both
    entries and the fix."""
    log_dir = audit_log_dir(env, cfg)
    _write_json(cfg, env, 1, by=_rule("r"), stage="s", op="exclude", features=["cc_flag"])
    _write_json(cfg, env, 3, by=_rule("r"), stage="s", op="exclude", features=["age"])
    assert [entry.seq for entry in read_entries(log_dir)] == [1, 3]
    _write_json(cfg, env, 4, by=_rule("r"), stage="s", op="revert", to_seq=2)
    missing = "entry 4 reverts to entry 2, which the log does not hold: .* restore it"
    with pytest.raises(ValueError, match=missing):
        read_entries(log_dir)


def test_newer_schema_and_unknown_ops_fail_loud(cfg: UseCaseConfig, env: EnvironmentConfig) -> None:
    """The log is a closed list of operations, read by one schema version; an entry without the
    number is not read as the current one."""
    log_dir = audit_log_dir(env, cfg)
    _write_json(cfg, env, 1, by=_rule("r"), stage="s", op="exclude", features=["cc_flag"])
    path = _write_json(cfg, env, 2, by=_rule("r"), stage="s", op="rename", features=["age"])
    with pytest.raises(ValueError, match=f"{path.name} is not valid"):
        read_entries(log_dir)
    _write_json(cfg, env, 2, by=_rule("r"), stage="s", op="rename", log_schema_version=2)
    with pytest.raises(ValueError, match="log_schema_version 2; this version reads 1; raise"):
        read_entries(log_dir)
    _write_json(cfg, env, 2, by=_rule("r"), stage="s", op="exclude", features=["age"],
                log_schema_version=None)  # fmt: skip
    with pytest.raises(ValueError, match="log_schema_version None; .* restore the file"):
        read_entries(log_dir)
    path.write_text('{"seq": 2, "op": ')
    with pytest.raises(ValueError, match=f"{path.name} is not valid JSON"):
        read_entries(log_dir)


def _model_in(annotation: object) -> type[BaseModel] | None:
    """The Pydantic model an annotation names, `X | None` unwrapped; None for a plain value."""
    for candidate in (annotation, *get_args(annotation)):
        if isinstance(candidate, type) and issubclass(candidate, BaseModel):
            return candidate
    return None


def _field_at(path: str) -> bool:
    """Whether a dotted path names a field of `UseCaseConfig`, walking the nested models."""
    model: type[BaseModel] | None = UseCaseConfig
    *parents, leaf = path.split(".")
    for key in parents:
        model = _model_in(model.model_fields[key].annotation)
        if model is None:
            return False
    return leaf in model.model_fields


def _leaves(model: type[BaseModel], prefix: str) -> list[str]:
    """Every non-model field under `model` as a dotted path, nested models walked."""
    paths = []
    for name, field in model.model_fields.items():
        nested = _model_in(field.annotation)
        paths += _leaves(nested, f"{prefix}.{name}") if nested else [f"{prefix}.{name}"]
    return paths


def test_loggable_settings_exist_and_never_touch_the_data_definition_or_decision() -> None:
    """Every listed path is a schema field; none is the data definition, declared before results,
    the training seed, or a setting that acts after registration."""
    assert all(_field_at(path) for path in LOGGABLE_SETTINGS), LOGGABLE_SETTINGS
    assert not [p for p in LOGGABLE_SETTINGS if p.startswith(NEVER_LOGGABLE)]
    assert set(LOGGABLE_SETTINGS.values()) <= {"eda", "feature_checks", "training", "evaluation"}


def test_every_feature_checks_threshold_is_loggable() -> None:
    """Each of the 21 threshold leaves of the five steps, nested ones included, is listed at stage
    `feature_checks`, so a new parameter can't be added without deciding it (D-125)."""
    leaves = _leaves(FeatureChecks, "feature_checks")
    assert len(leaves) == 21
    assert {path: LOGGABLE_SETTINGS.get(path) for path in leaves} == dict.fromkeys(
        leaves, "feature_checks"
    )


def test_decide_command_writes_an_entry(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """`python -m core_modelling decide` records a `set` with its value read as YAML."""
    command = [
        sys.executable,
        "-m",
        "core_modelling",
        "decide",
        str(config_path),
        "--reason",
        "AUC still rising",
        "--set",
        "training.max_iter=300",
        "--evidence",
        "model results report",
        "--env",
        str(env_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    log_dir = audit_log_dir(env, cfg)
    by = read_entries(log_dir)[0].by.id
    assert result.stdout.splitlines() == [
        f"starting a new audit log at {log_dir}",
        f"entry 1: set training.max_iter: 60 → 300 (by {by}, stage training)",
        f'  undo: record_decision("{config_path}", revert_to=0, reason="...", '
        f'env_path="{env_path}")',
        f'    or: python -m core_modelling decide {config_path} --revert-to 0 --reason "..." '
        f"--env {env_path}",
    ]
    assert resolve_config(cfg, env).training.max_iter == 300


def test_decide_command_reverts(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """`decide --revert-to 0` after a `set` records the revert; the config is as written again."""
    record_decision(config_path, set={"training.max_iter": 300}, reason="A", env_path=str(env_path))
    command = [
        sys.executable,
        "-m",
        "core_modelling",
        "decide",
        str(config_path),
    ]
    command += ["--reason", "start over", "--revert-to", "0", "--env", str(env_path)]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    entries = read_entries(audit_log_dir(env, cfg))
    by = entries[1].by.id
    assert result.stdout.splitlines()[0] == f"entry 2: revert to #0 (by {by}, stage training)"
    assert entries[1].to_seq == 0 and entries[1].stage == "training"
    assert resolve_config(cfg, env).training.max_iter == 60


def test_a_keep_without_a_feature_checks_result_says_it_settles_nothing(
    config_path: Path, env_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no result stored, a keep naming a finding is refused for that reason, and a plain one
    is written with a line saying it settles no flag."""
    decide = dict(keep=["age"], reason="r", env_path=str(env_path))
    with pytest.raises(ValueError, match="no Feature Checks result exists"):
        record_decision(config_path, findings=[LEAK], **decide)
    assert record_decision(config_path, **decide).findings == []
    assert "this keep settles no flag" in capsys.readouterr().out


def test_keep_findings_default_to_the_flags_open_on_its_features(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A `keep` without `findings` stores every flag open on its feature (sorted), `[]` when none
    is open; named findings are stored as named, and one not open on a named feature is refused
    (a misspelt finding would settle nothing)."""
    decide = dict(env_path=str(env_path))
    flags = {LEAK: ["age", "income"], "quality.near_constant": ["age"]}
    _store_findings(cfg, env, _raised(flags))
    kept = record_decision(config_path, keep=["age"], reason="r", **decide)
    assert kept.findings == ["leakage.too_strong", "quality.near_constant"]
    stored = json.loads(Path(audit_log_dir(env, cfg), "0001.json").read_text())
    assert stored["findings"] == kept.findings
    with pytest.raises(ValueError, match=r"\['income: leakage.too_strng'\] are not open"):
        record_decision(config_path, keep=["income"], findings=["leakage.too_strng"],
                        reason="r", **decide)  # fmt: skip
    named = record_decision(config_path, keep=["income"], findings=[LEAK], reason="r",
                            **decide)  # fmt: skip
    assert named.findings == [LEAK] and _held(cfg, env) == []
    unflagged = record_decision(config_path, keep=["tenure_months"], reason="r", **decide)
    assert unflagged.findings == []
    assert resolve_config(cfg, env).features.kept == ["age", "income", "tenure_months"]


def test_the_held_set_is_the_stored_flags(cfg: UseCaseConfig, env: EnvironmentConfig) -> None:
    """The features Feature Checks' stored flags name are held and move the resolved-input hash,
    a note holds none; a finding no longer raised releases its features, and without a result
    nothing is held."""
    unflagged = resolved_input_hash(resolve_config(cfg, env))
    note = {"stability.psi_latest": {"kind": "note", "count": 1, "features": ["tenure_months"]}}
    _store_findings(cfg, env, {**_raised({LEAK: ["income", "age"]}), **note})
    assert _held(cfg, env) == ["age", "income"]
    assert resolved_input_hash(resolve_config(cfg, env)) != unflagged
    _store_findings(cfg, env, {**_raised({LEAK: []}), **note})
    assert _held(cfg, env) == []
    assert resolved_input_hash(resolve_config(cfg, env)) == unflagged


def test_a_revert_releases_no_held_feature(
    worked_example: None,
    config_path: Path,
    env_path: Path,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """A revert to 0 after a Feature Checks run undoes people's entries only, printed one line
    per kind: every flagged feature is held again (`CLAUDE.md` §4.6)."""
    capsys.readouterr()
    record_decision(config_path, revert_to=0, reason="start over", env_path=str(env_path))
    features = resolve_config(cfg, env).features
    assert features.held == sorted([*QUALITY, *LEAKS, *UNSTABLE])
    assert features.excluded == features.kept == []
    undone = [line for line in capsys.readouterr().out.splitlines() if "undone" in line]
    assert undone == [
        f"  undone excludes: #1 {', '.join(LEAKS)}; #4 nationality",
        f"  undone keeps: #2 {', '.join(UNSTABLE)} (settles {UNSTABLE_FINDING})",
        "  undone settings: #3 training.max_iter: 60 → 300",
    ]


def test_keep_settles_only_its_findings(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The same finding raised again leaves a kept feature settled; a different finding opens it
    again; a revert that undoes the keep holds it again."""
    decide = dict(env_path=str(env_path))
    _store_findings(cfg, env, _raised({LEAK: ["age"]}))
    record_decision(config_path, keep=["age"], reason="known at scoring", **decide)
    assert _held(cfg, env) == []
    _store_findings(cfg, env, _raised({LEAK: ["age", "income"]}))
    assert _held(cfg, env) == ["income"]
    flags = {LEAK: ["age", "income"], "time_alignment.client_constant": ["age"]}
    _store_findings(cfg, env, _raised(flags))
    entries = read_entries(audit_log_dir(env, cfg))
    assert open_flags(entries, _raised(flags)) == {
        "age": ["time_alignment.client_constant"],
        "income": [LEAK],
    }
    _store_findings(cfg, env, _raised({LEAK: ["age"]}))
    record_decision(config_path, revert_to=0, reason="undo the keep", **decide)
    assert _held(cfg, env) == ["age"]


def test_an_excluded_feature_is_excluded_not_held(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """An `exclude` in force takes a flagged feature out of the held set, and a `keep` of it is
    refused, since it would settle nothing; an `include` brings the still-open flag back."""
    decide = dict(env_path=str(env_path))
    _store_findings(cfg, env, _raised({LEAK: ["age", "income"]}))
    record_decision(config_path, exclude=["age"], reason="set after the offer", **decide)
    resolved = resolve_config(cfg, env)
    assert (resolved.features.excluded, resolved.features.held) == (["age"], ["income"])
    with pytest.raises(ValueError, match=r"keep refused: \['age'\] are excluded.*include"):
        record_decision(config_path, keep=["age"], reason="known after all", **decide)
    record_decision(config_path, include=["age"], reason="known after all", **decide)
    assert _held(cfg, env) == ["age", "income"]


def test_config_file_carrying_held_is_refused(config_path: Path) -> None:
    """`features.held` is written by the replay only (D-134)."""
    raw = yaml.safe_load(config_path.read_text())
    raw["features"]["held"] = ["age"]
    config_path.write_text(yaml.safe_dump(raw))
    with pytest.raises(ValueError, match="features.held is written by the audit log's replay"):
        load_config(config_path)


def test_validation_period_a_run_compared_is_refused(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A `set` moving the validation period to one a Feature Checks run compared is refused, also
    after a later run compared other periods, an EDA rerun removed `feature_checks/` and a
    revert (D-088); a period no run compared is accepted."""
    decide = dict(env_path=str(env_path))
    _store_findings(cfg, env, {})
    record_compared_periods(cfg, env, COMPARED)
    record_compared_periods(cfg, env, ["2025-02"])
    remove_stage(feature_dir(env, cfg, "feature_checks"))  # as an EDA rerun does
    record_decision(config_path, exclude=["age"], reason="r", **decide)
    record_decision(config_path, revert_to=0, reason="start over", **decide)
    stored = json.loads(Path(feature_dir(env, cfg), "compared_periods.json").read_text())
    assert stored == {"compared_periods_schema_version": 1, "periods": ["2025-02", *COMPARED]}
    refused = "the validation period 2026-02 was compared by a Feature Checks run"
    with pytest.raises(ValueError, match=refused):
        record_decision(config_path, set={"time.validation_period": "2026-02-28"},
                        reason="later", **decide)  # fmt: skip
    entry = record_decision(config_path, set={"time.validation_period": "2025-12-01"},
                            reason="one more month", **decide)  # fmt: skip
    assert entry.stage == "eda"  # EDA reads the validation period, so it reruns from there
    assert str(resolve_config(cfg, env).time.validation_period) == "2025-12-31"


def test_a_compared_periods_file_of_another_format_is_refused(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A list this version cannot read never passes for one without the validation period."""
    path = Path(feature_dir(env, cfg), "compared_periods.json")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"compared_periods_schema_version": 2, "periods": []}))
    refused = "compared_periods_schema_version 2, this version reads 1: restore the file, or use"
    with pytest.raises(ValueError, match=refused):
        resolve_config(cfg, env)


def test_findings_of_another_format_version_are_not_read(
    cfg: UseCaseConfig, env: EnvironmentConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Feature Checks result of another format, whatever its findings block looks like, holds
    nothing and stops no config from resolving, so the stage can renew it; one line says so."""
    _store_findings(cfg, env, _raised({LEAK: ["age"]}))
    assert _held(cfg, env) == ["age"]
    path = Path(feature_dir(env, cfg, "feature_checks"), "feature_checks.json")
    path.write_text(json.dumps({"schema_version": 99, "written_at": "2026-10-27T09:00:00+00:00"}))
    capsys.readouterr()
    assert _held(cfg, env) == []
    (line,) = capsys.readouterr().out.splitlines()
    assert "schema_version 99" in line and line.endswith("rerun feature_checks")
    assert stored_findings(cfg, env) == ({}, "")  # what `register` refuses as no result


def test_validation_period_set_to_null_is_refused(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """An EDA-only config is written in the file: a `set` of the validation period to null is
    refused, and nothing is written to the log."""
    refused = "write null in the config file instead: a frozen training config does not become"
    with pytest.raises(ValueError, match=refused):
        record_decision(config_path, set={"time.validation_period": None},
                        reason="EDA only", env_path=str(env_path))  # fmt: skip
    assert read_entries(audit_log_dir(env, cfg)) == []


def test_findings_belong_to_a_keep(cfg: UseCaseConfig) -> None:
    """`findings` only on a keep, needed there, each written `<step>.<finding>`; a feature op
    names at least one feature."""
    with pytest.raises(ValidationError, match="op 'exclude' takes no `findings`"):
        _entry(cfg, op="exclude", features=["age"], findings=[LEAK])
    with pytest.raises(ValidationError, match="op 'keep' needs `findings`"):
        _entry(cfg, op="keep", features=["age"])
    with pytest.raises(ValidationError, match="String should match pattern"):
        _entry(cfg, op="keep", features=["age"], findings=["too strong"])
    with pytest.raises(ValidationError, match="op 'exclude' needs a non-empty `features`"):
        _entry(cfg, op="exclude", features=[])


def test_set_under_a_step_the_config_does_not_run_is_refused(
    config_path: Path, env_path: Path
) -> None:
    """A `feature_checks` mapping with `leakage: null` runs no leakage step, so its
    threshold can't be set (D-137); a listed step's can."""
    raw = yaml.safe_load(config_path.read_text())
    raw["feature_checks"] = {"leakage": None}
    config_path.write_text(yaml.safe_dump(raw))
    decide = dict(env_path=str(env_path), reason="r")
    with pytest.raises(ValueError, match="feature_checks.leakage is null in this config"):
        record_decision(config_path, set={"feature_checks.leakage.concordance_max": 0.9},
                        **decide)  # fmt: skip
    path = "feature_checks.quality.nulls_may_be_zeros.missing_min"
    assert record_decision(config_path, set={path: 0.3}, **decide).from_value == 0.2


def test_decide_keep_with_findings_round_trip(
    config_path: Path,
    env_path: Path,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """`decide --keep … --findings …` settles the named finding only; `--findings` without
    `--keep` is refused by `record_decision`."""
    _store_findings(cfg, env, _raised({LEAK: LEAKS, "quality.near_constant": LEAKS[:1]}))
    command = ["decide", str(config_path), "--env", str(env_path)]
    main([*command, "--reason", "known at scoring", "--keep", *LEAKS, "--findings", LEAK])
    entry = read_entries(audit_log_dir(env, cfg))[-1]
    keep = f"keep {', '.join(LEAKS)} (settles {LEAK})"
    printed = f"entry 1: {keep} (by {entry.by.id}, stage feature_checks)"
    assert printed in capsys.readouterr().out.splitlines()
    assert entry.findings == [LEAK] and _held(cfg, env) == LEAKS[:1]
    with pytest.raises(ValueError, match="`findings` goes with `keep` only"):
        main([*command, "--reason", "r", "--findings", LEAK])


def test_keep_settles_only_pairs_open_on_every_feature(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """Two features with different open flags: one default keep of both is refused, split keeps
    are accepted, and a finding raised later on the second feature holds it. A named finding not
    open on every feature, and `findings=[]` while flags are open, are refused."""
    decide = dict(env_path=str(env_path), reason="r")
    _store_findings(cfg, env, _raised({LEAK: ["age"], UNSTABLE_FINDING: ["income"]}))
    with pytest.raises(ValueError, match="the features' open flags differ.*split the keep"):
        record_decision(config_path, keep=["age", "income"], **decide)
    with pytest.raises(ValueError, match=r"\['income: leakage.too_strong'\] are not open"):
        record_decision(config_path, keep=["age", "income"], findings=[LEAK], **decide)
    with pytest.raises(ValueError, match=r"findings=\[\] settles nothing.*\{'age': \["):
        record_decision(config_path, keep=["age"], findings=[], **decide)
    assert record_decision(config_path, keep=["age"], **decide).findings == [LEAK]
    split = record_decision(config_path, keep=["income"], **decide)
    assert split.findings == [UNSTABLE_FINDING] and _held(cfg, env) == []
    unflagged = record_decision(config_path, keep=["tenure_months"], findings=[], **decide)
    assert unflagged.findings == []
    _store_findings(cfg, env, _raised({LEAK: ["age", "income"], UNSTABLE_FINDING: ["income"]}))
    assert _held(cfg, env) == ["income"]


def _new_definition(config_path: Path, env: EnvironmentConfig) -> tuple[Path, str]:
    """A config of another data definition (`_after_eda`; "gone" is no candidate any more) with a
    Feature Checks result of its own, and the first one's folder name, which holds two excludes,
    one reversed, and four keeps."""
    old = load_config(config_path)
    flags = {LEAK: ["age", "income", "segment", "gone"], UNSTABLE_FINDING: ["age"]}
    _store_findings(old, env, _raised(flags))
    decide = dict(env_path=str(config_path.with_name("environment.yml")))
    record_decision(config_path, exclude=["branch_code", "nationality"], reason="policy", **decide)
    record_decision(config_path, include=["nationality"], reason="allowed", **decide)
    for finding in (LEAK, UNSTABLE_FINDING):
        record_decision(config_path, keep=["age"], findings=[finding], reason="known", **decide)
    record_decision(config_path, keep=["income", "segment", "gone"], reason="fine", **decide)
    record_decision(config_path, keep=["tenure"], reason="needed", evidence=["#7"], **decide)
    other = _variant(config_path, {"include": ["*"], "exclude": ["gone"]})
    candidates = ["age", "income", "segment", "tenure", "branch_code", "nationality"]
    new = _after_eda(other, env, candidates)
    _store_findings(load_config(new), env, _raised({LEAK: ["age", "income"]}))
    return new, short(data_definition_hash(old))


def test_copied_decisions_apply_where_they_still_answer_something(
    config_path: Path, env_path: Path, env: EnvironmentConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    """The excludes and keeps in force under another data definition are copied with their reason
    and origin. Left out and printed: a feature that is no candidate, one decided here already,
    and a keep whose finding is not open here. A second copy writes nothing."""
    new, old = _new_definition(config_path, env)
    cfg = load_config(new)
    record_decision(new, exclude=["income"], reason="own", env_path=str(env_path))
    capsys.readouterr()
    copies = copy_decisions(new, old, env_path=str(env_path))
    assert [(e.seq, e.op, e.features, e.findings, e.reason) for e in copies] == [
        (2, "exclude", ["branch_code"], None, "policy"),
        (3, "keep", ["age"], [LEAK], "known"),
        (4, "keep", ["tenure"], [], "needed"),
    ]
    assert copies == read_entries(audit_log_dir(env, cfg))[1:]
    assert copies[2].evidence[0] == "#7"
    assert copies[2].evidence[1].startswith(f"copied from data definition {old}, entry 6 (by ")
    features = resolve_config(cfg, env).features
    assert (features.excluded, features.held) == (["branch_code", "income"], [])
    printed = capsys.readouterr().out
    assert "not copied, no candidate here: gone" in printed
    assert "not copied, decided here already: income" in printed
    assert "not copied, the flags kept there are not the ones open here: age, segment" in printed
    assert f'undo: record_decision("{new}", revert_to=1, ' in printed
    main(["decide", str(new), "--copy-from", old, "--env", str(env_path)])
    assert "no feature decision to copy" in capsys.readouterr().out
    assert len(read_entries(audit_log_dir(env, cfg))) == 4


def test_copy_decisions_refusals(config_path: Path, env_path: Path, env: EnvironmentConfig) -> None:
    """A data definition without a log is refused, naming the ones that have one, and so is a
    copy before Feature Checks has run on the new one, since no flag is known then."""
    new, old = _new_definition(config_path, env)
    with pytest.raises(ValueError, match=rf"no audit log of .*'0000'.*\['{old}'\]"):
        copy_decisions(new, "0000", env_path=str(env_path))
    remove_stage(feature_dir(env, load_config(new), "feature_checks"))
    with pytest.raises(ValueError, match="run eda and feature_checks first"):
        copy_decisions(new, old, env_path=str(env_path))


def test_a_copy_is_refused_when_its_source_compared_the_validation_period(
    config_path: Path, env_path: Path, env: EnvironmentConfig
) -> None:
    """Decisions taken knowing a period's drift are not carried to a config that validates on it,
    the validation period being the one in force after a `set` (D-088); nothing is written."""
    new, old = _new_definition(config_path, env)
    decide = dict(env_path=str(env_path))
    record_decision(new, set={"time.validation_period": "2026-02-28"}, reason="later", **decide)
    record_compared_periods(load_config(config_path), env, COMPARED)
    refused = f"copy refused: the validation period 2026-02 .* data definition {old}, .*D-088"
    with pytest.raises(ValueError, match=refused):
        copy_decisions(new, old, **decide)
    cfg = load_config(new)
    assert len(read_entries(audit_log_dir(env, cfg))) == 1
    assert not Path(feature_dir(env, cfg), "compared_periods.json").exists()


def test_a_copy_brings_the_compared_periods_of_its_source(
    config_path: Path, env_path: Path, env: EnvironmentConfig
) -> None:
    """The source's compared periods join this data definition's own, so a later `set` of the
    validation period to one of them is refused."""
    new, old = _new_definition(config_path, env)
    record_compared_periods(load_config(config_path), env, COMPARED)
    record_compared_periods(load_config(new), env, ["2025-02"])
    copy_decisions(new, old, env_path=str(env_path))
    path = Path(feature_dir(env, load_config(new)), "compared_periods.json")
    assert json.loads(path.read_text())["periods"] == ["2025-02", *COMPARED]
    with pytest.raises(ValueError, match="the validation period 2026-02 was compared by"):
        record_decision(new, set={"time.validation_period": "2026-02-28"}, reason="later",
                        env_path=str(env_path))  # fmt: skip


def test_revert_is_checked_like_a_set(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """A revert bringing back a validation period a run compared is refused at write; the same
    revert written by hand stops `resolve_config` as stale, while the state before it still
    resolves."""
    decide = dict(env_path=str(env_path))
    record_decision(config_path, set={"time.validation_period": "2025-12-31"},
                    reason="one more month", **decide)  # fmt: skip
    record_compared_periods(cfg, env, [*COMPARED, "2025-11"])
    compared = "the validation period 2025-11 was compared by a Feature Checks run"
    with pytest.raises(ValueError, match=f"revert_to=0 refused: {compared}"):
        record_decision(config_path, revert_to=0, reason="start over", **decide)
    _write_json(cfg, env, 2, by={"kind": "person", "id": "someone"}, stage="training",
                op="revert", to_seq=0, reason="by hand")  # fmt: skip
    with pytest.raises(ValueError, match=f"the replayed config is stale: {compared}"):
        resolve_config(cfg, env)
    assert str(resolve_config(cfg, env, upto=1).time.validation_period) == "2025-12-31"


def test_revert_may_not_null_the_validation_period(
    config_path: Path, env_path: Path, cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """In an EDA-only config a revert is accepted while the validation period stays null; once a
    `set` gave it one, a revert to a null state is refused."""
    raw = yaml.safe_load(config_path.read_text())
    raw["time"]["validation_period"] = None
    config_path.write_text(yaml.safe_dump(raw))
    decide = dict(env_path=str(env_path))
    record_decision(config_path, exclude=["age"], reason="r", **decide)
    record_decision(config_path, revert_to=0, reason="undo", **decide)
    record_decision(config_path, set={"time.validation_period": "2025-11-30"},
                    reason="ready to train", **decide)  # fmt: skip
    with pytest.raises(ValueError, match="revert_to=2 refused: it moves time.validation_period"):
        record_decision(config_path, revert_to=2, reason="r", **decide)
    assert len(read_entries(audit_log_dir(env, cfg))) == 3


def test_a_writer_starting_a_new_log_says_where(
    config_path: Path,
    env_path: Path,
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """Entry 1 prints the log's folder, so a wrong root or a log left at an old path shows
    itself; a later entry does not."""
    decide = dict(reason="r", env_path=str(env_path))
    record_decision(config_path, exclude=["age"], **decide)
    started = f"starting a new audit log at {audit_log_dir(env, cfg)}"
    assert started in capsys.readouterr().out.splitlines()
    record_decision(config_path, keep=["income"], **decide)
    assert "starting a new audit log" not in capsys.readouterr().out


def test_stale_set_under_a_step_the_config_does_not_run(
    config_path: Path, env: EnvironmentConfig
) -> None:
    """A hand-written `set` under a `feature_checks` step the config turns off stops the replay
    naming the entry (`check_settable`)."""
    raw = yaml.safe_load(config_path.read_text())
    raw["feature_checks"] = {"leakage": None}
    config_path.write_text(yaml.safe_dump(raw))
    cfg = load_config(config_path)
    _write_json(cfg, env, 1, by={"kind": "person", "id": "someone"}, stage="feature_checks",
                op="set", path="feature_checks.leakage.concordance_max", to=0.9)  # fmt: skip
    stale = "entry 1 is stale: feature_checks.leakage is null in this config"
    with pytest.raises(ValueError, match=stale):
        resolve_config(cfg, env)


def _numeric(names: list[str]) -> list[dict]:
    """Final features as a sign-off covers them: numeric, no level order, no direction."""
    return [{"name": name, "kind": "numeric", "levels": None, "monotone": None} for name in names]


def _sign_off(cfg: UseCaseConfig, seq: int, run: str, signed: list[dict]) -> Entry:
    """A person's `sign_off` of a run's final features as the signature covers them, with their
    names and signature, on the sign-off stage."""
    names = [feature["name"] for feature in signed]
    return _entry(cfg, seq, op="sign_off", stage="sign_off", run_id=run, features=names,
                  signed_features=signed, feature_signature=feature_signature(signed))  # fmt: skip


def test_a_sign_off_covers_later_runs_of_the_same_feature_list(cfg: UseCaseConfig) -> None:
    """The sign-off in force for a signature covers a later run with the same final list (a higher
    budget), not a changed list or a changed direction; a revert past it undoes it (D-125)."""
    signed, changed = _numeric(["age", "income"]), _numeric(["age"])
    log = [
        _entry(cfg, 1, op="exclude", features=["segment"]),
        _sign_off(cfg, 2, "r001", signed),
        _entry(cfg, 3, op="set", stage="training", path="training.max_iter", to=300),
    ]
    sig = feature_signature(signed)
    assert signed_off(log, sig).run_id == "r001"  # the same list: still covered
    assert signed_off(log, feature_signature(changed)) is None  # a changed list: its own
    directed = [{**signed[0], "monotone": "increasing"}, signed[1]]
    assert signed_off(log, feature_signature(directed)) is None  # a new direction: its own
    log.append(_entry(cfg, 4, op="revert", to_seq=1))
    assert signed_off(log, sig) is None
    log.append(_sign_off(cfg, 5, "r003", signed))
    assert signed_off(log, sig).seq == 5


def test_a_sign_off_names_its_run_signature_and_list(cfg: UseCaseConfig) -> None:
    """Each of them is required, the signed features carry the list's names in its order,
    the signature is theirs and the run is a run number."""
    signed = _numeric(["age", "income"])
    given = {"run_id": "r001", "feature_signature": feature_signature(signed),
             "features": ["age", "income"], "signed_features": signed}  # fmt: skip
    for missing in ("run_id", "feature_signature", "signed_features"):
        fields = {name: value for name, value in given.items() if name != missing}
        with pytest.raises(ValidationError, match="op 'sign_off' needs `run_id`, `signed_fea"):
            _entry(cfg, op="sign_off", stage="sign_off", **fields)
    with pytest.raises(ValidationError, match="op 'sign_off' needs a non-empty `features`"):
        _entry(cfg, op="sign_off", stage="sign_off", run_id="r001", feature_signature="s",
               features=[])  # fmt: skip
    with pytest.raises(ValidationError, match="same order; .* features are \\['income', 'age'\\]"):
        _entry(cfg, op="sign_off", stage="sign_off", run_id="r001", features=["income", "age"],
               signed_features=signed, feature_signature=feature_signature(signed))  # fmt: skip
    with pytest.raises(ValidationError, match="is not the signature of its signed_features"):
        _entry(cfg, op="sign_off", stage="sign_off", run_id="r001", features=["age", "income"],
               signed_features=signed, feature_signature=feature_signature(signed[:1]))  # fmt: skip
    with pytest.raises(ValidationError, match="run_id 'r7' is not a run number such as 'r007'"):
        _sign_off(cfg, 1, "r7", _numeric(["age"]))
    with pytest.raises(ValidationError, match="entry 1: a sign_off is a person's, never a rule's"):
        _entry(cfg, op="sign_off", stage="sign_off", by=_rule("training"),
               run_id="r001", features=["age", "income"], signed_features=signed,
               feature_signature=feature_signature(signed))  # fmt: skip
    with pytest.raises(ValidationError, match="op 'set' takes no `feature_signature`"):
        _entry(cfg, op="set", path="training.max_iter", to=300, feature_signature="s")


def test_a_stored_sign_off_alone_recomputes_its_signature(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """The entry file holds each signed feature's name, kind, level order and direction, so its
    signature is recomputed from the file alone; a fresh log gets `definition.json` too."""
    tier = {"name": "tier", "kind": "ordered", "levels": ["low", "high"], "monotone": None}
    signed = [tier, {**_numeric(["age"])[0], "monotone": "increasing"}]
    record_sign_off(cfg, env, run_id="r001", signed_features=signed, reason="reviewed")
    log_dir = Path(audit_log_dir(env, cfg))
    stored = json.loads((log_dir / "0001.json").read_text())
    assert (stored["features"], stored["signed_features"]) == (["tier", "age"], signed)
    assert feature_signature(stored["signed_features"]) == stored["feature_signature"]
    assert (log_dir.parent / "definition.json").exists()


def test_a_truncated_or_foreign_definition_json_stops_the_next_write(
    cfg: UseCaseConfig, env: EnvironmentConfig
) -> None:
    """An existing `definition.json` is read, not only found: truncated, or naming another data
    definition, it stops the next write naming the file and the fix; deleted, the next entry
    writes it again as it was."""
    signed = _numeric(["age"])
    record_sign_off(cfg, env, run_id="r001", signed_features=signed, reason="reviewed")
    path = Path(audit_log_dir(env, cfg)).parent / "definition.json"
    written = path.read_text()
    path.write_text(written[:20])
    with pytest.raises(ValueError, match=r"definition.json is not valid JSON .*: delete "):
        record_sign_off(cfg, env, run_id="r001", signed_features=signed, reason="again")
    path.write_text(json.dumps({**json.loads(written), "data_definition_hash": "f" * 64}))
    with pytest.raises(ValueError, match="names data definition ffffffffffff, not this folder's"):
        record_sign_off(cfg, env, run_id="r001", signed_features=signed, reason="again")
    path.unlink()
    record_sign_off(cfg, env, run_id="r001", signed_features=signed, reason="again")
    assert path.read_text() == written
    assert len(read_entries(audit_log_dir(env, cfg))) == 2


def test_a_dropped_entry_fails_as_an_unknown_op(cfg: UseCaseConfig, env: EnvironmentConfig) -> None:
    """Automated drops live in the per-run ledger only (D-125): an old `dropped` entry fails."""
    path = _write_json(cfg, env, 1, by=_rule("selection.importance"), stage="training",
                       op="dropped", features=["age"])  # fmt: skip
    unknown = f"(?s){path.name} is not valid.*Input should be 'exclude'"
    with pytest.raises(ValueError, match=unknown):
        read_entries(audit_log_dir(env, cfg))


def test_the_training_and_evaluation_settings_a_set_may_change() -> None:
    """Exactly the spec's loggable modelling leaves: every training leaf but `path` and `seed`
    and the declared level orders rerun from Training; the views and intervals from Evaluation;
    the slices from EDA, which shows them."""
    modelling = {p: s for p, s in LOGGABLE_SETTINGS.items() if s in ("training", "evaluation")}
    training = ["estimator_list", "max_iter", "trials", "folds", "fold_repeats",
                "objective", "tweedie_variance_power", "monotone", "search_space",
                "selection.cluster", "selection.floor_z", "selection.prune", "selection.protect",
                "drop_refit_clusters",
                "categoricals.min_level_client_count", "categoricals.unordered",
                "calibration.method", "sampling"]  # fmt: skip
    assert modelling == {
        "features.order": "training",
        **{f"training.{leaf}": "training" for leaf in training},
        "evaluation.skip_views": "evaluation",
        "evaluation.intervals.replicates": "evaluation",
        "evaluation.intervals.level": "evaluation",
    }
    assert LOGGABLE_SETTINGS["evaluation.slices.top_pct"] == "eda"


def test_a_set_on_a_task_filled_setting_records_the_value_in_force(
    config_path: Path, env_path: Path
) -> None:
    """After the objective moves to `tweedie`, a later `set` of the calibration or the power
    records the value then in force (`mean`, 1.5), not the stored one (`none`, null)."""
    raw = yaml.safe_load(config_path.read_text())
    raw["task"] = "regression"
    raw["data"]["target"] = {"rule": "forward_sum", "column": "spend_cc_vol"}
    config_path.write_text(yaml.safe_dump(raw))
    decide = dict(reason="r", env_path=str(env_path))
    first = record_decision(config_path, set={"training.objective": "tweedie"}, **decide)
    assert first.from_value == "squared_error"
    entries = [
        record_decision(config_path, set={path: value}, **decide)
        for path, value in (("training.calibration.method", "none"),
                            ("training.tweedie_variance_power", 1.3))
    ]  # fmt: skip
    assert [entry.from_value for entry in entries] == ["mean", 1.5]


def test_a_decision_under_another_entitys_environment_file_is_refused(
    config_path: Path, env_path: Path
) -> None:
    """A config of one entity never writes into another entity's log (D-034): the refusal names
    both entities, and no log folder is started."""
    content = yaml.safe_load(env_path.read_text())
    env_path.write_text(yaml.safe_dump({**content, "entity": "entity_b"}))
    with pytest.raises(ValueError, match=r"entity 'entity_a'.*'entity_b'"):
        record_decision(config_path, exclude=LEAKS, reason="leak", env_path=str(env_path))
    assert not list(env_path.parent.rglob("decisions"))
