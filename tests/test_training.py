"""The Training stage end to end on the unit preset (D-139, D-140): the card config and the
regression variant, each trained once per session in `conftest.py` (`lgbm`, four trials) after
EDA and Feature Checks. What a run must leave and keep: every artifact of the run folder, a model
that is the one the search judged, the train split and nothing else, the feature set in force
without a held feature, the `run` entry without periods, one `model_hash` for a repeated run, an
incomplete run after a crash, no run number for a screen that leaves no feature, and the
`autonomous` rule of `run` (`CLAUDE.md` §4.4, §4.10, §4.13).
The four families through the search are the slow test on the `dev` preset.
"""

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml
from conftest import (
    ENTITY,
    QUICK_SEARCH,
    with_evaluation,
    with_training,
    write_environment_file,
)
from pyspark.sql import SparkSession

import core_modelling.training.run as training_run
from core_modelling.artifacts import (
    STAGE_SCHEMA_VERSIONS,
    StageResult,
    read_stage,
    read_stage_meta,
)
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.audit_log import read_entries
from core_modelling.dataset import Frames
from core_modelling.eda import run_eda
from core_modelling.environment import (
    EnvironmentConfig,
    audit_log_dir,
    feature_dir,
    load_environment,
    models_dir,
)
from core_modelling.ledger import LEDGER_SCHEMA_VERSION, read_ledger
from core_modelling.model.bundle import load_bundle
from core_modelling.run import run
from core_modelling.run_artifacts import (
    ANALYSIS_COLUMNS,
    ANALYSIS_COPY_SCHEMA_VERSION,
    ANALYSIS_FILE,
    ANALYSIS_REPORTS,
    ANALYSIS_TABLES,
    DROP_REFIT_COLUMNS,
    open_run_folder,
    read_analysis_copy,
    read_run_ledger,
)
from core_modelling.runs import list_runs, show_run
from core_modelling.stage_warnings import WARNING_KEYS
from core_modelling.statistics.losses import mean_fold_loss
from core_modelling.training import run_training
from core_modelling.training.features.gate import Analysis, save_analysis

ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "trials",
    "selection",
    "oof",
    "explanation_sample",
    "calibration",
    "signoff",
    "drop_refit",
}
META_KEYS = {"run_id", "summary", "best", "search", "search_space", "metrics",
             "final_features", "sampling", "folds", "reproducible_to", "warnings",
             "timings", "judged_model", "threads", "library_versions", "pruning"}  # fmt: skip
LIBRARIES = {"flaml", "lightgbm", "xgboost", "catboost", "numpy", "scikit-learn"}
VIEWS = {"opening", "warnings", "search", "selection", "calibration", "signoff", "explanation"}
A_FEW_CANDIDATES = ["age", "income", "segment", "onboarding_channel", "tenure_months"]


@pytest.fixture(params=["trained_card", "trained_regression"])
def trained(request: pytest.FixtureRequest) -> StageResult:
    """Each config's trained run in turn."""
    return request.getfixturevalue(request.param)


@pytest.fixture(scope="module")
def env(
    trained_env: EnvironmentConfig,
    trained_card: StageResult,
    trained_regression: StageResult,
    tmp_path_factory: pytest.TempPathFactory,
) -> EnvironmentConfig:
    """The trained runs' environment on a copy of their data root, this module's own: a test
    that trains again writes there."""
    root = tmp_path_factory.mktemp("training_data")
    shutil.copytree(trained_env.roots.data, root, dirs_exist_ok=True)
    roots = trained_env.roots.model_copy(update={"data": str(root)})
    return trained_env.model_copy(update={"roots": roots})


def _run_tokens(folder: Path) -> dict[str, str]:
    """The EDA and Feature Checks run tokens a run folder's `run.json` holds, their one owner."""
    return json.loads((folder / "run.json").read_text())["analysis"]


