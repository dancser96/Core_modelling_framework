# Run modes: CLI, Python API, guided notebooks
**Status:** built; `promote`, `deploy` and experiment sweeps are not (2026-12-22) · **Legacy:** `run_product.py`, `notebooks/`
**Related:** [config](config.md) · [audit log](audit_log.md) · [environment](environment.md) ·
[dataset](dataset.md) (the window ablation) · [lifecycle](lifecycle.md) · [inference](inference.md) ·
[notebooks](../../notebooks/README.md) · D-006, D-022, D-023, D-024, D-033, D-039, D-047, D-083, D-125, D-131,
D-132, D-137 · OD-02, OD-04

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
The same functions, used three ways. The framework is a versioned library, not a service (D-024), so
a user can see and debug what runs.

- **Guided notebooks,** one per step, for interactive work and learning. They load, call and
  display, and define nothing ([rules](../../notebooks/README.md)).
- **The CLI,** `python -m core_modelling <command>`, for automated and production runs.
- **The Python API,** one public function per stage plus `run`
  ([the list](../architecture.md#public-api)).

`run <config>` alone runs Target Factory, EDA, Feature Checks, Training and Evaluation, in that
order. Registering and scoring are commands of their own.

## Level 2: How it fits together
**One `run`:**
1. The request is checked before anything runs (the refusals are below).
2. The configs and the environment file are loaded, then the Spark session is opened.
3. Each stage runs over every config before the next one starts, in the fixed order, whatever order
   the stages were named in. One line per config says what runs, so the last line printed names the
   one that failed.
4. EDA, Feature Checks, Training and Evaluation each replay the audit log themselves and save the
   resolved config with their artifacts. Target Factory runs on the config as loaded.

**What connects to what:**
- **Model input.** Configs that name the same one share one save. A default run keeps a saved table
  that all of them accept; naming `target_factory` rebuilds it, which new source periods need
  ([dataset](dataset.md#model-input-d-131)).
- **Missing analysis.** At `autonomous`, `run` first runs whichever of EDA and Feature Checks the
  data definition lacks. `run_training` and `run_evaluation` called alone refuse (D-132).

**How it is checked.** `tests/test_run.py` runs two configs through every stage, sign-off,
registration and scoring, and checks that every shipped notebook calls only the Public API and
defines nothing; `test_cli.py` covers the arguments and `test_use_case_init.py` the new folder.

## Level 3: Details

### Requirements and design constraints
1. `__main__.py` parses and calls; no logic. No HTTP or scheduler layer: a scheduler calls the CLI.
2. An entry point applies the environment adapter first (compat shim, Spark session).
3. Gated steps are separate commands, run by different actors: the change-request process runs
   `deploy` (D-033).
4. No option overrides the automation level: it changes by a config edit or an audit-log entry
   (D-023).
5. The default stages are frozen from release 1.0: a stage built later runs only when named, so an
   unchanged `run <config>` keeps doing the same.
6. Users may copy the notebooks and explore. Production runs, registered models and reports never
   depend on notebook code (D-039).
7. A release ships the guided notebooks run end to end on the synthetic data, outputs included.
8. **Experiment sweeps** (not built, name undecided): a function that runs one config with a single
   field varied, everything else fixed, and compares the variants on one validation period. It picks
   on train and test metrics only; validation is reported (D-083). The first use is the
   [window ablation](dataset.md#why-these-choices-hold).

### The commands
Each takes `--env <file>`, except `init`; without it, `$CORE_MODELLING_ENVIRONMENT` names the file.

| Command | Does | Owner doc |
|---|---|---|
| `run <config>… [--stages …] [--run r007]` | runs the stages; `--run` names the run to evaluate (default: the latest) | this one |
| `decide <config> --reason R` with one of `--exclude`, `--include`, `--keep [--findings …]`, `--set PATH=VALUE`, `--revert-to N`; `--evidence` optional | records a decision | [audit log](audit_log.md) |
| `decide <config> --sign-off --run r007 --reason R` | signs off a run's features | [audit log](audit_log.md) |
| `decide <config> --copy-from <definition>` | copies the feature decisions of another data definition; takes no reason | [audit log](audit_log.md) |
| `decide <config> --update-reason N --reason R` | rewrites the reason of entry N | [audit log](audit_log.md) |
| `runs <config>`, `show-run <config> --run r007` | list the runs, show one | [model bundle](model_bundle.md) |
| `register <config> --run r007 [--note T]`, `registered [use_case…]` | publish a signed-off run as a version, list the versions | [lifecycle](lifecycle.md) |
| `infer use_case… --period YYYY-MM-DD [--version U=V] [--source N=T] [--from-batch B]` | scores registered versions on one period | [inference](inference.md) |
| `check [--install]` | checks the workspace; exits non-zero on a failure | [environment](environment.md) |
| `init <folder> --config NAME [--entity E]` | starts a use case's folder | below |

`check` and `init` start even when a model library is missing. `init` copies the guided notebooks and
the config template out of the clone and points them at the new config. An existing file is left
alone, and the line printed for a skipped notebook says that it still names the config it was written
for.

### What `run` refuses, and returns
Refused before any stage runs: no config; an unknown stage, naming the built ones; a config of
another entity than the environment file's; `--run` unless Evaluation is the only stage and there is
one config; Training or Evaluation when `time.validation_period` is null after the audit log.

It returns a dict by stage. `target_factory` holds `summary` (a `TargetSummary` per use case) and
`model_input` (the path per model-input name); every other stage holds, per use case, the paths it
wrote.

### Code map
`run.py` (`run`, and `STAGES`, stage name → function, in run order), `__main__.py` (the parser and
one function per command), `use_case_init.py` (`init_use_case`).

### Interface
Public: `run(config_paths, env_path=None, stages=None, run=None) -> dict`. Everything the commands
call is in [architecture](../architecture.md#public-api).

## Open questions
- Where use cases live and how users get the notebooks (OD-02). Leaning: one repo per entity and
  domain, a use case branching into its own as it grows. The notebooks' setup cell finds the configs
  from the package's location, which works on an editable install only.
- The release mechanics (OD-04). The package ships in the base image, which sets the default version,
  and the use case pins its own (D-047).
