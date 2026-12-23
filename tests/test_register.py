"""`register` (lifecycle.md): the gate's refusals, a run or a model registered once, a run
folder changed while registering, a decision made after training named, the version's contract,
the labels frozen at registration, the scoring reference, a lost `register` entry written again,
and the version read back with `open_version`. The registered fixtures are shared and read-only;
a test that registers, edits a file or records a decision does so on its own copy of the trained
data root (`copy_workspace`)."""

import json
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import yaml
from conftest import Registered, build_entry, copy_workspace
from pyspark.sql import SparkSession

from core_modelling import __version__
from core_modelling.artifacts import StageResult
from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import (
    Entry,
    read_entries,
    record_decision,
)
from core_modelling.config.identities import feature_signature, resolved_input_hash
from core_modelling.config.replay import dump_resolved
from core_modelling.environment import (
    EnvironmentConfig,
    audit_log_dir,
    feature_dir,
    models_dir,
    registered_dir,
)
from core_modelling.evaluation.records.drift_reference import DRIFT_REFERENCE_FILE
from core_modelling.lifecycle import register
from core_modelling.lifecycle.register import (
    CARD_FILE,
    DRIFT_FILES,
    _check_signed_after,
    _later_decisions,
    _trained_config,
)
from core_modelling.lifecycle.versions import (
    RECORD_FILE,
    RECORD_KEYS,
    RESOLVED_CONFIG_FILE,
    file_hashes,
    open_version,
)
from core_modelling.periods import period_labels, period_spec
from core_modelling.runs import register_entry, sign_off, signing_entry
from core_modelling.sources import feature_source_names

REASON = "every final feature is defensible"
LEAK = "leakage.too_strong"
# The version's files besides its bundle's (lifecycle.md → "A registered version").
VERSION_FILES = {
    "registration.json",
    "resolved_config.yml",
    "model_card.json",
    "model_card_page.html",
    "drift_reference/drift_edges.parquet",
    "drift_reference/drift_features.parquet",
    "drift_reference/drift_scores.parquet",
    "drift_reference/_drift_reference.json",
    "reports/eda.html",
    "reports/feature_checks.html",
    "reports/model_results.html",
    "decisions.json",
    "findings.parquet",
}


def _local(uri: str) -> Path:
    """A `file://` URI on the shared root as a path on the disk."""
    return Path(uri.removeprefix("file://"))


def _version_folder(env: EnvironmentConfig, record: dict) -> Path:
    """The folder of the version `record` describes, on the disk."""
    return _local(registered_dir(env, record["use_case"], record["model_version"]))


def _run_folder(env: EnvironmentConfig, cfg: UseCaseConfig, run: str) -> Path:
    """A run's folder on the workspace's disk."""
    return Path(models_dir(env, cfg, run))


def _signed_copy(
    env: EnvironmentConfig, cfg: UseCaseConfig, run: str, folder: Path
) -> EnvironmentConfig:
    """`env` on a copy of its data root at `folder` (`copy_workspace`), `run` signed off there."""
    copied = copy_workspace(env, folder)
    sign_off(cfg, copied, run, REASON)
    return copied


def _decision_files(cfg: UseCaseConfig, env: EnvironmentConfig, folder: Path) -> dict[str, str]:
    """The config and the environment written as files, which `record_decision` reads, as its
    `config_path` and `env_path`."""
    config_path, env_path = folder / "config.yml", folder / "environment.yml"
    config = cfg.model_dump(mode="json", exclude={"housekeeping"})
    config_path.write_text(yaml.safe_dump(config, sort_keys=False))
    env_path.write_text(yaml.safe_dump(env.model_dump(mode="json"), sort_keys=False))
    return {"config_path": str(config_path), "env_path": str(env_path)}


def _flag_after_the_sign_off(
    env: EnvironmentConfig, cfg: UseCaseConfig, run: str, feature: str
) -> None:
    """Make the workspace's Feature Checks result flag `feature` and be later than the run's
    sign-off, which is dated back (times are to the second)."""
    path = Path(feature_dir(env, cfg, "feature_checks")) / "feature_checks.json"
    raised = json.loads(path.read_text())["findings"]
    raised[LEAK]["features"].append(feature)
    _edit_json(path, findings=raised)
    signing = signing_entry(cfg, env, run)
    _edit_json(Path(audit_log_dir(env, cfg)) / f"{signing.seq:04d}.json",
               time="2000-01-01T00:00:00+00:00")  # fmt: skip


