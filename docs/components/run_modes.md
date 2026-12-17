# Run modes: CLI, Python API, guided notebooks
**Status:** built thin (M2.1, 2026-10-27: `run` with its one stage, the CLI `run` and `decide`, the first guided notebook; M2.2 adds the `eda` and `feature_checks` stages and notebooks 02 and 03; M2.3 major step 1, 2026-11-13/14: the CLI `runs` and `show-run` and `decide --sign-off`; M2.3 major step 2, 2026-11-16: the `training` stage and notebook 04; major step 3: the `evaluation` stage and `run --run`; M2.4, 2026-12-15/16: the CLI `check`, `init`, `register`, `registered` and `infer`, notebooks `00_environment_check`, `06_register` and `07_inference`) · **Legacy:** `run_product.py`, `notebooks/`
**Related:** [config](config.md) · [environment](environment.md) · [dataset](dataset.md) (experiment sweeps) ·
`notebooks/README.md` · D-006, D-022, D-024, D-039, D-047, D-083, D-125, D-137 · OD-02, OD-04

## Purpose
The same functions, used two ways: guided notebooks for interactive work and learning, and a CLI / Python
API for automated and production runs. The framework is a versioned library, not a service (D-024),
so users can see and debug what happens under the hood.

## Phase 2 requirements
1. **CLI:** `python -m core_modelling run <config>… [--stages …] [--entity …] [--run r007]` (several configs save one model input; an empty list or configs listing different entities are refused), plus
   separate `register`, `promote` and `deploy` commands. They are gated steps run by different
   actors: the change-request process runs `deploy`. Built in M2.4: `register` and
   `registered` ([lifecycle](lifecycle.md)), `infer` ([inference](inference.md)), `init` (a new
   use case's folder) and `check` (the session's checks, [environment](environment.md)); `overview`
   is not built, and `promote` and `deploy` come with M3. `decide` records a person's decision, the
   feature sign-off (D-031) included, as an entry in the decision audit log; it is the CLI form of
   `record_decision` (D-125, [config](config.md#decision-audit-log-d-125)). There is no
   automation-level override: a level changes through a config edit or an audit-log entry (D-023).
   `runs <config> --entity E` and `show-run <config> --entity E --run r007` list and show a use
   case's runs, and `decide --sign-off --run r007 --reason …` records the feature sign-off
   (built, M2.3 major step 1). `training` and `evaluation` are stages of `run` and in its
   default list (built, major steps 2 and 3). Evaluation evaluates each config's latest trained run
   of its data definition; `run --stages evaluation --run r007` evaluates that run instead. `--run`
   is refused before anything runs unless the stages are `evaluation` alone and there is one
   config. A bare `run` runs every built stage. At `autonomous` only `run` runs the missing upstream stages;
   `run_training` and `run_evaluation` called alone refuse (D-132; [training](training.md),
   [evaluation](evaluation.md), [model bundle](model_bundle.md)).
2. **Python API:** one function per stage, plus `run(config_paths, stages=...)` taking one config
   path or a list of them. These, the CLI commands, the config schema, the audit log's functions
   (`record_decision`, `show_decisions`, `resolve_config`) and the adapter's Spark-session function
   (public from M2.1, [environment](environment.md)) are the Public API (D-024, the table in
   [architecture](../architecture.md#public-api)); the shipped
   notebooks call only them, which a small test checks. Everything else is private.
3. **Experiment sweeps:** a function that runs one config with a single field varied (e.g. the
   observation window) and compares the variants on the same validation set ([dataset](dataset.md)
   window ablation, whose design that doc owns). Each variant changes only that field (same
   eligibility, candidates, budget, seeds, sampling rule). The comparison report comes from
   [evaluation](evaluation.md). A sweep that picks a variant picks on train and test metrics,
   weighted; the validation period is reported, never chosen on (D-083). The reports,
   sweep tables included, show the validation metric and people are trusted not to choose on it.
   The name is still to be decided.
4. **Guided notebooks, one per stage.** Each opens with what the stage is for, what to look at, which
   decisions to record in the decision audit log (`record_decision`, D-125), and links to the
   docs. Then: load config → call the stage → display the artifacts. Written as instructions, not
   commentary. Thin in M2 (load, call, display); the guidance text is written in M3 with the LDS
   reviewing as the proxy user (D-022). Notebooks 02 (EDA) and 03 (Feature Checks) exist from
   M2.2 with first-draft guidance (D-137).
5. **Example notebooks on release** = the guided notebooks run end to end on the synthetic dataset,
   outputs included. No other example modes are needed for now (the LDS, 2026-11-03).
6. **Users may copy the notebooks and explore.** Production runs, registered models and reports never
   depend on notebook code (D-039).
7. Entry points apply the environment adapter first (compat shim, Spark session).

## Design constraints
- No logic in `__main__.py` beyond parsing arguments and calling the API.
- No HTTP / scheduler layer. Scheduling, if any, calls the CLI.

## Interface
In `core_modelling/run.py`, `core_modelling/__main__.py`, `core_modelling/runs.py` (`list_runs`,
`show_run` and `sign_off`, which the commands `runs`, `show-run` and `decide --sign-off` call) and
`notebooks/01_target_factory.ipynb`.
- `run(config_paths: str | Path | list[str | Path], env_path=None, stages=None, entity=None,
  run=None) -> dict` (public, D-024): the stages (default: every built one; the asked ones always run in
  `STAGES` order, whatever order they are given in) for the entities (the one given, which every
  config must list; default: the configs' entities, which must agree) of one config or a list;
  per entity and stage what the stage returned. An empty list, an unknown stage or an entity
  some config lacks fails before anything runs. `STAGES` is the dict stage name → function
  `(cfgs, entity, env, spark)` over the list of configs: `target_factory` (`run_target_factory`
  per config, then one `save_model_input` for them all when they name a model input, D-131; it
  returns `{"summary": {use_case: TargetSummary}, "model_input": path}`, the path only when one
  is saved), `eda` (`run_eda` per config, the paths per use case), `feature_checks`
  (`run_feature_checks` per config, the paths per use case), `training` (one numbered run per
  config) and `evaluation` (`run_evaluation` per config, the paths of its `evaluation/` folder
  per use case; `run` names the run to evaluate), in that order; each stage function
  resolves the config itself (`resolve_config`) and saves the resolved config with its artifacts.
  `register` and `infer` are commands of their own, not stages of `run`.
- CLI: `python -m core_modelling run <config>… [--stages …] [--entity …] [--run …] [--env …]`, `decide`
  ([config](config.md)) with `--keep`, `--findings` and `--sign-off --run r007`, `runs` and
  `show-run` (these three need `--entity`; requirement 1); `__main__` parses and calls.
  `check`, `register`, `registered`, `infer` and `init` are built. `init`
  makes a new use case's folder, with its config from the template and the guided notebooks
  copied out of the clone, and leaves an existing file alone (D-137); each command's arguments are in its owner doc.
- Public API of M2.2: `run_eda`, `run_feature_checks`, `StageResult` and
  `pivot_target` (the table in [architecture](../architecture.md#public-api)); the stage
  functions return a `StageResult` that the notebooks display.
- `notebooks/01_target_factory.ipynb`: the guide cell, the setup cell (`load_environment`,
  `get_spark_session`, `load_config`), `run_target_factory`, `save_model_input`,
  `build_frames(stage="eda")` with the snapshot's summary, the population counts and the tags' shares. `tests/test_run.py` checks
  that every shipped notebook imports from the Public API only and defines nothing, and runs
  every stage on the two example configs at once
  (`test_run_two_configs_runs_every_stage`).

## Open questions
- Where use cases live and how users get the notebooks (OD-02). Leaning: one repo per entity ×
  domain, with a use case branching into its own repo as it grows; not one shared repo with code
  folders. The notebooks' setup cell finds the configs from the package's location, which works
  on an editable install only: run from a use-case repo with the wheel installed, the setup
  cell must name that repo's own config and environment paths.
- The package ships in the base image through Nexus, which sets each use case's default framework
  version; the use case pins it (D-024, D-047). A use case can also take a newer framework version within its base image's
  year, as a newer package in the same image (D-047). Still open: the release mechanics (OD-04).
  A use case is one config and its audit log; a repo may hold several similar use cases, each with
  its own, and extension code lives in the repo that holds the use case, never in the framework
  (D-006).
