"""The runs of a use case without Spark: the run number, the exclusive run folder and `run.json`,
`find_run`'s rule (another minor version passed over, a patch version taken), `list_runs`'
states, the sign-off and the CLI's `runs`, `show-run` and
`decide --sign-off`. Run folders are built by hand in a `tmp_path`-rooted environment."""

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from core_modelling import __version__, runs
from core_modelling.__main__ import main
from core_modelling.artifacts import write_json
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.audit_log import record_register, record_stage_entry, resolve_config
from core_modelling.config.identities import HASH_VERSION, feature_signature, signed_features
from core_modelling.environment import EnvironmentConfig, audit_log_dir, models_dir
from core_modelling.evaluation.compare import _check_runs
from core_modelling.model.bundle import MANIFEST_SCHEMA_VERSION
from core_modelling.model.encoder import ENCODER_SCHEMA_VERSION
from core_modelling.runs import (
    _canonical_run,
    create_run,
    find_run,
    list_runs,
    next_run_id,
    read_run,
    show_run,
    sign_off,
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "tests/conf/cc_acquisition.yml"
ENTITY = "entity_a"
FEATURES = ["age", "income"]
ANALYSIS = {"eda": "a1b2c3", "feature_checks": "d4e5f6"}
SOURCES = ["retail_mart", "retail_fs_extract", "retail_holdings", "retail_acquisition_input"]


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    """The example config copied next to the test's data root."""
    return Path(shutil.copy(EXAMPLE, tmp_path / "cc_acquisition.yml"))


@pytest.fixture
def env_path(tmp_path: Path) -> Path:
    """An environment file whose data root is the test folder, mapping the config's sources
    (never read: `run.json` records only where they are)."""
    sources = {name: {"format": "parquet", "path": str(tmp_path / name)} for name in SOURCES}
    content = {"schema_version": 1, "entity": ENTITY, "roots": {"data": str(tmp_path)},
               "sources": sources}  # fmt: skip
    path = tmp_path / "environment.yml"
    path.write_text(yaml.safe_dump(content))
    return path


@pytest.fixture
def env(env_path: Path) -> EnvironmentConfig:
    """The same environment as `env_path`, as a model."""
    return EnvironmentConfig.model_validate(yaml.safe_load(env_path.read_text()))


@pytest.fixture
def cfg(config_path: Path) -> UseCaseConfig:
    """The copied example config, loaded."""
    return load_config(config_path)


@pytest.fixture
def resolved(cfg: UseCaseConfig, env: EnvironmentConfig) -> UseCaseConfig:
    """The example config resolved (an empty log)."""
    return resolve_config(cfg, env)


def _new_run(env: EnvironmentConfig, resolved: UseCaseConfig) -> str:
    """A new run reserved through `create_run`."""
    return create_run(env, resolved, ANALYSIS)


def _train(
    env: EnvironmentConfig,
    cfg: UseCaseConfig,
    run: str,
    features: list[str] = FEATURES,
    manifest: dict | None = None,
    *,
    kinds: dict[str, dict] | None = None,
    monotone: dict[str, str] | None = None,
    parameters: dict | None = None,
) -> Path:
    """Mark a run trained by hand: `training/training.json` with a summary, and the bundle's
    `bundle.json` with the final list, its encoder (numeric features, a feature's entry in
    `kinds` replacing its defaults) and its recipe's monotone directions and parameters, and the
    manifest with their signature and the current versions, each replaced by `manifest`'s."""
    folder = Path(models_dir(env, cfg, run))
    (folder / "training").mkdir(parents=True)
    (folder / "bundle").mkdir()
    summary = {"family": "lgbm", "features": len(features)}
    (folder / "training" / "training.json").write_text(json.dumps({"summary": summary}))
    kinds = kinds or {}
    entries = [{"name": name, "kind": "numeric", "raw_type": "number", **kinds.get(name, {})}
               for name in features]  # fmt: skip
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "codes", "features": entries}
    recipe = {"parameters": parameters or {"num_leaves": 31}, "monotone": monotone or {}}
    signature = feature_signature(signed_features(encoder, recipe["monotone"]))
    manifest = {"manifest_schema_version": MANIFEST_SCHEMA_VERSION, "feature_signature": signature,
                "hash_version": HASH_VERSION} | (manifest or {})  # fmt: skip
    content = {"features": features, "encoder": encoder, "recipe": recipe}
    (folder / "bundle" / "manifest.json").write_text(json.dumps(manifest))
    (folder / "bundle" / "bundle.json").write_text(json.dumps(content))
    return folder


