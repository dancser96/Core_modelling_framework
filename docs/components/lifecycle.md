# Lifecycle: register, promote, deploy
**Status:** `register` and the version store built (2026-12-22); `promote`, `deploy` and the
production tier designing, for M3 · **Legacy:** `src/inference.py` (`promote_model`,
`verify_model`, manifests)
**Related:** [model bundle](model_bundle.md) (the run folder, the bundle, the hashes) ·
[training](training.md) · [evaluation](evaluation.md) (the card, the drift reference) ·
[audit log](audit_log.md) (the sign-off, the register entry) · [environment](environment.md)
(`roots.shared`, the transport) · [inference](inference.md) (reads a version) ·
[monitoring](monitoring.md) · [reporting](reporting.md) (the model card) ·
[bank build FAQ](../guides/bank_build_faq.md) · [getting started](../guides/getting_started.md) ·
[the move into the bank](../guides/bank_move.md) · D-016, D-021, D-031, D-033, D-034, D-047,
D-051, D-052, D-073, D-079, D-111, D-125, D-128, D-134, D-142, D-143, D-144 · OD-06, OD-08, OD-14,
OD-23, OD-27

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
A model moves through three tiers, **local → registered → production**, by explicit, gated
steps that are separate from inference (D-033). A data scientist's session never writes to
production.
- **`register`** takes one named run that is trained, evaluated and signed off, and publishes
  it as it was trained as the next **version** of its use case: `v001`, `v002`, … under
  `<roots.shared>/<use_case>/06_models/`. A version holds the model and its documentation, no
  table at the grain of a client. It is published whole or not at all and never changes once
  published.
- **The sign-off is the last word.** A decision or a finding about one of the model's features
  that came after it refuses the registration until the run is signed off again.
- **Inference scores registered versions only;** an unregistered run is scored by Evaluation
  alone (D-143, [inference](inference.md)).
- **No run number leaves the workspace,** except in a version's copy of the audit log
  (D-142 (c)).
