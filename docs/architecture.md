# Target architecture (Phase 2)

**Status:** target design. **Nothing below is built yet** unless `docs/UPDATES.md` says so. This file
is the map. When code diverges from it, update this file (`CLAUDE.md` §8). Why the framework exists
and what it aims for: `docs/context/project.md`. Terms: `docs/glossary.md`.

**Verdict:** a versioned Python library of plain functions, driven by one config file per use case.
- Each stage runs alone, from guided notebooks, the CLI or the Python API, and writes its own
  artifacts. EDA and Feature Checks together are a product within the product: a data-analysis
  report in its own right; the other reports are model performance, the model card and monitoring.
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
| **feature_checks** | EDA's artifacts only (the counts table, the correlation table, the `client_constant` table, `tables/ranking` with the window's best-order concordance, `tables/concordance_per_period`, `eda.json`, the ledger) + `feature_checks.*` | Findings (flags that hold features out of training, notes), the flag and run entries in the audit log, the proposed decisions, the ledger's check columns, `feature_checks.json`, the report (D-134) | [feature_checks](components/feature_checks.md) |
| **training** | Resolved features + train split | Local-tier run: the numbered run folder with the model bundle, the per-run ledger, `analysis/` and `training/` ([model bundle](components/model_bundle.md); no refit on more data in Phase 2, D-052) | [training](components/training.md) |
| **evaluation** | Model + test + OOT validation + baselines | Metrics (overall and stratified), the report's views, comparisons, the model results report, the model card and the drift reference (D-054, D-141) | [evaluation](components/evaluation.md) |
| **register** | Local run + the feature sign-off (its one gate, D-033) | Registered version (immutable, hashed) | [lifecycle](components/lifecycle.md) |
| **promote** | Registered version + approved PR | Promotion record + verified deployment bundle | [lifecycle](components/lifecycle.md) |
| **deploy** | Promoted bundle, run by the change-request process | Production copy (by default retrained on the same data definition before it scores, D-052) + production record | [lifecycle](components/lifecycle.md) |
| **inference** | Registered versions (each use case's newest, or pinned) + a period, in the sandpit; production's models from M3 | Batch-scoped scores + the batch's record | [inference](components/inference.md) |
| **monitoring** | Scores, inputs, drift reference, matured labels, baselines | Monitoring tables + report | [monitoring](components/monitoring.md) |

**Cross-cutting pieces:**
- [config](components/config.md)
- [dataset](components/dataset.md): observation window, frames, the model input, splits, sampling
- [feature ledger](components/feature_ledger.md)
- [reporting](components/reporting.md)
- [environment adapter](components/environment.md)
- [run modes](components/run_modes.md)
- [synthetic data](components/test_harness.md) (dev only)

**Due-diligence gate (§4.13):** training requires EDA and Feature Checks artifacts for the same
data-definition hash. The `autonomous` level runs them automatically (D-031). A person signs off
the final feature list after training and before any model is registered: one gate, at every
automation level (D-031).

**Integrations (first release, D-021):** the feature store upstream, limited in Phase 2 to M2.1
(M2.1 Foundation), where a use case's data comes in, so no later stage knows about it (alone or with other sources,
OD-26), thin; and the data observability framework, to which every deploy points the model's
source tables, with nothing built for it.

## 3. Config

- **One config file per use case** (unless it bloats, D-043), plus its decision audit log (D-006),
  written in YAML and validated by Pydantic v2; the Pydantic model is the programmatic API. It
  carries `schema_version`, `task`, `automation_level` and `decision`. Shared sections
  (`decision`, `data`, `time`, `features`, `strata`) plus one section per stage, every
  section validated from M2.1 with the level's defaults (D-129). Details:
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
- **`conf/base/`** is committed and holds the use-case configs, the template and the environment
  file's example. **`conf/local/environment.yml`** is gitignored and holds the environment facts
  only, under its own schema (Spark settings, roots, the physical sources of its entity, the collect
  budget, the theme). It is loaded beside the config, never merged into it, and sits outside every
  hash (D-130; [environment](components/environment.md)).