def _model_file(folder: Path) -> str:
    """The bundle's model file in a version's `folder`, by its path in it."""
    names = json.loads((folder / "bundle" / "manifest.json").read_text())["files"]
    return next(f"bundle/{name}" for name in names if name != "bundle.json")


def _edit_json(path: Path, **values: object) -> None:
    """Rewrite the JSON object at `path` with `values` set."""
    path.write_text(json.dumps({**json.loads(path.read_text()), **values}, indent=2))


def _logged_matched_share(registered: Registered) -> dict[str, dict[str, float]]:
    """Each feature source the config joins to its spine with its matched share in each period
    of the observation window, from Training's log: its one `joined` entry's `matched` over the
    spine entry's `rows`. The registered record's expected `matched_share`."""
    run_folder = _run_folder(registered.env, registered.cfg, registered.run)
    log = json.loads((run_folder / "training" / "log.json").read_text())
    joins = [entry for entry in log if entry.get("step") == "join"]
    [rows] = [entry["rows"] for entry in joins if entry["role"] == "spine"]
    window = registered.cfg.time.observation_window
    labels = period_labels(window.first, window.last, period_spec(registered.cfg))
    expected = {}
    for source in feature_source_names(registered.cfg)[1:]:
        [matched] = [join["matched"] for join in joins
                     if join["role"] == "joined" and join["source"] == source]  # fmt: skip
        expected[source] = {label: matched[label] / rows[label] for label in labels}
    return expected


def _registered_without_entry(
    spark: SparkSession, env: EnvironmentConfig, cfg: UseCaseConfig, run: str
) -> dict:
    """Register `run` and delete its `register` entry, as when the entry's write failed after
    publishing; the version's record."""
    record = register(cfg, env, spark, run)
    lost = register_entry(cfg, env, run)
    (Path(audit_log_dir(env, cfg)) / f"{lost.seq:04d}.json").unlink()
    return record


def test_register_refuses_a_note_of_several_lines(
    spark: SparkSession, registered_card: Registered
) -> None:
    """A note holding a line break is refused before anything is read."""
    with pytest.raises(ValueError, match="one line of text"):
        register(registered_card.cfg, registered_card.env, spark, registered_card.run,
                 note="first line\nsecond line")  # fmt: skip


