# Identities, folders and what reruns

**Verdict:** a data scientist's guide to the identities. It says what each hash covers, which
folder it names, what a change makes you rerun, and how a score traces back to its model,
config and data. The definitions are owned by
[config → Identities](../components/config.md#identities-d-088-d-125-how-the-hashes-work). This
is the one doc with diagrams (D-072 (aa)). Each is followed by the same content as text, since
Mermaid may not render in every repo viewer (unverified inside the bank).

**Related:** [config](../components/config.md) (the identities, the audit log) ·
[model bundle](../components/model_bundle.md) (the run folder, `run.json`, the model's hashes) ·
[lifecycle](../components/lifecycle.md) (a registered version) ·
[inference](../components/inference.md) (the scores, `_batch.json`) ·
[`data/README.md`](../../data/README.md) (the folders) · [glossary](../glossary.md) · D-088,
D-125, D-131, D-136, D-139, D-142, D-143

## The three names you use
- **The data definition:** its hash in the 12-character short form, e.g. `28f8bc322919`. It
  names the folder that holds the audit log and the EDA and Feature Checks artifacts.
- **The run number:** `r007`. One Training call and its Evaluation. It never leaves the workspace.
- **The registered version:** `v003`, numbered per use case. It is what Inference scores and what
  a score row names.

Everything else is bookkeeping the framework checks for you (D-139). Quote a model by its run
number inside the workspace, and by its use case and version once registered. The model hash
names the exact model everywhere; reports and the card print its short form and training time
in place of a run number (D-142 (c)).

**A new `<use_case>/04_feature/<hash>/` folder means a new DATA DEFINITION, not a new run.**
Runs are numbered folders under `<use_case>/06_models/`. Every Training call adds one, all
data definitions side by side.

## Which config part feeds which hash

```mermaid
flowchart TD
  CFG["the config file"] --> CH["config hash"]
  CFG --> DD["data definition"]
  DD --> DDH["data-definition hash"]
  DD --> TS["its target part"]
  TS --> TSH["target-spec hash"]
  CFG --> RES["resolved config"]
  LOG["audit-log entries"] --> RES
  RES --> RIH["resolved-input hash"]
  RES --> SD["settings digest, per stage"]
```

In text:
- The **config hash** covers the whole config file after level resolution.
- The **data-definition hash** covers the entity, `task`, `data.sources`, the keys, eligibility,
  the target spec, `time.period`, the observation window, the target window `w` and the
  candidates. It excludes the validation period, `features.kinds`, the stage sections,
  `product` and `activity`.
- The **target-spec hash** covers what one label column depends on: `task`, the target spec,
  the keys, `w` and the target source.
- The config plus the audit-log entries, replayed, gives the **resolved config**. Its hash is the
  **resolved-input hash**. Each stage's **settings digest** is taken over the resolved values of
  the settings paths that stage reads.

## Each identity

### The inputs
- **Config hash.** It covers every section, without the housekeeping block, the environment file
  and the audit-log entries. It moves when the config file changes. Decisions in the log leave
  it alone. It is stored in every stage json, `run.json`, the manifest, the card and
  `registration.json`. You see it in every report's identity rows and in the card's footer.
- **Data-definition hash.** It covers the population, the target, the unit of analysis, the window
  and the candidates (list above). It moves when one of them changes, which takes a new config.
  It is stored in `definition.json` beside the audit log (with the hashed fields as plain data),
  in every audit-log entry, every stage json, `run.json`, the manifest and `registration.json`.
  You see its short form as the folder's name, in `list_data_definitions` (notebooks 02 and 03),
  in every report's identity rows and in `list_runs`.
- **Target-spec hash.** It moves when the label's meaning changes: the same upstream column read
  as binary and as regression is two labels. It is stored per use case in the model input's
  sidecar `_model_input.json`. You see it only when a reader is refused, naming
  `save_model_input`.
- **The model input's key.** This is not one hash. The sidecar holds the shared sources, keys
  and period, plus each use case's target-spec hash, and never the data-definition hash. A
  changed eligibility, window or candidate list therefore keeps the saved table
  ([dataset → Model input](../components/dataset.md#model-input-d-131)).
- **Settings digests.** One per stage, over the paths that stage reads
  ([`artifacts.py:SETTINGS_PATHS_BY_STAGE`](../../src/core_modelling/artifacts.py)). EDA's
  covers `features.kinds`, `strata`, `eda`, the validation period, `decision.type`, `decision.n`
  and `evaluation.slices`. Feature Checks' adds its thresholds to those. Training's covers
  `training`, the client split, `features.order`, `features.kinds`, the held, kept and excluded
  features, `decision.type` and `decision.metric`. Evaluation's covers `evaluation`, the split,
  `decision` and `strata`. A digest moves when a value under its paths changes. It is stored in
  the stage json, and Training's also in `run.json`. You see it as `check_upstream`'s refusal,
  which names the changed path and the stage to rerun.
- **Sources digest.** Per stage, the environment file's entries for the sources the config
  names: the feature sources, the target source and the model input
  (`artifacts.py:stage_identity`). It moves when a source is mapped somewhere else. It is stored
  in every stage json and in `run.json`. You see it as a refusal that names the moved source.
- **Resolved-input hash.** It covers the config plus every entry that changes the input (`exclude`,
  `include`, `keep`, `set`, `revert`, and `flag` through the held features). It excludes
  `product` and `activity`. It is stored in every stage json, the audit log's `run` entries,
  `run.json`, the manifest and `registration.json`. You see it in the header of the resolved
  config file: `# resolved: <use case> + entries up to #n (input hash …)`.

### What the model is
- **Feature signature.** It covers the final features in the model's order, each with its kind,
  declared level order and monotone direction. It moves when a feature enters or leaves, or
  changes one of those, and never with the hyperparameters. One `sign_off` covers every run of
  the data definition that has the same signature. It is stored in the manifest, the `sign_off`
  entry, `registration.json` and `_batch.json`. You see it in Training's sign-off view and in
  the card.
- **`recipe_hash`.** It covers what a retrain repeats, but not the calibration's fitted numbers
  ([model bundle → The hashes](../components/model_bundle.md#the-hashes)). It is stored in the
  manifest, the card, `registration.json` and `_batch.json`. Nothing compares it.
- **`model_hash`.** One SHA-256 over the model file and `bundle.json`. It moves with every
  retrain that changes the trees, the encoder, the calibration or the recipe. Every loader
  recomputes it and refuses a difference. It is stored in the manifest, `training.json`, the
  card, the `register` entry, `registration.json`, `_batch.json` and every score row. You see its
  short form in Training's opening line ("Model … of …, trained …"), in the reports and the card,
  and in full in the card's footer.

### Names and bookkeeping
- **Run number** (`run_id`). One per Training call, running per use case. A number is not given
  again while its run is on disk, registered or named in the audit log, so a
  [tidy](../components/config.md#tidying-the-log) frees a deleted run's number. It is stored as
  the folder's name, in `run.json` and in the audit log's `run`, `sign_off` and `register`
  entries. You see it in `list_runs`, in `show_run` and in the line `training r007 written`.
- **Version** (`model_version`). `v001`, `v002`, … per use case, never given again by the
  workspace that registered it. It is stored as the folder's name on the shared root, in
  `registration.json`, `_batch.json`, the batch id and every score row. You see it in
  `register`'s printout and in `list_registered`.
- **Scoring batch id.** The call's UTC time and the version, e.g. `20261217T010203Z-v001`. A
  rerun of a period is a new batch. It is stored as the folder's name, in `_batch.json` and in
  the `scoring_batch_id` column. You see it in the call's printed outcome table.
- **Code version** (`framework_version`). The package's version. No git commit is stored (D-144
  (f)). It is stored in every stage json, `run.json`, the manifest, `registration.json`,
  `_batch.json` and every score row.
- **`hash_version`.** The recipe that computed the hashes, today `1`. It is stored beside every
  hash. Only the manifest, the model input and the sign-off check read it back. Until release
  1.0 a recipe change re-pins the hashes and leaves it at 1
  ([Across releases](../components/config.md#across-releases)).

## What is saved where

```mermaid
flowchart TD
  DDH["data-definition hash"] --> F4["04_feature/ddh/ with definition.json"]
  TSH["target-spec hash"] --> F5["05_model_input with _model_input.json"]
  RUN["run number"] --> F6["06_models/r007/ with run.json"]
  VER["version"] --> FV["shared 06_models/v003/ with registration.json"]
  BID["scoring batch id"] --> FB["07_model_output batch folder with _batch.json"]
```

In text, under `roots.data`, the workspace's disk (D-136):
- `<use_case>/`
  - `04_feature/<ddh>/`: named by the data-definition hash. One per data definition.
    - `definition.json`: the full hash, its `hash_version` and the hashed fields.
    - `decisions/`: the audit log, one `<seq>.json` per entry, each carrying the hash.
    - `eda/`, `feature_checks/`: each with its stage json (identities, digests) and `report.html`.
    - `ledger.parquet` with `_ledger.json`: the feature ledger.
  - `06_models/<run_id>/`: named by the run number. One per Training call.
    - `run.json`: written first, never rewritten. It holds the config, data-definition and
      resolved-input hashes, `replayed_to`, Training's digest, the sources digest and the
      framework version.
    - `bundle/`: the model file, `bundle.json`, `manifest.json` (`model_hash`, `recipe_hash`,
      feature signature).
    - `analysis/`: the run's copy of what it read from EDA and Feature Checks.
    - `training/` (with `resolved_config.yml`) and `evaluation/`.
  - `08_reporting/<version>/`: a fetched copy of a registered version, for reading its reports.
- `05_model_input/`: the saved model input with `_model_input.json`. The exact path is the
  environment file's entry; several use cases may share one table.

Under `roots.shared` (on a laptop, the same root):
- `<use_case>/06_models/v003/`: named by the version. It holds `registration.json` (every hash),
  the bundle, `resolved_config.yml`, the card, the drift reference, the three reports and
  `decisions.json` (the entries in force for the run).
- `<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`: named by the period and the
  batch id. It holds the scores' parquet files and `_batch.json`.

## I changed something: what moves and what do I rerun

```mermaid
flowchart TD
  A["new config: sources, keys, period, target spec or w"] --> TF["Target Factory: save the model input again"]
  TF --> EDA["EDA"]
  B["new config: eligibility, window or candidates"] --> EDA
  C["set: an EDA setting or the validation period"] --> EDA
  EDA --> FC["Feature Checks"]
  D["set: a Feature Checks threshold"] --> FC
  FC --> TR["Training: a new run"]
  E["keep, exclude or a training setting"] --> TR
  TR --> EV["Evaluation"]
  F["set: an evaluation setting"] --> EV
```

| Change | How it is made | What moves | What reruns | Earlier folders, decisions, runs |
|---|---|---|---|---|
| Sources, keys, period, target spec or `w` | a new config (the data part is frozen) | data-definition hash; target-spec hash for the target, keys, `w` or target source | Target Factory when the model input is saved, then EDA onwards | the old `04_feature/` folder and its audit log are orphaned; its runs stay listed, but Evaluation passes them over and `sign_off` refuses them; their bundles still load |
| Eligibility, observation window or candidates | a new config | data-definition hash only | EDA onwards, on the same model input while it covers the periods | as above; the new folder starts an empty audit log |
| Validation period | a `set` entry (a config edit before the config freezes) | resolved-input hash; EDA's and Feature Checks' digests | EDA and Feature Checks before the next Training | folder, log and model input stay; an earlier run can be evaluated on the new period without retraining; refused for a period a Feature Checks run compared, and for `null` |
| An EDA or Feature Checks setting on the list | a `set` entry naming its stage | resolved-input hash; that stage's digest | that stage onwards; an EDA rerun removes Feature Checks' folder | folder and decisions stay; earlier runs stay valid, unless the path is in Training's digest (`features.kinds`) or the rerun changes which features are held |
| A training setting on the list | a `set` entry | resolved-input hash; Training's digest | Training (a new run), Evaluation | EDA and Feature Checks stay; Evaluation passes earlier runs over unless one is named; a sign-off covers a new run with the same feature signature |
| A `keep` or `exclude` | an entry in the audit log | resolved-input hash; Training's digest | Training, Evaluation | as for a training setting; a new sign-off when the final features' signature changes |
| `evaluation.skip_views`, `evaluation.intervals` | a `set` entry | resolved-input hash; Evaluation's digest | Evaluation only, rewriting `evaluation/` | every run stays (`evaluation.slices` is read by EDA, so it reruns from EDA) |
| `product`, `activity` | a config edit (not loggable) | config hash only | nothing; `register` takes the labels as they stand | everything stays; the run's card shows the labels Evaluation ran with |
| A source mapped elsewhere in the environment file | an edit of the environment file | sources digest | the stage that read it, after Target Factory when the model input was built from it | Evaluation passes earlier runs over |
| Raising the framework version | raising the use case's pin (D-047) | `framework_version`; the config and resolved-input hashes when the release adds, renames or migrates a field; the data-definition hash when that field is one of its parts | each stage whose stored format changed: its reader refuses the old artifact, naming the fix | a moved data-definition hash orphans the folder, and the gate reports the artifacts missing; `register` refuses a run trained by another minor version; in 0.x a version scores only under its own major and minor version |

Scoring a new period changes nothing: the inference period is a run argument. A registered
version never changes either: it carries its own resolved config, and Inference never reads the
use case's config. The detail behind each cell:
[What moves a hash](../components/config.md#what-moves-a-hash) and
[What a moved hash breaks](../components/config.md#what-a-moved-hash-breaks). Re-keying an
orphaned audit-log folder is an open question in [config](../components/config.md#open-questions).

## Reproducing a run
1. Open `06_models/r007/run.json`. It records the config hash, the data-definition hash, the
   resolved-input hash, `replayed_to` (the last audit-log entry the run read), Training's settings
   and their digest, the sources digest and `framework_version`.
2. Read the run's input in `training/resolved_config.yml`, whose hash `run.json` records. It
   can be regenerated from the config and the log with `resolve_config(…, upto=<replayed_to>)`.
3. Use the same framework version (the use case's pin) and the same sources (the stage jsons'
   `sources`).
4. Train. Under a trial budget, the same resolved config on the same machine and library versions
   gives the same trials and the same `model_hash` in every family. Under
   `training.time_budget_s` the run is reproducible to the recipe only. Across machines this is
   unverified ([training → The search](../components/training.md#the-search), item 12).
5. Training reads the log as it stands, so training at an earlier state takes a `revert` to
   `replayed_to` first. That the new run then repeats the earlier resolved-input hash is unverified.

All of this assumes a source period never changes after it was loaded (`CLAUDE.md` §4.10). A
[reinference](../components/inference.md#reinference) checks the row counts, not the values.

## From a score back to its model

```mermaid
flowchart TD
  S["score row: use_case, model_version, model_hash, scoring_batch_id"] --> B["_batch.json in the batch folder"]
  B --> V["version folder v003"]
  V --> R["registration.json: every hash"]
  R --> RC["resolved_config.yml"]
  R --> D["decisions.json: the entries in force"]
  R --> M["bundle: model_hash checked on open"]
  V --> L["the workspace's audit log: the register entry names the run"]
  L --> RUN["06_models/r007/run.json"]
```

1. A score row carries `use_case`, `model_version`, `model_hash`, `framework_version`, `period`
   and `scoring_batch_id`.
2. The batch's folder holds `_batch.json`: the version and how it was chosen, every hash, the
   sources as read and the eligibility counts. `find_batch` reads one call's records.
3. The version's folder holds `registration.json`. It lists every hash, the observation window,
   the validation period scored and `log_entries`: the run's training, evaluation and sign-off
   entry numbers.
4. `open_version` checks the bundle against `model_hash` and the resolved config against its hash.
5. `resolved_config.yml` is the model's input; `decisions.json` holds the audit-log entries in
   force for it, under the working log's numbers.
6. The way back to the run folder is the workspace's audit log: its `register` entry names the
   run, the version and the model hash. In the version only `decisions.json`, copied unedited,
   names a run (D-142 (c)).

## When the config freezes
- **Data part:** sources, keys, period, target spec and `w` freeze when the model input is saved,
  or at the first EDA run when the frames are built in memory. After that, only a new config
  changes them.
- **The rest of the data definition** (eligibility, the observation window, the candidates)
  changes only by a new config. That reruns EDA onwards and keeps the saved table.
- **Through the audit log:** feature decisions (`exclude`, `include`, `keep`, `revert`) and a
  `set` on a setting the list names
  ([which settings](../components/config.md#which-settings-a-set-may-touch-and-maintaining-the-list)).
  Anything else is refused with "this needs a new config".
- **Never through the audit log:** the decision (its type, metric and baselines), the client
  split and `training.seed`. They are declared before any result is seen (`CLAUDE.md` §4.3), and
  every run in one log is compared on the same test clients. `product` and `activity` are
  written in the config file.