def _hand_run(env: EnvironmentConfig, cfg: UseCaseConfig, run: str, **changes: object) -> None:
    """A run folder whose `run.json` is r001's with `changes`."""
    record = {**read_run(env, cfg, "r001"), "run_id": run, **changes}
    folder = Path(models_dir(env, cfg, run))
    folder.mkdir()
    (folder / "run.json").write_text(json.dumps(record))


def test_run_numbers_are_normalised() -> None:
    """`r7`, `7`, `R007` and `r007` are one run; `r1000` stays; anything else is refused."""
    assert {_canonical_run(text) for text in ("r7", "7", "R007", "r007", " r7 ")} == {"r007"}
    assert _canonical_run("r1000") == "r1000"
    for text in ("x7", "", "r", "r0", "r7a"):
        with pytest.raises(ValueError, match="is not a run number"):
            _canonical_run(text)


def test_next_number_counts_the_folders_and_the_log(tmp_path: Path) -> None:
    """`r001` on nothing; else one above the highest folder, in any case, or run the log names."""
    assert next_run_id(str(tmp_path / "missing"), []) == "r001"
    (tmp_path / "r002").mkdir()
    (tmp_path / "notes").mkdir()
    assert next_run_id(str(tmp_path), []) == "r003"
    assert next_run_id(str(tmp_path), ["r005"]) == "r006"
    (tmp_path / "R009").mkdir()
    assert next_run_id(str(tmp_path), ["r005"]) == "r010"


