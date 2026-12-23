# Architecture

**Status:** built up to Inference. `promote`, `deploy`, the production tier and Monitoring are
designs (M3); how deep each part is built: the status table in [UPDATES](UPDATES.md). This file is
the map: when code diverges from it, update this file (`CLAUDE.md` §8). Why the framework exists and
what it aims for: [project](context/project.md). Terms: [glossary](glossary.md).

**Verdict:** a versioned Python library of plain functions, driven by one config file per use case.
- Each stage runs alone, from guided notebooks, the CLI or the Python API, and writes its own
  artifacts. EDA and Feature Checks together are a product within the product: a data-analysis
  report in its own right; the other reports are the model results, the model card and monitoring.
- An environment adapter isolates everything bank-specific.
- A three-tier lifecycle (local → registered → production) keeps a large estate of models
  maintainable.

## 1. Framework vs use case

- **Framework** (versioned library, pinned per use case):
  - `src/core_modelling/`: plain functions;
  - guided notebooks: interface + learning;
  - CLI + Python API: automated / production runs.
- **Use case** (one modelling problem):
  - one config file (the intent, for one entity) and its decision audit log (D-006);
    a repo may hold several similar use cases (which repos: OD-02);
  - extension functions, only at named points (mostly Target Factory), in the repo that holds the
    use case;
  - its own copies of the guided notebooks, to explore in.

There is no service layer (D-024). Each use case pins the framework version it runs with, upgrades
at its own pace, and scores its models with that version (D-047). Many versions therefore write to
the same shared tables at once, so a new version must not break use cases or those tables
(`CLAUDE.md` §2). The package ships in the base image through Nexus, so the image a use case starts
on sets its default version, which the use case pins and may raise within the image's year
(D-024). Still open: where use cases live (OD-02) and the release mechanics (OD-04).

## 2. Stages

Every stage can be called alone from a config and writes its own artifacts. An end-to-end run calls
them in order (D-028).