def test_the_run_folder_holds_every_artifact(
    trained: StageResult, trained_env: EnvironmentConfig
) -> None:
    """The run folder holds `run.json`, the bundle, the per-run ledger, the `analysis/` copies of
    the final features and `training/` with its json, tables and FLAML's log, and each reads
    back; every final feature passed the `unused` rule or is protected; the listing shows the run
    as trained."""
    cfg, run_id = trained.config, trained.meta["run_id"]
    folder = Path(models_dir(trained_env, cfg, run_id))
    final = trained.meta["final_features"]
    assert (folder / "run.json").is_file()
    assert load_bundle(str(folder / "bundle")).features == final
    saved = read_run_ledger(str(folder))
    assert list(saved.columns) == list(trained.ledger.columns)
    assert saved["feature"].tolist() == trained.ledger["feature"].tolist()
    for name in ANALYSIS_TABLES:
        assert set(pd.read_parquet(folder / "analysis" / f"{name}.parquet")["feature"]) <= set(
            final
        )
    candidates = pd.read_parquet(folder / "analysis" / "ledger.parquet")["feature"]
    assert set(trained.ledger["feature"]) < set(candidates)
    meta, tables = read_stage(str(folder / "training"), "training")
    assert META_KEYS <= set(meta) and set(tables) == TABLES and set(trained.views) == VIEWS
    assert "analysis" not in meta and sorted(_run_tokens(folder)) == ["eda", "feature_checks"]
    for name in ("log.json", "resolved_config.yml", "flaml_lgbm.log"):
        assert (folder / "training" / name).is_file()
    assert meta["summary"]["family"] == meta["best"]["family"] == "lgbm"
    assert meta["summary"]["trials"] == len(tables["trials"]) == QUICK_SEARCH["max_iter"]
    assert meta["reproducible_to"] == "model" and "n_jobs" not in meta["best"]["parameters"]
    assert meta["judged_model"]["agrees"] and meta["judged_model"]["dealings"] == 1
    assert meta["threads"] >= 1 and set(meta["library_versions"]) == LIBRARIES
    assert tables["oof"]["score_in_sample"].notna().all()
    assert all(set(warning) == set(WARNING_KEYS) for warning in meta["warnings"])
    assert list(tables["drop_refit"].columns) == DROP_REFIT_COLUMNS
    assert "drop_refit" in meta["timings"]["seconds"]
    unused = tables["selection"].query("rule == 'unused'").set_index("feature")
    assert unused.loc[final, "outcome"].isin(["passed", "protected"]).all()
    step = next(entry for entry in trained.log if entry.get("step") == "selection_unused")
    assert (step["entered"], step["final"]) == (len(unused), len(final))
    listed = list_runs(cfg, ENTITY, trained_env).set_index("run").loc[run_id]
    assert listed["trained"] and listed["family"] == "lgbm" and not listed["signed_off"]
    assert meta["summary"]["model_hash"] in show_run(cfg, ENTITY, trained_env, run_id)


def test_the_run_keeps_its_analysis_versions_and_the_report_blocks(
    trained: StageResult, trained_env: EnvironmentConfig
) -> None:
    """`analysis/_analysis.json` records the versions of the copies and the two runs' tokens
    (`run.json`'s), and `read_analysis_copy` reads every copy back; the metrics carry their
    optimism note; the views hold the search's best and the calibration's train-side metrics."""
    folder = Path(models_dir(trained_env, trained.config, trained.meta["run_id"]))
    versions = json.loads((folder / "analysis" / ANALYSIS_FILE).read_text())
    assert versions == {
        "analysis_copy_schema_version": ANALYSIS_COPY_SCHEMA_VERSION,
        "eda_schema_version": STAGE_SCHEMA_VERSIONS["eda"],
        "ledger_schema_version": LEDGER_SCHEMA_VERSION,
        "runs": _run_tokens(folder),
    }
    assert set(read_analysis_copy(str(folder))) == {"ledger", *ANALYSIS_TABLES}
    note = trained.meta["metrics"]["note"]
    assert isinstance(note, str) and note
    assert "best" in trained.views["search"]
    assert "metrics" in trained.views["calibration"]


def test_an_eda_rerun_leaves_the_reports_the_run_trained_against(
    spark: SparkSession,
    trained_card: StageResult,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    tmp_path: Path,
) -> None:
    """The run's `analysis/` holds EDA's and Feature Checks' `report.html` as they were when it
    trained; EDA rerun afterwards, at other slices on a copy of the data root, writes another
    report and the run's copy stays the one it trained against (D-142 (d)). The stages take the
    config as loaded (`card_quick`), never the run's resolved one."""
    shutil.copytree(trained_env.roots.data, tmp_path, dirs_exist_ok=True)
    env = trained_env.model_copy(
        update={"roots": trained_env.roots.model_copy(update={"data": str(tmp_path)})}
    )
    cfg = card_quick
    copies = Path(models_dir(env, cfg, trained_card.meta["run_id"])) / "analysis"
    copy = {stage: (copies / name).read_bytes() for stage, name in ANALYSIS_REPORTS.items()}
    reports = {stage: Path(feature_dir(env, cfg, ENTITY, stage)) / "report.html"
               for stage in ANALYSIS_REPORTS}  # fmt: skip
    assert all(copy[stage] == reports[stage].read_bytes() for stage in ANALYSIS_REPORTS)
    run_eda(with_evaluation(cfg, slices={"top_pct": [0.5]}), ENTITY, env, spark)
    assert reports["eda"].read_bytes() != copy["eda"]
    assert (copies / ANALYSIS_REPORTS["eda"]).read_bytes() == copy["eda"]


