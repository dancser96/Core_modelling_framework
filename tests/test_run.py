"""`run` and the CLI (D-024): the Target Factory stage through `python -m core_modelling run`,
every stage on the two example configs at once (one model input, then EDA, Feature Checks,
Training and Evaluation per config), then one of the two runs signed off, registered and scored by
Inference, the refusals before anything runs, and the guided notebooks calling only the Public
API."""

import json
import re
from pathlib import Path

import pytest
import yaml
from conftest import QUICK_INTERVALS, QUICK_SEARCH, write_environment_file
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from core_modelling.__main__ import main
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.audit_log import record_decision
from core_modelling.dataset.model_input import METADATA_FILE
from core_modelling.environment import (
    EnvironmentConfig,
    feature_dir,
    load_environment,
    models_dir,
    spark_path,
)
from core_modelling.evaluation.metrics.scores import SCORES_FOLDER
from core_modelling.feature_checks.findings import STEP_ORDER
from core_modelling.inference import read_scores, run_inference
from core_modelling.ledger import COLUMNS_BY_STAGE, read_ledger
from core_modelling.lifecycle import register
from core_modelling.run import _check_validation_period, run
from core_modelling.runs import sign_off

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "tests/conf/cc_acquisition.yml"
SECOND_CONFIG = ROOT / "tests/conf/td_acquisition.yml"
INPUT_NAME = "retail_acquisition_input"  # both configs' data.model_input
MODEL_INPUT = "05_model_input/retail_acquisition"
NOTEBOOK = ROOT / "notebooks/01_target_factory.ipynb"
NOTEBOOKS = [
    NOTEBOOK,
    ROOT / "notebooks/02_eda.ipynb",
    ROOT / "notebooks/03_feature_checks.ipynb",
    ROOT / "notebooks/04_training.ipynb",
    ROOT / "notebooks/05_evaluation.ipynb",
    ROOT / "notebooks/00_audit_log.ipynb",
    ROOT / "notebooks/review/00_eda_fc_helper.ipynb",
    ROOT / "notebooks/00_environment_check.ipynb",
    ROOT / "notebooks/06_register.ipynb",
    ROOT / "notebooks/07_inference.ipynb",
]
EDA_CANDIDATES = ["age", "income", "segment", "onboarding_channel", "cc_bal", "spend_cc_cnt"]
UNSELECTED = {"cluster": False, "floor_z": None, "prune": False}  # six candidates need no rule
ARCHITECTURE = ROOT / "docs/architecture.md"  # its Public API table: what notebooks may import


def _environment_file(tmp_path: Path, unit_output: tuple[str, dict]) -> Path:
    """An environment file on the written unit preset with the model input under the test
    folder and the Spark settings of the test session."""
    return write_environment_file(unit_output[0], tmp_path)