| Stage | Consumes | Produces | Doc |
|---|---|---|---|
| **target_factory** (optional) | The target source (or a feature source's column) | Targets + target lineage, passed on in memory or saved with the joined sources as the model input, one table for one or several use cases (D-131); labels for scored periods, for monitoring (M4) | [target_factory](components/target_factory.md) |
| **eda** | Data definition (entity, sources, eligibility, target spec, observation window, candidates); `eda.*`, `strata.*`, `features.kinds` | The snapshot collected whole and the window as one Spark counts table; the statistics, ranking and key features; the ledger created; `eda.json`, the tables, the EDA report (D-135) | [eda](components/eda.md) |
| **feature_checks** | EDA's artifacts only (its tables, `eda.json`, the ledger) + `feature_checks.*` | Findings (flags that hold features out of training, notes), the proposed decisions, the ledger's check columns, `feature_checks.json`, the compared periods, the report (D-134) | [feature_checks](components/feature_checks.md) |
| **training** | Resolved config and features + train split | Local-tier run: the numbered run folder with the model bundle, the per-run ledger, `analysis/` and `training/` ([model bundle](components/model_bundle.md); no refit on more data in Phase 2, D-052) | [training](components/training.md) |
| **evaluation** | Model + test + OOT validation + baselines | Metrics (overall and stratified), the report's views, comparisons, the model results report, the model card and the drift reference (D-054, D-141) | [evaluation](components/evaluation.md) |
| **register** | Local run + the feature sign-off (its one gate, D-033) | Registered version (immutable, hashed) | [lifecycle](components/lifecycle.md) |
| **promote** | Registered version + approved PR | Promotion record + verified deployment bundle | [lifecycle](components/lifecycle.md) |
| **deploy** | Promoted bundle, run by the change-request process | Production copy (by default retrained on the same data definition before it scores, D-052) + production record | [lifecycle](components/lifecycle.md) |
| **inference** | Registered versions (each use case's newest, or pinned) + a period, in the sandpit; production's models from M3 | Batch-scoped scores + the batch's record | [inference](components/inference.md) |
| **monitoring** | Scores, inputs, drift reference, matured labels, baselines | Monitoring tables + report | [monitoring](components/monitoring.md) |

**Cross-cutting pieces:**
- [config](components/config.md) and the [decision audit log](components/audit_log.md)
- [dataset](components/dataset.md): observation window, frames, the model input, splits, sampling
- [feature ledger](components/feature_ledger.md)
- [reporting](components/reporting.md)
- [environment adapter](components/environment.md)
- [run modes](components/run_modes.md)
- [synthetic data](components/test_harness.md) (dev only)

**Due-diligence gate (§4.13):** training requires EDA and Feature Checks artifacts for the same
data-definition hash. At `autonomous`, `run` produces missing ones before Training. A person signs
off the final feature list after training and before any model is registered: one gate, at every
automation level (D-031).

**Integrations (first release, D-021):** the feature store upstream, where a use case's data comes
in, so no later stage knows about it (alone or with other sources, OD-26), thin; and the data
observability framework, to which every deploy points the model's source tables, with nothing built
for it.

## 3. Config

- **One config file per use case** (unless it bloats, D-043), plus its decision audit log (D-006),
  written in YAML and validated by Pydantic v2; the Pydantic model is the programmatic API. It
  carries `schema_version`, `task`, `automation_level` and `decision`: shared sections
  (`decision`, `data`, `time`, `features`, `strata`) plus one section per stage (D-129). Details:
  [config](components/config.md).
- **Shared tables** (registry, scores, monitoring, model cards, labels) are written and read by
  many pinned versions at once (D-047), so they follow one rule (D-007): every row carries
  `schema_version` and `framework_version`; within a major version columns are only added
  (nullable), never renamed, retyped or removed; readers select columns by name and ignore
  unknown ones; removal only at a major bump, which keeps old readers for one image lifetime.
  The promise is about outputs (D-007): what a version writes or saves (shared tables, configs,
  bundles, other artifacts) stays similar and readable, while internals change freely. The 0.x
  pre-release writes only to sandpit and local paths; shared formats freeze from the first row
  release 1.0 writes inside the bank.
- **`conf/base/`** is committed and holds the use-case configs, the two templates and the
  environment file's example. **`conf/local/environment.yml`** is gitignored and holds the
  environment facts only, under its own schema (Spark settings, roots, the physical sources of its
  entity, the collect budget, the theme). It is loaded beside the config, never merged into it, and
  sits outside every hash (D-130; [environment](components/environment.md)).
- **The model input:** one saved table per name (`data.model_input`), written by Target Factory for
  one or several use cases that share the entity's feature sources, keys and period: the sources
  joined plus one target column per use case, nothing else. Eligibility, the candidates, the
  contract checks and the client split are derived on read from each reader's config, so a change to
  them keeps the table. Without the field the frames are built in memory (D-131;
  [dataset](components/dataset.md#model-input-d-131)).
- **Automation levels** (`autonomous` / `assisted`; `manual` later) fill no setting. They differ in
  one thing: at `autonomous`, `run` first runs an EDA or Feature Checks that Training misses, at
  `assisted` it refuses. Who decides what:
  [config](components/config.md#decision-points-and-the-automation-levels-d-132). The **decision**
  drives the metric and what reports emphasise; no pass or fail gate is built (D-032).
- **Stepwise sections:** eligibility is an ordered list of named steps that log rows in → out and
  the reason; the feature checks are one typed mapping of five steps run in a fixed order, each
  logging its findings per feature with the value and the threshold (D-137). The feature ledger
  carries the per-feature trail.
- **Resolved config:** the config with the audit log's entries replayed and the held features filled
  in, saved with every artifact and report as plain data, with a housekeeping block (framework
  version, time, identities). Reports and reproduction use only resolved configs.
- **The audit log** holds people's decisions only, one entry each, and never changes the data
  definition (D-125). No entry is deleted or renumbered; a `revert` goes back to an earlier state
  ([audit log](components/audit_log.md)).
- **The config itself freezes** in its data part (sources, keys, period, target spec, target window)
  once the model input is saved, or at the first EDA run when the frames are built in memory.
  Eligibility, the observation window and the candidates change only by a new config, which reruns
  EDA onwards but keeps the saved table.
- Breaking a schema follows `CLAUDE.md` §2 (version bump + migration + test).

## 4. Time model and splits

The unit of analysis is a **period** (`time.period`: month, week or day; one row per unit per
period, held as its last day, D-129). Train and test are all eligible unit-periods in the
observation window `t1 … tk`, split by client. Validation is the OOT period `v ≥ tk + w`, so its
target window never overlaps a training target window. Inference periods come after `v`. The
full timeline, span by span, is owned by [dataset](components/dataset.md#time-model).

Features are as-of each observation period; targets look forward `(1, w)` periods. Validation is
a single period for panel tasks (series tasks will need rolling validation). EDA analyses one
snapshot period of the window on every client and reads the window and the later compared periods
as Spark counts over the eligible rows; Feature Checks judges EDA's artifacts (D-135). Labels are
included, and label-based views never show periods after the window; the
train/test client split happens after Feature Checks, and from Training on, fitting, automated
selection, calibration and every choice use train-split clients only. Label-free comparisons may
use later periods except `v` (D-030). The cost, stated in the model results report: feature
decisions in EDA and Feature Checks have seen test clients' labels, so `v` stays the one honest
number.

## 5. Model lifecycle

`training → LOCAL → register → REGISTERED → promote → deploy → PRODUCTION`. Inference scores
registered versions only, never a local run (D-143); production's models come with M3. Gates,
sign-off, the change-request path and the open questions are owned by
[lifecycle](components/lifecycle.md).

- **Identities:** the config's hashes are owned by
  [config](components/config.md#identities-d-088-d-125-how-the-hashes-work), the run's and the
  model's by [model bundle](components/model_bundle.md#the-hashes), and
  [the hashes](guides/identities.md) explains them all with diagrams. A run is numbered per use case
  (`r007`); a scoring batch is named by the call's time and the version that scored; the code version
  is the framework version, and no repository commit is stored (D-144 (f)). The model key is
  (entity, domain, use case, split), with split = `all` in Phase 2.
- **The model bundle is a versioned artifact:** every part as plain data, JSON where possible;
  what is promoted is never pickle, while the sandpit (the local and registered tiers) may save any
  format. The bundle is plain data from Training on and `register` copies it byte for byte, so
  every registered version stays promotable without unpickling, and `promote` takes it (D-051).
- **Retraining in production is the default deploy path in Phase 2** (D-033, D-052): `promote`
  carries the recipe, and production refits it on the same data definition before it scores, so the
  parameters differ only because production data differs from sandpit data. The retrain must pass a
  check against its evaluated parent, never on the validation period. Deploying the fitted model
  without a retrain is also allowed, and the sandpit has no refit command. The check, its tolerances
  and what happens on a failure: [lifecycle](components/lifecycle.md). Whether production has the
  data and compute stays open with the platform / MLOps team (OD-27).
- **A DS session never writes to production** (D-033).
- **The batch's record** (`_batch.json`) links a scoring batch to the versions that produced it;
  reproduction verifies the hash before loading ([inference](components/inference.md)).
- Production paths are separate from the sandpit (D-033, D-051); the folder layout per entity ×
  domain is open (OD-06), so path construction stays in the environment adapter.

## 6. Baselines and monitoring

- Baselines are declared in config before results: `population_base_rate` (default; the standard for
  business reporting), `single_feature`, `previous_model`, `historic_predicted_rate`
  ([config](components/config.md)).
- Evaluation writes a **drift reference** per run, on the true population, and Target Factory
  builds labels for scored periods (D-054).
- Monitoring has four layers (D-040). Phase 2 builds their frame properly and keeps the content
  light (D-040):
  - operational health and input/score drift: a deep frame, a few measures with flags;
  - realised performance against baselines: thin, built so it works as soon as outcomes exist;
  - business impact: a stub.

  Source-table quality is the data observability framework's (D-021); tooling and dashboards are
  the platform / MLOps team's (D-079). Details: [monitoring](components/monitoring.md).

## 7. Run modes

- **Interactive:** guided notebooks, one per stage. They load the config, call the stage and display
  its artifacts. Users may copy them and explore; production never depends on notebook code (D-039).
- **Automated / production:** the CLI (`python -m core_modelling <command>`) and the matching Python
  API. `run` takes one or several configs and runs the named stages in order; it saves one model
  input per `data.model_input` name, for the configs that share it. The commands and what each
  refuses: [run modes](components/run_modes.md#the-commands). Scheduling, if any, calls the CLI.
- **Experiment sweeps:** run one config with a single field varied (e.g. the observation window) and
  compare the variants on train and test metrics, weighted. The validation period is reported,
  never chosen on (D-083): in Phase 2 reports show it everywhere, and people are trusted not to
  choose on it. The same mechanism is what the LLM branch will later drive.

## 8. Generality without frameworks

- **Task:** every task-specific hook (target builder, EDA ranking, leakage screen, selection rule,
  contract checks, baselines, metrics, views, calibration, output columns…) lives in one per-task
  spec dict keyed by `task` (D-050). Panel tasks come first: binary and regression in Phase 2
  (D-020). A task that is not built is refused with a clear message.
- **Domains, entities, sources:** configuration only; never names in code; no data merged across
  entities (D-034).
- **Scale:** Spark prunes and samples, training is single-node on the collected sample, and scoring
  runs in Spark executors or, in driver mode, on the driver in chunks
  ([dataset](components/dataset.md) explains when that stops being enough).
- **Defaults:** every default is written out in the config schema and explained in the reference
  template; the declared decision drives the metric. No hidden magic.

## 9. Reports

The stages that write reports (EDA, Feature Checks, the model results in Evaluation and Monitoring,
plus the model card; D-036) render through one shared renderer as self-contained HTML (pandas Styler
tables + plotly with embedded plotly.js). Each report has a summary page with a choices block, then
core views, extended views ("not available: reason" where a view is incompatible) and an appendix;
each stage's own doc lists its views. Chart axes follow the data. Details:
[reporting](components/reporting.md).

## 10. Environment adapter

The adapter (`environment.py`, with `transport.py` and `_compat.py`) owns:
- the Spark session
- the compat shim
- the transport (the session's Hadoop file library, on the workspace's disk and on HDFS alike) and
  driver mode (D-144)
- path construction, per root (`data`, `shared`) and use case (the root is the entity's area, D-136)
- source resolution (logical source → a parquet path or table, or the feature store:
  OD-26)
- the report theme's location (not built: the environment file's `theme` stays null)

Everything it needs comes from the environment file, `conf/local/environment.yml`, loaded beside
the config under its own schema (D-130). Framework code calls only its functions. On a laptop the
environment file points the logical sources at the synthetic dataset. See
[environment](components/environment.md) and
[`docs/context/environment.md`](context/environment.md).

## 11. Package layout

One line per module or folder. Each module's docstring says what it holds, each package's
`__init__.py` lists its modules, and each component doc has a code map.

- `src/core_modelling/`
  - `__main__.py`: the CLI; `run.py`: `run`, the stages in their order and the default ones
  - `_compat.py`: the numpy and PySpark shim, imported before anything else (T1)
  - `environment.py`: the environment file, the Spark session, source reading, paths
  - `transport.py`: files on the disk and on HDFS alike
  - `environment_check.py`: the workspace check; `libraries.py`: a library's version
  - `use_case_init.py`: a new use case's folder
  - `config/`: the schema, the migrations, the hashes, replay and the audit log
  - `tasks.py`: `TASK_SPECS`, every task-specific choice but the ones the schema checks at load
    (`TASK_CHOICES` in `config/schema.py`)
  - `periods.py`: the unit of analysis; `sources.py`: a source read with its keys renamed
  - `target_factory.py`: the targets and their lineage
  - `dataset/`: the panel, eligibility, the contract, the split, the folds, the frames, the saved
    model input, Inference's rows
  - `statistics/`: every statistical calculation, shared by all stages (D-137)
  - `artifacts.py`: a stage's folder, result and digests; `stage_warnings.py`: a warning as a record
  - `ledger.py`: the feature ledger
  - `eda/`, `feature_checks/`: one package per stage: `run.py`, the calculations, `report.py`
  - `training/`: `features/` (the gate, the train rows, the selection), `fitting/` (the search, the
    fold models, the calibration, drop and refit), `records/` (what a run stores)
  - `runs.py`: the run folder, listing runs, the sign-off; `run_artifacts.py`: a run folder as later
    stages read it
  - `model/`: what every user of a trained model shares: the encoder, the families, the bundle,
    scoring
  - `evaluation/`: `metrics/`, `explanation/`, `views/`, `records/` (the card's facts, the drift
    reference), `compare.py`
  - `lifecycle/`: `register` and the version store
  - `inference/`: the versions chosen, the checks, the published batch
  - `reporting/`: the HTML writer, the charts, the blocks reports share, the model card's pages
- `conf/base/`: the example configs, `TEMPLATE.yml` (the short one a use case copies),
  `TEMPLATE_reference.yml` (every field explained), `environment.example.yml`
- `synthetic/`: the dev-only synthetic data package, not part of `core_modelling`

**Rules the layout rests on:**
- `tasks.py` never imports the reporting side. The two per-task dicts of drawing functions therefore
  stay beside their functions: `CALIBRATION_CHARTS` in `evaluation/views/core.py` and
  `CALIBRATION_LINES` in `reporting/training_views.py`.
- Nothing outside `training/` imports from it but `run.py`, so a run folder is read without
  Training's code or FLAML (`tests/test_code_rules.py`).
- A folder becomes a single module when it only needs one; no empty sub-packages ahead of need. A
  package with more than a handful of modules splits them into role subfolders (D-003).

## Public API

Public = the stage functions, `run`, the CLI commands, the config schema, the decision audit log's
functions, the environment adapter's Spark-session function and the readers below (D-024). The
shipped notebooks call only these, which a test checks against this table. Everything else is
private and changes freely. From release 1.0 a public function's signature and return shape change
only after one minor version of deprecation (`CLAUDE.md` §2); in 0.x they change freely (D-007 (c)).

Arguments and returns are in each component doc's Interface section; the CLI commands and their
flags in [run modes](components/run_modes.md#the-commands). `build_frames` and `save_model_input` are
public because the frames and the model input are what a data scientist explores in a notebook copy.

| Function | Module | Since |
|---|---|---|
| `load_config`, `UseCaseConfig` ([config](components/config.md#interface)) | `core_modelling.config` | 0.2.0 |
| `load_environment`, `get_spark_session` ([environment](components/environment.md#interface)) | `core_modelling.environment` | 0.2.0 |
| `check_environment(env, spark, install=False)`: one row per check, after installing the libraries off their pin when asked to | `core_modelling.environment_check` | 0.7.0 |
| `record_decision`, `show_decisions`, `resolve_config`, `read_resolved_config` ([audit log](components/audit_log.md#interface)) | `core_modelling.config.audit_log` | 0.2.0 |
| `load_entries`: a use case's entries, checked | `core_modelling.config.audit_log` | 0.3.0 |
| `update_reason`: a decision's reason rewritten in place | `core_modelling.config.audit_log` | 0.7.0 |
| `copy_decisions(config_path, from_definition, env_path=None) -> list[Entry]`: the feature decisions of another data definition, copied after Feature Checks has run here | `core_modelling.config.audit_log` | 0.8.0 |
| `run(config_paths, env_path=None, stages=None, run=None) -> dict`: without stages, Target Factory to Evaluation, a set frozen from 1.0, so a stage built later runs only when named; the last argument names the run to evaluate | `core_modelling.run` | 0.2.0 |
| `run_target_factory`, `TargetSummary` ([target factory](components/target_factory.md#interface)) | `core_modelling.target_factory` | 0.2.0 |
| `build_frames`, `save_model_input`, `Frames` ([dataset](components/dataset.md#interface)) | `core_modelling.dataset` | 0.2.0 |
| `StageResult`: what every stage from EDA to Evaluation returns | `core_modelling.artifacts` | 0.3.0 |
| `run_eda`, `pivot_target`, `lift_by_group`, `compare_sides`, `rate_by_period` ([eda](components/eda.md)) | `core_modelling.eda` | 0.3.0 |
| `run_feature_checks` ([feature checks](components/feature_checks.md)) | `core_modelling.feature_checks` | 0.3.0 |
| `feature_dir`: the folder of a data definition's artifacts | `core_modelling.environment` | 0.3.0 |
| `read_stage`: a stage's stored result; `list_data_definitions(env, cfg)`: the use case's data definitions, the config's first, a damaged one with its reason | `core_modelling.artifacts` | 0.3.0 |
| `read_ledger` ([feature ledger](components/feature_ledger.md)) | `core_modelling.ledger` | 0.3.0 |
| `run_training`: each call trains a new numbered run ([training](components/training.md)) | `core_modelling.training` | 0.4.0 |
| `list_runs`, `show_run`, `sign_off` ([model bundle](components/model_bundle.md#interface)) | `core_modelling.runs` | 0.4.0 |
| `load_bundle`, `Bundle`, `score_frame` ([model bundle](components/model_bundle.md#interface)) | `core_modelling.model` | 0.4.0 |
| `run_evaluation`, `compare_runs` ([evaluation](components/evaluation.md#interface)) | `core_modelling.evaluation` | 0.4.0 |
| `register`, `list_registered`, `fetch_registered` ([lifecycle](components/lifecycle.md#interface)) | `core_modelling.lifecycle` | 0.7.0 |
| `run_inference`, `read_scores` ([inference](components/inference.md)) | `core_modelling.inference` | 0.7.0 |
| CLI `run`, `decide` | `python -m core_modelling` | 0.2.0 |
| CLI `runs`, `show-run` | `python -m core_modelling` | 0.4.0 |
| CLI `check`, `register`, `registered`, `infer`, `init` | `python -m core_modelling` | 0.7.0 |

## Artifact inventory

Every artifact a version writes, with its version field, who writes and reads it and the
compatibility rule (D-007 (d)). The formats are in their owner docs. **Unless a row says otherwise,
a reader refuses another version and names the fix, which until 1.0 is usually to rerun the
stage that wrote it** (D-007 (c)). The versions, keys and columns are pinned by `tests/test_stored_formats.py`.

| Artifact | Owner doc | Version field | Written by | Read by | Rule |
|---|---|---|---|---|---|
| Use-case config | [config](components/config.md) | `schema_version` (1) | the DS | every stage | migrated at load; an older version loads with a warning, a newer one fails loud |
| Environment file | [environment](components/environment.md) | `schema_version` (1) | the platform / the DS | every stage | as the config |
| Audit log entry | [audit log](components/audit_log.md) | `log_schema_version` (1), `hash_version` | people, through `record_decision`, `copy_decisions` and `sign_off`; `register` | `resolve_config`, `show_decisions`, the sign-off and register checks | never deleted or renumbered; only `update_reason` rewrites one, its reason. From 1.0 a new entry field bumps the version |
| `definition.json`, beside the log | [audit log](components/audit_log.md#storage) | `definition_schema_version` (1) | the first entry | the audit log's own check, people | never rewritten |
| `compared_periods.json`, beside the log | [audit log](components/audit_log.md#storage) | `compared_periods_schema_version` (1) | Feature Checks, and `copy_decisions`, which adds its source's periods | the check of a new validation period | only grows; a damaged file is restored, never deleted |
| Exported log (`decisions.json` in a version) | [audit log](components/audit_log.md#storage) | `log_export_schema_version` (1) | `register`, the whole log | people, audits | taken just before publishing, so without its own `register` entry |
| Resolved config (`resolved_config.yml`) | [config](components/config.md) | `schema_version` (the config's), `housekeeping.hash_version` | `resolve_config`, every stage from EDA on | every later stage, the reports | read through `read_resolved_config`, migrated like a config |
| Model input (the table + `_model_input.json`) | [dataset](components/dataset.md#model-input-d-131) | `schema_version` (5), `hash_version` | `save_model_input` | every later stage | refused when what it is keyed by differs (sources, keys, period, a target spec) or periods are missing; not on another eligibility, window, split or candidate list |
| EDA artifacts (`eda.json`, `tables/`, `log.json`, `resolved_config.yml`, `report.html`) | [eda](components/eda.md) | `schema_version` (6) | `run_eda` | Feature Checks, Training | rewritten whole per run; refused when the settings or the sources moved |
| Feature Checks artifacts (`feature_checks.json` and the same files) | [feature_checks](components/feature_checks.md) | `schema_version` (5) | `run_feature_checks` | the resolved config (the held features), Training, the sign-off view | as EDA's |
| Feature ledger (`ledger.parquet` + `_ledger.json`) | [feature_ledger](components/feature_ledger.md) | `ledger_schema_version` (3) | EDA creates, Feature Checks appends | Training, Evaluation, the reports, the model card | a stage never rewrites another's columns; the sidecar's run tokens pair it with the stage jsons |
| Run record `run.json` | [model bundle](components/model_bundle.md) | `run_schema_version` (2) | Training, first | every later reader of the run | never rewritten |
| Model bundle (`bundle/`: the model file, `bundle.json`, `manifest.json`) | [model bundle](components/model_bundle.md) | `bundle_schema_version` (2), `manifest_schema_version` (2), the encoder's `schema_version` (2) | Training | Evaluation, Inference, `register` (copies it byte for byte) | plain data, never pickle; `model_hash` recomputed at every load |
| Per-run ledger (`ledger_run.parquet` + `_ledger_run.json`) | [feature ledger](components/feature_ledger.md#the-per-run-part) | `ledger_run_schema_version` (6) | Training, once | Evaluation, the sign-off view, the model card | never rewritten |
| Run copy of EDA's and Feature Checks' output (`analysis/`) | [training](components/training.md#what-training-writes) | `analysis_copy_schema_version` (2) | Training | Evaluation, the drift reference, the card; `register` copies the two reports and the findings into the version | a rerun of EDA never changes an older run |
| Training artifacts (`training/`) | [training](components/training.md#what-training-writes) | `schema_version` (6) | `run_training`, `training.json` last | Evaluation, `list_runs`, `show_run`, the sign-off view | a run without `training.json` is listed as incomplete; an all-null text or list column is stored as parquet type `null` (T44) until the tables get typed schemas before 1.0 |
| Run folder as a whole | [model bundle](components/model_bundle.md#the-run-folders-contract) | each piece's own | Training | every later stage, through `open_run_folder` | checked once, when it is opened: each piece's version, the files, `model_hash` |
| Evaluation artifacts (`evaluation/`) | [evaluation](components/evaluation.md#what-evaluation-writes) | `schema_version` (5) | `run_evaluation`, `evaluation.json` last | `compare_runs`, `list_runs`, `show_run`, `register`, Monitoring | written whole by each run; never touches the rest of the run folder |
| Model card (`model_card.json`, `model_card_page.html`) | [reporting](components/reporting.md#the-model-card) | `schema_version` (4) | Evaluation; `register` writes the version's copy | `register` | facts only; the version's copy fills in the model key, the sign-off and the lifecycle |
| Drift reference (`drift_features`, `drift_edges`, `drift_scores`, `_drift_reference.json`) | [monitoring](components/monitoring.md) | `drift_reference_schema_version` (3) | Evaluation | `register` (copies it byte for byte), Monitoring | belongs to the run's `model_hash`; a re-evaluation never touches a version's copy |
| Registered version (`<use_case>/06_models/v003/` on the shared root) | [lifecycle](components/lifecycle.md#a-registered-version) | `registration_schema_version` (1) | `register`, published whole by one rename | `list_registered`, `fetch_registered`, Inference | never rewritten; every file's SHA-256 checked at every open; one of another version is listed as not readable; file and folder names frozen from 1.0 |
| Scores (`<use_case>/07_model_output/period=…/scoring_batch_id=…/` on the shared root) | [inference](components/inference.md) | the `schema_version` column (1), repeated in the batch's record | `run_inference`, once per batch | `read_scores`, any engine, Monitoring | a rerun is a new batch; columns are only added, at the end. `read_scores` reads a batch of any scores version and returns its own columns |
| Batch record (`_batch.json` in the batch's folder) | [inference](components/inference.md) | `batch_schema_version` (1) | `run_inference`, with the batch | `read_scores`, reinference, Monitoring | a published batch always has it |
| Production records, monitoring tables (M3) | their owner docs | `schema_version`, `framework_version` | their stages | later stages | rows only gain nullable columns within a major version (D-007 (b)) |

**A fact that several JSON files hold has one owner.** A reader takes the fact from the owner;
a copy stays only where the table says why.

| Fact | Owner | Copies that stay, and why |
|---|---|---|
| A run's number | the run folder's name and `run.json` | the stage records, the per-run ledger's sidecar and the audit log's sign-off and register entries, all local. The manifest, the card and the drift reference's sidecar, which travel into a version, name none (D-142 (c)) |
| A run's input (`data_definition_hash`, `config_hash`, `resolved_input_hash`, `replayed_to`, `hash_version`) | `run.json` | each stage record holds its own run's input, which for EDA, Feature Checks and Evaluation can differ from the run's; the manifest holds the model's |
| The model (`model_hash`, `recipe_hash`, the feature signature) | `manifest.json` | `evaluation.json` (the model it scored, checked against the bundle); the card prints them; `registration.json` freezes them; every open checks its model hash against the one the bundle's loader recomputes |
| The final features, the encoder, the task, the family | `bundle.json`, top level | `recipe` repeats them as what a retrain repeats, and the writer refuses a difference; `training.json`'s list is compared when the run is opened |
| The training settings, their digest, the client split | `run.json` | `training.json` (`settings`) |
| The EDA and Feature Checks runs a model was trained against | `run.json` (`analysis`) | `_analysis.json` (`runs`), the copy's own stamp; `training.json` and `_ledger_run.json` hold none |
| When the model was trained | the manifest's `written_at` | `evaluation.json` and the card take `trained_at` from it; `registration.json` freezes it |
| Sampling | `recipe.sampling` holds the spec, `training.json` what happened | two facts, not one |
| Training's metrics, warnings and seconds | `training.json` | `evaluation.json` and the card, so the report and the card are built from one record each |
| The sources read and their digest | each stage record, for its own read | `run.json` (`sources_digest`), which later stages compare |
| Library versions | `bundle.json` (`library_version`: the model's library, compared at scoring) | `training.json` (`library_versions`: all six, as provenance) |
| A registered version's identity | `registration.json` | the manifest (its model hash checked at every open), the card (printed) |

Keys of the local stage records that no code reads (`log.json`, `search_space`, `pruning` and the
like) stay: the helper notebooks print them, and they are the stage's own account of what it did.

## Data folders

`data/` keeps the Kedro-style numbered layers as a naming convention (no Kedro dependency). The
root is one entity's area; under it use case first, then the layer: `<use_case>/04_feature/<ddh>/`
for the audit log, the EDA and Feature Checks artifacts and the ledger, `<use_case>/06_models/r007/`
(one folder per run, [model bundle](components/model_bundle.md#the-run-folder)). Registered versions
(`06_models/v003/`) and scores (`07_model_output/`) lie on the shared root. Reports live beside their
artifacts (D-136). See [`data/README.md`](../data/README.md).
