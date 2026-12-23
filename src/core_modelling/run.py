"""`run`: the stages of one or several use cases from their configs, in order (D-024).

`STAGES` maps a stage name to the function that runs it over the list of configs; `run` loads
every config and the environment, refuses a config of another entity than the environment
file's, opens the Spark session and runs the asked stages. Target Factory prints its summary per
use case and saves each model input the configs name, one table for the configs that share it
(D-131); a default run keeps a saved table that serves them all. EDA and then Feature Checks run
per config and return the paths they wrote (`eda/`, `feature_checks/`, each with its report); each
resolves the config itself (the audit log replayed, D-125), and Feature Checks reads EDA's
artifacts, so it runs after EDA. Training trains one numbered run per config and returns
the paths of its `training/` folder; at `autonomous` it first runs whichever of EDA and Feature
Checks has not run on the config's data definition (D-132). Evaluation evaluates per config the
latest trained run of its data definition, or the run named (`run=`, with Evaluation alone and one
config), and returns the paths of its `evaluation/` folder. Registration and inference are not
stages of `run`: they are the `register` and `infer` commands.
"""

from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

from pyspark.sql import SparkSession

from core_modelling import ledger
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.audit_log import resolve_config
from core_modelling.dataset import save_model_input
from core_modelling.dataset.model_input import find_saved_model_input
from core_modelling.eda import run_eda
from core_modelling.environment import (
    EnvironmentConfig,
    check_entity,
    get_spark_session,
    load_environment,
)
from core_modelling.evaluation import run_evaluation
from core_modelling.feature_checks import run_feature_checks
from core_modelling.target_factory import run_target_factory
from core_modelling.training import run_training

Stage = Callable[..., dict]  # (cfgs, env, spark), and the stage's own option in `run`


def _announce_each(stage: str, cfgs: list[UseCaseConfig]) -> Iterator[UseCaseConfig]:
    """The configs one by one, each named right before its stage runs, so the last line printed
    names the one that failed."""
    for cfg in cfgs:
        print(f"run {stage} for {cfg.use_case} ({cfg.entity})")
        yield cfg


def _run_target_factory_stage(
    cfgs: list[UseCaseConfig], env: EnvironmentConfig, spark: SparkSession, rebuild: bool
) -> dict:
    """Every config's target summary (by use case), then the model inputs' paths by name, each
    saved for the configs that share it; a config without one is skipped. Without `rebuild` a
    saved table that every config sharing it accepts is kept."""
    # The target source is read twice on purpose: the summary first, so a refused target is
    # reported before anything is written, then once more inside the save.
    announced = _announce_each("target_factory", cfgs)
    summary = {cfg.use_case: run_target_factory(cfg, env, spark) for cfg in announced}
    groups: dict[str, list[UseCaseConfig]] = {}
    for cfg in cfgs:
        if cfg.data.model_input is not None:
            groups.setdefault(cfg.data.model_input, []).append(cfg)
    paths = {}
    for name, group in groups.items():
        print(f"model input {name} for {', '.join(cfg.use_case for cfg in group)}")
        kept = None if rebuild else find_saved_model_input(group, env, spark)
        paths[name] = kept or save_model_input(group, env, spark)
    return {"summary": summary, "model_input": paths}


ANALYSIS_RUNNERS = {"eda": run_eda, "feature_checks": run_feature_checks}


def _run_analysis_stage(
    stage: str, cfgs: list[UseCaseConfig], env: EnvironmentConfig, spark: SparkSession
) -> dict:
    """Every config's EDA or Feature Checks (`stage`), by use case: the paths it wrote. The
    result itself is not kept, so one config's snapshot is freed before the next is collected."""
    run_stage = ANALYSIS_RUNNERS[stage]
    return {cfg.use_case: run_stage(cfg, env, spark).paths for cfg in _announce_each(stage, cfgs)}