def test_run_through_the_cli_prints_the_summary_and_saves_the_model_input(
    spark: SparkSession,  # so `run`'s get_spark_session reuses the test session (same settings)
    tmp_path: Path,
    unit_output: tuple[str, dict],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`run <config> --env … --stages target_factory` prints the target summary
    and the join printout and writes the model input with its metadata."""
    env_file = _environment_file(tmp_path, unit_output)
    command = ["run", str(CONFIG), "--env", str(env_file)]
    main([*command, "--stages", "target_factory"])
    out = capsys.readouterr().out
    assert "run target_factory for cc_acquisition (entity_a)" in out and "positive_events" in out
    assert "model input saved:" in out and "ran target_factory" in out
    metadata = json.loads((tmp_path / "data" / MODEL_INPUT / METADATA_FILE).read_text())
    assert metadata["use_cases"] == ["cc_acquisition"] and metadata["entity"] == "entity_a"


def _changed_config(tmp_path: Path, use_case: str, section: str, **changes: object) -> Path:
    """The first config's file under another use-case name, with fields of one section changed."""
    raw = yaml.safe_load(CONFIG.read_text())
    raw["use_case"] = use_case
    raw[section].update(changes)
    path = tmp_path / f"{use_case}.yml"
    path.write_text(yaml.safe_dump(raw))
    return path


def test_default_run_keeps_a_shared_model_input_that_serves_its_configs(
    spark: SparkSession,
    tmp_path: Path,
    unit_output: tuple[str, dict],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A default run (cut to its first stage) of one of the two use cases on a saved table keeps
    it as it is, and a config without a model input beside it is skipped; Target Factory named
    explicitly rebuilds, which is refused here since it would drop the other use case."""
    env_file = str(_environment_file(tmp_path, unit_output))
    saved = tmp_path / "data" / MODEL_INPUT
    out = run([CONFIG, SECOND_CONFIG], env_path=env_file, stages=["target_factory"])
    assert out["target_factory"]["model_input"] == {INPUT_NAME: str(saved)}
    before = (saved / METADATA_FILE).read_text()
    monkeypatch.setattr("core_modelling.run.DEFAULT_STAGES", ("target_factory",))
    in_memory = _changed_config(tmp_path, "in_memory", "data", model_input=None)
    stage = run([in_memory, CONFIG], env_path=env_file)["target_factory"]
    assert sorted(stage["summary"]) == ["cc_acquisition", "in_memory"]
    assert stage["model_input"] == {INPUT_NAME: str(saved)}
    assert "model input kept:" in capsys.readouterr().out
    with pytest.raises(ValueError, match=r"also holds the use cases \['td_acquisition'\]"):
        run(CONFIG, env_path=env_file, stages=["target_factory"])
    assert (saved / METADATA_FILE).read_text() == before


def _check_inference_repeats_evaluation(
    spark: SparkSession, env: EnvironmentConfig, cfg: UseCaseConfig, evaluation: dict
) -> None:
    """Sign off and register the run `evaluation` (its `evaluation.json`) is of, then score the
    validation period with it. Inference reads the sources and Evaluation read the saved model
    input, so both paths must give the same rows and scores: every client eligible then is scored
    once, and each one Evaluation scored (a known label) has the score and margin it stored."""
    run_id, period = evaluation["run_id"], cfg.time.validation_period
    sign_off(cfg, env, run_id, "every final feature is defensible")
    register(cfg, env, spark, run_id)
    run_inference(env, spark, period, [cfg.use_case])
    values = ["unit_id", "score", "margin"]
    published = read_scores(env, spark, [cfg.use_case], period)
    published = published.withColumnRenamed(env.scores.id_column, "unit_id").select(values)
    eligible = evaluation["eligible_rows"][evaluation["validation_period"]]
    assert published.count() == published.select("unit_id").distinct().count() == eligible
    folder = models_dir(env, cfg, run_id, "evaluation", SCORES_FOLDER)
    stored = spark.read.parquet(spark_path(folder)).where(F.col("part") == "validation")
    assert stored.count() > 0
    assert stored.select(values).exceptAll(published).count() == 0


def test_run_two_configs_runs_every_stage(
    spark: SparkSession, tmp_path: Path, unit_output: tuple[str, dict]
) -> None:
    """`run([a, b])` runs every built stage (a few candidates, the quick search and the fewest
    replicates, to keep it short): Target Factory returns both summaries and saves one model
    input whose sidecar lists both use cases and whose table carries both target columns; EDA
    and then Feature Checks run per config on it and return the folders they wrote by use case,
    `eda/` with its json and report, every Feature Checks step run, and the ledger beside them
    pairs the two runs; Training trains one run per config and Evaluation evaluates that run,
    `evaluation/` with its json and report. The first config's run then goes on to Inference,
    under a shared root of its own (`_check_inference_repeats_evaluation`)."""
    env_file = _environment_file(tmp_path, unit_output)
    paths = []
    for config in (CONFIG, SECOND_CONFIG):
        raw = yaml.safe_load(config.read_text())
        raw["features"]["candidates"]["include"] = EDA_CANDIDATES
        raw["training"].update({**QUICK_SEARCH, "selection": UNSELECTED})
        raw["evaluation"].update(QUICK_INTERVALS)
        paths.append(tmp_path / config.name)
        paths[-1].write_text(yaml.safe_dump(raw))
    out = run(paths, env_path=str(env_file))
    stage = out["target_factory"]
    assert sorted(stage["summary"]) == ["cc_acquisition", "td_acquisition"]
    model_input = stage["model_input"][INPUT_NAME]
    metadata = json.loads(Path(model_input, METADATA_FILE).read_text())
    assert metadata["use_cases"] == ["cc_acquisition", "td_acquisition"]
    columns = spark.read.parquet(model_input).columns
    assert {"target_cc_acquisition", "target_td_acquisition"} <= set(columns)
    assert "target" not in columns and "eligible" not in columns
    assert sorted(out["eda"]) == sorted(out["feature_checks"]) == sorted(stage["summary"])
    env = load_environment(str(env_file))
    for cfg in map(load_config, paths):
        eda, checks = out["eda"][cfg.use_case], out["feature_checks"][cfg.use_case]
        assert eda["folder"] == feature_dir(env, cfg, "eda")
        assert f"/{cfg.use_case}/04_feature/" in eda["folder"]
        assert Path(eda["eda.json"]).is_file() and Path(eda["report.html"]).is_file()
        assert checks["folder"] == feature_dir(env, cfg, "feature_checks")
        meta = json.loads(Path(checks["folder"], "feature_checks.json").read_text())
        assert meta["steps_run"] == STEP_ORDER
        eda_token = json.loads(Path(eda["eda.json"]).read_text())["run_token"]
        tokens = {"eda": eda_token, "feature_checks": meta["run_token"]}
        folder = feature_dir(env, cfg)
        ledger = read_ledger(folder, meta["data_definition_hash"], tokens)
        assert set(COLUMNS_BY_STAGE["feature_checks"]) <= set(ledger.columns)
        trained = json.loads(Path(out["training"][cfg.use_case]["training.json"]).read_text())
        evaluated = out["evaluation"][cfg.use_case]
        assert Path(evaluated["report.html"]).is_file()
        evaluation = json.loads(Path(evaluated["evaluation.json"]).read_text())
        assert evaluation["run_id"] == trained["run_id"] and evaluation["summary"]
    first = load_config(paths[0])
    evaluation = json.loads(Path(out["evaluation"][first.use_case]["evaluation.json"]).read_text())
    roots = env.roots.model_copy(update={"shared": f"file://{tmp_path / 'shared'}"})
    shared_env = env.model_copy(update={"roots": roots})
    _check_inference_repeats_evaluation(spark, shared_env, first, evaluation)


def test_run_refuses_an_unknown_stage_or_entity_or_no_config(
    tmp_path: Path, unit_output: tuple[str, dict]
) -> None:
    """A stage not built, an empty config list, a config of another entity than the environment
    file's, or a named run given with another stage or several configs (through the CLI too),
    each fail before anything runs."""
    env_file = _environment_file(tmp_path, unit_output)
    with pytest.raises(ValueError, match=r"unknown stages \['inference'\]; the built"):
        run(CONFIG, env_path=str(env_file), stages=["inference"])
    named = r"run='r001' names one trained run: give it with stages=\['evaluation'\] and one"
    for stages, configs in ((["eda", "evaluation"], CONFIG), (None, CONFIG),
                            (["evaluation"], [CONFIG, SECOND_CONFIG])):  # fmt: skip
        with pytest.raises(ValueError, match=named):
            run(configs, env_path=str(env_file), stages=stages, run="r001")
    with pytest.raises(ValueError, match=named):
        main(["run", str(CONFIG), "--env", str(env_file), "--stages", "eda", "--run", "r001"])
    with pytest.raises(ValueError, match="run needs at least one config"):
        run([], env_path=str(env_file))
    second = yaml.safe_load(CONFIG.read_text())
    second["use_case"] = "td_acquisition"
    second["entity"] = "entity_b"
    second_path = tmp_path / "td_acquisition.yml"
    second_path.write_text(yaml.safe_dump(second))
    other = "the config 'td_acquisition' is for entity 'entity_b', the environment file for"
    with pytest.raises(ValueError, match=other):
        run([CONFIG, second_path], env_path=str(env_file))


def test_run_refuses_training_without_a_validation_period(
    tmp_path: Path, unit_output: tuple[str, dict]
) -> None:
    """An EDA-only config in a default run is refused before the Spark session, naming the
    stages it can run; those pass, and so does a config whose audit log set the period."""
    env_file = str(_environment_file(tmp_path, unit_output))
    path = _changed_config(tmp_path, "eda_only", "time", validation_period=None)
    with pytest.raises(ValueError, match=r"null in the configs of \['eda_only'\].*--stages"):
        run([CONFIG, path], env_path=env_file)
    cfgs, env = [load_config(path)], load_environment(env_file)
    _check_validation_period(cfgs, env, ["target_factory", "eda", "feature_checks"])
    period = str(load_config(CONFIG).time.validation_period)
    record_decision(path, set={"time.validation_period": period}, reason="r", env_path=env_file)
    _check_validation_period(cfgs, env, ["training"])


def _public_api() -> dict[str, set[str]]:
    """The Public API table of `docs/architecture.md`, the one list of public names: per module
    of a row's Module column, every name a backticked span of its Function column opens with
    (a CLI command's row names no `core_modelling` module)."""
    section = ARCHITECTURE.read_text().split("## Public API", 1)[1].split("\n## ", 1)[0]
    public: dict[str, set[str]] = {}
    for row in section.splitlines():
        cells = row.split("|")
        if len(cells) < 4:
            continue
        names = set(re.findall(r"`([A-Za-z_]\w*)", cells[1]))
        for module in re.findall(r"`(core_modelling[\w.]*)`", cells[2]):
            public.setdefault(module, set()).update(names)
    return public


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda path: path.stem)
def test_notebook_calls_only_the_public_api(notebook: Path) -> None:
    """Each shipped notebook imports from the Public API table only and defines nothing (D-024,
    D-039)."""
    public = _public_api()
    cells = json.loads(notebook.read_text())["cells"]
    code = "\n".join("".join(cell["source"]) for cell in cells if cell["cell_type"] == "code")
    imports = re.findall(r"^from (core_modelling\S*) import (.+)$", code, flags=re.MULTILINE)
    assert imports, "the notebook imports nothing from core_modelling"
    for module, names in imports:
        assert module in public, f"{module} has no public function"
        unknown = {name.strip() for name in names.split(",")} - public[module]
        assert not unknown, f"{module}: {unknown} are not public"
    assert not re.search(r"^\s*(def|class) ", code, flags=re.MULTILINE)


def _code_cells(notebook: str) -> dict[str, str]:
    """A notebook's code cells, id → source."""
    cells = json.loads((ROOT / "notebooks" / notebook).read_text())["cells"]
    return {c["id"]: "".join(c["source"]) for c in cells if c["cell_type"] == "code"}


def test_notebooks_record_nothing_by_themselves_into_the_real_log() -> None:
    """`00_audit_log` records only through the environment file of its throwaway copy, and
    `03_feature_checks` ships with empty decision lists and no data definition to copy from."""
    practice = _code_cells("00_audit_log.ipynb")
    calls = [
        src for src in practice.values() if re.search(r"(record_decision|update_reason)\(", src)
    ]
    assert calls and all("env_path=PRACTICE" in src for src in calls)
    assert not any("ENVIRONMENT" in src for name, src in practice.items() if name != "setup")
    checks = _code_cells("03_feature_checks.ipynb")
    assert 'KEEP, KEEP_REASON = [], ""' in checks["record"]
    assert 'EXCLUDE, EXCLUDE_REASON, EXCLUDE_EVIDENCE = [], "", []' in checks["record"]
    assert checks["copy"].startswith("COPY_FROM = None")


def test_example_configs_share_one_model_input() -> None:
    """The two example configs load and share what one model input needs: the entity, the feature
    sources, the keys, the period and the model input's name; the notebook names both."""
    first, second = load_config(CONFIG), load_config(SECOND_CONFIG)
    assert (first.use_case, second.use_case) == ("cc_acquisition", "td_acquisition")
    for cfg in (first, second):
        assert cfg.data.model_input == "retail_acquisition_input"
    assert first.entity == second.entity
    assert first.data.sources.features == second.data.sources.features
    assert first.data.keys == second.data.keys and first.time.period == second.time.period
    notebook = NOTEBOOK.read_text()
    # by file name: the setup cell may point at a local copy of an example (conf/local/)
    assert "cc_acquisition.yml" in notebook
    assert "td_acquisition.yml" in notebook
