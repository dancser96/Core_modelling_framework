"""Shared fixtures: one real local Spark session (never a stub, T15), the synthetic datasets, the
config variants several modules read, EDA's frames and EDA's runs on the unit preset, the
trained runs, an audit-log entry builder and the helpers both config-template tests read.

The unit preset is generated in memory once and written to disk once. The dev preset is written
once per session by a separate process, with an environment file on it, and run through Target
Factory, EDA and Feature Checks once (`dev_analysis`) for the trap acceptance test
(`test_traps.py`) and the modelling acceptance tests (`test_modelling_acceptance.py`). The
canonical dataset is written once per session by a separate process (`python -m synthetic`),
for the slow tests (`pytest -m slow`). Each slow test checks one family of it in a separate
process too: a family's working set at the canonical size reaches several GB
(the panel is sorted, joined and turned into bools, copies of the columns read), so the test run
itself stays small and every family's memory goes back to the system when it ends.

EDA's frames and the two EDA runs (the card config and the regression variant) are built once per
session and shared: `test_eda.py` reads the runs and Feature Checks' tests run on a copy of their
data root. The two trained runs (`trained_card`, `trained_regression`) are built once on another
copy, after Feature Checks there, for Training's and Evaluation's tests, and evaluated once there
(`evaluated_card`, `evaluated_regression`). Each evaluated run is signed off and registered once
on a copy of that root's run folders and audit logs with a shared root of its own
(`registered_card`, `registered_regression`), so the trained runs' audit logs see no new entry. A
shared value is read-only; a test that changes one, or a file under it, works on its own copy.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

import pandas as pd
import pytest
import yaml
from pydantic import BaseModel
from pydantic.fields import FieldInfo
from pyspark.sql import DataFrame, SparkSession

from core_modelling.artifacts import StageResult
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.audit_log import DEFINITION, LOG_SCHEMA_VERSION, read_resolved_config
from core_modelling.config.identities import HASH_VERSION, resolved_input_hash
from core_modelling.config.levels import LEVEL_DEFAULTS
from core_modelling.config.replay import Entry, dump_resolved
from core_modelling.dataset import Frames, build_frames
from core_modelling.eda import run_eda
from core_modelling.environment import (
    EnvironmentConfig,
    Roots,
    Source,
    feature_dir,
    get_spark_session,
    registered_dir,
)
from core_modelling.evaluation import run_evaluation
from core_modelling.evaluation.metrics.scores import SCORES_FOLDER
from core_modelling.feature_checks import run_feature_checks
from core_modelling.inference import run_inference
from core_modelling.lifecycle import register
from core_modelling.lifecycle.versions import RECORD_FILE, RESOLVED_CONFIG_FILE, file_hashes
from core_modelling.run import run
from core_modelling.runs import sign_off
from core_modelling.training import run_training
from synthetic.generate import generate_mart
from synthetic.output import load_truth, write_mart

ENTITY = "entity_a"
# the two example configs, frozen copies, that the dev preset's EDA and Feature Checks runs
# (`dev_analysis`)
DEV_CONFIGS = [Path(__file__).resolve().parent / "conf" / name
               for name in ("cc_acquisition.yml", "td_acquisition.yml")]  # fmt: skip
QUICK_SEARCH = {"estimator_list": ["lgbm"], "max_iter": 4}  # a search of seconds, for the tests
QUICK_INTERVALS = {"intervals": {"replicates": 20}}  # the fewest replicates the schema allows
# a valid value for each placeholder of the two config templates in `conf/base/`
PLACEHOLDERS = {
    "<use_case>": "cc_acquisition",
    "<domain>": "retail",
    "<entity>": "entity_a",
    "<feature_source>": "retail_mart",
    "<target_source>": "retail_holdings",
    "<unit_id_column>": "client_id",
    "<period_column>": "snapshot_month",
    "<step_name>": "non_holders",
    "<spark_sql>": "cc_flag = 0",
    "<reason>": "scored for non-holders",
    "<target_column>": "cc_flag",
    "<first_period>": "2025-03-01",
    "<last_period>": "2025-08-01",
    "<validation_period>": "2025-11-01",
    "<strata_variable>": "segment",
}
# The regression variant's sections: card spend summed forward for holders, on the mart alone.
REGRESSION = {
    "task": "regression",
    "data": {
        "sources": {"features": ["retail_mart"], "targets": None},
        "model_input": None,
        "target": {"rule": "forward_sum", "column": "spend_cc_vol"},
        "eligibility": {
            "modelling": [
                {"name": "holders", "filter": "cc_flag = 1", "reason": "spend needs a card"}
            ]
        },
    },
}


@pytest.fixture(scope="session")
def spark(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SparkSession]:
    """A local Spark session shared by the whole test run, built through the adapter with its local
    defaults and stopped at the end."""
    env = EnvironmentConfig(
        schema_version=1, entity=ENTITY, roots=Roots(data=str(tmp_path_factory.mktemp("data")))
    )
    session = get_spark_session(env)
    yield session
    session.stop()


@pytest.fixture(scope="session")
def unit() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """The unit preset with seed 0 in memory: (mart, oracle, truth), read-only."""
    return generate_mart("unit", seed=0)


@pytest.fixture(scope="session")
def unit_output(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, dict]:
    """The unit preset with seed 0 written to a temporary folder: (out_dir, truth)."""
    out_dir = str(tmp_path_factory.mktemp("unit_output"))
    return out_dir, write_mart(out_dir, preset="unit", seed=0)


@pytest.fixture(scope="session")
def unit_env(
    unit_output: tuple[str, dict], tmp_path_factory: pytest.TempPathFactory
) -> EnvironmentConfig:
    """An environment of `entity_a` whose sources are the written unit mart, holdings and
    feature-store extract, with the local Spark defaults and a temporary data root."""
    tables = {
        "retail_mart": "mart",
        "retail_holdings": "holdings",
        "retail_fs_extract": "fs_extract",
    }
    sources = {
        name: Source(format="parquet", path=f"{unit_output[0]}/{table}")
        for name, table in tables.items()
    }
    return EnvironmentConfig(
        schema_version=1,
        entity=ENTITY,
        roots=Roots(data=str(tmp_path_factory.mktemp("data"))),
        sources=sources,
    )


@pytest.fixture(scope="session")
def cc_config() -> UseCaseConfig:
    """The walking skeleton's config, `tests/conf/cc_acquisition.yml` (a frozen copy of the
    shipped example, so a try-out in `conf/base/` changes no test), loaded; tests derive variants
    from its dump, re-validated, and never change it."""
    return load_config(Path(__file__).resolve().parents[1] / "tests/conf/cc_acquisition.yml")


@pytest.fixture(scope="session")
def variant(cc_config: UseCaseConfig) -> Callable[..., UseCaseConfig]:
    """A function giving `cc_config` with sections changed and re-validated: each keyword is a
    section (`time`, `data`, …) whose dict merges into it, nested dicts merging too, and any
    other value replaces it (`task="regression"`)."""

    def make(**sections: object) -> UseCaseConfig:
        """The changed config, validated."""
        data = cc_config.model_dump()
        for name, change in sections.items():
            data[name] = _merged(data[name], change) if isinstance(change, dict) else change
        return UseCaseConfig.model_validate(data)

    return make


def _merged(base: dict, change: dict) -> dict:
    """`base` with `change` merged in, dict values merged one level deeper."""
    out = dict(base)
    for key, value in change.items():
        nested = isinstance(value, dict) and isinstance(out.get(key), dict)
        out[key] = _merged(out[key], value) if nested else value
    return out


@pytest.fixture(scope="session")
def in_memory(variant: Callable[..., UseCaseConfig]) -> UseCaseConfig:
    """The skeleton's config without a model input: its frames are built in memory."""
    return variant(data={"model_input": None})