def test_register_refuses_an_untrained_run(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A run folder without Training's commit marker is refused, naming a new run as the fix."""
    run = evaluated_card.meta["run_id"]
    env = copy_workspace(trained_env, tmp_path)
    (_run_folder(env, card_quick, run) / "training" / "training.json").unlink()
    with pytest.raises(ValueError, match="is not trained.*train a new run"):
        register(card_quick, env, spark, run)


def test_register_refuses_an_evaluation_of_another_model(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A run whose Evaluation scored another model than its bundle's is refused."""
    run = evaluated_card.meta["run_id"]
    env = copy_workspace(trained_env, tmp_path)
    _edit_json(_run_folder(env, card_quick, run) / "evaluation" / "evaluation.json",
               model_hash="0" * 64)  # fmt: skip
    with pytest.raises(ValueError, match="Evaluation scored the model.*evaluate the run again"):
        register(card_quick, env, spark, run)


@pytest.mark.parametrize(
    ("name", "key"),
    [(CARD_FILE, "schema_version"), (DRIFT_REFERENCE_FILE, "drift_reference_schema_version")],
)
def test_register_refuses_an_evaluation_file_of_another_format(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
    name: str,
    key: str,
) -> None:
    """A run whose card or drift-reference sidecar has another format number than this version
    writes is refused, naming the file, the number found and Evaluation as the fix."""
    run = evaluated_card.meta["run_id"]
    env = copy_workspace(trained_env, tmp_path)
    _edit_json(_run_folder(env, card_quick, run) / "evaluation" / name, **{key: 0})
    refusal = f"{re.escape(name)} has {key} 0, .*evaluate the run again"
    with pytest.raises(ValueError, match=refusal):
        register(card_quick, env, spark, run)


def test_register_refuses_an_unevaluated_run(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A signed-off run without Evaluation's output is refused, naming Evaluation as the fix."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    shutil.rmtree(_run_folder(env, card_quick, run) / "evaluation")
    with pytest.raises(ValueError, match="is not evaluated.*evaluate it"):
        register(card_quick, env, spark, run)


def test_register_refuses_an_unsigned_run(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """An evaluated run no sign-off covers is refused, naming the sign-off as the fix."""
    run = evaluated_card.meta["run_id"]
    env = copy_workspace(trained_env, tmp_path)
    with pytest.raises(ValueError, match="signed off by no entry.*sign it off"):
        register(card_quick, env, spark, run)


def test_register_refuses_a_changed_resolved_config(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """Training's `resolved_config.yml` changed after training no longer hashes to `run.json`'s
    `resolved_input_hash`, and the run is refused."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    path = _run_folder(env, card_quick, run) / "training" / RESOLVED_CONFIG_FILE
    resolved = yaml.safe_load(path.read_text())
    resolved["training"]["seed"] += 1
    path.write_text(yaml.safe_dump(resolved, sort_keys=False))
    with pytest.raises(ValueError, match="run.json records.*train the run again"):
        register(card_quick, env, spark, run)


def test_a_config_stored_before_a_field_existed_is_as_trained(
    cc_config: UseCaseConfig, tmp_path: Path
) -> None:
    """Training's resolved config is hashed as stored: one written before a field with a default
    existed is accepted, the default filled; a changed value is refused."""
    path = tmp_path / "training" / RESOLVED_CONFIG_FILE
    path.parent.mkdir()
    stored = yaml.safe_load(dump_resolved(cc_config))
    del stored["evaluation"]["intervals"]["level"]
    path.write_text(yaml.safe_dump(stored, sort_keys=False))
    run = {"resolved_input_hash": resolved_input_hash(stored)}
    read = SimpleNamespace(folder=str(tmp_path), run=run)
    assert _trained_config(read) == cc_config
    stored["training"]["seed"] += 1
    path.write_text(yaml.safe_dump(stored, sort_keys=False))
    with pytest.raises(ValueError, match="run.json records.*train the run again"):
        _trained_config(read)


def test_register_refuses_another_framework_version(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A run whose manifest names a framework version of another minor number is refused."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    path = _run_folder(env, card_quick, run) / "bundle" / "manifest.json"
    manifest = json.loads(path.read_text())
    major, minor = __version__.split(".")[:2]
    manifest["framework_version"] = f"{major}.{int(minor) + 1}.0"
    path.write_text(json.dumps(manifest, indent=2))
    with pytest.raises(ValueError, match="registered by the version that trained it"):
        register(card_quick, env, spark, run)


def test_register_refuses_a_run_registered_twice(
    spark: SparkSession, registered_card: Registered
) -> None:
    """Registering a registered run again is refused, naming its version; nothing is written."""
    version = registered_card.record["model_version"]
    with pytest.raises(ValueError, match=f"registered already, as {version}"):
        register(registered_card.cfg, registered_card.env, spark, registered_card.run)


def test_register_refuses_the_model_of_another_run_of_the_workspace(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A second run holding a registered run's model is refused, naming the version the log
    names."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    record = register(card_quick, env, spark, run)
    other = _run_folder(env, card_quick, run).with_name("r099")
    shutil.copytree(_run_folder(env, card_quick, run), other)
    for name in ("run.json", "training/training.json"):
        _edit_json(other / name, run_id="r099")
    named = re.escape(f"registered already, as {[record['model_version']]}")
    with pytest.raises(ValueError, match=named):
        register(card_quick, env, spark, "r099")


def test_register_needs_a_sign_off_after_a_later_decision_and_takes_the_labels(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A final feature excluded after the sign-off and one held by a Feature Checks result written
    after it stop the registration, naming both; signed off again, the run registers, and both
    are printed and kept in
    `later_decisions`. Labels set after Evaluation, which ran without them, reach the record and
    the version's card and one-page form."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path / "workspace")
    training = _run_folder(env, card_quick, run) / "training" / "training.json"
    excluded, held = json.loads(training.read_text())["final_features"][:2]
    files = _decision_files(card_quick, env, tmp_path)
    entry = record_decision(files["config_path"], exclude=[excluded], reason="drifts",
                            env_path=files["env_path"])  # fmt: skip
    _flag_after_the_sign_off(env, card_quick, run, held)
    labels = {"product": "label_product", "activity": "label_activity"}
    labelled = UseCaseConfig.model_validate({**card_quick.model_dump(), **labels})
    unseen = (f"{excluded} is excluded by audit-log entry {entry.seq}",
              f"{held} is held by Feature Checks on {LEAK}")  # fmt: skip
    with pytest.raises(ValueError, match=re.escape(f"since then {'; '.join(unseen)}")):
        register(labelled, env, spark, run)
    assert not _local(registered_dir(env, card_quick.use_case)).exists()
    signing = sign_off(card_quick, env, run, "seen, registered as trained")
    record = register(labelled, env, spark, run)
    assert signing.seq == record["log_entries"]["sign_off"]
    assert record["later_decisions"] == [
        {"feature": excluded, "state": "excluded", "entry": entry.seq, "findings": []},
        {"feature": held, "state": "held", "entry": None, "findings": [LEAK]},
    ]
    printed = capsys.readouterr().out
    assert all(line in printed for line in unseen)
    assert "train again to apply it" in printed
    folder = _version_folder(env, record)
    card = json.loads((folder / "model_card.json").read_text())
    page = (folder / "model_card_page.html").read_text()
    assert card["sign_off"]["later_decisions"] == record["later_decisions"]
    assert card["sign_off"]["entry"] == signing.seq
    assert {name: record[name] for name in labels} == labels
    assert {name: card["details"][name] for name in labels} == labels
    assert all(value in page for value in labels.values())


def test_the_versions_decisions_are_the_whole_log(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """The version's `decisions.json` holds every entry of the working log as it was before the
    `register` entry, an undone one and its revert included."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path / "workspace")
    files = _decision_files(card_quick, env, tmp_path)
    undone = record_decision(files["config_path"], set={"training.max_iter": 7}, reason="try",
                             env_path=files["env_path"])  # fmt: skip
    record_decision(files["config_path"], revert_to=undone.seq - 1, reason="undo",
                    env_path=files["env_path"])  # fmt: skip
    record = register(card_quick, env, spark, run)
    document = json.loads((_version_folder(env, record) / "decisions.json").read_text())
    copied = [Entry.model_validate(entry) for entry in document["entries"]]
    *before, last = read_entries(audit_log_dir(env, card_quick))
    assert copied == before and last.op == "register"
    assert [entry.op for entry in copied] == ["sign_off", "set", "revert"]


def _signing(seq: int, names: list[str]) -> Entry:
    """A person's `sign_off` of run `r001` as entry `seq`, for these numeric final features."""
    signed = [{"name": name, "kind": "numeric", "levels": None, "monotone": None} for name in names]
    return build_entry(seq, "sign_off", stage="sign_off", run_id="r001", features=names,
                       signed_features=signed,
                       feature_signature=feature_signature(signed))  # fmt: skip


def test_the_gate_refuses_what_the_signer_has_not_seen() -> None:
    """A final feature excluded before the sign-off, and one held by a Feature Checks result
    older than it, pass; an exclusion renewed after it, and a result written after it, are
    refused, naming both."""
    raised = {LEAK: {"kind": "flag", "count": 1, "features": ["age"]}}
    signing = _signing(2, ["tenure", "age"])
    entries = [build_entry(1, "exclude", features=["tenure"]), signing]
    seen = _later_decisions(entries, raised, ["tenure", "age"])
    assert [(item["feature"], item["state"]) for item in seen] == [
        ("tenure", "excluded"),
        ("age", "held"),
    ]
    _check_signed_after("r001", seen, signing, "2026-11-06T09:59:59+00:00")
    entries += [build_entry(3, "include", features=["tenure"]),
                build_entry(4, "exclude", features=["tenure"])]  # fmt: skip
    later = _later_decisions(entries, raised, ["tenure", "age"])
    unseen = f"tenure is excluded by audit-log entry 4; age is held by Feature Checks on {LEAK}"
    with pytest.raises(ValueError, match=f"since then {unseen}"):
        _check_signed_after("r001", later, signing, "2026-11-06T10:00:01+00:00")


def test_an_include_after_the_sign_off_that_holds_a_feature_again_is_unseen() -> None:
    """A flagged feature, excluded (4) and signed off as excluded (6), is held again by an
    include after the sign-off (8), which the signer never saw."""
    raised = {LEAK: {"kind": "flag", "count": 1, "features": ["age"]}}
    signing = _signing(6, ["age"])
    entries = [build_entry(4, "exclude", features=["age"]), signing,
               build_entry(8, "include", features=["age"])]  # fmt: skip
    later = _later_decisions(entries, raised, ["age"])
    with pytest.raises(ValueError, match=f"age is held by Feature Checks on {LEAK}"):
        _check_signed_after("r001", later, signing, "2026-11-06T09:00:00+00:00")


def test_the_gate_refuses_a_run_without_a_feature_checks_result() -> None:
    """No result (an EDA rerun removed it) is refused, though nothing is known to be held."""
    signing = _signing(1, ["age"])
    with pytest.raises(ValueError, match="no Feature Checks result.*rerun feature_checks"):
        _check_signed_after("r001", [], signing, "")


def test_version_holds_the_contract_files_and_names_no_run(registered_card: Registered) -> None:
    """The version holds exactly the contract's files, each listed in its record with its
    SHA-256, the record its keys in order; the bundle, the drift reference and the findings are
    the run's byte for byte, and no file but `decisions.json` names the run."""
    env, record = registered_card.env, registered_card.record
    folder = _version_folder(env, record)
    run_folder = _run_folder(env, registered_card.cfg, registered_card.run)
    bundle = {f"bundle/{path.name}" for path in (run_folder / "bundle").iterdir()}
    found = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    assert found == VERSION_FILES | bundle
    assert list(record) == list(RECORD_KEYS)
    assert record["files"] == file_hashes(str(folder))
    for name in bundle:
        assert (folder / name).read_bytes() == (run_folder / name).read_bytes()
    for name in DRIFT_FILES:
        copied = folder / "drift_reference" / Path(name).name
        assert copied.read_bytes() == (run_folder / "evaluation" / name).read_bytes()
    findings = run_folder / "analysis" / "findings.parquet"
    assert (folder / "findings.parquet").read_bytes() == findings.read_bytes()
    run_number = re.compile(rb"(?<![0-9A-Za-z_])" + registered_card.run.encode() + rb"(?![0-9])")
    naming = [name for name in sorted(found - {"decisions.json"})
              if run_number.search((folder / name).read_bytes())]  # fmt: skip
    assert naming == []


def test_registered_card_is_filled_in_the_version_only(registered_card: Registered) -> None:
    """The version's card carries the sign-off, the lifecycle and the model key, as the record
    does, and names the registering framework version as its writer; the run folder's card keeps
    them empty."""
    env, record = registered_card.env, registered_card.record
    card = json.loads((_version_folder(env, record) / "model_card.json").read_text())
    lifecycle = ("model_version", "registered_at", "registered_by")
    assert card["lifecycle"] == {"state": "registered", **{key: record[key] for key in lifecycle}}
    assert card["sign_off"]["entry"] == record["log_entries"]["sign_off"]
    assert card["sign_off"]["reason"] == REASON
    model_key = {key: record[key] for key in ("use_case", "entity", "domain")}
    assert card["details"]["model_key"] == model_key
    assert card["details"]["framework_versions"]["card"] == __version__
    run_folder = _run_folder(env, registered_card.cfg, registered_card.run)
    in_run = json.loads((run_folder / "evaluation" / "model_card.json").read_text())
    filled = (in_run["sign_off"], in_run["lifecycle"], in_run["details"]["model_key"])
    assert filled == ({}, {}, None)


def test_scoring_reference_comes_from_the_run_folder(registered_card: Registered) -> None:
    """The record's scoring reference: the sources as trained, the joined feature source's
    matched share per period of the window as Training logged its counts (no target source's,
    no period after the window), the eligible rows of the window's periods as Evaluation
    counted them, the train split's mean target, and each final feature's
    shares on the test split as Evaluation's features table holds them."""
    record, cfg = registered_card.record, registered_card.cfg
    reference = record["scoring_reference"]
    run_folder = _run_folder(registered_card.env, cfg, registered_card.run)
    training = json.loads((run_folder / "training" / "training.json").read_text())
    evaluation = json.loads((run_folder / "evaluation" / "evaluation.json").read_text())
    assert reference["sources"] == training["sources"]
    window = cfg.time.observation_window
    labels = period_labels(window.first, window.last, period_spec(cfg))
    assert record["validation_period"] not in labels
    expected = _logged_matched_share(registered_card)
    assert expected and reference["matched_share"] == expected
    assert all(list(shares) == labels for shares in expected.values())
    assert reference["eligible_rows"] == {label: evaluation["eligible_rows"][label]
                                          for label in labels}  # fmt: skip
    assert reference["target_mean"] == evaluation["train_level"]
    table = pd.read_parquet(run_folder / "evaluation" / "tables" / "features.parquet")
    columns = {"null_share": "null_share_test", "unseen_share": "unseen_share_test"}
    shares = table.set_index("feature").loc[training["final_features"], list(columns.values())]
    assert reference["features"] == {
        feature: {name: None if pd.isna(row[column]) else float(row[column])
                  for name, column in columns.items()}
        for feature, row in shares.iterrows()
    }  # fmt: skip
    # a numeric has no unseen level: its share is None, never 0
    assert any(shares["unseen_share"] is None for shares in reference["features"].values())


def test_regression_run_registers(registered_regression: Registered) -> None:
    """The regression variant's run registers, with its task, its pooled headline metrics and
    no matched share: its one source is the spine, which its target is built from too."""
    record = registered_regression.record
    assert record["task"] == "regression"
    assert record["metrics"] and {row["period"] for row in record["metrics"]} == {"pooled"}
    expected = _logged_matched_share(registered_regression)
    assert record["scoring_reference"]["matched_share"] == expected == {}


def test_open_version_gives_the_registered_version(
    spark: SparkSession, registered_card: Registered
) -> None:
    """`open_version` gives the version's record, bundle and resolved config, verified, and its
    local copy exists inside the `with` block only."""
    env, record = registered_card.env, registered_card.record
    with open_version(env, spark, record["use_case"], record["model_version"]) as opened:
        folder = Path(opened.folder)
        assert (folder / "bundle").is_dir()
    assert not folder.exists()
    assert opened.record == record
    assert opened.bundle.model_hash == record["model_hash"]
    assert resolved_input_hash(opened.resolved) == record["resolved_input_hash"]


@pytest.mark.parametrize("changed", ["model", "resolved_config"])
def test_open_version_refuses_a_changed_file(
    spark: SparkSession, registered_card: Registered, tmp_path: Path, changed: str
) -> None:
    """A version whose model file or resolved config changed after registration is refused at
    open, on a copy of the shared root."""
    env, record = registered_card.env, registered_card.record
    shutil.copytree(_local(env.roots.shared), tmp_path / "shared")
    roots = env.roots.model_copy(update={"shared": f"file://{tmp_path / 'shared'}"})
    env = env.model_copy(update={"roots": roots})
    folder = _version_folder(env, record)
    path = folder / (_model_file(folder) if changed == "model" else RESOLVED_CONFIG_FILE)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="do not have the SHA-256"):
        with open_version(env, spark, record["use_case"], record["model_version"]):
            pass


def test_register_writes_a_lost_register_entry(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """With the version published and its `register` entry lost, registering the run again
    writes the entry and returns the version's record, publishing nothing new; the run folder's
    card stays as Evaluation wrote it."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    card_path = _run_folder(env, card_quick, run) / "evaluation" / "model_card.json"
    before = card_path.read_bytes()
    record = _registered_without_entry(spark, env, card_quick, run)
    assert register(card_quick, env, spark, run) == record
    assert "nothing new was published" in capsys.readouterr().out
    versions = [path.name for path in _local(registered_dir(env, record["use_case"])).iterdir()]
    assert versions == [record["model_version"]]
    assert register_entry(card_quick, env, run).model_version == record["model_version"]
    assert card_path.read_bytes() == before


def test_register_refuses_a_lost_entry_of_another_run(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path: Path,
) -> None:
    """A version holding the run's model that the log names in no entry, but trained at another
    time, is another run's or workspace's: the run is refused and no entry is written."""
    run = evaluated_card.meta["run_id"]
    env = _signed_copy(trained_env, card_quick, run, tmp_path)
    record = _registered_without_entry(spark, env, card_quick, run)
    _edit_json(_version_folder(env, record) / RECORD_FILE, trained_at="2000-01-01T00:00:00Z")
    with pytest.raises(ValueError, match="from another run or workspace"):
        register(card_quick, env, spark, run)
    assert register_entry(card_quick, env, run) is None