def test_a_trained_folder_meets_the_run_contract_and_a_missing_key_is_named(
    trained: StageResult, trained_env: EnvironmentConfig, tmp_path: Path
) -> None:
    """`open_run_folder` accepts the folder Training wrote; a copy whose `training.json` lacks a
    nested key the readers use (`timings/seconds`) is refused naming that key."""
    folder = Path(models_dir(trained_env, trained.config, trained.meta["run_id"]))
    read = open_run_folder(str(folder))
    assert read.run["run_id"] == read.training["run_id"] == trained.meta["run_id"]
    copy = tmp_path / folder.name
    shutil.copytree(folder, copy)
    training_file = copy / "training" / "training.json"
    meta = json.loads(training_file.read_text())
    del meta["timings"]["seconds"]
    training_file.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="lacks the keys.*timings/seconds"):
        open_run_folder(str(copy))


def _frozen(features: list[str], name: str) -> pd.DataFrame:
    """A table with `ANALYSIS_COLUMNS[name]`, one row per feature, plus a column the copy drops."""
    columns = {column: [0] * len(features) for column in ANALYSIS_COLUMNS[name]}
    return pd.DataFrame({**columns, "feature": features, "dropped": 1})


def test_the_analysis_copy_reads_back_and_refuses_a_version_it_cannot_read(
    tmp_path: Path,
) -> None:
    """No Spark: a copy `save_analysis` wrote reads back table by table with its frozen columns
    (the final features' rows, every candidate's ledger row); a copy of another
    `analysis_copy_schema_version` or of none, a missing column and a missing `_analysis.json` are
    refused, and so is an EDA table lacking a frozen column before anything is written."""
    tables = {name: _frozen(["age", "income"], name) for name in ANALYSIS_TABLES}
    ledger = _frozen(["age", "income", "segment"], "ledger")
    reports = {stage: f"<html>{stage}</html>".encode() for stage in ANALYSIS_REPORTS}
    analysis = Analysis({"schema_version": STAGE_SCHEMA_VERSIONS["eda"]}, tables, {}, ledger,
                        {"eda": "aa", "feature_checks": "bb"}, reports)  # fmt: skip
    run_folder = tmp_path / "r001"
    run_folder.mkdir()
    save_analysis(str(run_folder / "analysis"), analysis, final=["income"])
    copy = read_analysis_copy(str(run_folder))
    pd.testing.assert_frame_equal(copy["ledger"], ledger[list(ANALYSIS_COLUMNS["ledger"])])
    assert all(copy[name]["feature"].tolist() == ["income"] for name in ANALYSIS_TABLES)
    for stage, name in ANALYSIS_REPORTS.items():
        assert (run_folder / "analysis" / name).read_bytes() == reports[stage]
    versions_file = run_folder / "analysis" / ANALYSIS_FILE
    versions = json.loads(versions_file.read_text())
    versions_file.write_text(json.dumps({**versions, "analysis_copy_schema_version": 0}))
    with pytest.raises(ValueError, match="analysis_copy_schema_version 0, this framework reads"):
        read_analysis_copy(str(run_folder))
    versions.pop("analysis_copy_schema_version")
    versions_file.write_text(json.dumps(versions))
    with pytest.raises(ValueError, match="analysis_copy_schema_version None.*train the run again"):
        read_analysis_copy(str(run_folder))
    versions_file.write_text(
        json.dumps({**versions, "analysis_copy_schema_version": ANALYSIS_COPY_SCHEMA_VERSION})
    )
    report = run_folder / "analysis" / ANALYSIS_REPORTS["eda"]
    report.unlink()
    with pytest.raises(FileNotFoundError, match=r"holds no \['eda_report.html'\].*train the run"):
        read_analysis_copy(str(run_folder))
    report.write_bytes(reports["eda"])
    cells = run_folder / "analysis" / "cells.parquet"
    pd.read_parquet(cells).drop(columns="sum_y2").to_parquet(cells)
    with pytest.raises(ValueError, match=r"lacks the columns \['sum_y2'\]"):
        read_analysis_copy(str(run_folder))
    versions_file.unlink()
    with pytest.raises(FileNotFoundError, match=rf"holds no {ANALYSIS_FILE}"):
        read_analysis_copy(str(run_folder))
    analysis.eda_tables["edges"] = tables["edges"].drop(columns="edge")
    with pytest.raises(ValueError, match=r"the edges table lacks the columns \['edge'\]"):
        save_analysis(str(tmp_path / "r002" / "analysis"), analysis, final=["income"])