@pytest.fixture(scope="session")
def regression_cfg(variant: Callable[..., UseCaseConfig]) -> UseCaseConfig:
    """`REGRESSION` on a narrow candidate list that keeps the spend leak."""
    include = ["age", "income", "segment", "onboarding_channel", "employment_status",
               "cc_active_flag", "cc_bal*", "cc_limit", "spend_cc_*",
               "*_trap_spend_leak"]  # fmt: skip
    return variant(**REGRESSION, features={"candidates": {"include": include, "exclude": []}})


@pytest.fixture(scope="session")
def eda_frames(
    spark: SparkSession, unit_env: EnvironmentConfig, in_memory: UseCaseConfig
) -> Frames:
    """EDA's frames of `in_memory` on the unit preset, built once for every module."""
    return build_frames(in_memory, unit_env, spark, "eda")


@pytest.fixture(scope="session")
def eda_env(
    unit_env: EnvironmentConfig, tmp_path_factory: pytest.TempPathFactory
) -> EnvironmentConfig:
    """The unit environment on a data root that only the shared EDA runs write."""
    roots = unit_env.roots.model_copy(update={"data": str(tmp_path_factory.mktemp("eda_data"))})
    return unit_env.model_copy(update={"roots": roots})


def _run_with_stale_checks(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> StageResult:
    """EDA after planting a Feature Checks folder, as an earlier run would have left it."""
    stale = Path(feature_dir(env, cfg, "feature_checks"))
    stale.mkdir(parents=True, exist_ok=True)
    (stale / "feature_checks.json").write_text("{}")
    return run_eda(cfg, env, spark)


@pytest.fixture(scope="session")
def eda_card(
    spark: SparkSession, eda_env: EnvironmentConfig, in_memory: UseCaseConfig
) -> StageResult:
    """The card config's EDA (every candidate, built in memory), run once on `eda_env`."""
    return _run_with_stale_checks(in_memory, eda_env, spark)


@pytest.fixture(scope="session")
def eda_regression(
    spark: SparkSession, eda_env: EnvironmentConfig, regression_cfg: UseCaseConfig
) -> StageResult:
    """The regression variant's EDA, run once on `eda_env`."""
    return _run_with_stale_checks(regression_cfg, eda_env, spark)


def with_training(cfg: UseCaseConfig, **training: object) -> UseCaseConfig:
    """`cfg` with its training section's fields changed, validated: the data definition and the
    settings EDA and Feature Checks ran with stay, so their artifacts stay valid."""
    data = cfg.model_dump()
    data["training"] = _merged(data["training"], training)
    return UseCaseConfig.model_validate(data)


def with_evaluation(cfg: UseCaseConfig, **evaluation: object) -> UseCaseConfig:
    """`cfg` with its evaluation section's fields changed, validated: no earlier stage's settings
    digest covers the intervals, so EDA's, Feature Checks' and Training's artifacts stay valid."""
    data = cfg.model_dump()
    data["evaluation"] = _merged(data["evaluation"], evaluation)
    return UseCaseConfig.model_validate(data)


@pytest.fixture(scope="session")
def trained_env(
    spark: SparkSession,
    eda_env: EnvironmentConfig,
    eda_card: StageResult,
    eda_regression: StageResult,
    in_memory: UseCaseConfig,
    regression_cfg: UseCaseConfig,
    tmp_path_factory: pytest.TempPathFactory,
) -> EnvironmentConfig:
    """The shared EDA runs' environment on a copy of their data root, with Feature Checks run
    there for both configs: the root the trained runs are written under."""
    root = tmp_path_factory.mktemp("trained_data")
    shutil.copytree(eda_env.roots.data, root, dirs_exist_ok=True)
    roots = eda_env.roots.model_copy(update={"data": str(root)})
    env = eda_env.model_copy(update={"roots": roots})
    for cfg in (in_memory, regression_cfg):
        run_feature_checks(cfg, env, spark)
    return env


@pytest.fixture(scope="session")
def card_quick(in_memory: UseCaseConfig) -> UseCaseConfig:
    """The card config with `QUICK_SEARCH` and `QUICK_INTERVALS`."""
    return with_evaluation(with_training(in_memory, **QUICK_SEARCH), **QUICK_INTERVALS)


@pytest.fixture(scope="session")
def regression_quick(regression_cfg: UseCaseConfig) -> UseCaseConfig:
    """The regression variant with `QUICK_SEARCH` and `QUICK_INTERVALS`."""
    return with_evaluation(with_training(regression_cfg, **QUICK_SEARCH), **QUICK_INTERVALS)


@pytest.fixture(scope="session")
def trained_card(
    spark: SparkSession, trained_env: EnvironmentConfig, card_quick: UseCaseConfig
) -> StageResult:
    """The card config's first Training run on `trained_env` (`r001` of its use case)."""
    return run_training(card_quick, trained_env, spark)


@pytest.fixture(scope="session")
def trained_regression(
    spark: SparkSession, trained_env: EnvironmentConfig, regression_quick: UseCaseConfig
) -> StageResult:
    """The regression variant's Training run on `trained_env`."""
    return run_training(regression_quick, trained_env, spark)


@pytest.fixture(scope="session")
def evaluated_card(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    trained_card: StageResult,
) -> StageResult:
    """The card run's Evaluation on `trained_env`, its run named."""
    return run_evaluation(card_quick, trained_env, spark, trained_card.meta["run_id"])


@pytest.fixture(scope="session")
def evaluated_regression(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    regression_quick: UseCaseConfig,
    trained_regression: StageResult,
) -> StageResult:
    """The regression variant's run's Evaluation on `trained_env`, its run named."""
    return run_evaluation(regression_quick, trained_env, spark, trained_regression.meta["run_id"])


@dataclass(frozen=True)
class Registered:
    """A registered version of an evaluated run: the environment it is published under (a copy
    of the trained data root and a shared root of its own), the config it was trained and
    registered with, the run, and the record `register` returned (`model_version` its version)."""

    env: EnvironmentConfig
    cfg: UseCaseConfig
    run: str
    record: dict


def copy_workspace(env: EnvironmentConfig, folder: Path) -> EnvironmentConfig:
    """`env` on a copy at `folder/data` of what signing off and registering read from its data
    root: each use case's run folders (`06_models`, without Evaluation's scores) and each data
    definition's audit log with the `definition.json` beside it; an empty shared root at
    `folder/shared`, given as a `file://` URI, as the cluster's is an `hdfs://` one."""
    data, copied = Path(env.roots.data), folder / "data"
    for models in data.glob("*/06_models"):
        shutil.copytree(models, copied / models.relative_to(data),
                        ignore=shutil.ignore_patterns(SCORES_FOLDER))  # fmt: skip
    for log in data.glob("*/04_feature/*/decisions"):
        shutil.copytree(log, copied / log.relative_to(data))
        shutil.copyfile(log.parent / DEFINITION, copied / log.relative_to(data).parent / DEFINITION)
    update = {"data": str(copied), "shared": f"file://{folder / 'shared'}"}
    return env.model_copy(update={"roots": env.roots.model_copy(update=update)})


def _register_copy(
    spark: SparkSession, env: EnvironmentConfig, cfg: UseCaseConfig, run_id: str, folder: Path
) -> Registered:
    """Sign off and register run `run_id` of `cfg` on a copy of `env`'s data root (`folder`)."""
    copied = copy_workspace(env, folder)
    sign_off(cfg, copied, run_id, "every final feature is defensible")
    return Registered(copied, cfg, run_id, register(cfg, copied, spark, run_id))


@pytest.fixture(scope="session")
def registered_card(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    card_quick: UseCaseConfig,
    evaluated_card: StageResult,
    tmp_path_factory: pytest.TempPathFactory,
) -> Registered:
    """The card run, evaluated, signed off and registered once (`v001`), on its own copy."""
    run_id = evaluated_card.meta["run_id"]
    folder = tmp_path_factory.mktemp("registered_card")
    return _register_copy(spark, trained_env, card_quick, run_id, folder)


@pytest.fixture(scope="session")
def registered_regression(
    spark: SparkSession,
    trained_env: EnvironmentConfig,
    regression_quick: UseCaseConfig,
    evaluated_regression: StageResult,
    tmp_path_factory: pytest.TempPathFactory,
) -> Registered:
    """The regression variant's run, evaluated, signed off and registered once, on its own copy."""
    run_id = evaluated_regression.meta["run_id"]
    folder = tmp_path_factory.mktemp("registered_regression")
    return _register_copy(spark, trained_env, regression_quick, run_id, folder)


def copy_version_as(registered: Registered, shared: Path, name: str) -> None:
    """The registered version copied under `shared` as the first version of a use case called
    `name`, as registering the same run under that name would give it: `use_case` renamed in
    the resolved config and the record, and the record's `resolved_input_hash` and the resolved
    config's SHA-256 in `files` taken again from the rewritten file. The bundle stays as it is,
    since the data-definition hash does not depend on the use case. So one shared root holds
    several use cases although the session trains one per task."""
    record = registered.record
    source = registered_dir(registered.env, record["use_case"], record["model_version"])
    target = shared / name / "06_models" / record["model_version"]
    shutil.copytree(source.removeprefix("file://"), target)
    config = target / RESOLVED_CONFIG_FILE
    resolved = read_resolved_config(config).model_copy(update={"use_case": name})
    config.write_text(dump_resolved(resolved))
    copied = json.loads((target / RECORD_FILE).read_text())
    files = {
        **copied["files"],
        RESOLVED_CONFIG_FILE: file_hashes(str(target))[RESOLVED_CONFIG_FILE],
    }
    input_hash = resolved_input_hash(read_resolved_config(config))
    renamed = {**copied, "use_case": name, "files": files, "resolved_input_hash": input_hash}
    (target / RECORD_FILE).write_text(json.dumps(renamed))


@pytest.fixture(scope="session")
def scored_batch(
    spark: SparkSession,
    registered_card: Registered,
    registered_regression: Registered,
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[EnvironmentConfig, pd.DataFrame]:
    """One inference call on the validation period over a shared root of three use cases: the
    card version under its own name and as `cc_twin` (two use cases on the same sources), and
    the regression variant's as `cc_spend`. Gives the call's environment and outcome table."""
    shared = tmp_path_factory.mktemp("scored") / "shared"
    use_case = registered_card.record["use_case"]
    copies = {
        use_case: registered_card,
        "cc_twin": registered_card,
        "cc_spend": registered_regression,
    }
    for name, registered in copies.items():
        copy_version_as(registered, shared, name)
    roots = registered_card.env.roots.model_copy(update={"shared": f"file://{shared}"})
    env = registered_card.env.model_copy(update={"roots": roots})
    period = registered_card.cfg.time.validation_period
    return env, run_inference(env, spark, period, sorted(copies))


def build_entry(seq: int, op: str, **fields: object) -> Entry:
    """Audit-log entry `seq` built in code at the current hash and log versions: a person's, on
    Feature Checks' stage, unless `fields` say otherwise."""
    defaults = {"time": "2026-11-06T10:00:00+00:00", "by": {"kind": "person", "id": "someone"},
                "stage": "feature_checks", "reason": "r",
                "data_definition_hash": "d" * 64}  # fmt: skip
    versions = {"hash_version": HASH_VERSION, "log_schema_version": LOG_SCHEMA_VERSION}
    return Entry(seq=seq, op=op, **versions, **{**defaults, **fields})


@pytest.fixture
def write_sources(spark: SparkSession, tmp_path: Path) -> Callable[..., EnvironmentConfig]:
    """A function writing keyed panels (`unit_id`, `period`, …) to parquet under the config's key
    names (`client_id`, `snapshot_month`) as the sources of a new `entity_a` environment on the
    test's folder; other keywords are environment settings (`collect_budget_gb=…`)."""

    def write(panels: dict[str, DataFrame], **settings: object) -> EnvironmentConfig:
        """The environment whose sources are the panels written."""
        sources = {}
        for name, panel in panels.items():
            path = str(tmp_path / name)
            raw = panel.withColumnRenamed("unit_id", "client_id")
            raw.withColumnRenamed("period", "snapshot_month").write.parquet(path)
            sources[name] = Source(format="parquet", path=path)
        return EnvironmentConfig(
            schema_version=1,
            entity=ENTITY,
            roots=Roots(data=str(tmp_path)),
            sources=sources,
            **settings,
        )

    return write


@pytest.fixture(scope="session")
def canonical_output(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, dict, dict]:
    """The canonical dataset (seed 0) written by a separate process: (out_dir, truth, timing).

    The separate process keeps the generator's memory out of the test run and lets its wall time
    and peak memory (`timing`: seconds, peak_bytes) be measured on their own.
    """
    out_dir = str(tmp_path_factory.mktemp("canonical_output"))
    command = [sys.executable, "-m", "synthetic", "--preset", "canonical", "--seed", "0"]
    start = time.perf_counter()
    process = subprocess.Popen([*command, "--out", out_dir])
    # wait4 gives this child's own peak, whatever other processes the test run started.
    _, status, usage = os.wait4(process.pid, 0)
    seconds = time.perf_counter() - start
    process.returncode = os.waitstatus_to_exitcode(status)  # reaped here, not by Popen
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, process.args)
    # ru_maxrss is in bytes on macOS and in KiB on Linux.
    peak_bytes = usage.ru_maxrss if sys.platform == "darwin" else usage.ru_maxrss * 1024
    return out_dir, load_truth(out_dir), {"seconds": seconds, "peak_bytes": peak_bytes}


@pytest.fixture(scope="session")
def dev_output(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, dict]:
    """The dev preset (seed 0) written by a separate process, which keeps the generator's memory
    (about 1.2 GB) out of the test run: (out_dir, truth)."""
    out_dir = str(tmp_path_factory.mktemp("dev_output"))
    command = [sys.executable, "-m", "synthetic", "--preset", "dev", "--seed", "0"]
    subprocess.run([*command, "--out", out_dir], check=True)
    return out_dir, load_truth(out_dir)


def write_environment_file(out_dir: str, root: Path) -> Path:
    """Write `root/environment.yml` of `entity_a`: its sources are the mart, holdings and
    feature-store extract written to `out_dir` and the model input under the data root
    `root/data`, with the local Spark defaults (so `run` reuses the `spark` session)."""
    data = str(root / "data")
    tables = {"retail_mart": "mart", "retail_holdings": "holdings",
              "retail_fs_extract": "fs_extract"}  # fmt: skip
    sources = {name: {"format": "parquet", "path": f"{out_dir}/{table}"}
               for name, table in tables.items()}  # fmt: skip
    model_input = f"{data}/05_model_input/retail_acquisition"
    sources["retail_acquisition_input"] = {"format": "parquet", "path": model_input}
    path = root / "environment.yml"
    content = {"schema_version": 1, "entity": ENTITY, "roots": {"data": data}, "sources": sources}
    path.write_text(yaml.safe_dump(content))
    return path


@pytest.fixture(scope="session")
def dev_env_file(dev_output: tuple[str, dict], tmp_path_factory: pytest.TempPathFactory) -> str:
    """An environment file on the written dev preset under a temporary data root."""
    return str(write_environment_file(dev_output[0], tmp_path_factory.mktemp("dev_env")))


@pytest.fixture(scope="session")
def dev_analysis(spark: SparkSession, dev_env_file: str) -> dict[str, str]:
    """Target Factory on `DEV_CONFIGS` (one model input), then EDA and Feature Checks per
    config, on the dev preset under `dev_env_file`, once per session: each config's Feature
    Checks folder, by use case. The trap test reads them; a module that trains or decides works
    on a copy of the data-definition folder holding them."""
    run(DEV_CONFIGS, env_path=dev_env_file, stages=["target_factory"])
    folders = {}
    for config in DEV_CONFIGS:
        paths = run(config, env_path=dev_env_file, stages=["eda", "feature_checks"])
        for use_case, written in paths["feature_checks"].items():
            folders[use_case] = written["folder"]
    return folders


@pytest.fixture(scope="session")
def canonical_checks(
    canonical_output: tuple[str, dict, dict], tmp_path_factory: pytest.TempPathFactory
) -> Callable[..., pd.DataFrame]:
    """A function giving one family's check table on the canonical dataset, run in a separate
    process the way `checks.suite.write_checks` runs it (the mart family on its client sample)."""
    folder = tmp_path_factory.mktemp("canonical_checks")

    def check_family(family: str) -> pd.DataFrame:
        """The family's check table, from a separate process."""
        path = Path(folder, f"{family}.parquet")
        command = [sys.executable, "-m", "synthetic.checks.suite", canonical_output[0], family]
        subprocess.run([*command, str(path)], check=True)
        return pd.read_parquet(path)

    return check_family


def section_model(field: FieldInfo) -> type[BaseModel] | None:
    """The section model a config field holds (`Sampling | None`, `Quality | None`, `Sources`),
    else None."""
    for arg in (field.annotation, *get_args(field.annotation)):
        if isinstance(arg, type) and issubclass(arg, BaseModel):
            return arg
    return None


def level_problem(path: str, value: object, text: str) -> str | None:
    """A config template's level path is null, and its own line names both levels' values."""
    levels, name = LEVEL_DEFAULTS[path], path.rsplit(".", 1)[-1]
    named = f"autonomous {levels['autonomous']} · assisted {levels['assisted']}"
    if value is None and re.search(rf"\b{name}: null\b.*{re.escape(named)}", text):
        return None
    return f"{path}: must be null with `{named}` in its line's comment"