- **The model input:** one saved table per name (`data.model_input`), written from Target
  Factory's notebook or `run a.yml b.yml --stages target_factory` for one or several use cases
  that share the entity's feature sources, keys and period: the sources joined plus one target
  column per use case, nothing else; eligibility, the candidates, the contract checks and the
  client split are derived on read from each reader's config, so a change to them keeps the
  table. Its sidecar is keyed by the shared sources, keys and period plus each use case's
  target-spec hash, never by the data-definition hash; without the field the frames are built
  in memory (D-131; [dataset](components/dataset.md#model-input-d-131)).
- **Automation levels** (`autonomous` / `assisted`; `manual` later) set defaults for every
  stage (D-023); a level changes through a config edit or an audit-log entry, never a CLI
  override; what each level decides by rule and by a person is D-132 (the table in
  [config](components/config.md)). The **decision** drives the metric and what reports emphasise;
  no pass or fail gate is built (D-032).
- **Stepwise sections:** eligibility is an ordered list of named steps that log rows in → out and
  the reason; the feature checks are one typed mapping of five steps run in a fixed order, each
  logging its findings per feature with the value and the threshold (D-137). The feature ledger
  carries the per-feature trail.
- **Resolved config:** the config with the audit-log entries replayed, saved with every artifact
  and report as plain data, with a housekeeping block (framework and library versions, time,
  identities). Reports and reproduction use only resolved configs, and the resolved-input hash covers it.
  The config itself (the intent) freezes in its data part (sources, keys, period, target spec,
  target window) once the model input is saved, or at the first EDA run when the frames are
  built in memory; eligibility, the observation window and the candidates change only by a new
  config, which reruns EDA onwards but keeps the saved table. Every later decision, by a person
  or a rule, is an entry in the decision audit log, never changed or renumbered (a `revert`
  entry goes back to an earlier state without deleting anything; `update_reason` rewrites a
  person's decision reason in place, since a reason feeds no hash, and `tidy_log` removes the
  stage-written entries no longer needed: [config](components/config.md#decision-audit-log-d-125)), and
  replaying the config plus its entries gives a run's resolved input; the log never changes the data definition
  (D-125; design in [config](components/config.md#decision-audit-log-d-125)).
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
number. The window's effects on every
stage are tabulated in [dataset](components/dataset.md).

## 5. Model lifecycle

`training → LOCAL → register → REGISTERED → promote → deploy → PRODUCTION`. Inference scores
registered versions only, never a local run (D-143); production's models come with M3. Gates, sign-off, the
change-request path and the open questions are owned by [lifecycle](components/lifecycle.md).

- **Identities** (D-052, D-088, D-094, D-139): the config hash, the `data_definition_hash`, the
  target-spec hash, the resolved-input hash and the stage settings digest are in
  [config](components/config.md#identities-d-088-d-125-how-the-hashes-work), with the worked
  example; the run's own identities are in [model bundle](components/model_bundle.md#the-hashes):
  - `run_id` = the run number (`r007`), a running number per use case; the hashes the run was
    built from are fields of its `run.json`
  - `feature_signature`, `recipe_hash` and `model_hash`; a retrain in production is one more fit
    of a recipe (the link to its evaluated parent is M3's)
  - model key = (entity, domain, use case, split), with split = `all` in Phase 2
  - `scoring_batch_id` = the call's time and the version that scored (`20261217T010203Z-v001`;
    [inference](components/inference.md#the-folders-and-why))
  - code version = the framework version, `framework_version`; no repository commit is stored
    (D-144 (f))
  - every hash is computed on the migrated canonical form and stored with a `hash_version`
- **The model bundle is a versioned artifact:** every part as plain data, JSON where possible;
  what is promoted is never pickle, while the sandpit (the local and registered tiers) may save any
  format. The bundle is plain data from Training on and `register` copies it byte for byte, so
  every registered version stays promotable without unpickling, and `promote` takes it (D-051).
- **Retraining in production is the default deploy path in Phase 2** (D-033, D-052): `promote`
  carries the recipe, and production refits it on the same data definition (neither more clients
  nor a longer window) before it scores, so the parameters differ only because production data
  differs from sandpit data; deploying the fitted model without a retrain is also allowed. A
  Phase 2 production retrain keeps the window and the clients; only the inference period moves,
  since inference scores the period it is given. Before it scores, it passes the production
  retrain check against its evaluated parent (label-free agreement on the inference period, its
  test-split AUC and calibration per window period, and per-period rows and positive events
  against the parent's EDA artifact, within tolerances declared in the config, never on the
  validation period); failing
  keeps whatever production model is current and is recorded, and at a first deploy the deploy
  fails loud. There is no refit command in the
  sandpit. Retraining on moved or extended data (later periods, all clients, a longer window)
  comes later (D-052). Whether production has the data and compute, determinism and what
  "deployed" records stay open with the platform / MLOps team in M4 (OD-27).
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
- **Automated / production:** `python -m core_modelling run <config> [<config> …] [--stages …]`
  (several configs share one model input, D-131; an empty list is refused, and so is a config of another entity than the environment file's) and the matching Python API, plus
  separate `register` and `registered`, `promote` and `deploy` (M3) commands, `infer`, `init`, `check` (the environment check), and `decide`, which records a person's
  decision,
  the feature sign-off (D-031) and a `revert` included, as an audit-log entry (D-125), or
  rewrites a decision's reason in place.
  Scheduling, if any, calls the CLI.
- **Experiment sweeps:** run one config with a single field varied (e.g. the observation window) and
  compare the variants on the same validation set. A sweep that picks a variant picks on train and
  test metrics, weighted; the validation period is reported, never chosen on (D-083): in Phase 2
  reports show it everywhere, sweep tables included, and people are trusted not to choose on it.
  The same mechanism is what the LLM branch will later drive. Details: [run modes](components/run_modes.md),
  [dataset](components/dataset.md).

## 8. Generality without frameworks

- **Task:** every task-specific hook (target builder, EDA ranking, leakage screen, selection rule,
  contract checks, baselines, metrics, views, calibration, output columns…) lives in one per-task
  spec dict keyed by `task` (D-050). Panel tasks come first: binary and regression in Phase 2 (D-020). Unbuilt tasks fail with a
  clear "not implemented".
- **Domains, entities, sources:** configuration only; never names in code; no data merged across
  entities (D-034).
- **Scale:** Spark prunes and samples, training is single-node on the collected sample, and scoring
  runs in Spark executors or, in driver mode, on the driver in chunks ([dataset](components/dataset.md) explains when that stops being enough).
- **Defaults:** the automation level and the declared decision drive defaults explicitly;
  population size and positive rate inform them, with no hidden magic.

## 9. Reports

The stages that write reports (EDA, Feature Checks, the model results in Evaluation and Monitoring,
plus the model card; D-036) render through one shared renderer as self-contained HTML (pandas Styler
tables + plotly with embedded plotly.js). Each report has a summary page with a choices block, then
core views, extended views ("not available: reason" where a view is incompatible) and an appendix;
the Evaluation report's views are settled (D-141; [evaluation](components/evaluation.md) owns their count; EDA's and Feature Checks' views, D-135). Chart axes
follow the data. Details: [reporting](components/reporting.md), [evaluation](components/evaluation.md).

## 10. Environment adapter

One module owns:
- the Spark session
- the compat shim
- the transport (the session's Hadoop file library, on the workspace's disk and on HDFS alike; built, M2.4 step 1) and driver mode (D-144)
- path construction, per root (`data`, `shared`) and use case (the root is the entity's area, D-136)
- source resolution (logical source → a parquet path or table, or the feature store:
  OD-26)
- the report theme location (not built yet: the environment file's `theme` stays null)

Everything it needs comes from the environment file, `conf/local/environment.yml`, loaded beside
the config under its own schema (D-130). Framework code calls only its functions. On a laptop the
environment file points the logical sources at the synthetic dataset. See
[environment](components/environment.md) and
[`docs/context/environment.md`](context/environment.md).

## 11. Package layout

M2.1 builds the first part; the rest is proposed and confirmed as each component is
built.

- `src/core_modelling/`
  - `__init__.py`: version
  - `__main__.py`: CLI entry: `run` and `decide` (M2.1), `runs`, `show-run` and `decide --sign-off`
    (M2.3), `check` (M2.4 step 1), `register`, `registered` and `init` (M2.4 step 2), `infer` (M2.4 step 3), `decide --update-reason` (M2.4); `promote`, `deploy` later
    (§7; [run modes](components/run_modes.md) owns the list)
  - `_compat.py`: numpy/PySpark compat shim, imported first by `__init__.py` (T1)
  - `environment.py`: the environment file's schema, `get_spark_session`, source reading, paths, `spark_path`
  - `transport.py`: files read, written, listed, copied, renamed and removed through the Hadoop file library the session holds, on the disk and on HDFS (built, M2.4 step 1)
  - `libraries.py`: `library_version`, a library's version read from the imported module (built, M2.4 step 1)
  - `environment_check.py`: `check_environment`, what a notebook or the CLI's `check` shows of a workspace, one row per check; with `install`, a library not at its pin is installed at it (built, M2.4 step 1)
  - `use_case_init.py`: `init_use_case`, the CLI's `init`: a new use case's folder, with the guided stage notebooks and the config template copied out of the clone; it names the config in both, the use case in `07_inference`'s `USE_CASES` and, when given, the entity in the template's `entity:` line; the notebooks under `notebooks/review/` stay behind (built, M2.4 step 2)
  - `config/`: `schema.py` (the Pydantic models, one per section), `levels.py` (`LEVEL_DEFAULTS`),
    `migrations.py`, `identities.py` (the hashes), `replay.py` (the entry model, the
    operations, replay, `open_flags` and `held_features`, `check_resolved` (a loaded config
    refused where the resolved one is needed), `dump_resolved` (its one YAML form)), `audit_log.py`
    (storage, `record_decision`, `update_reason` (a person's reason rewritten in place),
    `record_stage_entry` (the stages' `flag` and `run` entries),
    `record_sign_off`, `record_register`, `export_log` (the given entries as one document),
    `show_decisions`, `resolve_config`), `names.py` (`known_columns`, `check_names`: the
    column names a person typed, checked where they are entered)
  - `periods.py`: `PERIODS`, the unit of analysis (month, week, day: index, start, end, label);
    `label_by_period` and `period_labels`, the per-period dicts every log entry uses
  - `tasks.py`: `TASK_SPECS`, the per-task spec (the target rules, the target-column check, the
    target summary and the contract checks in M2.1; the entries EDA and Feature Checks read
    in M2.2, pointing at `statistics/` for the statistics; Training's calibration entries and
    Evaluation's metrics, score grid and report wording in M2.3). Two dicts of functions stay
    beside their functions, since `tasks.py` must not import the reporting side:
    `evaluation/views/core.py`'s `CALIBRATION_CHARTS` and `reporting/training_views.py`'s
    `CALIBRATION_LINES`
  - `sources.py`: `KEYS` and `HELPER_COLUMNS` (`target`, `split`, `eligible`, `part`, `cv_fold`);
    `source_name`, `source_keys` and `feature_source_names` for a source entry (a name or
    `{source, keys}`); `read_keyed_source`, a source entry with its keys renamed (`unit_id` as a string, a
    non-key column named like a key read as `source_<name>`) and its periods at their end;
    `rename_reserved`, the one naming rule for such clashes; Target Factory, the dataset and
    Inference all read through it (D-129)
  - `target_factory.py`: `build_targets`, `load_targets`, `target_lineage`, `run_target_factory`
    and its `TargetSummary` (the per-period summary and the occurrences per period)
  - `dataset/`: `scoring_rows.py` (`build_scoring_rows`: one period's eligible feature rows for Inference), `panel.py` (the build side: sources joined, one target column per use case, and
    `join_definition`, the definition the model input is keyed by; the read side,
    `prepare_panel`: eligibility, candidates, contract, split), `eligibility.py`
    (who is in: the eligibility steps, the modelling tags, the candidates), `split.py` (the
    client split and sampling), `contract.py` (the contract checks), `frames.py` (`Frames`:
    the snapshot collected with its printout, the Spark rows of the compared periods, the
    modelling frames), `counts.py` (the two Spark passes that build the counts table, the
    client-constant shares and the population counts per period, D-135, and `cap_levels`, a
    collected column's levels named as the counts table names them, which EDA and Evaluation
    share), `model_input.py`
    (the model input saved and read), `folds.py` (the client folds Training's search, selection
    and calibration share)
  - `run.py`: `run`, `STAGES` (`target_factory`, `eda`, `feature_checks`, `training`,
    `evaluation`, in run order) and `DEFAULT_STAGES`, what `run` runs when no stage is named:
    today the same five, frozen from 1.0, so a stage built later runs only when named
  - `statistics/`: every statistical calculation, shared by EDA, Feature Checks and later
    Training, Evaluation and Monitoring (D-137): `cells.py` (the counts table read as cells),
    `concordance.py` (the concordance from the two-way table, its standard error, the
    best-order concordance, Cochran's Q, the shrunk level encoding), `scope.py` (a feature's
    concordance over a scope: its SE, direction, availability guards, null concordance and the
    encoding's prior), `capture.py` (an ordered list cut at shares: lift and capture),
    `distributions.py` (quantile edges, PSI, new levels, `level_text`, standardised differences,
    Cohen's h and d), `intervals.py` (Wilson, t-interval), `association.py` (Spearman, Cramér's V, the
    correlation ratio, the clusters), `calibration.py` (Platt, beta, the offset, the level
    factor), `losses.py` (the decision's metric as a loss on rows, the row concordance),
    `score_cells.py` (a scorer's scores summed into score cells: the grid, the weights and the
    row losses; what `reporting/` shares with `evaluation/` lives here, T50), `metrics.py` (every metric and curve table, from one replicate's
    cells) and `bootstrap.py` (the client bootstrap's intervals from the replicates' cells)
  - `artifacts.py`: `StageResult`, the stage folder, the tables and json written and read, the
    temporary folder renamed on success (D-136); the stages' shared plumbing:
    `SETTINGS_PATHS_BY_STAGE` and the settings digest, `stage_identity` (the head of a stage's
    meta), `read_upstream` (read and check an upstream stage), the run token, `lap`, and the
    local path, time and JSON helpers the ledger, the audit log and the model input use
  - `stage_warnings.py`: a stage's warnings as records (what happened, why it matters, what to do);
    used by Training and Evaluation
  - `eda/`: `population.py` (the funnel, the sources per period, the target per period and by
    stratum, the reference groups), `ranking.py` (the ranking, the key features), `slices.py`
    (the key features at the decision's slices), `profile.py` (the value profile),
    `deep_dives.py` (the group tables,
    quartiles, the strata pivots), `report.py` (the views, the four parts, the warnings), `run.py`
    (`run_eda`), `explore.py` (`pivot_target`, `lift_by_group`, `compare_sides`,
    `rate_by_period`: they read a stage result and change nothing)
  - `feature_checks/`: `findings.py` (the findings' kinds and texts, the finding-row builders),
    `inputs.py` (EDA's artifacts gathered and checked into `CheckInputs`), `measures.py` (the
    measures the steps share), `steps.py` (the `STEPS` dict and the five step functions),
    `decisions.py` (the flag entries a run writes, the proposed decisions; the open flags and the
    held set are `config/replay.py`'s), `report.py` (the views), `run.py` (`run_feature_checks`)
  - `reporting/formats.py`: how numbers read in a report's tables, shared by every report
  - `ledger.py`: the feature ledger (create, append, save, read paired with the stage runs by
    their tokens, `read_candidates`, the decisions derived at render time, `resolve_features`)
  - `model/`: what every user of a trained model shares: `encoder.py`,
    `families.py` with one module per library, `calibration.py` (applying a calibration),
    `bundle.py`, `scoring.py` ([model bundle](components/model_bundle.md#code-map))
  - `runs.py`: the run folder, `run.json`, listing and showing runs, the
    sign-off, the log's view of a run (`signing_entry`, `register_entry`) and the log's tidy
    (`tidy_log`)
  - `run_artifacts.py`: what Training wrote into a run folder, as every later stage reads it:
    the run folder's contract (`open_run_folder`), its readers, and the names the writing and
    the reading side share ([model bundle](components/model_bundle.md#the-run-folders-contract))
  - `training/`, in role subfolders: `fitting/` (`search_space.py`: the ranges, starts,
    constants and FLAML's switches as data; `search.py`: one search per family and its checks;
    `automl.py`: FLAML's side, the splitter, the settings, the log read back; `fold_models.py`;
    `drop_refit.py`: drop and refit, the loss the kept model's fold models lose without one
    redundancy cluster or one family of associated features; `calibrate.py`), `features/`
    (`gate.py`: the gate, the count and kind checks, the `analysis/` copy; `train_data.py`: the
    encoder on train, the frame encoded and selected; `train_statistics.py` and `selection.py`:
    the four rules), `records/` (`ledger_run.py`: the per-run ledger; `run_bundle.py`;
    `signoff.py`: the sign-off table; `tables.py`) and `run.py` (`run_training`); the
    predefined path (Optuna) later
    ([training](components/training.md#function-structure)). Nothing outside `training/`
    imports from it but `run.py`, for `run_training`, so a run folder is read without
    Training's code or FLAML (two tests in `tests/test_code_rules.py`)
  - `evaluation/` (built, M2.3 step 3; [evaluation](components/evaluation.md)):
    - `run.py` (`run_evaluation`: orchestrates only) and `compare.py` (`compare_runs`);
    - `metrics/`: `scores.py` (the one scoring pass and the scores table), `cells.py` (the
      score cells in Spark, with the bootstrap weights), `tables.py` (one scorer's cells as the
      metric tables with intervals), `slices.py` (the slices and the strata's list
      composition), `baselines.py` (the baselines chosen, scored and compared with the model);
    - `explanation/`: `explain.py` (the explanation tables), `permutation.py` (permutation
      importance per cluster and per family), `effects.py` (the effect features, the model's
      mean contribution per EDA group beside EDA's lift);
    - `views/`: `core.py`, `summary.py`, `importance.py` and `explain.py` (the report's views)
      and `report.py` (the compatibility table and the page);
    - `records/`: `card.py` (`check_card_inputs`, `build_card`: the model card's facts),
      `drift_reference.py` (Monitoring's yardstick and its sidecar) and `meta.py`
  - `lifecycle/` (built, M2.4 step 2; [lifecycle](components/lifecycle.md#interface)): `versions.py` (the version store: the next version, publish, open, list, fetch), `register.py` (`register`: the gate and staging) and `record.py` (`build_record`, `registration.json`); promote, deploy and the production records later (M3)
  - `inference/` (built, M2.4 step 3; [inference](components/inference.md)): `choice.py` (choosing the versions: the use cases the call names, their versions, what is refused before scoring), `run.py` (`run_inference`: each chosen use case scored, checked and published), `checks.py` (type conversion, the period's position, the scores' description, the comparison with training) and `batch.py` (the call's time in the batch ids, the scores table, publishing, `read_scores`, `find_batch`)
  - `monitoring/`: health, drift, outcome joins, impact vs baselines
  - `reporting/`: `html.py` (the renderer, plotly.js embedded once; the stage writes the page
    with its artifacts), `charts.py` (the chart primitives with the chart rules), `blocks.py`
    (the choices table, the identity rows, the headline, warnings, "not available" lines and the
    appendix every report ends with), `theme.py` (the neutral palette), `explain_charts.py` (the contribution charts, built with
    Training), `training_views.py` (Training's views: the search, selection, calibration and
    sign-off blocks notebook 04 shows and Evaluation's report reuses), `model_charts.py` (the model results report's charts: ROC, precision-recall,
    capture, reliability, score distribution, a metric by period, predicted against observed),
    `card.py` (`render_card`: the model card's page, tables only; `render_card_page`: the one-page card)
- `conf/base/`: `cc_acquisition.yml`, `td_acquisition.yml`, `TEMPLATE.yml` (the short template
  a use case copies), `TEMPLATE_reference.yml` (every field explained),
  `environment.example.yml`
- `synthetic/`: dev-only synthetic data package (top level; not part of `core_modelling`)

A folder becomes a single module file when it only needs one. Don't create empty sub-packages ahead
of need. A package with more than a handful of modules splits them into role subfolders (rules as
plain data, functions, checks), as `synthetic/` does (`CLAUDE.md` §1 rule 5, D-003).

## Public API

Public = the stage functions, `run`, the CLI commands, the config schema, the decision audit log's
functions and the environment adapter's Spark-session function (D-024). The shipped notebooks call
only these, which a small test checks against the table below. Everything else is
private (`_name`). Only what is listed here is public and covered by `CLAUDE.md` §2: from release
1.0 a public function's signature and return shape change only after one minor version of
deprecation; in 0.x they change freely (D-007 (c)). The table is filled in as it is built.

M2.1 makes these public (D-024): `load_config`, `load_environment`,
`get_spark_session`, `run_target_factory`, `build_frames`, `save_model_input`,
`record_decision`, `show_decisions`, `resolve_config`, `read_resolved_config` and `run`, plus the
CLI commands `run` and `decide`; the table lists them all (M2.1 is built, 2026-10-27). M2.2 adds `StageResult` (built), `run_eda` and the four exploration functions (built 2026-11-04, review 2 applied 2026-11-05) and `run_feature_checks` (built 2026-11-06)
(D-137). M2.3 adds the functions in the 0.4.0 rows of the table below; a row marked 0.5.0
names what changed then; M2.4 adds the 0.7.0 rows. Planned beyond: one function per later
stage and the CLI commands `promote` and `deploy`. Signatures: [config](components/config.md#interface),
[environment](components/environment.md#interface),
[target factory](components/target_factory.md#interface), [dataset](components/dataset.md#interface).
The frames and the model input are what a DS explores in a notebook copy, which is why
`build_frames` and `save_model_input` are public.

| Function | Module | Since |
|---|---|---|
| `load_config`, `UseCaseConfig` | `core_modelling.config` | 0.2.0 (M2.1) |
| `load_environment`, `get_spark_session` | `core_modelling.environment` | 0.2.0 (M2.1) |
| `record_decision` (`revert_to` as the fifth operation), `show_decisions`, `resolve_config`, `read_resolved_config` | `core_modelling.config.audit_log` | 0.2.0 (M2.1) |
| CLI `decide` (`--revert-to N`) | `python -m core_modelling decide` | 0.2.0 (M2.1) |
| `run_target_factory` (per config; returns `TargetSummary(per_period, occurrences)` since 2026-11-06, a `pd.DataFrame` before: D-007 (c)), `TargetSummary` | `core_modelling.target_factory` | 0.2.0 (M2.1); `TargetSummary` 0.3.0 |
| `build_frames` (`features` required for `training` / `evaluation` and refused for `eda`; `training` gets the train frame only, with the client folds; `evaluation` gets `rows`, one Spark frame of the test split and the validation period, and takes `carry`, the columns its baselines read, which ride along as the strata do; its `meta["eligible_rows"]` is each period's eligible rows, null targets included: [dataset](components/dataset.md#interface)), `save_model_input` (one config or a list), `Frames` (`snapshot`, `rows`, `train`, `log`, `meta`) | `core_modelling.dataset` | 0.2.0 (M2.1) |
| `run` (one or several config paths; the default runs `DEFAULT_STAGES`, frozen from 1.0 so a stage built later runs only when named, and the asked stages run in `STAGES` order: `feature_checks` in the default since 0.3.0, `training` and `evaluation` since 0.4.0, so a call without `--stages` trains a new numbered run, evaluates it and appends a `run` entry per stage; `run=None` is the default, and `run="r007"` names the trained run Evaluation evaluates, accepted with `stages=["evaluation"]` and one config only) | `core_modelling.run` | 0.2.0 (M2.1) |
| CLI `run` (one or several configs; `--run r007`, only with `--stages evaluation` and one config) | `python -m core_modelling run` | 0.2.0 (M2.1); `--run` 0.4.0 |
| `run_eda`, `pivot_target`, `lift_by_group`, `compare_sides`, `rate_by_period`; CLI `run <config>… --stages eda` (returns the paths per use case) | `core_modelling.eda`, `python -m core_modelling run` | 0.3.0 (built 2026-11-04, M2.2 major step 2; review 2 applied 2026-11-05) |
| `run_feature_checks`; CLI `run <config>… --stages eda feature_checks` | `core_modelling.feature_checks`, `python -m core_modelling run` | 0.3.0 (built 2026-11-06, M2.2 major step 3) |
| `StageResult` | `core_modelling.artifacts` | 0.3.0 (built 2026-11-03, M2.2 major step 1) |
| `load_entries` (a use case's log entries, read through the checked reader; Feature Checks reads the log with it) | `core_modelling.config.audit_log` | 0.3.0 |
| `feature_dir`, `read_stage`, `read_ledger`: read-only access to a stage's stored artifacts, for the helper notebook `review/00_eda_fc_helper` (promoted as they are) | `core_modelling.environment`, `core_modelling.artifacts`, `core_modelling.ledger` | 0.3.0 (2026-11-09) |
| `list_data_definitions(env, cfg)`: the use case's data-definition folders, the config's first (`in_use`), with when each stage last ran; notebooks 02, 03 and the helper show it | `core_modelling.artifacts` | 0.3.0 (2026-11-11) |
| `load_bundle`, `Bundle` (the type `load_bundle` returns), `score_frame(bundle, frame, threads=None)` (`threads` caps the model library's threads; the scores are the same at any count) | `core_modelling.model` | 0.4.0 (built in M2.3 major step 1, for review; [model bundle](components/model_bundle.md#interface)) |
| `list_runs(cfg, env)`, `show_run(cfg, env, run)` (the arguments in the stages' order since 0.5.0, `env` moved from first to last, renamed in place, no alias: D-007 (c)), `sign_off`; CLI `decide --sign-off --run r007 --reason …`, `runs`, `show-run` | `core_modelling.runs`, `python -m core_modelling` | 0.4.0 (built in M2.3 major step 1, for review; [model bundle](components/model_bundle.md#interface)); argument order 0.5.0 |
| `run_training` (each call trains a new numbered run); CLI `run <config>… --stages training`: at `autonomous` it first runs a missing EDA or Feature Checks (D-132); `--stages training evaluation` trains a new run and evaluates it | `core_modelling.training`, `python -m core_modelling run` | 0.4.0 (built 2026-11-16, M2.3 major step 2; [training](components/training.md)) |
| `run_evaluation(cfg, env, spark, run=None) -> StageResult` (`run` names the trained run, else the latest of the data definition; writes `evaluation/` whole), `compare_runs(cfg, env, spark, run_a, run_b) -> dict[str, pd.DataFrame]` (small tables; writes nothing) | `core_modelling.evaluation` | 0.4.0 (built 2026-11-17, M2.3 major step 3; [evaluation](components/evaluation.md)) |
| `check_card_inputs(run_folder, resolved) -> RunFolder` (refuses a run folder the model card cannot be built from, through the run folder's contract; returns what it read as a `RunFolder`, the type defined in `core_modelling.run_artifacts`) | `core_modelling.evaluation.records.card` | 0.4.0 ([evaluation](components/evaluation.md#interface)); returns `RunFolder` 0.5.0; the module moved from `core_modelling.evaluation.card` in 0.6.0, in place, no alias (D-007 (c)) |
| `check_environment(env, spark, install=False) -> pd.DataFrame` (one row per check with its result and what the result decides; `install` tries to install a library not at its pin); CLI `check [--install]` | `core_modelling.environment_check`, `python -m core_modelling check` | 0.7.0 (built 2026-12-15, M2.4 step 1; [environment](components/environment.md#the-environment-check)) |
| `register(cfg, env, spark, run, note=None) -> dict` (the record it published), `list_registered(env, spark, use_cases=None) -> pd.DataFrame` (one row per version; None: every use case on the shared root), `fetch_registered(env, spark, use_case, version, to) -> str` (a verified copy in a new local folder) | `core_modelling.lifecycle` | 0.7.0 (built 2026-12-15, M2.4 step 2, for the EDS's review; [lifecycle](components/lifecycle.md#interface)) |
| CLI `register <config> --run r007 [--note TEXT] [--env F]`, `registered [use_case ...] [--env F]` | `python -m core_modelling register`, `python -m core_modelling registered` | 0.7.0 (built 2026-12-15, M2.4 step 2) |
| `run_inference(env, spark, period, use_cases=None, versions=None, sources=None, from_batch=None) -> pd.DataFrame` (`use_cases` None or empty is refused unless `from_batch` gives them), `read_scores(env, spark, use_cases, period=None) -> DataFrame`; CLI `infer use_case… --period [--version U=V] [--source N=T] [--env FILE]`, or `--from-batch TIME_OR_ID` in place of the use cases | `core_modelling.inference`, `python -m core_modelling infer` | 0.7.0 (built 2026-12-16, M2.4 step 3; [inference](components/inference.md)) |
| CLI `init <folder> --config <name> [--entity <name>]` (a new use case's folder: the guided stage notebooks and `<config>.yml` from the template, copied out of the clone, the config named in both, the use case in `07_inference`'s `USE_CASES` and, when given, the entity in the config's `entity:` line; an existing file is left alone) | `python -m core_modelling init` | 0.7.0 (built 2026-12-15, M2.4 step 2) |
| `update_reason(config_path, seq, reason, env_path=None) -> Entry` (rewrites the reason of a person's decision entry, `exclude`, `include`, `keep`, `set` or `revert`, in place; appends nothing); CLI `decide <config> --update-reason N --reason "<text>"` | `core_modelling.config.audit_log`, `python -m core_modelling decide` | 0.7.0 (M2.4; [config](components/config.md#decision-audit-log-d-125)) |
| `tidy_log(cfg, env) -> list[Entry]` (saves the whole log beside the log folder, then removes the stage-written entries no longer needed; each kept entry keeps its number); CLI `decide <config> --tidy` | `core_modelling.runs`, `python -m core_modelling decide` | 0.7.0 (M2.4; [config](components/config.md#tidying-the-log)) |
| `record_decision` gains `keep` and `findings` (`keep_despite_flag=` and `--keep-despite-flag` renamed in place, no alias: D-007 (c), D-136); CLI `decide --keep --findings` | `core_modelling.config.audit_log` | 0.3.0 (built 2026-11-03, M2.2 major step 1) |

## Artifact inventory

Every artifact a version writes, with its version field, who writes and reads it and the
compatibility rule (D-007 (d)); each carries its version field from its first version. Built
rows are M2.1's; the rest join as their stages are built (the formats are in their owner
docs).

| Artifact | Owner doc | Version field | Written by | Read by | Rule |
|---|---|---|---|---|---|
| Use-case config | [config](components/config.md) | `schema_version` | the DS | every stage | migrated `dict → dict` at load; an older version loads with a warning, a newer one fails loud |
| Environment file | [environment](components/environment.md) | `schema_version` | the platform / the DS | every stage | as the config |
| Audit log entry, with `definition.json` beside the log folder and the export `decisions.json` | [config](components/config.md) | `log_schema_version`, `hash_version`; `definition_schema_version` (1); `log_export_schema_version` (1) | `record_decision` (people), `update_reason` (a person's decision entry with its reason rewritten in place), `record_stage_entry` (the stages' `flag` and `run` entries), `record_sign_off` (a person's sign-off; one whose `by.kind` is not `person` is refused), `record_register` (after a version is published); the first writer writes `definition.json` once; `export_log` writes `decisions.json` into a version (the entries in force for the run) and `tidy_log` the whole log beside the log folder before a tidy | `resolve_config`, `show_decisions`, `signing_entry`, `register_entry`, `register` | an entry is never changed or renumbered, with two exceptions: `update_reason` rewrites a person's decision reason in place, since a reason feeds no hash, and `tidy_log` removes the stage-written entries no longer needed, so the numbers may have gaps ([config](components/config.md#tidying-the-log)); `definition.json` never rewritten; an older framework reading a newer entry field fails on the config model's "extra inputs" message; another version fails naming the file; an entry under another data definition fails; M2.2 added `finding`, `findings` and `periods` in place under version 1 (D-136); from 1.0 a new entry field bumps `log_schema_version`; `periods` holds `periods.py` labels; `finding` values are the names in Feature Checks' finding table, so a name or kind changed is a log-format change (from 1.0: bump `log_schema_version` and migrate) |
| Resolved config | [config](components/config.md) | `schema_version` (the config's) + `housekeeping.hash_version` | `resolve_config`, the stages (`resolved_config.yml`), one YAML form (`dump_resolved`) | every stage after Target Factory, the reports | read back through `read_resolved_config`, migrated like a config file |
| Model input (`_model_input.json` + the parquet table) | [dataset](components/dataset.md) | `schema_version` (`MODEL_INPUT_SCHEMA_VERSION`, 4: the join entries' `columns`), `hash_version` | `save_model_input` (Target Factory), for one or several use cases (an empty list refused) | every later stage, the audit log's feature decisions | refused on another schema version, naming the framework version that wrote it (an older pin raises its pin rather than rebuild over a newer table), or another hash version, other sources, keys or period, a use case the table lacks, another target spec, uncovered periods or a validation period whose target window reaches beyond the saved target source's last period: rebuild with `save_model_input` (the migration until 1.0); not refused on a changed eligibility, window, split or candidate list, which are derived on read (D-131) |
| EDA artifacts (`eda.json` with `stage`, `tables`, `settings`, `settings_digest`, `sources`, `sources_digest` and `run_token`; `tables/*.parquet`, `log.json`, `resolved_config.yml`, `report.html`) | [eda](components/eda.md) | `schema_version` (6: the report's audit-log appendix names no run, since the report travels into a version; 5 the `edges` table, the numeric bin edges at full precision; 4 EDA's narrowed settings digest; 3 the sources' digest; 2 the `run_token`; an older json is refused, the stage reruns, then Feature Checks) | `run_eda` | Feature Checks (refuses on a digest mismatch or a moved source), Training (the population counts, D-088), the acceptance test | local paths, rewritten whole per run; until 1.0 a framework upgrade means rerunning EDA (the cells gained `sum_y2` and the numeric `bin` text changed in review 2; `tables/ranking` gained `raw_sign`, `eda.json` `slices`, and the tables `sources`, `slices`, `capture_curve` and `profile` were added 2026-11-06; `tables/ranking` gained `concordance_best_order_window` and the table `concordance_per_period` was added 2026-11-09, which Feature Checks refuses an EDA without), from 1.0 a change to a table's columns or its `bin` text bumps `schema_version` (built 2026-11-04, M2.2 major step 2; D-136) |
| Feature Checks artifacts (`feature_checks.json` with `run_token` and the sources' digest, `tables/`, `log.json`, `resolved_config.yml`, `report.html`) | [feature_checks](components/feature_checks.md) | `schema_version` (5: the report's audit-log appendix names no run, as EDA's 6; 4 EDA's narrowed settings digest; 3 the sources' digest; 2 the `run_token`; an older json is refused, the stage reruns) | `run_feature_checks` | Training (through the ledger and the audit log), the sign-off view | as EDA's (built 2026-11-06, M2.2 major step 3) |
| Feature ledger (`ledger.parquet` + `_ledger.json`: `ledger_schema_version`, `framework_version`, `written_at`, `data_definition_hash`, `runs` (`{stage: run_token}`)) | [feature_ledger](components/feature_ledger.md) | `ledger_schema_version` (3: the run tokens; an older ledger refused, EDA reruns) | EDA creates, Feature Checks appends; the per-run part (M2.3) is a separate file | Training, Evaluation, the reports, the model card | stages append and never rewrite another stage's columns; decisions derived from the audit log at render time; the sidecar carries the data-definition hash and each stage run's token, which `read_ledger(..., expect=…)` pairs with the stage jsons (`ledger.py` built 2026-11-03; EDA writes it since 2026-11-04) |
| Run record `run.json` | [model bundle](components/model_bundle.md) | `run_schema_version` | `create_run` (Training), once | every later reader of the run | built (M2.3 step 1); written first, never rewritten; another version is refused |
| Model bundle (`bundle/`: the model file, `bundle.json`, `manifest.json`) | [model bundle](components/model_bundle.md) | `bundle_schema_version` (2: no `output_columns`), `manifest_schema_version` (2: no `run_id`), the encoder's `schema_version` (2: each feature's `raw_type`) | `write_bundle` (Training) | Evaluation, Inference, `register` (copies the folder byte for byte, any checksum side files included) | built (M2.3 step 1); plain data, never pickle; `model_hash` recomputed and checked at every load |
| Per-run ledger (`ledger_run.parquet` + `_ledger_run.json`) | [feature ledger](components/feature_ledger.md) | `ledger_run_schema_version` (6: the sidecar without `analysis`, which `run.json` holds; 5 the `unused` rule's columns; 4 the prune columns are means over the pruning's ten draws, and the floor runs before the cluster rule) | Training, once | Evaluation, the sign-off view, the model card | built 2026-11-16 (M2.3 step 2); never rewritten; another version is refused |
| Run copy of EDA and Feature Checks output (`analysis/`: `ledger.parquet`, EDA's `cells`, `edges`, `bins`, `levels`, the two reports `eda_report.html` and `feature_checks_report.html`, `_analysis.json`) | [training](components/training.md#what-training-writes) | `analysis_copy_schema_version` (2: the two reports; in `_analysis.json`; the EDA and ledger versions beside it are provenance, never checked) | Training (`save_analysis`: exactly the frozen `ANALYSIS_COLUMNS` and the two reports) | Evaluation, the drift reference, the card (`read_analysis_copy`, the only reader of the tables); `register` copies the two reports into the version | built 2026-11-16 (M2.3 step 2); an EDA rerun or an EDA schema bump never changes an older run; a copy of another version, or without one, is refused: train the run again |
| Run folder as a whole (`run.json`, `bundle/`, `training/`, the per-run ledger, `analysis/`) | [model bundle](components/model_bundle.md#the-run-folders-contract) | each piece's own | Training | every later stage, through `open_run_folder` | the contract (the keys, nested keys and table columns a later stage reads) is checked once when a run is opened; the golden run folder (`tests/data/golden_run/`) is read by every version's tests: regenerated at each format bump until 1.0, frozen from 1.0, each later format version adding its own folder with its reader; a Spark test checks that the writers still write its format, so a format cannot change under an unchanged version ([test harness](components/test_harness.md#the-run-folders-contract)) |
| Training artifacts (`training/`: `training.json`, `tables/` (six), `flaml_<family>.log`, `log.json`, `resolved_config.yml`) | [training](components/training.md#what-training-writes) | `schema_version` (6: no `analysis`, which `run.json` holds; 5 `drop_refit`'s `level`, the `unused` rule's rows; 4 the `selection` table's `hits` and `client_hits`, the rules' order; another version is refused: rerun the stage) | `run_training`, last (the commit marker) | Evaluation, `list_runs`, `show_run`, the sign-off view | built 2026-11-16 (M2.3 step 2); a run without it is listed as incomplete; all-null text and list columns are written as parquet type `null` (T44) until the tables get typed schemas before 1.0 |
| Evaluation artifacts (`evaluation/`: `evaluation.json`, `tables/`, `scores/` (the scores table), `report.html`, `model_card.json`, `model_card.html`, `model_card_page.html`, `log.json`, `resolved_config.yml`) | [evaluation](components/evaluation.md#what-evaluation-writes) | `schema_version` (5: the report's audit-log appendix names no run, since the report travels into a version, the passed-over warning's values and `trained_at` as the manifest has it; 4 `level` in `permutation_importance` and the carried `training_drop_refit`; 3 the warnings as records, the permutation and effects columns; another version is refused: rerun the stage) | `run_evaluation`, `evaluation.json` last (the commit marker) | `compare_runs` (the stored scores), `list_runs` and `show_run` (only whether `evaluation.json` exists and its flat `summary`), `register`, Monitoring | built 2026-11-17 (M2.3 step 3); written whole by each run; a rerun never touches `training/`, `bundle/` or the per-run ledger |
| Model card (`model_card.json`, `model_card.html`, `model_card_page.html`) | [reporting](components/reporting.md) | `schema_version` (`CARD_SCHEMA_VERSION` = 4: no `details.run_id`, `parent_run` or `parent_metrics`, and `details.product` and `activity`; inside the json) | `build_card`, `render_card` and `render_card_page`, written by Evaluation; `register` writes the version's copy | `register`, which refuses a card of another version | built 2026-11-17 (M2.3 step 3); facts only, no sentence; in the run folder the model key, `sign_off` and `lifecycle` stay empty; the version's copy fills them, with the config's `product` and `activity` at registration and the later decisions in `sign_off`, and renders both pages again ([lifecycle](components/lifecycle.md#the-contract-of-m24-a-registered-version)) |
| Drift reference (`drift_features`, `drift_edges`, `drift_scores` under `evaluation/tables/`, with the sidecar `evaluation/_drift_reference.json`) | [monitoring](components/monitoring.md) | `drift_reference_schema_version` (3: the sidecar names the model by `model_hash` alone, no run; 2 every scored test row in the score side, the sidecar; in the sidecar with `model_hash`, `framework_version`, `written_at`; also in `evaluation.json`) | Evaluation | `register` (copies it byte for byte, refuses a sidecar of another version), Monitoring | built 2026-11-17 (M2.3 step 3); Monitoring, not built, must check the version; belongs to the run's `model_hash`; a re-evaluation replaces the run folder's, never a version's copy ([evaluation](components/evaluation.md#what-evaluation-writes)) |
| Registered version (`<use_case>/06_models/v003/` on the shared root: `registration.json` and the files its `files` lists) | [lifecycle](components/lifecycle.md#the-contract-of-m24-a-registered-version) | `registration_schema_version` (1), with exactly `RECORD_KEYS` | `register`, once: the record written last in the staged folder, published whole by one rename | `open_version`, `list_registered`, `fetch_registered`, `register` (the use case's records, strictly), Inference | built 2026-12-15 (M2.4 step 2); never rewritten; every file's SHA-256 checked at every open and fetch; a record of another version is refused by the readers and listed as not readable; the file and folder names are part of the format, frozen from 1.0 |
| Scores (`<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/` on the shared root: the parquet files) | [inference](components/inference.md) | the `schema_version` column (1), repeated in the batch's record as `scores_schema_version` | `publish_batch`, once per batch: written to a staging folder and renamed in whole | `read_scores`, any engine reading the use case's folder as one table, Monitoring (M3) | built 2026-12-16 (M2.4 step 3); a batch is never rewritten, a rerun is a new batch; columns are only ever added at the end; the id column's name is fixed per use case's folder; anything else under the folder starts with `_` and holds no `=`; a batch of another version is refused by `read_scores` |
| Batch record (`_batch.json` inside a batch's folder) | [inference](components/inference.md) | `batch_schema_version` (1) | `publish_batch`, with the batch | `read_scores`, `find_batch` (reinference), Monitoring (M3) | built 2026-12-16 (M2.4 step 3); written before the rename, so a published batch always has it; a record of another version is refused; the batch id's shape is fixed |
| Production records (M3), monitoring tables | their owner docs | `schema_version` (+ `framework_version` on shared-table rows) | their stages (M3) | later stages, monitoring | D-007 (b): rows only gain nullable columns within a major version |

**A fact that several JSON files hold has one owner.** A reader takes the fact from the owner;
a copy stays only where the table says why.

| Fact | Owner | Copies that stay, and why |
|---|---|---|
| A run's number | the run folder's name and `run.json` | the stage records, the per-run ledger's sidecar and the audit log, all local. The manifest, the card and the drift reference's sidecar, which travel into a version, name none (D-142 (c)) |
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

`bundle.json` holds no `output_columns` (a constant nothing reads; the code's list is the
rule), and the card no `parent_metrics` (the production retrain's link to its parent is M3's).
Keys of the local stage records that no code reads
(`log.json`, `search_space`, `pruning`, `judged_model`, `threads` and the like) stay: the helper
notebooks print them and they are the stage's own account of what it did.

## Data folders

`data/` keeps the Kedro-style numbered layers as a naming convention (no Kedro dependency). The
root is one entity's area; under it use case first, then the layer: `<use_case>/04_feature/<ddh>/`
for the audit log, the EDA and Feature Checks artifacts and the ledger, `<use_case>/06_models/r007/` (one folder per run, [model bundle](components/model_bundle.md#the-run-folder)),
`<use_case>/07_model_output/`; reports live beside their artifacts (D-136). See `data/README.md`.