def test_the_kept_model_is_the_one_the_search_judged(trained: StageResult) -> None:
    """FLAML only searches: the fold models the framework fitted at the best configuration on
    the searched list give, on the uncalibrated score and the same folds, the loss FLAML
    reported for its best trial (`judged_model`). The `oof` table holds the final list's fold
    models: the same loss when the `unused` rule dropped nothing."""
    oof, trials, judged = (
        trained.tables["oof"],
        trained.tables["trials"],
        trained.meta["judged_model"],
    )
    assert judged["agrees"]
    assert judged["fold_models_loss"] == pytest.approx(trials["fold_loss"].min(), abs=1e-9)
    unused = next(entry for entry in trained.log if entry["step"] == "selection_unused")
    if not unused["dropped"]:
        metric = trained.config.decision.metric
        own = mean_fold_loss(metric, oof["target"], oof["score_raw"], oof["cv_fold"])
        assert own == pytest.approx(judged["fold_models_loss"], abs=1e-9)
    assert json.loads(trials.loc[trials["fold_loss"].idxmin(), "configuration"]).items() <= (
        trained.meta["best"]["parameters"].items()
    )


def test_training_sees_the_feature_set_in_force_and_no_held_feature(
    trained_card: StageResult, trained_env: EnvironmentConfig
) -> None:
    """A flag holds a feature out of training until a person decides (§4.6): the features that
    entered selection are the ledger's candidates without the held ones, and the opening names
    them; the final features are among those that entered."""
    cfg = trained_card.config
    opening = next(entry for entry in trained_card.log if entry.get("step") == "feature_set")
    definition = cfg.housekeeping["data_definition_hash"]
    folder = Path(models_dir(trained_env, cfg, trained_card.meta["run_id"]))
    analysis = read_ledger(feature_dir(trained_env, cfg, ENTITY), definition, _run_tokens(folder))
    held = set(opening["held"])
    entered = set(trained_card.ledger["feature"])
    assert opening["step"] == "feature_set" and held and len(entered) == opening["features"]
    assert not held & entered and entered < set(analysis["feature"])
    assert set(trained_card.meta["final_features"]) <= entered


def test_the_run_entry_names_the_run_and_no_periods(
    trained: StageResult, trained_env: EnvironmentConfig
) -> None:
    """A Training run never blocks moving the validation period (D-088): its `run` entry holds
    the run number and no periods."""
    entries = read_entries(audit_log_dir(trained_env, trained.config, ENTITY))
    runs = [entry for entry in entries if entry.stage == "training"]
    assert [(entry.op, entry.run_id) for entry in runs] == [("run", trained.meta["run_id"])]
    assert runs[0].periods is None