def test_create_run_counts_the_run_numbers_a_newer_entry_names(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """An entry a newer framework version wrote (another `log_schema_version`, an unknown field)
    does not stop `create_run`, and the run number it names is never given again; an entry file
    that is not JSON still fails, naming it."""
    record_stage_entry(cfg, env, stage="training", op="run", run_id="r001", reason="t")
    log = Path(audit_log_dir(env, cfg))
    newer = {**json.loads((log / "0001.json").read_text()), "seq": 2, "run_id": "r005",
             "log_schema_version": 2, "field_of_a_newer_version": 1}  # fmt: skip
    (log / "0002.json").write_text(json.dumps(newer))
    assert _new_run(env, resolved) == "r006"
    (log / "0003.json").write_text('{"seq": 3, "run_')
    with pytest.raises(ValueError, match=r"0003.json is not valid JSON"):
        _new_run(env, resolved)


def test_a_number_taken_between_the_count_and_the_create_moves_on(
    env: EnvironmentConfig, resolved: UseCaseConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another writer creates the counted folder first: the run takes the next number and
    writes nothing into the other's folder; a number that stays taken fails after a few tries."""
    count = runs.next_run_id

    def clash(folder: str, run_ids: list[str]) -> str:
        """The real count, whose folder another writer then takes, once."""
        run = count(folder, run_ids)
        monkeypatch.setattr(runs, "next_run_id", count)
        Path(folder, run).mkdir()
        return run

    monkeypatch.setattr(runs, "next_run_id", clash)
    assert _new_run(env, resolved) == "r002"
    assert not any(Path(models_dir(env, resolved, "r001")).iterdir())
    monkeypatch.setattr(runs, "next_run_id", lambda folder, run_ids: "r001")
    with pytest.raises(RuntimeError, match="5 run numbers in a row were taken"):
        _new_run(env, resolved)


def test_a_deleted_folders_number_is_not_given_again(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """Training's `run` entry names r001, so after its folder is deleted the next run is r002."""
    assert _new_run(env, resolved) == "r001"
    record_stage_entry(cfg, env, stage="training", op="run", run_id="r001", reason="t")
    shutil.rmtree(models_dir(env, resolved, "r001"))
    assert _new_run(env, resolved) == "r002"


def test_run_json_is_written_once_from_the_resolved_config(
    env: EnvironmentConfig, resolved: UseCaseConfig
) -> None:
    """`run.json` holds the spec's keys, filled from the resolved config, and cannot be written
    twice; an `analysis` without exactly EDA's and Feature Checks' tokens is refused before a
    number is taken."""
    run = _new_run(env, resolved)
    record = read_run(env, resolved, "1")
    assert list(record) == list(runs.RUN_KEYS) and record["run_id"] == run == "r001"
    assert record["analysis"] == ANALYSIS and record["entity"] == ENTITY
    assert record["resolved_input_hash"] == resolved.housekeeping["resolved_input_hash"]
    with pytest.raises(FileExistsError):
        write_json(record, Path(models_dir(env, resolved, run, "run.json")), exclusive=True)
    with pytest.raises(ValueError, match=r"analysis holds \['eda'\]"):
        create_run(env, resolved, {"eda": "a1"})
    with pytest.raises(FileNotFoundError, match="no run r009"):
        read_run(env, resolved, "r9")
    assert sorted(p.name for p in Path(models_dir(env, resolved)).iterdir()) == ["r001"]


def test_incomplete_crashed_and_truncated_runs(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """No runs give the fixed columns; a run without `training/` lists with its states false; a
    folder without `run.json` is described as a crash; a truncated stage json fails naming its
    file."""
    columns = runs.FIXED_COLUMNS + runs.STATE_COLUMNS + [runs.REGISTERED, runs.UNREADABLE]
    assert list(list_runs(cfg, env).columns) == columns
    _new_run(env, resolved)
    (row,) = list_runs(cfg, env).to_dict("records")
    assert row["run"] == "r001" and not (row["trained"] or row["evaluated"] or row["signed_off"])
    assert "not trained (incomplete)" in show_run(cfg, env, "r1")
    Path(models_dir(env, cfg, "r002")).mkdir()
    listed = list_runs(cfg, env).set_index("run")[runs.UNREADABLE]
    assert listed.to_dict() == {"r002": runs.CRASHED, "r001": ""}
    with pytest.raises(FileNotFoundError, match="the run crashed before it was written"):
        show_run(cfg, env, "r2")
    with pytest.raises(ValueError, match="r002: no run.json: the run crashed"):
        find_run(env, resolved)
    shutil.rmtree(models_dir(env, cfg, "r002"))
    _train(env, cfg, "r001")
    Path(models_dir(env, cfg, "r001", "training", "training.json")).write_text('{"summ')
    with pytest.raises(ValueError, match=r"training/training.json is not valid JSON"):
        list_runs(cfg, env)


def test_find_run_takes_the_latest_matching_trained_run(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """r001 matches; r002 has other training settings, r003 is not trained, r004 is of another
    data definition: the latest match is r001, and a named run must be of the data definition
    and trained."""
    with pytest.raises(ValueError, match="latest runs: none. Run Training first"):
        find_run(env, resolved)
    _train(env, cfg, _new_run(env, resolved))
    _hand_run(env, cfg, "r002", training_settings_digest="other")
    _train(env, cfg, "r002")
    _hand_run(env, cfg, "r003")
    _hand_run(env, cfg, "r004", data_definition_hash="e" * 64)
    _train(env, cfg, "r004")
    assert find_run(env, resolved)[0] == "r001"
    assert find_run(env, resolved, run="2")[0] == "r002"
    with pytest.raises(ValueError, match="r004 was trained for data definition eeeeeeeeeeee"):
        find_run(env, resolved, run="r4")
    with pytest.raises(ValueError, match="r003 is incomplete"):
        find_run(env, resolved, run="r3")
    shutil.rmtree(models_dir(env, cfg, "r001"))
    with pytest.raises(ValueError, match="r004: data definition eeeeeeeeeeee") as refusal:
        find_run(env, resolved)
    assert "r003: not trained" in str(refusal.value)
    assert "other training settings" in str(refusal.value)


def test_an_older_run_taken_names_the_newer_runs_passed_over(
    env: EnvironmentConfig,
    cfg: UseCaseConfig,
    resolved: UseCaseConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """The newest run matching prints nothing; an older one taken returns and prints the newer
    runs passed over, each with why; a named run passes over none."""
    _train(env, cfg, _new_run(env, resolved))
    capsys.readouterr()
    assert find_run(env, resolved)[0] == "r001"
    assert capsys.readouterr().out == ""
    _hand_run(env, cfg, "r002", training_settings_digest="other")
    _train(env, cfg, "r002")
    _hand_run(env, cfg, "r003")
    run, passed = find_run(env, resolved)
    assert run == "r001"
    assert passed == ["r003: not trained (no training/)", "r002: other training settings"]
    assert find_run(env, resolved, run="r2")[1] == []
    printed = capsys.readouterr().out
    assert printed.startswith("find_run: took r001, not the newest run; passed over ")
    assert "r003: not trained (no training/); r002: other training settings" in printed


def test_an_unreadable_run_json_is_listed_and_passed_over(
    env: EnvironmentConfig,
    cfg: UseCaseConfig,
    resolved: UseCaseConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """A truncated `run.json` and one of another `run_schema_version` stop neither `list_runs`,
    which marks each unreadable with why, nor `find_run`, which passes over each with why;
    opening either still fails."""
    _train(env, cfg, _new_run(env, resolved))
    later = runs.RUN_SCHEMA_VERSION + 1
    _hand_run(env, cfg, "r002", run_schema_version=later)
    Path(models_dir(env, cfg, "r003")).mkdir()
    Path(models_dir(env, cfg, "r003", "run.json")).write_text('{"run_id": "r0')
    listed = list_runs(cfg, env).set_index("run")[runs.UNREADABLE]
    assert listed.index.tolist() == ["r003", "r002", "r001"]
    assert listed["r003"].startswith("run.json is not valid JSON")
    assert (listed["r002"], listed["r001"]) == (f"run_schema_version {later}", "")
    capsys.readouterr()
    assert find_run(env, resolved)[0] == "r001"
    printed = capsys.readouterr().out
    assert "r003: run.json is not valid JSON" in printed
    assert f"r002: run_schema_version {later}" in printed
    with pytest.raises(ValueError, match=r"r003: run.json is not valid JSON"):
        show_run(cfg, env, "r3")
    with pytest.raises(ValueError, match=f"r002: run_schema_version {later}; this version"):
        find_run(env, resolved, run="r2")
    shutil.rmtree(models_dir(env, cfg, "r001"))
    with pytest.raises(ValueError, match="r003: run.json is not valid JSON"):
        find_run(env, resolved)


def test_a_named_run_of_another_split_or_other_sources_is_refused(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """r002 was trained under another client split and r003 from sources now mapped elsewhere:
    named, each is refused; by default the latest match, r001, is taken, and once it is gone
    the refusal names r003's moved sources."""
    _train(env, cfg, _new_run(env, resolved))
    settings = read_run(env, cfg, "r001")["training_settings"]
    other = {**settings["data.split"], "seed": settings["data.split"]["seed"] + 1}
    _hand_run(
        env,
        cfg,
        "r002",
        training_settings={**settings, "data.split": other},
        training_settings_digest="digest of the other split",
    )
    _train(env, cfg, "r002")
    _hand_run(env, cfg, "r003", sources_digest="moved")
    _train(env, cfg, "r003")
    with pytest.raises(ValueError, match="r002 was trained with the client split"):
        find_run(env, resolved, run="r2")
    with pytest.raises(ValueError, match="r003 was trained from sources the environment now"):
        find_run(env, resolved, run="r3")
    assert find_run(env, resolved)[0] == "r001"
    shutil.rmtree(models_dir(env, cfg, "r001"))
    with pytest.raises(ValueError, match="r003: trained from sources the environment now maps"):
        find_run(env, resolved)


def test_a_run_of_another_minor_version_is_passed_over_and_refused(
    env: EnvironmentConfig,
    cfg: UseCaseConfig,
    resolved: UseCaseConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """r003, trained by another minor version, is passed over with why and refused by name, by
    Evaluation and by `compare_runs`, yet still listed; r002, of another patch version only, is
    taken."""
    major, minor, patch = __version__.split(".")
    other_minor, other_patch = f"{major}.{int(minor) + 1}.0", f"{major}.{minor}.{int(patch) + 1}"
    _train(env, cfg, _new_run(env, resolved))
    _hand_run(env, cfg, "r002", framework_version=other_patch)
    _train(env, cfg, "r002")
    _hand_run(env, cfg, "r003", framework_version=other_minor)
    _train(env, cfg, "r003")
    capsys.readouterr()
    assert find_run(env, resolved) == ("r002", [f"r003: trained by framework {other_minor}"])
    assert f"r003: trained by framework {other_minor}" in capsys.readouterr().out
    assert find_run(env, resolved, run="r2")[0] == "r002"
    refusal = (
        f"run r003 was trained by framework {other_minor}, this is {__version__}: a run is "
        "{} by the version that trained it (the same major and minor number); train it again "
        "with this one"
    )
    with pytest.raises(ValueError, match=re.escape(refusal.format("evaluated"))):
        find_run(env, resolved, run="r3")
    with pytest.raises(ValueError, match=re.escape(refusal.format("compared"))):
        _check_runs(cfg, env, "r001", "r3")
    assert list_runs(cfg, env)["run"].tolist() == ["r003", "r002", "r001"]
    assert f"framework_version: {other_minor}" in show_run(cfg, env, "r3")


def test_a_sign_off_covers_the_runs_of_its_feature_list(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """`sign_off` writes the run, the list and its signature; `list_runs` then shows that run and
    a later one with the same list signed off, not one with another list."""
    for features in (FEATURES, FEATURES, ["age"]):
        _train(env, cfg, _new_run(env, resolved), features)
    _new_run(env, resolved)
    with pytest.raises(ValueError, match="r004 is incomplete"):
        sign_off(cfg, env, "r4", "defensible")
    entry = sign_off(cfg, env, "r1", "each defensible")
    assert (entry.op, entry.by.kind, entry.stage) == ("sign_off", "person", "sign_off")
    assert (entry.run_id, entry.features) == ("r001", FEATURES)
    numeric = [
        {"name": name, "kind": "numeric", "levels": None, "monotone": None} for name in FEATURES
    ]
    assert [feature.model_dump() for feature in entry.signed_features] == numeric
    assert entry.signature == feature_signature(numeric)
    table = list_runs(cfg, env)
    signed = dict(zip(table["run"], table["signed_off"], strict=True))
    assert signed == {"r004": False, "r003": False, "r002": True, "r001": True}
    assert table.columns[4:6].tolist() == ["family", "features"]
    assert "signed off: yes, entry 1" in show_run(cfg, env, "r2")


def test_a_sign_off_covers_a_retrain_that_changes_only_hyperparameters(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """A retrain with other hyperparameters stays covered (`signing_entry`, `list_runs`); the same
    names with another kind, another level order or another direction each need a new
    sign-off."""
    tier = {"kind": "ordered", "levels": ["low", "mid", "high"], "raw_type": "text"}
    flipped = {**tier, "levels": tier["levels"][::-1]}
    up, down = {"income": "increasing"}, {"income": "decreasing"}
    variants = [
        {"kinds": {"age": tier}, "monotone": up},
        {"kinds": {"age": tier}, "monotone": up, "parameters": {"num_leaves": 63}},
        {"monotone": up},  # age numeric
        {"kinds": {"age": flipped}, "monotone": up},
        {"kinds": {"age": tier}, "monotone": down},
    ]
    for variant in variants:
        _train(env, cfg, _new_run(env, resolved), **variant)
    sign_off(cfg, env, "r1", "each defensible")
    covered = {run: runs.signing_entry(cfg, env, run) is not None for run in
               ("r001", "r002", "r003", "r004", "r005")}  # fmt: skip
    assert covered == {"r001": True, "r002": True, "r003": False, "r004": False, "r005": False}
    table = list_runs(cfg, env)
    assert dict(zip(table["run"], table["signed_off"], strict=True)) == covered


def test_a_sign_off_refuses_a_manifest_that_does_not_name_its_list(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """A manifest whose signature is not the list's is refused; one without a signature too, by
    `sign_off`, and `list_runs` lists that run as not signed off with why, without stopping the
    listing; one of another hash version is refused naming the version, not as a changed
    bundle."""
    _train(env, cfg, _new_run(env, resolved), ["zzz"], {"feature_signature": "sig1"})
    with pytest.raises(ValueError, match="is not the signature of bundle.json's features"):
        sign_off(cfg, env, "r1", "looks fine")
    _train(env, cfg, _new_run(env, resolved), FEATURES, {"feature_signature": None})
    lacks = "lacks bundle.json's encoder or recipe, or the manifest's feature_signature"
    with pytest.raises(ValueError, match=lacks):
        sign_off(cfg, env, "r2", "looks fine")
    listed = list_runs(cfg, env).set_index("run")
    assert not listed.loc["r002", "signed_off"] and listed.loc["r002", "trained"]
    assert lacks in listed.loc["r002", runs.UNREADABLE]
    _train(env, cfg, _new_run(env, resolved), FEATURES, {"hash_version": HASH_VERSION + 1})
    with pytest.raises(ValueError, match=f"computed under hash_version {HASH_VERSION + 1}"):
        sign_off(cfg, env, "r3", "looks fine")
    _train(env, cfg, _new_run(env, resolved), FEATURES, {"manifest_schema_version": 1})
    with pytest.raises(ValueError, match="manifest_schema_version is 1, this version reads"):
        sign_off(cfg, env, "r4", "looks fine")
    (_train(env, cfg, _new_run(env, resolved)) / "bundle" / "manifest.json").unlink()
    with pytest.raises(ValueError, match="has no manifest.json: the bundle is incomplete"):
        sign_off(cfg, env, "r5", "looks fine")


def test_list_runs_and_show_run_name_the_registered_version(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """A run with a `register` entry shows its version in `registered` and in `show_run`; a run
    without one shows "" and "no". A run of another entity is refused by name, and not listed."""
    for _ in range(2):
        _train(env, cfg, _new_run(env, resolved))
    record_register(cfg, env, "r001", "v001", "a" * 64)
    table = list_runs(cfg, env)
    assert dict(zip(table["run"], table["registered"], strict=True)) == {"r002": "", "r001": "v001"}
    assert "registered: v001, entry 1 by " in show_run(cfg, env, "r1")
    assert "registered: no" in show_run(cfg, env, "r2")
    assert runs.register_entry(cfg, env, "r1").version == "v001"
    assert runs.register_entry(cfg, env, "r2") is None
    _hand_run(env, cfg, "r003", entity="entity_b")
    with pytest.raises(ValueError, match="r003 was trained on entity 'entity_b', the config is"):
        runs.register_entry(cfg, env, "r3")
    assert "r003" not in list_runs(cfg, env)["run"].tolist()


def test_summary_keys_both_stages_hold_are_prefixed(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """A key in both summaries gets its stage's prefix; the others keep their names."""
    folder = _train(env, cfg, _new_run(env, resolved))
    (folder / "evaluation").mkdir()
    summary = {"features": 2, "roc_auc": 0.81}
    (folder / "evaluation" / "evaluation.json").write_text(json.dumps({"summary": summary}))
    (row,) = list_runs(cfg, env).to_dict("records")
    assert row["training_features"] == row["evaluation_features"] == 2
    assert row["family"] == "lgbm" and row["roc_auc"] == 0.81 and row["evaluated"]


def test_cli_lists_shows_and_signs_off(
    config_path: Path,
    env_path: Path,
    env: EnvironmentConfig,
    cfg: UseCaseConfig,
    resolved: UseCaseConfig,
    capsys: pytest.CaptureFixture,
) -> None:
    """`runs`, `show-run` and `decide --sign-off` print what the functions return, the sign-off
    its list first; a sign-off without `--run`, or with a decision's operand, is refused."""
    common = [str(config_path), "--env", str(env_path)]
    main(["runs", *common])
    assert capsys.readouterr().out.startswith("no runs at ")
    _train(env, cfg, _new_run(env, resolved))
    main(["runs", *common])
    assert "r001" in capsys.readouterr().out
    main(["decide", *common, "--sign-off", "--run", "r1", "--reason", "each defensible"])
    *_, shown, written = capsys.readouterr().out.splitlines()
    assert shown.startswith("signed off r001: 2 features, signature ")
    assert shown.endswith(": age, income")
    assert written.startswith("entry 1: sign_off of r001 by ")
    main(["show-run", *common, "--run", "1"])
    assert "signed off: yes, entry 1" in capsys.readouterr().out
    for extra in ([], ["--run", "r1", "--revert-to", "0"], ["--run", "r1", "--evidence", "x"]):
        with pytest.raises(SystemExit):
            main(["decide", *common, "--sign-off", "--reason", "r", *extra])
    with pytest.raises(SystemExit):
        main(["decide", *common, "--run", "r1", "--reason", "r", "--keep", "age"])


def test_compare_runs_reads_run_json_first_and_refuses_runs_that_are_not_comparable(
    env: EnvironmentConfig, cfg: UseCaseConfig, resolved: UseCaseConfig
) -> None:
    """From `run.json` alone, before any scores are read (the comparison's own checks, built here
    on hand-made runs): a run of another entity, two runs of two data definitions and two runs of
    another data definition than the config's are each refused, naming what differs."""
    _new_run(env, resolved)
    other = "f" * 64
    _hand_run(env, cfg, "r002", entity="entity_b")
    _hand_run(env, cfg, "r003", data_definition_hash=other)
    _hand_run(env, cfg, "r004", data_definition_hash=other)
    with pytest.raises(ValueError, match=r"the runs \['r002'\] were trained on another entity"):
        _check_runs(cfg, env, "r001", "r2")
    with pytest.raises(ValueError, match="run r001 is of data definition .* of .*never compared"):
        _check_runs(cfg, env, "r1", "r003")
    with pytest.raises(ValueError, match="pass the config the runs were trained with"):
        _check_runs(cfg, env, "r003", "r004")