- **`promote` and `deploy`** and the production tier are M3's design
  ([below](#promote-deploy-and-the-production-tier-m3)).
- **Run it:** `register` in Python or the CLI, or notebook `06_register`, which names the run,
  registers it, lists the use case's versions and shows a fetched copy's card
  ([interface](#interface)).

## Level 2: How it fits together

### What drives what
- **The run folder is the input** ([model bundle](model_bundle.md#the-run-folder)): the bundle,
  Training's resolved config, Evaluation's output, and the `analysis/` copy with the EDA and
  Feature Checks reports and findings the run was trained against. `register` reads no data and
  never writes the run folder.
- **The audit log and Feature Checks' stored result decide with it:** the log holds the person's
  sign-off, the exclusions and the `register` entries ([audit log](audit_log.md)); the stored
  result holds features with an open finding (D-134).
- **The config passed in** gives the entity and the data definition, which must be the run's (they
  name its audit log), and `product` and `activity` as they stand at registration. Everything else
  comes from the run folder.
- **A run is registered as it was trained.** A decision made after training is not applied to it;
  to apply one, train again.
- **Where versions live:** the environment file's `roots.shared` (null means `roots.data`, as on a
  laptop), reached through the transport
  ([environment](environment.md#how-a-path-reaches-storage), D-144).
- **Downstream:** Inference and the notebooks read exactly what
  [a registered version](#a-registered-version) holds.

### How one registration flows
1. **The gate:** the named run is the config's, trained, evaluated, of this framework version,
   unchanged and signed off; else it is refused, saying which condition failed and what to do.
2. **Registered once:** a run or a model that is registered already is refused, naming the
   version. A version that holds this run's own model while the log lost its entry gets the entry
   written, and nothing is published.
3. **Later decisions:** a final feature that is now excluded or held. One the signer has not seen
   refuses the run; one the sign-off followed is printed and recorded.
4. **The number:** the next free version, and the `register` entry's shape checked before anything
   is published.
5. **Staging:** the version is put together in a local temporary folder, `registration.json` last.
6. **Publishing:** the staged folder is copied beside the versions, read back and checked, then
   renamed into place by a rename that refuses an existing name.
7. **The log:** the workspace's audit log gets a `register` entry.
8. **The printout:** the version, where it is, the lines of step 3, and a note when `product` or
   `activity` is unset.

### The function structure in brief
- `lifecycle/register.py`: `register` and its steps, in the order above.
- `lifecycle/record.py`: what `registration.json` says, from the run folder and the audit log.
- `lifecycle/versions.py`: the version store: number, publish, open, list and fetch.
- Beside them: `runs.py` (the sign-off and register entry of a run), `reporting/card.py` (the
  card's page and the wording of a later decision) and `transport.py` (every read, write and
  rename on the shared root, shared with Inference's batches).

### How it is checked
With the shared root on a second local folder:
- **`tests/test_register.py`:** the refusals of the gate; a run or model registered twice; each
  kind of later decision, before and after a new sign-off; a lost entry written again; the files
  of a version and its record.
- **`tests/test_versions.py`:** a published version is listed, opened and fetched byte for byte;
  one changed, added or missing file is refused; two registrations never share a number; a folder
  left behind is listed and kept.

## Level 3: Details

### Requirements and design constraints
1. `register`, `promote` and `deploy` are separate commands with recorded outcomes. None of them
   happens as a side effect of inference.
2. **A gated step never guesses:** the run is always named; there is no "latest run" default.
   `register` has no force flag, so nothing overrides a refusal.
3. **Immutable by construction:** no code path overwrites a version, the publishing rename refuses
   an existing name, and every open verifies the hashes. The framework changes no permission;
   permission policy is the platform's (D-079). A retrain is a new version.
4. **Plain data only:** the bundle is copied byte for byte, so every version stays promotable
   without unpickling (D-051).
5. **Task-agnostic:** one flow for binary and regression.
6. **Versioned records** (`CLAUDE.md` §2): `registration_schema_version` and, for the version's
   `decisions.json`, `log_export_schema_version`. The version's file and folder names are part of
   its format and freeze from 1.0.
7. **Model key** = (entity, domain, use case, split) (D-033). `registration.json` records the
   first three, and the path only the use case; the split joins the record when per-segment
   models are built, and a record without it is the whole population.

### The gate
`register` reads the run once and refuses it, naming the condition and what to do, unless:
- **It is the config's:** `run.json`'s entity and data-definition hash are the config's, so the
  audit log the config names is the run's. Nothing else of the config is compared with the run.
- **Trained and evaluated:** the run folder passes
  [its contract](model_bundle.md#the-run-folders-contract), and Evaluation scored the bundle's
  model.
- **Evaluation's records in this format:** the card, the drift reference's sidecar and Evaluation's
  feature table exist, the first two in the format this version writes; else evaluate again.
- **Trained by this framework version:** the same major and minor number; patch versions are one.
- **Unchanged input:** Training's `resolved_config.yml`, hashed as stored, still has the hash
  `run.json` records.
- **Signed off:** a sign-off in force covers the run's feature signature
  ([model bundle](model_bundle.md#the-feature-signature-and-the-sign-off)), so a retrain that
  changes only hyperparameters stays covered. A `sign_off` entry is always a person's (D-031).

### Decisions after training
A run is registered once the work on it is wrapped up, so whatever is decided or found about its
final features after the sign-off needs a new one: the person who signed has not seen it (D-031).
- **Refused,** naming each feature, its state and the entry or finding:
  - an `exclude` later than the sign-off;
  - an `include` later than the sign-off that brings a hold back;
  - a Feature Checks result written after the sign-off that holds one of the features;
  - a data definition without a Feature Checks result (an EDA rerun removes it), since what is
    held is then unknown: rerun `feature_checks`.
- **What lifts it:** sign the run off again, which registers it as trained and names the decisions
  made since; settle the decision (`include`, `keep`); or train again, which applies it in a new
  run with its own sign-off.
- **Already there at the sign-off:** one printed line each. The record keeps the list as
  `later_decisions`, and the registered card shows it beside the sign-off, in one wording: "f1 is
  excluded by audit-log entry 12", "f2 is held by Feature Checks on `<findings>`".
- **A held feature the model did not use** may stay held, undecided (D-134); the card lists it.

### Registered once
- **A run** with a `register` entry is refused, naming the version and the entry.
- **A model** is found by its full model hash among the records of every version of the use case.
  The hash covers the model alone, so the same config trained on the same data in another run or
  workspace has it too. It is refused when the log names the version, and when the version's record
  is not this run's, naming who registered it and when.
- **A lost entry:** the record is this run's (the same entity, data definition, resolved input and
  training time) and the log names the version nowhere, so the entry was lost after publishing.
  `register` writes the entry, says so, publishes nothing and returns the version's record.

### The version's name
- `v` and three digits or more, per use case: one above the highest of the version folders and of
  the versions the workspace's log names. It is independent of run numbers, so two people on one
  use case never share a version number.
- A number the workspace's log names is never given again, also after its folder is removed by
  hand; a removed version leaves a gap. Another workspace, whose log does not name it, may give it
  again.
- An optional `note` carries one line of text; a line break is refused.

### Publishing
1. `publish_version` copies the staged folder to `06_models/_staging-<token>/`, a name Spark, Hive
   and Impala skip.
2. It copies that folder back to the workspace's disk and checks it: the record has the staged
   record's bytes, and the folder holds exactly the record's files with their SHA-256.
3. One rename that refuses an existing name moves it into place, HDFS's one all-or-nothing step.
4. When another registration took the number meanwhile, `register` fails naming the number and
   publishes nothing; running it again takes the next one. No retry is built: two registrations of
   one use case in the same seconds are rare.
5. The `register` entry is written after the rename. The version's copy of the log is taken before
   it, so the link from a version back to its run exists only in the workspace's log.

What a failure leaves:
- **Before the rename:** nothing on the shared root. The staging folders are removed; when a
  removal fails too, the error names the folder to remove by hand.
- **A killed registration** may leave its `_staging-<token>` folder: `list_registered` lists it,
  and the framework never deletes it.
- **After the rename,** when the entry cannot be written: the version stays published, and the
  error says where, and that registering the run again writes the entry.

### A registered version
**The version's folder,** `<roots.shared>/<use_case>/06_models/v003/`. No file in it names a run,
except `decisions.json`.

| Path in the version | Holds | Comes from |
|---|---|---|
| `registration.json` | the record and the registered event in one (below) | `register`, written last |
| `bundle/` | the model file, `bundle.json`, `manifest.json` | the run's `bundle/`, byte for byte |
| `resolved_config.yml` | the config the model was trained from; eligibility and features at scoring come from it | the run's `training/`, byte for byte |
| `model_card.json` | the card, every fact of it, with the registered parts filled in: `details` (`model_key`, `product`, `activity`, `framework_versions.card`), `sign_off` (`signed_by`, `signed_at`, `reason`, `entry`, `later_decisions`) and `lifecycle` (`state`, `model_version`, `registered_at`, `registered_by`) | Evaluation's card; the run folder's stays as it is |
| `model_card_page.html` | the card's one page | rendered again from this copy |
| `drift_reference/` | `drift_edges.parquet`, `drift_features.parquet`, `drift_scores.parquet`, `_drift_reference.json` | the run's `evaluation/`, byte for byte |
| `reports/` | `eda.html`, `feature_checks.html` and `model_results.html` | the run's `analysis/` and `evaluation/`: the reports the run was trained against and its own |
| `findings.parquet` | the Feature Checks findings the run was trained under | the run's `analysis/`, byte for byte |
| `decisions.json` | the whole audit log as it stood at registration, each entry as stored: `log_export_schema_version` 1 and `entries`. The version's own `register` entry comes later and is not in it | the workspace's audit log |

**`registration.json`,** `registration_schema_version` 1, with exactly these keys (`RECORD_KEYS`):

| Key | Holds |
|---|---|
| `registration_schema_version` | `1` |
| `event`, `event_id` | `registered` and the event's UUID (D-111): the record is the event, published in the same rename as the version |
| `use_case`, `entity`, `domain` | the model key: the first two as `run.json` records them, the domain of Training's resolved config |
| `product`, `activity` | the config's labels as they stand at registration, null when unset (D-128); scoring takes them from here |
| `model_version`, `note` | `v003`, the name every score row uses; the optional line of text |
| `registered_at`, `registered_by` | UTC time; the session's Hadoop user name (the log's entry records the operating system's user) |
| `framework_version` | the version that registered, which is also the one that trained, patch versions aside |
| `task` | the task of Training's resolved config |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `sources_digest`, `hash_version` | every identity, under the names the run's records use |
| `observation_window`, `validation_period`, `trained_at` | the window as `{first, last}` period labels, the validation period Evaluation scored, and when the model was trained |
| `log_entries` | `{replayed_to, sign_off}`: the last audit-log entry Training replayed and the sign-off covering the run, by their numbers in `decisions.json` |
| `later_decisions` | `{feature, state, entry, findings}` per final feature that was excluded or held at registration: `state` `excluded` with its `exclude` entry, or `held` with its open findings and the `include` that held it again, else null. Empty when none |
| `metrics` | the card's pooled rows of the headline metrics as long rows, `{part, period, metric, value}` (D-016 (d)) |
| `scoring_reference` | what a scoring call compares against (below) |
| `findings_schema_version` | the format number of the version's `findings.parquet`: Feature Checks' stage version |
| `files` | every other file of the version, Spark's hidden ones included, by its path in the folder, with its SHA-256 |

**The `scoring_reference`** is frozen from the run folder:
- `sources`: each logical source's physical entry as trained;
- `matched_share`: per joined feature source, its share of the spine's rows in each period of the
  observation window;
- `eligible_rows`: per period of the window;
- `target_mean`: the unsampled train split's mean target, the rate for a binary task;
- `features`: each final feature's `null_share` and `unseen_share` on the test split (null for a
  numeric's `unseen_share`). Test, because train is counted after sampling, so its null share
  depends on outcomes under negative downsampling, and an unseen level in train is zero by
  construction.

### Reading, fetching and retiring
- **`open_version`** is a `with` block. It copies the whole version to a temporary local folder,
  since neither `pathlib` nor the bundle's loaders read HDFS, and verifies it there: the record's
  format, its version and use case against the folder, every file's SHA-256, the model hash, and
  the hash of the resolved config as stored. The folder exists only inside the block; the record,
  the bundle and the resolved config stay usable after it. Without a version it takes the latest.
- **What a refused hash means:** the version's folder was changed after registration, by damage or
  a hand edit, whatever framework version reads it. A config field a later framework version adds
  refuses no registered version, since the stored config is hashed as stored. A damaged version is
  never repaired: train the run again and register the new one.
- **`list_registered`** gives one row per version, from its record, then the staging folders. It
  never stops at a bad one: a record that is missing or unreadable, a staging folder and a use case
  whose folder cannot be listed are each a row saying so in `status`. A named use case with no
  version gets a printed line, since a mistyped name otherwise lists nothing.
- **`fetch_registered`** copies a version to a new local folder and checks every file, so its
  reports open in a browser, which cannot open a file on HDFS. A copy that fails is removed, and an
  existing folder is refused. Notebook `06_register` fetches to
  `<roots.data>/<use_case>/08_reporting/<version>`; it can be reopened later by setting the
  version by hand.
- **The workspace's view:** `list_runs`' column `registered` and `show_run` name the version a run
  became.
- **Retiring** a version is removing its folder by hand. A `retire` command is on the
  [Phase 3 wishlist](../roadmap.md#phase-3-wishlist).

### Limits
- **A version with a missing or unreadable `registration.json` blocks every later registration of
  its use case,** since `register` reads every record. Remove its folder by hand, or register with
  the framework version that reads it.
- **In 0.x a version is scored by the framework version that registered it** (the same major and
  minor number, [inference](inference.md#the-framework-version)). From release 1.0 every later
  version reads and scores a registered version, so a use case that stalled after its first models
  is picked up again without training anew (D-047).
- **An Evaluation of the same run that finishes while `register` runs** can put Evaluation files of
  two moments into one version: the run folder is read at the gate and copied at staging.
- **Every open and every registration holds whole versions in the temporary folder,** reports and
  drift reference included: about 17 MB each on the synthetic data.
- **Nothing hashes the record itself.** Its names, model hash, resolved config hash and file list are checked
  against the folder at every open; its other keys, the `scoring_reference` among them, are
  protected only by the shared root's permissions.
- **`sources_digest`** hashes the source entries with their defaults (the 1.0 hardening hashes
  only the fields that are set, D-088).
- **Checksum side files** (`.crc`) in the run's `bundle/` are copied with it.
- **A second user publishing** into a `06_models/` folder the first one made: whether the shared
  root's permissions allow it is unverified until tried inside the bank.

### Code map
In reading order:
- `lifecycle/register.py`: `register`: the gate, the checks for a run or model registered already,
  the later decisions, staging, the entry and the printout.
- `lifecycle/record.py`: `build_record`, `registration.json` but its files.
- `lifecycle/versions.py`: the version store (`next_version`, `publish_version`, `open_version`,
  `list_registered`, `fetch_registered`, `read_record`, `registered_records`).
- `transport.py`: `move_into_place`, the exclusive rename, and `discard`, the removal of the
  folder a failed publish made.
- `config/audit_log.py`: `export_log`, `record_register`, `read_registered_versions`.

### Interface
Public (`core_modelling.lifecycle`):
- `register(cfg, env, spark, run, note=None)`: publishes the run and returns the version's record.
- `list_registered(env, spark, use_cases=None)`: one row per version; every use case when none is
  named.
- `fetch_registered(env, spark, use_case, version, to)`: a checked local copy of a version.

Inference imports `open_version`, `read_record` and `version_names` from `lifecycle/versions.py`.

The CLI:
- `python -m core_modelling register <config> --run r007 [--note TEXT] [--env F]`
- `python -m core_modelling registered [use_case ...] [--env F]`

### Promote, deploy and the production tier (M3)
Nothing of it is built, and the steps may change as they are built (D-073).
- **`promote`** picks the production candidate among the registered versions (D-033). The approved
  PR is the promotion sign-off and the only gate: no metric gate is built (D-032). It builds a
  verified bundle (model, resolved config, audit log, card, drift reference, checksums, framework
  version) from the version's plain data, never pickle (D-051). The bundle carries the recipe, so
  production can retrain from it.
- **`deploy`:** the change-request process moves the promoted bundle to production paths and records
  it. By default production then retrains the recipe on the same data definition before it scores;
  deploying the fitted model without a retrain is also allowed (D-033, D-052). Only the scored
  period moves.
- **The production retrain check:** before it scores, the retrain is compared with its evaluated
  parent: label-free agreement on the scored period; its own test-split AUC and calibration per
  window period; per-period rows and positive rows against the parent's EDA artifact; each
  within declared tolerances, never on the validation period. Failing keeps the current production
  model and is recorded; at a first deploy the deploy fails loud (D-052).
- **PRODUCTION** holds one version per model key (D-111).
- **A DS session never writes to production.** `deploy` is the framework command the change-request
  (CR) process runs, in pre-agreed windows with platform and security approval
  ([environment](../context/environment.md) → Change requests); it verifies checksums before
  copying. The first CR (release 1.0) carries only the framework; a model's first deploy is a later,
  quicker one (D-021).
- **Data observability:** every deploy CR points the model's source tables at that framework, the
  whole of our contact with it (D-021). `deploy` prints and records the physical source tables, so
  the CR has the list; the framework's own scores table stays out, since Monitoring checks each
  batch.
- **Production paths are separate from the sandpit** (D-033, D-051). What stays in the sandpit may
  be in any format; what moves to production is never pickle. `roots.production` stays reserved
  (D-144 (c)).
- **Sign-offs, kept apart:** the feature sign-off (D-031) gates `register` and is an audit-log
  entry; the promotion sign-off is the approved PR; the CR process approves and runs `deploy`. The
  framework builds no log of who approves a promotion or a deploy.
- **Records:** `list_registered` is the table of registered models (D-111). M3 adds the append-only
  events (promoted, deployed, rolled back), the production table derived from them, and a small
  `production.json` per model key, which every pinned framework version reads to find the
  production model.
- **MLflow** goes in with the other integrations in M4 once it is confirmed available, as a store
  beside the own records (OD-08). Its default flavors pickle, so a bundle is registered there as
  plain files.
- **Library upgrades:** XGBoost promises that older JSON models load; LightGBM and CatBoost do not,
  so every pin bump needs a reload test against stored predictions.
- **Rollback** is recorded, not deleted. A production retrain links to its evaluated parent.
- **Model inventory** (an overview of every model across use cases and entities) is in scope; its
  design is open (OD-14).

### Lessons from the crunch
Promotion was coupled to inference; hash verification; manifest reproduction; T2–T4 for HDFS
handling.

## Open questions
The OD rows are in the [roadmap](../roadmap.md#open-decisions).
- OD-06: whether storage permissions differ per entity, and the production root's structure.
- OD-08: whether MLflow is available in the bank.
- OD-14: the model inventory's design.
- OD-23: who builds the registry and deployment; until then the M3 design above is a straw man.
- OD-27: whether production has the data and compute to train, determinism, and what "deployed" then
  records.
- The exact CR steps (who runs what, windows, approvals), to confirm with the platform / MLOps team.
- Whether security accepts CatBoost's binary `.cbm` and LightGBM's text model (D-051). Default: the
  EDS raises it through the CDS before the pre-release.
- Promote accepts only listed file types, and pin bumps rerun stored bundles against stored
  predictions. Default: yes to both.
- A hash of the record itself, repeated in `_batch.json`. Default: no, since a hand edit that
  recomputes the hashes defeats any of them; the checks are there for copies and accidents.
- Which repo's PR is the promotion sign-off, and the code version of a run made from uncommitted
  code (depends on OD-02).