def test_a_second_run_repeats_the_model_and_reads_train_only(
    spark: SparkSession,
    env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    trained_card: StageResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rerun under the same config, data and seed gives the same model and recipe hashes
    under the next run number (§4.10), and the one set of frames Training asks for is the train
    split alone: no test or validation row reaches it (§4.4)."""
    asked: list[tuple[str, Frames]] = []
    build_frames = training_run.build_frames

    def recording(*arguments: object, **keywords: object) -> Frames:
        """`build_frames`, recording the stage asked for and the frames returned."""
        frames = build_frames(*arguments, **keywords)
        asked.append((arguments[4], frames))
        return frames

    monkeypatch.setattr(training_run, "build_frames", recording)
    again = run_training(card_quick, ENTITY, env, spark)
    first, second = trained_card.meta["summary"], again.meta["summary"]
    assert again.meta["run_id"] != trained_card.meta["run_id"]
    for key in ("model_hash", "recipe_hash", "feature_signature", "oof_log_loss"):
        assert second[key] == first[key]
    assert again.tables["trials"]["configuration"].equals(
        trained_card.tables["trials"]["configuration"]
    )
    ((stage, frames),) = asked
    assert stage == "training" and frames.snapshot is None and frames.rows is None
    assert set(frames.train["split"]) == {"train"}
    assert len(frames.train) == len(again.tables["oof"])


def test_the_judged_model_check_runs_at_two_dealings(
    spark: SparkSession, env: EnvironmentConfig, card_quick: UseCaseConfig
) -> None:
    """With `fold_repeats: 2` FLAML averages each trial over both dealings, and the run fits
    the second dealing's fold models too, so `training.json` records the check over both."""
    trained = run_training(with_training(card_quick, fold_repeats=2), ENTITY, env, spark)
    judged = trained.meta["judged_model"]
    assert judged["dealings"] == 2 and judged["agrees"]
    assert judged["fold_models_loss"] == pytest.approx(judged["search_loss"], abs=1e-9)


def test_a_crash_after_the_number_is_reserved_leaves_an_incomplete_run(
    spark: SparkSession,
    env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run that fails after `create_run` keeps its folder and number, is listed as not
    trained and writes no `run` entry: `training/` is the commit marker (D-136)."""
    before = read_entries(audit_log_dir(env, card_quick, ENTITY))
    known = list_runs(card_quick, ENTITY, env)["run"].tolist()

    def failing(*arguments: object) -> None:
        """A step that crashes."""
        raise RuntimeError("the machine went away")

    monkeypatch.setattr(training_run, "finish_selection", failing)
    with pytest.raises(RuntimeError, match="the machine went away"):
        run_training(card_quick, ENTITY, env, spark)
    listed = list_runs(card_quick, ENTITY, env).set_index("run")
    (crashed,) = listed.index.difference(known)  # the one run this test's call reserved
    folder = Path(models_dir(env, card_quick, crashed))
    assert not listed.loc[crashed, "trained"] and (folder / "run.json").is_file()
    assert not (folder / "training").exists()
    assert read_entries(audit_log_dir(env, card_quick, ENTITY)) == before


def test_a_screen_that_leaves_no_feature_takes_no_run_number(
    spark: SparkSession, env: EnvironmentConfig, card_quick: UseCaseConfig
) -> None:
    """The cluster rule and the floor fit no model, so they run before `create_run`: a floor
    that leaves no feature refuses, naming itself, and leaves no run folder and no `run`
    entry behind."""
    cfg = with_training(card_quick, selection={"floor_z": 50.0})
    folders = sorted(Path(models_dir(env, cfg)).iterdir())
    before = read_entries(audit_log_dir(env, cfg, ENTITY))
    with pytest.raises(ValueError, match="the floor rule left no feature"):
        run_training(cfg, ENTITY, env, spark)
    assert sorted(Path(models_dir(env, cfg)).iterdir()) == folders
    assert read_entries(audit_log_dir(env, cfg, ENTITY)) == before


def _config_file(folder: Path, level: str, **training: object) -> Path:
    """The card config as a file at an automation level, built in memory from a few candidates
    with `QUICK_SEARCH` and no selection rule (five features need none); `training` changes
    fields of its training section."""
    raw = yaml.safe_load((ROOT / "tests/conf/cc_acquisition.yml").read_text())
    raw["automation_level"] = level
    raw["data"]["model_input"] = None
    raw["features"]["candidates"]["include"] = A_FEW_CANDIDATES
    unselected = {"cluster": False, "floor_z": None, "prune": False}
    raw["training"].update({**QUICK_SEARCH, "selection": unselected, **training})
    path = folder / f"{level}.yml"
    path.write_text(yaml.safe_dump(raw))
    return path


def test_run_adds_the_missing_stages_at_autonomous_and_training_alone_refuses(
    spark: SparkSession, tmp_path: Path, unit_output: tuple[str, dict]
) -> None:
    """No model without data knowledge (§4.13, D-132): on a root where neither stage has run,
    `run_training` refuses at both levels naming `run`, `run --stages training` refuses at
    `assisted`, and at `autonomous` it runs EDA, then Feature Checks, then Training."""
    env_file = str(write_environment_file(unit_output[0], tmp_path))
    env = load_environment(env_file)
    for level in ("assisted", "autonomous"):
        with pytest.raises(FileNotFoundError, match="needs the artifacts of eda and feature_ch"):
            run_training(load_config(_config_file(tmp_path, level)), ENTITY, env, spark)
    with pytest.raises(FileNotFoundError, match="run --stages eda feature_checks training"):
        run(_config_file(tmp_path, "assisted"), env_path=env_file, stages=["training"])
    out = run(_config_file(tmp_path, "autonomous"), env_path=env_file, stages=["training"])
    paths = out[ENTITY]["training"]["cc_acquisition"]
    meta = json.loads(Path(paths["training.json"]).read_text())
    tokens = _run_tokens(Path(paths["training.json"]).parents[1])
    assert meta["run_id"] == "r001" and sorted(tokens) == ["eda", "feature_checks"]
    assert 0 < len(meta["final_features"]) <= len(A_FEW_CANDIDATES)


@pytest.fixture(scope="module")
def unit_env_file(unit_output: tuple[str, dict], tmp_path_factory: pytest.TempPathFactory) -> str:
    """An environment file on the unit preset with a data root of its own, shared by the
    family runs below: the first of them runs EDA and Feature Checks (`autonomous`), the others
    find them."""
    return str(write_environment_file(unit_output[0], tmp_path_factory.mktemp("unit_family_env")))


@pytest.mark.parametrize("family", ["xgboost", "xgb_limitdepth", "catboost"])
def test_xgboost_and_catboost_complete_the_stage_on_the_unit_preset(
    family: str, spark: SparkSession, unit_env_file: str, tmp_path: Path
) -> None:
    """The five-feature run (no selection rule) with two trials and two folds of each family the
    default suite otherwise leaves to the slow test: the run completes, so the bundle round trip
    inside it passed; its bundle loads with the family and the final features, and the model
    the search judged is the one kept."""
    path = _config_file(tmp_path, "autonomous", estimator_list=[family], max_iter=2, folds=2)
    out = run(path, env_path=unit_env_file, stages=["training"], entity=ENTITY)
    folder = Path(out[ENTITY]["training"]["cc_acquisition"]["folder"])
    meta = read_stage_meta(str(folder), "training")
    bundle = load_bundle(str(folder.parent / "bundle"))
    assert meta["best"]["family"] == bundle.family == family
    assert bundle.features == meta["final_features"] and meta["final_features"]
    assert set(bundle.features) <= set(A_FEW_CANDIDATES)
    assert meta["judged_model"]["agrees"] and len(meta["search"]) == 1


@pytest.fixture(scope="module")
def family_env_file(dev_output: tuple[str, dict], tmp_path_factory: pytest.TempPathFactory) -> str:
    """An environment file on the dev preset with a data root of its own. The family runs read
    the sources directly; under `dev_env_file` they would meet `dev_analysis`'s EDA, which read the
    model input, and Training refuses artifacts read from other data."""
    return str(write_environment_file(dev_output[0], tmp_path_factory.mktemp("family_env")))


@pytest.mark.slow
@pytest.mark.parametrize("family", ["lgbm", "xgboost", "xgb_limitdepth", "catboost"])
def test_every_family_trains_end_to_end_on_dev(
    family: str, spark: SparkSession, family_env_file: str, tmp_path: Path
) -> None:
    """Each family alone through the whole stage on the `dev` preset, on every candidate in
    force (no selection rule, so the declared categoricals and the constrained numeric stay):
    its search, the framework's own fits, and inside the run the bundle's round trip and the
    constraint's sweep on the reloaded model. The kept model is the one its search judged
    (XGBoost's margins are float32, hence the tolerance). The first case runs EDA and Feature
    Checks (`autonomous`); the others find them."""
    raw = yaml.safe_load((ROOT / "tests/conf/cc_acquisition.yml").read_text())
    raw["automation_level"] = "autonomous"
    raw["data"]["model_input"] = None
    raw["training"].update(
        estimator_list=[family], max_iter=3, monotone={"age": "increasing"},
        selection={"cluster": False, "floor_z": None, "prune": False},
    )  # fmt: skip
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(raw))
    out = run(path, env_path=family_env_file, stages=["training"], entity=ENTITY)
    meta, tables = read_stage(out[ENTITY]["training"]["cc_acquisition"]["folder"], "training")
    oof, trials = tables["oof"], tables["trials"]
    assert meta["best"]["family"] == family and len(trials) == 3
    assert {"age", "segment"} <= set(meta["final_features"])
    own = mean_fold_loss("log_loss", oof["target"], oof["score_raw"], oof["cv_fold"])
    assert own == pytest.approx(trials["fold_loss"].min(), abs=1e-8)
