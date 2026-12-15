# Lifecycle: register, promote, deploy
**Status:** `register` specified 2026-12-15, built in M2.4 step 2 (D-142); `promote`, `deploy`
and the production tier designing, for M3 · **Legacy:** `src/inference.py` (`promote_model`,
`verify_model`, manifests); promotion was coupled to inference in the crunch
**Related:** [model bundle](model_bundle.md) (the run folder, the bundle, the hashes) ·
[training](training.md) · [evaluation](evaluation.md) (the card, the drift reference) ·
[config](config.md#decision-audit-log-d-125) (the audit log, the sign-off) ·
[environment](environment.md) (`roots.shared`, the transport) · [inference](inference.md) (reads
a version) · [monitoring](monitoring.md) · [reporting](reporting.md) (the model card) · D-016,
D-021, D-031, D-033, D-034, D-047, D-051, D-052, D-073, D-079, D-111, D-125, D-128, D-134,
D-142, D-143, D-144 · OD-06, OD-08, OD-14, OD-23, OD-27

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
A model moves through three tiers, **local → registered → production**, by explicit, gated
steps that are separate from inference (D-033). A data scientist's session never writes to
production.
- **`register`** takes one named run that is trained, evaluated and signed off, and publishes
  it as it was trained as the next **version** of its use case: `v001`, `v002`, … under
  `<roots.shared>/<use_case>/06_models/`. A version holds the model and its documentation, no
  table at the grain of a client, and never changes once published (specified, M2.4 step 2).
- **Inference scores registered versions only;** an unregistered run is scored by Evaluation
  alone (D-143, [inference](inference.md)).
- **No run number leaves the workspace.** A version is named by its number and its hashes;
  only its copy of the audit log names runs (D-142 (c)).
- **`promote` and `deploy`** and the production tier are M3's design
  ([below](#promote-deploy-and-the-production-tier-m3)).
- **Run it:** `register(cfg, entity, env, spark, run, note=None)` or the CLI's `register`
  command; `list_registered`, `open_version` and `fetch_registered` read versions back.

## Level 2: How it fits together

### What drives what
- **The run folder is the input** ([model bundle](model_bundle.md#the-run-folder)): the bundle,
  Training's resolved config, Evaluation's card, drift reference and report, and the
  `analysis/` copy, which holds the EDA and Feature Checks reports the run was trained against
  ([training](training.md#what-training-writes)).
- **The audit log decides the gate:** the run's training and evaluation entries, and a
  sign-off whose feature signature covers the run ([config](config.md#decision-audit-log-d-125)).
- **A run is registered as it was trained.** Entries written after its training entry are not
  applied to it. A final feature the log would now exclude or hold is named, and registration
  goes on; to apply that decision, train again.
- **Where versions live:** the environment file's `roots.shared` (null means `roots.data`, as on
  a laptop), reached through the transport ([environment](environment.md#the-contract-of-m24-keys-paths-transport),
  D-144).
- **What a version holds** is [the contract](#the-contract-of-m24-a-registered-version);
  inference and the notebooks read exactly that.

### How one registration flows
1. **The gate:** the named run must be trained, evaluated and signed off, and its resolved
   config unchanged; else it is refused, saying which.
2. **Twice:** the same run or the same model already registered is refused, naming the version.
3. **Later decisions:** one printed line per final feature that the log would now exclude or
   hold; registration goes on.
4. **Staging:** the version's files are copied into a local folder, the card's registered parts
   are filled in that copy and its pages rendered again, the audit log is exported as one
   file, and `registration.json` is written last.
5. **Publishing:** the staged folder is copied beside the versions, read back and checked, then
   renamed into place by a rename that refuses an existing name.
6. **The log:** the local audit log gets a `register` entry.
7. **The printout:** the version, where it is, the lines of step 3, and a note when `product`
   or `activity` is unset.

### The function structure in brief
- `lifecycle/register.py`: `register`, and the CLI's `register` and `registered` commands in
  `__main__.py`.
- `lifecycle/versions.py`: `next_version`, `publish_version`, `open_version`, `list_registered`,
  `fetch_registered`.
- `config/audit_log.py`: `export_log` (the whole log as one document) and `record_register`.
- `transport.py`: every read, write, copy and rename on the shared root
  ([environment](environment.md)).

### How it is checked
Specified for M2.4 step 2, with the shared root on a second local folder:
- the gate's four refusals; a later exclusion is named and the run registers; a regression run
  registers;
- the version holds exactly the contract's files and no run number outside `decisions.json`,
  and the run folder's card is unchanged;
- a published version verifies when read back, and one changed byte in any file is refused at
  open; a fetched version is byte for byte the published one;
- a number taken between the choice and the rename fails the registration, naming the number,
  and a number the log names is not reused after its folder is removed.

## Level 3: Details

### Requirements and design constraints
1. `register`, `promote` and `deploy` are separate commands with recorded outcomes. None of them
   happens as a side effect of inference.
2. **A gated step never guesses:** the run is always named; there is no "latest run" default.
3. **Immutable by construction:** no code path overwrites a version, the publishing rename
   refuses an existing name, and every open verifies the hashes. The framework changes no
   permission; permission policy is the platform's (D-079). A retrain is a new version.
4. **Integrity:** `registration.json` holds a SHA-256 per file and every identity hash; every
   open checks the files, the model hash and the resolved config's hash, since eligibility and
   features at scoring come from that file. `register` checks every file once more on the
   shared root before the publishing rename.
5. **Plain data only:** the bundle is plain data from Training on and is copied byte for byte,
   so every version stays promotable without unpickling (D-051).
6. **Task-agnostic:** one flow for binary and regression.
7. **Versioned records** (`CLAUDE.md` §2): `registration_schema_version`; the `register` entry
   follows the audit log's `log_schema_version` ([config](config.md#one-entry)).
8. **Model key** = (entity, domain, use case, split) (D-033). `registration.json` records the
   first three, and the path only the use case; the split joins the record when per-segment
   models are built, and a record without it is the whole population.

### The gate
- **Trained and evaluated:** `training/` and `evaluation/` exist, and Evaluation's model hash is
  the bundle's. A run trained before M2.4 step 2 is refused, by its older formats, and trained
  again ([model bundle](model_bundle.md#the-contract-of-m24-what-changes-in-the-bundle-and-the-sign-off)).
- **Signed off:** a sign-off in force whose feature signature matches the run's: each final
  feature's name in order, its kind, declared level order and monotone direction. A retrain
  that changes only hyperparameters stays covered (D-125 (c)).
- **Unchanged input:** Training's `resolved_config.yml` still has the hash `run.json` records.
- **Held features** the model did not use may stay held, undecided (D-134); the card lists them.
- **Decisions after training:** `register` compares the run's final features with what the
  log and the open flags give today. Each final feature that would now be excluded or held is
  one printed line (the feature, its state, the entry, and "train again to apply it"), and
  `registration.json` keeps the list as `later_decisions`.

### The version's name
- `v` and three digits, per use case: the next free number, one above the highest of the
  version folders and of the versions the log's `register` entries name.
- A number is never reused, also after its folder is removed by hand; a removed version leaves
  a gap.
- Independent of run numbers, which each workspace counts on its own: two people on one use
  case never clash on a version. An optional `note` carries one line of text.

### Publishing
1. The staged folder is copied to a temporary folder beside the versions, `_staging-<token>`.
2. It is read back from the shared root and every file's SHA-256 checked.
3. One rename that refuses an existing name moves it into place: HDFS's one all-or-nothing
   step, so a version is published whole or not at all.
4. When another person took the number meanwhile, the rename refuses and `register` fails
   naming the number; nothing is published, and running `register` again takes the next
   number. No retry is built: two registrations of one use case in the same seconds are rare.
5. The local log's `register` entry is written after the rename, at the next free entry number
   with retries, as Training's `run` entries are ([config](config.md#storage)). The version's
   copy of the log was taken before it, so the link from a version back to its run exists only
   in the workspace's log.

A temporary folder left by a killed registration is named by `list_registered` and by the next
`register`, and the framework never deletes it.

### Reading, fetching and retiring
- **`open_version`** copies the record, the bundle and the resolved config to a temporary local
  folder and verifies them there, since neither `pathlib` nor the bundle's loaders read HDFS;
  without a version it takes the latest.
- **`list_registered`** reads the records under the shared root: one row per version.
- **`fetch_registered`** copies a version to a local folder, where its reports open in a
  browser; a browser cannot open a file on HDFS.
- **The workspace's view:** `list_runs` shows which runs are registered and `show_run` names
  the version ([model bundle](model_bundle.md#runjson)).
- **Retiring** a version is removing its folder by hand; 0.x has no command for it, and its
  number is not given again. A `retire` command is on the [Phase 3
  wishlist](../roadmap.md#phase-3-wishlist).

## The contract of M2.4: a registered version
Specified 2026-12-15 and built in M2.4's second major step (D-142). Inference and the notebooks
read exactly this.

**A version's folder,** `<roots.shared>/<use_case>/06_models/v003/`. It holds the model and its
documentation and no table at the grain of a client. No file in it names a run, except
`decisions.json`.

| Path in the version | Holds | Comes from |
|---|---|---|
| `registration.json` | the record and the registered event in one (below) | `register`, written last |
| `bundle/` | the model file, `bundle.json`, `manifest.json` | the run's `bundle/`, byte for byte |
| `resolved_config.yml` | the resolved config the model was trained from; eligibility and features at scoring come from it | the run's `training/resolved_config.yml`, the one whose hash `run.json` records |
| `model_card.json` | the card's record, with `sign_off` (`signed_by`, `signed_at`, `reason`, `entry`), `lifecycle` (`state`: `registered`, `model_version`, `registered_at`, `registered_by`) and the model key filled | Evaluation's card; the three parts are filled in this copy only |
| `model_card.html`, `model_card_page.html` | the card's page and its one-page form | rendered again from this copy's record |
| `drift_reference/` | `drift_edges.parquet`, `drift_features.parquet`, `drift_scores.parquet`, `_drift_reference.json` | the run's `evaluation/`, byte for byte |
| `reports/eda.html`, `reports/feature_checks.html` | the two reports the run was trained against | the run's `analysis/` copy |
| `reports/model_results.html` | the model results report | the run's `evaluation/report.html` |
| `decisions.json` | the whole audit log as it stood at registration, unedited, as one document: `log_export_schema_version` 1 and `entries` | `export_log` |

**`registration.json`,** format `registration_schema_version` 1. It names no run: the link from
a version back to its run exists only in the workspace's audit log (its `register` entry).

| Key | Holds |
|---|---|
| `registration_schema_version` | `1` |
| `event`, `event_id` | `registered` and the event's UUID (D-111): the record is the event, published in the same rename as the version |
| `use_case`, `entity`, `domain` | the model key; its fourth part, the split (D-033), is added when per-segment models are built (a record without it is the whole population) |
| `product`, `activity` | the config's labels, null when unset (D-128); scoring takes them from here |
| `model_version`, `note` | `v003`, the name the batch's record and the score rows use; an optional line of text |
| `registered_at`, `registered_by` | UTC time; the session's Hadoop user name |
| `framework_version` | the version that registered. `register` refuses a run trained by another minor version (the manifest's `framework_version`), so it is also the version that trained; scoring refuses another minor version (D-143 (a)) |
| `task` | the config's task |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `sources_digest`, `hash_version` | every identity, under the names the run's records use |
| `observation_window`, `validation_period`, `trained_at` | the window as `{first, last}` (the config's words), the validation period, and the manifest's `written_at` |
| `log_entries` | the run's own entries in `decisions.json`, by number: `{replayed_to, training, evaluation, sign_off}` |
| `later_decisions` | one item per final feature that the log, as it stood at registration, would exclude or hold: `{feature, state, entry}`; empty when none (D-142 (a)) |
| `metrics` | the headline metrics as long rows, `{part, period, metric, value}`, pooled rows only (D-016 (d)); the card holds the rest |
| `scoring_reference` | what a scoring call compares against, frozen from the run folder: `sources` (each logical source's physical entry as trained), `matched_share` per source, `eligible_rows` per period of the window, `target_mean` (the train split's mean target: the rate for a binary task), `features` (each final feature's `null_share` and `unseen_share` in train) |
| `files` | every other file of the version by its path in the folder, with its SHA-256; verified at every open |

**Reading a version** (`lifecycle/versions.py`).

| Function | Returns |
|---|---|
| `open_version(env, spark, use_case, version=None) -> RegisteredVersion` | the record, the bundle and the resolved config, each verified (every file's SHA-256, the model hash, the resolved config's hash); the latest version when none is named |
| `list_registered(env, spark, use_cases=None) -> pd.DataFrame` | one row per version under the shared root, from the records, in the order of the version numbers; a record of another `registration_schema_version` and a folder left by a killed registration (`_staging-<token>`) are each a row saying so, never deleted |
| `fetch_registered(env, spark, use_case, version, to) -> str` | the version copied to a local folder, where its reports open |

**`register(cfg, entity, env, spark, run, note=None) -> dict`** (`lifecycle/register.py`)
returns the record it published. Scoring takes a version's identity, `product` and `activity`
from `registration.json`, and `open_version` checks that record against the bundle (the model
hash recomputed) and the resolved config (its hash). A version is staged under
`06_models/_staging-<token>/`, a name Spark and Hadoop tools skip; when another registration
took the number first, `register` fails and is run again. The audit log's `register` entry, written after the version
is published, holds the run, the version and the model hash.


## Promote, deploy and the production tier (M3)
Designing for M3; nothing of it is built, and the steps may change as they are built (D-073).
- **`promote`** picks the production candidate among the registered versions (D-033). The
  approved PR is the promotion sign-off and the only gate: no metric gate is built (D-032). It
  builds a verified bundle (model, resolved config, the audit log read from the registered
  version, card, drift reference, checksums, framework version) from the plain-data model,
  never pickle (D-051). The bundle carries the recipe (`recipe_hash`, D-052), so production
  can retrain from it.
- **`deploy`**: the change-request process moves the promoted bundle to production paths and
  records it. By default production then retrains the recipe on the same data definition
  (neither more clients nor a longer window) before it scores; deploying the fitted model
  without a retrain is also allowed (D-033, D-052). Only the scored period moves. Before it
  scores, the retrain passes the **production retrain check** against its evaluated parent:
  label-free agreement on the scored period; its own test-split AUC and calibration per window
  period; per-period rows and positive events against the parent's EDA artifact; each within
  declared tolerances, never on the validation period. Failing keeps whatever production model
  is current and is recorded; at a first deploy the deploy fails loud (D-052).
- **PRODUCTION** holds one version per model key (D-111).
- **A DS session never writes to production.** Production changes go through change requests
  (CR), which need pre-agreed windows and platform and security approval (how long they take:
  [environment](../context/environment.md) → Change requests). `deploy` is the framework
  command the CR process runs; it verifies checksums before copying. The first CR (release 1.0)
  carries only the framework; a model's first deploy inside the bank is a later, quicker CR
  (D-021). Every deploy CR also points the model's source tables at the **data observability
  framework**, which runs its data checks on production tables; that is the framework's whole
  contact with it (D-021). `deploy` prints the physical source tables the model reads (from the
  environment file) and records them in the production record, so the CR has the list; the
  framework's own scores table stays out, since Monitoring checks each batch.
- **Production paths are separate from the sandpit** (D-033, D-051). The sandpit is the local
  and registered tiers; anything saved there may be in any format, pickle included. What moves
  from the sandpit to production is never pickle. `roots.production` stays reserved for M3
  (D-144 (c)).
- **Sign-offs, kept apart:** the **feature sign-off** (D-031) gates `register` and is an
  audit-log entry; the **promotion sign-off** is the approved PR (code review by the project
  owner or lead) behind `promote`; the CR process approves and runs `deploy`. The framework
  builds no log of who approves a promotion or a deploy: those approvals stay in the PR and
  the change request.
- **Records and visibility:** in M2.4 a version's `registration.json` is its record and its
  registered event in one, and `list_registered` is the table of registered models (D-111).
  M3 adds the append-only events (promoted, deployed, rolled back; each with a UUID, model key,
  version, hashes and framework version), the production table derived from them, and a small
  `production.json` per model key, at a path the adapter resolves, which every pinned
  framework version reads to find the production model. Metrics are long rows keyed by metric
  name (D-016). The own records map one-to-one onto MLflow's concepts (run, parameters,
  metrics, registered model version); MLflow goes in with the other integrations in M4 once
  the platform / MLOps team confirms it is available, as a store beside the own records, and
  `production.json` stays the pointer for the whole of major version 1 (OD-08).
- **Rollback** is recorded, not deleted. A production retrain links to its evaluated parent;
  what it records in the registry is open (OD-27).
- **Model inventory** (an overview of every model across use cases and entities) is in scope;
  its design is open (OD-14).

## Lessons from the crunch
Promote-on-inference coupling; hash verification; manifest reproduction; T2–T4 for HDFS
handling.

## Open questions
- The `register` entry is written after the version is published; what `register` does when
  that write fails on every attempt is not specified.
- OD-06: whether storage permissions differ per entity, and whether the production root needs
  its own structure, is the platform's to say (D-079); the shared root follows the data root's
  shape (D-136, D-144).
- OD-08: whether MLflow is available in the bank, and when it goes in (M4).
- OD-14: model inventory design.
- OD-23: who builds the registry and deployment. Downstream operation questions are the
  platform / MLOps team's (D-079); the EDS won't design the registry and deployment alone if
  they are to become the unit's new registry type, so the M3 design above is a straw man.
- The exact CR steps (who runs what, windows, approvals) are not known in detail; the design
  assumes the CR process runs the framework's `deploy` command. To confirm with the platform /
  MLOps team.
- **What a non-pickle promoted model costs** (D-051; scope: only what moves from the sandpit to
  production; facts verified on the pinned versions unless marked). The bundle is written at
  training and Evaluation scores that bundle through `score_frame`, so there is one scoring path
  ([model bundle](model_bundle.md#how-one-bundle-is-written-loaded-and-scored)); the other costs:
  1. Fewer families reach production: LightGBM (text) and XGBoost (JSON) round-trip
     identically, CatBoost only as binary `.cbm` (its JSON drifts by up to 1e-13, spike 2), and
     scikit-learn's forests have no format; FLAML must not search a family that can't be
     promoted (D-037).
  2. More of our own code: encoding, calibration and the prior shift become our own parameters
     and predict code, and inference redoes FLAML's in-memory preprocessing (D-094).
  3. Library upgrades: XGBoost promises that older JSON models load; LightGBM and CatBoost don't,
     so every pin bump needs a reload test against stored predictions (D-047).
  4. MLflow, if its registry is the promotion path (unverified): its default flavors pickle, so
     the bundle is registered as plain files and loaded with our own code, losing `pyfunc`
     loading, `spark_udf` and serving.
  5. Security still has to accept `.cbm` (binary) and LightGBM's text model.
- Promote accepts only listed file types, and pin bumps rerun stored bundles against stored
  predictions. Default: yes to both.
- Strict JSON, or any non-executable plain data, JSON preferred? This decides CatBoost. Default,
  taken for Training on 2026-11-11 (the EDS): plain data, as D-051 reads now, so CatBoost uses
  `.cbm`; security's view (next question) is still to come.
- Who confirms with security that `.cbm`, LightGBM's text model and, if ever used, MLflow's
  models from code are acceptable? Default: the EDS raises it through the CDS before the
  pre-release.
- OD-27: retraining in production. The shape is settled (D-052): the bundle carries the recipe,
  and production retrains it and passes the production retrain check against the parent before
  it scores (`deploy` above); `model_hash` identifies what scored. A production retrain on the
  same data definition is the default deploy path: the parameters differ only because
  production data differs from sandpit data. There is no refit command in the sandpit. Still
  open with the platform / MLOps team (M4): whether production has the data and compute to
  train, determinism, and what "deployed" then records.
- Not to solve now: the code version of a run made from uncommitted code, and which repo's PR is
  the sign-off (depends on OD-02; extension code lives in the use case's repo, D-006).
