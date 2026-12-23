# Config spine
**Status:** built (2026-12-22); the `monitoring` section is read from M3 on · **Legacy:** `configs/_schema.py`, `configs/_TEMPLATE.yaml`
**Related:** [audit log](audit_log.md) (the decisions taken after the config is written) ·
[environment](environment.md) (the environment file) · [dataset](dataset.md) (time model, frames, the model input) ·
[target factory](target_factory.md) (the target spec) · [eda](eda.md) · [feature checks](feature_checks.md) ·
[feature ledger](feature_ledger.md) · [training](training.md) · [model bundle](model_bundle.md) (the run's hashes) ·
[evaluation](evaluation.md) · [lifecycle](lifecycle.md) · [run modes](run_modes.md) ·
[the hashes](../guides/identities.md) · D-006, D-007, D-020, D-021, D-023, D-024, D-030, D-031,
D-032, D-034, D-043, D-047, D-050, D-052, D-088, D-091, D-125, D-128, D-129, D-130, D-131, D-132,
D-133, D-134, D-135, D-136, D-139, D-140, D-141, D-142, D-143 · OD-02, OD-26, OD-31

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
A use case is **one YAML file and its [audit log](audit_log.md)**. The file is the whole definition
of the use case, checked in full when it is loaded: an unknown key, a leftover placeholder or a
value the task does not allow fails there, with the field and the fix named, before anything
runs. It is the framework's main contract with its users, so a new version must keep reading it
(D-047).

- **Start** with `python -m core_modelling init <folder> --config <name>`, which copies
  `conf/base/TEMPLATE.yml`. It shows everything a use case can set, at its default.
  `TEMPLATE_reference.yml` explains every field and when to use each option.
- **A first run needs** the use case's names, its automation level, `decision.type`, `data`,
  `time` and `strata`. Every other section has defaults.
- **Physical names stay out.** The config names logical sources; the environment file maps them to
  tables and paths (D-130).
- **After the file is in use it is not edited for a decision.** A decision is an entry in the audit
  log, and the file plus its entries give the **resolved config**, which every stage from EDA on
  reads and stores with its artifacts.
- **Hashes trace every result.** The data-definition hash names the population, target, window and
  candidates; it keys the EDA and Feature Checks artifacts that Training requires. The
  resolved-input hash names a run's whole input.

## Level 2: How it fits together

### Which section drives what
| Section | Read by | Holds |
|---|---|---|
| `task`, `use_case`, `domain`, `entity`, `product`, `activity` | every stage | what the model is, and for whom |
| `automation_level` | `run` | whether `run` may start a missing EDA or Feature Checks itself |
| `decision` | Training, Evaluation (EDA: `type`, `n`; Feature Checks: the same and the baselines' columns) | how the scores are used; the metric and the baselines, declared before any result (`CLAUDE.md` §4.3) |
| `data` | every stage | the logical sources, keys, eligibility, target, client split, rate ceiling, saved model input |
| `time` | every stage | the unit of analysis, the observation window, `w`, the validation period |
| `features` | every stage | the candidate patterns, the kind overrides, the level orders |
| `strata` | EDA, Evaluation, Monitoring | the stratification variables, the level cap, the minimum events (D-038) |
| `eda` | EDA (`bins`: Training too) | the snapshot, the bins, the key features |
| `feature_checks` | Feature Checks | the five steps' thresholds |
| `training` | Training | the search, selection, categoricals, calibration, sampling |
| `evaluation` | Evaluation (`slices`: EDA too) | the slices, the views to leave out, the intervals |
| `monitoring` | nothing until M3 | drift thresholds, the outcome join, the retrain policy |

A stage reads the shared sections and its own, and nothing of a later stage but the slices.

### From the file to the resolved config
1. `load_config` reads the YAML and migrates it to the current `schema_version`.
2. It refuses what only a replay may write (`features.excluded`, `kept`, `held`, `housekeeping`)
   and any `<placeholder>` left from the template, listing each one.
3. The schema validates it: unknown keys, types, ranges and the rules between fields. A field the
   task fills when it is null (the metric, the objective, the calibration) gets its value here.
4. `resolve_config` replays the audit log over it and adds the held features
   ([from entries to the resolved config](audit_log.md#from-entries-to-the-resolved-config)).
5. It stamps the hashes, the framework version and the environment's values into the
   `housekeeping` block.
6. The stage checks the column names a person typed, then starts its first Spark job.

The environment file is loaded beside the config, under its own schema, and never merged into it.

### The functions in brief
- `load_config` → `migrate` → `UseCaseConfig` (the schema).
- `resolve_config` → `load_entries`, `stored_findings` → `replay` → the hashes.
- `check_resolved` guards every function that needs the resolved config.
- `check_names` over `known_columns` checks the typed column names.

The code: `core_modelling/config/` ([code map](#code-map)).

### How it is checked
- **The schema's rules**, one refusal at a time, and every field present in the reference
  template (`tests/test_config_schema.py`).
- **The two templates and the examples** agree with each other and with the schema's defaults
  (`tests/test_templates.py`).
- **The hashes:** `tests/test_identities.py` pins every hash and settings digest of the two
  example configs, so no change moves one unnoticed.
- **The stored formats:** `tests/test_stored_formats.py` pins each one's version and keys.
- **The names:** `tests/test_names.py`.

A failing pin means a hash or a format moved. Put it back, or, when `CLAUDE.md` §2 allows the
change, bump the version it asks for and edit the pin in the same change. After an edit to an
example config the pin is only renewed.

## Level 3: Details

### Layout (D-129)
```yaml
schema_version: 1
task: binary                  # or regression
use_case: cc_acquisition
domain: retail
entity: entity_a
product: null                 # labels for the scores' consumers
activity: null
automation_level: assisted    # or autonomous
decision: {type: probability, …}
data: {sources, keys, model_input, eligibility, target, split, rate_band}
time: {period, observation_window, target_window, validation_period}
features: {candidates, kinds, order}
strata: {variables, max_levels, min_events}
eda, feature_checks, training, evaluation, monitoring
```
In full, with every option: [the template](../../conf/base/TEMPLATE.yml),
[the reference](../../conf/base/TEMPLATE_reference.yml), and the examples for
[cards](../../conf/base/cc_acquisition.yml) and [deposits](../../conf/base/td_acquisition.yml).

A repo may hold several similar use cases, each with its own config and audit log; which repos:
OD-02.

**Model input.** `data.model_input` names the one saved table every stage after Target Factory
reads; null builds the same frames in memory on every run. One table may serve several use cases
that share the entity, sources, keys and period
([dataset](dataset.md#model-input-d-131)).

**Product and activity** (D-128). `product` is the consumer's word for what is sold, `activity`
what the business does with the score. They are labels:
- nothing parses them or checks them against the target;
- they are in the config hash only, so setting one after training needs no rerun;
- they are written in the config file, never through the audit log;
- `register` freezes them into the version's record, and scoring takes them from there
  ([lifecycle](lifecycle.md)).

### The modelling fields
Every field Training and Evaluation read. "Log" is the stage a `set` entry of the audit log reruns
from; "no" means the field changes in the config file only. `automation_level`, `features.kinds`,
`strata`, `time.validation_period`, every `eda` field and every `feature_checks` threshold are
loggable too ([eda](eda.md), [feature checks](feature_checks.md)).

**A null the task fills.** Some defaults depend on the task (`TASK_CHOICES`, `schema.py`). They are
filled at load and derived again at every replay, so the resolved config always states the value in
force, and a `set` on `training.objective` also moves a calibration nobody wrote. A value written
in the file stays.

**The shared sections**

| Field | Default | What it sets | Log |
|---|---|---|---|
| `decision.type` | required | `probability`, `threshold`, `ranking` or `top_n` (with `n`, which the others refuse) | no |
| `decision.metric` | null: binary `log_loss` for `probability` and `threshold`, `roc_auc` for `ranking` and `top_n`; regression `rmse` | The search metric and the headline metric. Binary: `log_loss`, `roc_auc`, `ap`. Regression: `rmse`, `mae`, `r2`, `tweedie_deviance`, `poisson_deviance`; a deviance needs the objective `tweedie` or `poisson` | no |
| `decision.baselines` | `[population_base_rate, single_feature]` | What Evaluation compares the model with, each form at most once; also `{previous_model: <column>}` and `{historic_predicted_rate: <number or column>}` ([evaluation](evaluation.md#baselines)) | no |
| `data.split` | `{test_share: 0.3, seed: 42}` | The client split | no |
| `data.rate_band.max` | null: binary 0.5 | The positive rate's ceiling; a regression refuses a value | no |
| `features.order` | `{}` | An ordered categorical's levels, lowest first. A train level missing from the list fails | Training |

A baseline's column is never a feature, whatever the candidate patterns say. Evaluation refuses a
run whose model reads the column of a baseline declared later; any other new baseline needs no new
run.

**`training`**

| Field | Default | What it sets | Log |
|---|---|---|---|
| `path` | `automl` | FLAML, the only path in Phase 2 (D-020) | no |
| `estimator_list` | `[lgbm, xgboost, xgb_limitdepth, catboost]` | The families searched, each once; one entry fixes the family | Training |
| `max_iter` | null: 60, unless `trials` is set | The run's trial budget, split equally over the families, the remainder to the first ones | Training |
| `trials` | null | A budget per family in place of `max_iter`, naming every listed family | Training |
| `seed` | 42 | Every seeded step of Training | no |
| `folds` | 5 | The client folds of the train split | Training |
| `fold_repeats` | 1 | Further dealings of the folds, every trial judged on all of them; 3 for few events | Training |
| `objective` | null: `log_loss` (binary), `squared_error` (regression) | How the booster learns. Regression also: `tweedie`, `poisson`, `absolute_error`, `huber` | Training |
| `tweedie_variance_power` | null: 1.5 under `tweedie` | Between 1 and 2; refused with another objective | Training |
| `monotone` | `{}` | `{feature: increasing \| decreasing}`, for numeric features and ordered categoricals ([training](training.md#monotone-constraints)) | Training |
| `search_space` | `{}`: the default ranges | `{family: {parameter: leaf}}`; a leaf is a range `{low, high, log, integer, start}` or a constant `{value}`, and replaces one leaf of the default space | Training |
| `selection.cluster` | `true` | One representative per redundancy cluster | Training |
| `selection.floor_z` | 2.0 | Drops a feature below a train concordance of 0.5 + z · SE; null: off. Below about 300 converting train clients use 1 or null | Training |
| `selection.prune` | `true` | Drops features that do not beat noise columns, and those the final model never uses | Training |
| `selection.protect` | `[]` | Features every rule measures and none drops. It does not settle an open flag | Training |
| `drop_refit_clusters` | 10 | Clusters refitted without, to show what the model loses; 0 or null: off | Training |
| `categoricals.min_level_client_count` | 50 | A level in fewer train clients joins `__other__` | Training |
| `categoricals.unordered` | `native` | `native`: declared to the library; `codes`: passed as numbers | Training |
| `calibration.method` | null: binary `platt` for `probability`, else `none`; regression `mean` for `tweedie` and `poisson`, else `none` | `platt`, `beta` or `none`; regression `mean` or `none`. The prior-shift offset applies under every method (`CLAUDE.md` §4.7) | Training |
| `sampling` | null | `negative_downsampling` (binary) with `keep_fraction`, or `client_sample` with `share` (D-117). It draws with `training.seed` | Training |

- **Trials:** a family's budget below 2 is raised to 2, with a warning. `max_iter` and `trials`
  exclude each other in the file. Through the log, a `set` of `trials` works on a filled
  `max_iter`; over a written one, first set `training.max_iter` to null.
- **A name outside the feature set in force** (held or excluded) in `monotone`, `features.order` or
  `protect` is a warning, not a refusal. A name that is no candidate is refused.
- The rules behind the selection, the search and the calibration: [training](training.md).

**`evaluation`**

| Field | Default | What it sets | Log |
|---|---|---|---|
| `slices.top_pct` | `[0.01, 0.05, 0.1]` | Shares of each period's ranking at which the metrics are cut. When the decision names no slice, the strata and the cut row use the first one | EDA |
| `slices.top_n` | `[]` | The same as counts of clients per period | EDA |
| `skip_views` | `[]` | The report's views to leave out | Evaluation |
| `intervals.replicates` | 200 | The client bootstrap's replicates, at least 20 | Evaluation |
| `intervals.level` | 0.95 | The interval's coverage | Evaluation |

The views `skip_views` accepts: `metrics`, `curves`, `capture`, `reliability`,
`score_distribution`, `strata`, `importance`, `beeswarm`, `effects`, `waterfalls`, `sign_off`,
`search`, `thresholds` and `pdp_ice`. The summary always renders. `curves`, `score_distribution`
and `thresholds` are not available for regression.

**Refused at load,** beyond types, ranges and unknown keys:
- **The task's lists:** a metric, objective, calibration method, target rule or sampling the task
  does not allow.
- **Pairs that do not go together:**
  - `absolute_error` with `monotone` (T43; use `huber`);
  - LightGBM's `monotone_constraints_method: advanced`, and `intermediate` with
    `colsample_bynode`: the constraint would break or be weakened silently.
- **In `search_space`** (each name is checked as written against the family's own list, so a
  non-empty space imports the model libraries at load):
  - a family not listed, a parameter its `fit` does not take, a `start` outside its range;
  - a class weight: it changes the class balance unknown to the calibration. Use `sampling`;
  - a parameter the framework sets for every fit (the objective, seeds, threads, constraints,
    categorical declarations): use its `training` field;
  - a parameter that names columns by position: selection drops columns, so a position would name
    another one.
- **Lists:** a repeated family, feature source or baseline form; an empty or repeated level order;
  a view that does not exist.

**What each stage's settings digest covers** (`artifacts.SETTINGS_PATHS_BY_STAGE`). A stage's stored
artifacts are stale when a value under its paths changed:

| Stage | Paths |
|---|---|
| EDA | `features.kinds`, `strata`, `eda`, `time.validation_period`, `decision.type`, `decision.n`, `evaluation.slices` |
| Feature Checks | EDA's, and `feature_checks` |
| Training | `training`, `data.split`, `eda.bins`, `features.order`, `features.kinds`, `features.excluded`, `kept` and `held`, `decision.type`, `decision.metric` |
| Evaluation | `evaluation`, `data.split`, `decision`, `strata` |

Evaluation finds its run by the data-definition hash and Training's digest, so an evaluation
setting never orphans a trained run (D-139). The client split is in both digests: a run evaluated
under another split would be scored on its own train clients.

### Phase 2 requirements
1. **Version and task.** Every config has `schema_version` and `task` (`binary` or `regression`).
   From release 1.0, a field that accepts a new form also bumps `schema_version`, so an older
   framework refuses the config by its version, not with a type error.
2. **The resolved config is plain data** (YAML), stored with every artifact and report. Its
   `housekeeping` block holds the framework version, the time, the config, data-definition and
   resolved-input hashes with `hash_version`, the last entry replayed (`replayed_to`) and the
   environment's values. The hashes leave the block out. A Training run is identified by its
   number and `run.json` ([model bundle](model_bundle.md#runjson)).
3. **Automation levels** (`autonomous`, `assisted`) set no value. They differ in one thing: what
   `run` does when EDA or Feature Checks is missing
   ([the table](#decision-points-and-the-automation-levels-d-132)). A level changes in the config
   file or with a `set` entry, never by a CLI override (D-023).
4. **The business decision** derives the metric (D-140) and a binary task's calibration (D-049),
   and shapes what the reports show first. For regression it changes no default. No gate is built
   on the metric: the report shows the model against each baseline and a person judges it (D-032).
5. **Entity and sources.** A config names one entity; a use case on two entities is two configs
   (D-034). `data.sources.features` is an ordered list: the first source is the spine and the
   others are left-joined to it. `data.sources.targets` contributes only the target, and is null
   when the target is a column of a feature source. A source whose keys are named otherwise is
   written `{source, keys}`; the spine is always a plain name
   ([dataset](dataset.md#sources-and-joins-d-129)). A feature-store source is refused until OD-26
   is designed.
6. **Stepwise sections.**
   - **Eligibility** is two ordered lists of Spark SQL steps with unique names. A `define` names a
     condition for the steps after it; a `filter` needs a `reason`, and a null condition counts as
     false. An `analysis` filter drops its rows before EDA. A `modelling` filter keeps them for
     EDA, tagged by the step's name, and drops them before Feature Checks
     ([dataset](dataset.md#eligibility)).
   - **Feature Checks'** five steps run in a fixed order. A step left out runs with its defaults, a
     step set to null is off, and at least one stays on (`CLAUDE.md` §4.5). The thresholds and
     their bounds: [feature checks](feature_checks.md).
7. **Features.** Candidates are patterns, and one that matches no column is refused.
   `features.kinds` overrides a column's kind. **Names are checked where they are entered**
   (`config/names.py`):
   - Seven fields hold column names: `features.kinds`, `features.order`, `strata.variables`,
     `eda.key_features.include`, `training.monotone`, `training.selection.protect` and the
     columns of `decision.baselines`. One error lists every unknown name with its closest matches.
     A baseline column the candidate patterns leave out is allowed.
   - The known columns come from the saved model input, else from the ledger EDA wrote. EDA itself
     checks against the model input only, since it rewrites the ledger.
   - It runs in EDA, Feature Checks, Training and Evaluation, after the config is resolved and
     before the stage's first Spark job, and in the audit log when an entry names a column.
   - Before either source exists the check is skipped; the frames, EDA and Training's gate check
     again later.
8. **Time.** `period` is the unit of analysis: `month` (the default), `week` or `day`, one row per
   unit per period.
   - A date is held as its period's **last day**. In the file a month is written as its first or
     last day (any other day is refused as a likely typo), a week as any of its days, a day as
     itself.
   - Checked at load: the window's order, `w ≥ 1`, `v ≥ tk + w` in periods, and a snapshot inside
     the window. Whether the sources reach far enough is checked when the frames are built
     ([dataset](dataset.md#time-model)).
   - The inference period is an argument of the scoring call, not a field (D-088).
   - **`validation_period: null`** is an EDA-only config. EDA and Feature Checks run; `run` refuses
     Training and Evaluation before a Spark session starts, naming the stages to run instead. A
     `set` entry adds the period later, unless Feature Checks has compared it
     ([audit log](audit_log.md#storage)).
9. **The data-definition hash** keys the EDA and Feature Checks artifacts that Training requires
   (D-031). It assumes a source period never changes after loading (`CLAUDE.md` §4.10), so Training
   counts the window's rows and positives per period again and fails when they differ from EDA's.
10. **Model key:** entity, domain, use case and split (D-033). `registration.json` records the first
    three; no split is stored in Phase 2, which means the whole population
    ([lifecycle](lifecycle.md)).
11. **Later sections come with defaults,** so adding one breaks no config. Scoring reads the
    registered version, never the config, so there is no `inference` section (D-143).
12. **Strata:** one section for EDA, Evaluation and Monitoring (D-038).
13. **Metric slices:** either list may be empty. EDA shows each key feature alone at the slices,
    `decision.n` first for a `top_n` decision ([eda](eda.md)).
14. **The templates guide** (D-043 (e)). `TEMPLATE.yml` lists everything a use case can set, at its
    default, but for `monitoring` (not read yet) and `training.path` (one value). A null there is
    off, or filled as its comment says. `TEMPLATE_reference.yml` adds when to use each option. The
    examples follow the short one's order.
15. **Migrations:** one small function per version step, applied at load with a deprecation
    warning; the list is empty at version 1, and a newer version than the framework's fails. From
    release 1.0 every schema change adds one; until then the schema changes in place (D-007 (c)).

**Design constraints:** one validator per rule, with a message that says how to fix the problem; no
bank identifiers or physical names. Extension functions for a use case are an open question below.

### Decision audit log (D-125)
What a person decides after the config is written (features excluded or kept, a setting changed, a
run signed off) is an entry in the use case's audit log, never an edit of the file. The operations,
the replay, the held features, the storage and the public functions are the
[audit log](audit_log.md)'s. The config's side is which fields a `set` may touch:
`LOGGABLE_SETTINGS` in `config/replay.py`, marked in [the modelling fields](#the-modelling-fields).

### Decision points and the automation levels (D-132)
Who decides what. The levels differ in one row, and only through `run`: `run_training` called alone
refuses at both when an artifact is missing. A plain `run`, which includes EDA and Feature Checks,
trains at both levels.

| Decision point | Decided by |
|---|---|
| Target, eligibility, split, sampling, decision, baselines | a person, in the config |
| **A missing EDA or Feature Checks before Training** (D-031) | `autonomous`: `run` runs them first. `assisted`: `run` refuses, and a person runs and reads them |
| EDA's key features | a rule (the top of the ranking) plus the person's list |
| A flag of Feature Checks | it holds its feature out; a person keeps or excludes it (D-134) |
| Automated selection, the search's choice, the calibration | rules in the config |
| Sign-off, register, promote, a level change | a person, always |
| Deploy | the change-request process |
| Which version scores | the latest registered one, or the one the call names (D-143) |

### Identities (D-088, D-125): how the hashes work
Each hash is SHA-256 over canonical JSON (sorted keys, every default filled in) of the parts it
covers, stored beside a `hash_version`. Paths use the first 12 characters. A guided explanation
with diagrams: [the hashes](../guides/identities.md).

| Identity | Covers | Leaves out |
|---|---|---|
| config hash | the whole config file as loaded | the housekeeping block, the environment file, the audit log |
| data-definition hash | entity, task, sources, keys, eligibility, target, period, observation window, target window, candidates | everything else: the validation period, the split, `features.kinds`, the stage sections, the labels, an eligibility step's `reason` |
| target-spec hash | task, target, keys, target window, target source | everything else. It keys one use case's target in the saved model input (D-131) |
| resolved-input hash | the config after replay, with the excluded, kept and held features | the housekeeping block, `product`, `activity` |
| stage settings digest | the settings a stage reads ([the table](#the-modelling-fields)) | every other setting |
| sources digest | the environment file's entries for the sources the config names | everything else |
| feature signature | each final feature's name, kind, level order and monotone direction | the hyperparameters and everything else. A sign-off covers every run with the same one |
| `recipe_hash` | how the model is built ([model bundle](model_bundle.md#the-hashes)) | the fitted numbers. A production retrain keeps it (D-052) |
| `model_hash` | the model file and `bundle.json` | the manifest and the resolved config |

- **The order of the target's lineage** moves neither the data-definition nor the target-spec hash.
  A filter's name moves the data-definition hash.
- **A run's number** (`r007`) is no hash. It counts up per use case and is not given again while a
  run folder, or a sign-off or register entry in the workspace's audit logs, names it (D-139).
- **The saved model input** is keyed by its shared sources, keys and period plus each use case's
  target-spec hash, so a changed eligibility, window or candidate list keeps the table
  ([dataset](dataset.md#model-input-d-131)).

### Where each hash is computed and checked
| Hash | Computed in | Compared by; on a mismatch |
|---|---|---|
| config hash | `config/identities.py` | the model card, against the meta of the Evaluation that builds it: refuses |
| data-definition hash | `config/identities.py` | it names the folder `04_feature/<ddh>/`; the audit log, `check_upstream`, the ledger, `sign_off` and `compare_runs` refuse; `find_run` passes the run over |
| target-spec hash | `config/identities.py` | the model input's reader: refuses, build it again |
| resolved-input hash | `config/identities.py` | `check_resolved`, and a registered version when opened: refuses |
| settings and sources digests | `artifacts.py` | `check_upstream` refuses, naming what changed; `find_run` passes the run over |
| feature signature | `config/identities.py` | the sign-off, against the bundle's manifest: refuses |
| `recipe_hash` | `config/identities.py` | nothing; it is stored in the manifest and the card |
| `model_hash` | `model/bundle.py` | every load of a bundle: refuses |

A stored config is hashed **as stored** (`read_stored_config`), so a field a later version adds with
a default refuses no registered version.

### The seeded and hash-based draws
Every Spark draw is keyed on `unit_id`, cast to text on reading. An upstream type change, such as an
integer id arriving as a decimal, changes that text and with it every draw; nothing checks it.

| Draw | Drawn from | Same on another machine? | Owner |
|---|---|---|---|
| Client split | `xxhash64` of the salt `split`, `unit_id`, `data.split.seed` | yes | [dataset](dataset.md) |
| Train sampling | the same, salt `sample`, `training.seed`; `negative_downsampling` adds `period` (one draw per row) | yes | [dataset](dataset.md) |
| Client folds | the same, salt `fold_<dealing>`, `training.seed` | yes; binary's converting clients are dealt in its order, so theirs depend on who is in train | [dataset](dataset.md) |
| Encoding folds of EDA and Feature Checks | `xxhash64(unit_id)` | yes | [eda](eda.md) |
| Evaluation's bootstrap weights | `xxhash64` of `unit_id`, the replicate, a salt | yes | [evaluation](evaluation.md) |
| Evaluation's explanation sample | `xxhash64` of the keys, `training.seed` | yes, for the same rows | [evaluation](evaluation.md) |
| Training's level-factor bootstrap | SHA-256 of the client id, mixed per replicate | yes | [training](training.md) |
| Training's explanation sample and selection noise; the permutation shuffles; the scatter charts | numpy `default_rng` by row position | numpy may change a stream in a minor release | [training](training.md), [evaluation](evaluation.md), [reporting](reporting.md) |
| EDA's association row cap | pandas `sample`, seed 0 | yes | [eda](eda.md) |

Tests pin the values of these draws, so an upgrade that changes one fails a test. They run on local
Spark: `xxhash64` on the bank's build is unverified.

### What moves a hash
- **A field added with a default, renamed, or given another default:** the config and
  resolved-input hashes, and every other hash or digest whose parts hold the field.
- **A migration:** the config and resolved-input hashes always, since `schema_version` is hashed.
- **Rewording an eligibility reason or reordering the lineage:** the config and resolved-input
  hashes only.
- **`1` written as `1.0`:** any hash over a field whose type keeps both forms.
- **Another version of a model library:** the `model_hash` of a new fit, since the model file
  carries the version.
- **Not moved:** another Python version. Another pydantic than the pinned one is unverified.

### What a moved hash breaks
- **Data-definition hash:** the old folder is not found, so its audit log, EDA and Feature Checks
  artifacts are orphaned, and Training reports them missing. `list_runs` still shows the runs, but
  `find_run` passes them over and `sign_off` refuses them. Bundles still load.
- **A settings or sources digest:** the stage's artifacts are refused and its runs passed over.
- **Config hash:** nothing stored is refused. The card only checks that it is built with the config
  its own Evaluation ran with.
- **`HASH_VERSION`:** every stored bundle, model input and sign-off check refuses, whatever the
  change was for.

### Across releases
A use case pins one framework version (D-047), so this matters when a pin is raised. Until release
1.0 a changed hash recipe only renews the pinned values in the tests; from 1.0 on it bumps
`HASH_VERSION` (D-007 (c)). As built, the first release that adds a field to the data definition
would orphan every use case's feature folder, and one `HASH_VERSION` guards unrelated recipes. The
hardening for 1.0 is decided (D-088, "Across releases"; [roadmap](../roadmap.md) → Stage 3). Two
more gaps wait for the first format change after 1.0:
- no reader accepts an older version of its format, which D-007 and D-047 will need;
- a stored config is validated with today's rules on reading ([OD-31](../roadmap.md)).

### Code map
| Module in `config/` | What it holds |
|---|---|
| `schema.py` | the sections as Pydantic models, the rules between fields, `TASK_CHOICES`, the period snapshot |
| `__init__.py` | `load_config` |
| `migrations.py` | the version steps |
| `identities.py` | the hashes and what each covers |
| `names.py` | the known columns and the check of typed names |
| `replay.py`, `audit_log.py` | the [audit log](audit_log.md#code-map) |

To review it, read `schema.py` from `UseCaseConfig` (at the end) backwards into its sections, then
`identities.py`.

### Interface
Public ([architecture](../architecture.md) → Public API):
- `load_config(path) -> UseCaseConfig`: the file, migrated and validated. An error names the file.
- `resolve_config(cfg, env, upto=None, save_to=None) -> UseCaseConfig`: the config after replay.
- `read_resolved_config(path) -> UseCaseConfig`: a saved resolved config, which `load_config`
  refuses.
- The audit log's functions: [audit log](audit_log.md#interface).

Used across the package:
- `check_resolved(cfg, what)`: refuses a config that was only loaded, or a resolved one edited by
  hand. Called by `build_frames` for Training, `stage_identity`, `check_upstream`,
  `render_decisions`, `resolve_features`, `create_run` and `find_run`.
- `dump_resolved(resolved) -> str`: the one YAML form every writer uses.
- `read_stored_config(path) -> dict`: a stored config as written, for hashing.
- `known_columns(cfg, env)` and `check_names(resolved, known)`: the name check.

CLI: `init <folder> --config <name> [--entity <entity>]` starts a use case; `run` and the rest:
[run modes](run_modes.md).

### Lessons from the crunch
T9, T13 ([lessons](../context/lessons.md)). The crunch's validated temporal order became the time
checks, and its two feature lists (candidates and survivors) the candidates, the decisions and the
feature ledger.

## Open questions
- **Extension functions** live in the use case's repo and are referenced by import path; the
  resolved config would record the path and a source hash (D-006). The fields are set when a use
  case first needs one.