def _run_training_stage(
    cfgs: list[UseCaseConfig], env: EnvironmentConfig, spark: SparkSession
) -> dict:
    """Every config's Training, by use case: the paths it wrote. At `autonomous` a config whose
    EDA or Feature Checks artifacts are missing gets them first, in that order (D-132): what is
    missing is looked up again after each, since an EDA run removes Feature Checks' folder. At
    `assisted`, and for stale artifacts at both levels, `run_training` refuses."""
    out = {}
    for cfg in _announce_each("training", cfgs):
        resolved = resolve_config(cfg, env)
        if resolved.automation_level == "autonomous":
            for stage in ledger.STAGES:
                if stage in ledger.missing_analysis(resolved, env):
                    print(f"run {stage} for {cfg.use_case} first: training needs it (autonomous)")
                    ANALYSIS_RUNNERS[stage](cfg, env, spark)
        out[cfg.use_case] = run_training(cfg, env, spark).paths
    return out


def _run_evaluation_stage(
    cfgs: list[UseCaseConfig],
    env: EnvironmentConfig,
    spark: SparkSession,
    run: str | None = None,
) -> dict:
    """Every config's Evaluation, by use case: the paths it wrote. `run` names the run to
    evaluate (given with one config only), else each config's latest trained run is."""
    announced = _announce_each("evaluation", cfgs)
    return {cfg.use_case: run_evaluation(cfg, env, spark, run).paths for cfg in announced}


STAGES: dict[str, Stage] = {
    "target_factory": _run_target_factory_stage,
    "eda": partial(_run_analysis_stage, "eda"),
    "feature_checks": partial(_run_analysis_stage, "feature_checks"),
    "training": _run_training_stage,
    "evaluation": _run_evaluation_stage,
}  # the run order
# What `run` runs when no stage is named: the stages built today. Frozen from 1.0, so a stage
# built later runs only when named and an unchanged `run <config>` keeps doing the same
DEFAULT_STAGES = ("target_factory", "eda", "feature_checks", "training", "evaluation")


def _check_validation_period(
    cfgs: list[UseCaseConfig], env: EnvironmentConfig, stages: list[str]
) -> None:
    """Training and Evaluation need a validation period: an EDA-only config is refused before
    any stage runs, unless its audit log has set one."""
    if not {"training", "evaluation"} & set(stages):
        return
    without = [cfg for cfg in cfgs if cfg.time.validation_period is None]
    names = [
        cfg.use_case for cfg in without if resolve_config(cfg, env).time.validation_period is None
    ]
    if names:
        raise ValueError(
            f"time.validation_period is null in the configs of {names}: Training and Evaluation "
            "need it; set it, or name the stages: --stages target_factory eda feature_checks"
        )


def run(
    config_paths: str | Path | list[str | Path],
    env_path: str | None = None,
    stages: list[str] | None = None,
    run: str | None = None,
) -> dict:
    """The stages (default: `DEFAULT_STAGES`, frozen from 1.0; a stage built later runs only
    when named) of one config or a list; by stage, what the stage returned. `run` names the
    trained run Evaluation evaluates (`r007`): it is accepted with `stages=["evaluation"]` and
    one config only, and refused before anything runs otherwise.

    The asked stages run in `STAGES` order, whatever order they are given in, so
    `stages=["feature_checks", "eda"]` refreshes EDA before Feature Checks reads it. Target
    Factory named in `stages` rebuilds the model input; by default a saved one that serves the
    configs is kept.
    """
    rebuild = bool(stages)
    asked = list(stages or DEFAULT_STAGES)
    unknown = [stage for stage in asked if stage not in STAGES]
    if unknown:
        raise ValueError(f"unknown stages {unknown}; the built stages: {list(STAGES)}")
    stages = [stage for stage in STAGES if stage in asked]
    paths = [config_paths] if isinstance(config_paths, str | Path) else list(config_paths)
    if not paths:
        raise ValueError("run needs at least one config")
    if run is not None and (stages != ["evaluation"] or len(paths) != 1):
        raise ValueError(
            f"run={run!r} names one trained run: give it with stages=['evaluation'] and one "
            f"config; got the stages {stages} and {len(paths)} configs"
        )
    cfgs = [load_config(path) for path in paths]
    env = load_environment(env_path)
    for cfg in cfgs:  # before the Spark session: a config of another entity is refused at once
        check_entity(cfg, env)
    _check_validation_period(cfgs, env, stages)
    spark = get_spark_session(env)
    options = {"target_factory": {"rebuild": rebuild}, "evaluation": {"run": run}}
    return {stage: STAGES[stage](cfgs, env, spark, **options.get(stage, {})) for stage in stages}
