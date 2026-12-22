# Lifecycle: register, promote, deploy
**Status:** `register` and the version store built 2026-12-15 (M2.4 step 2, D-142), for the
EDS's review; `promote`, `deploy` and the production tier designing, for M3 · **Legacy:**
`src/inference.py` (`promote_model`, `verify_model`, manifests); promotion was coupled to
inference in the crunch
**Related:** [model bundle](model_bundle.md) (the run folder, the bundle, the hashes) ·
[training](training.md) · [evaluation](evaluation.md) (the card, the drift reference) ·
[config](config.md#decision-audit-log-d-125) (the audit log, the sign-off) ·
[environment](environment.md) (`roots.shared`, the transport) · [inference](inference.md) (reads
a version) · [monitoring](monitoring.md) · [reporting](reporting.md) (the model card) ·
[bank build FAQ](../guides/bank_build_faq.md) · [getting started](../guides/getting_started.md) · [the move into the bank](../guides/bank_move.md) · D-016,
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
  table at the grain of a client. It is published whole or not at all and never changes once
  published.
- **Inference scores registered versions only;** an unregistered run is scored by Evaluation
  alone (D-143, [inference](inference.md)).
- **No run number leaves the workspace.** A version is named by its number and its hashes;
  only its copy of the audit log names runs (D-142 (c)).
- **`promote` and `deploy`** and the production tier are M3's design
  ([below](#promote-deploy-and-the-production-tier-m3)).
- **Run it:** `register(cfg, env, spark, run, note=None)` or the CLI's `register`
  command; `list_registered` (the CLI's `registered`), `open_version` and `fetch_registered`
  read versions back ([interface](#interface)). Notebook `06_register` names the run, registers
  it, lists the use case's versions and shows a fetched copy's card
  ([reading, fetching and retiring](#reading-fetching-and-retiring)).

## Level 2: How it fits together

### What drives what
- **The run folder is the input** ([model bundle](model_bundle.md#the-run-folder)): the bundle,
  Training's resolved config, Evaluation's `evaluation.json`, feature table (the test split's
  shares), card, drift reference and report, and the `analysis/` copy, which holds
  the EDA and Feature Checks reports the run was trained against
  ([training](training.md#what-training-writes)).
- **The run folder and the audit log decide the gate:** the run folder shows the run trained
  and evaluated with its bundle's model; the audit log holds the person's sign-off whose feature
  signature covers the run ([config](config.md#decision-audit-log-d-125)) and the `register`
  entries that show a run registered.
- **The config passed in** gives the entity and the data definition, which must be the run's
  (they name its audit log), and `product` and `activity` as they stand at registration.
  Everything else comes from the run folder; `register` reads no data and never writes the run
  folder.
- **A run is registered as it was trained, and the sign-off is the last word on its
  features.** Entries written after its training entry are not applied to it. A final feature
  the log would now exclude or hold stops the registration when that entry is later than the
  sign-off; one the sign-off follows is named, and registration goes on. To apply a decision,
  train again.
- **Where versions live:** the environment file's `roots.shared` (null means `roots.data`, as on
  a laptop), reached through the transport ([environment](environment.md#the-contract-of-m24-keys-paths-transport),
  D-144).
- **What a version holds** is [the contract](#the-contract-of-m24-a-registered-version);
  inference and the notebooks read exactly that.

### How one registration flows
1. **The gate:** the named run must be of the config's entity and data definition, trained,
   evaluated with its bundle's model (its card and drift reference in this framework's
   formats), trained by this framework version (the same major and minor number), its
   resolved config unchanged, and signed off by a person; else it is refused, saying which.
2. **Registered once:** a run the log names as registered is refused, naming the version, and
   so is a model already published, under a version the log names or by another run or
   workspace. A version that holds this run's own model while the log has no `register` entry
   for it lost that entry after publishing: the entry is written, and nothing is published.
3. **Later decisions:** a final feature the log would now exclude or hold. One whose entry is
   later than the sign-off in force refuses the run, naming it: the signer has not seen it. One the
   sign-off follows is a printed line, kept in the record and the registered card.
4. **The number:** the next free version, and the `register` entry's shape checked before
   anything is published.
5. **Staging:** in a local temporary folder the bundle, the resolved config, the drift
   reference and the reports are copied, the card's registered parts are filled in its copy and
   both pages rendered again, the audit-log entries in force for the run are exported as one
   file, and `registration.json` is written last.
6. **Publishing:** the staged folder is copied beside the versions, read back and checked, then
   renamed into place by a rename that refuses an existing name.
7. **The log:** the local audit log gets a `register` entry.
8. **The printout:** the version, where it is, the lines of step 3, and a note when `product`
   or `activity` is unset.

A failure before step 6's rename leaves nothing on the shared root; one after it leaves the
version published, and registering the run again writes the missing entry
([publishing](#publishing)).

### The function structure in brief
- `lifecycle/register.py`: `register` and its steps: the gate, the checks for a run or model
  registered already, the recovery of a lost entry, the later decisions and staging.
- `lifecycle/record.py`: `build_record`, `registration.json` from what the run folder and the
  audit log store.
- `lifecycle/versions.py`: the version store: `next_version`, `publish_version`,
  `open_version`, `list_registered`, `fetch_registered`, `read_record`, `registered_records`,
  `file_hashes`. `read_record` reads one version's record; `registered_records` reads it for
  every version, and Inference's plan for the chosen version alone
  ([inference](inference.md#choosing-the-versions)).
- `config/audit_log.py`: `export_log` (the given entries as one document), `record_register` and
  `read_registered_versions`; `runs.py`: `signing_entry` and `register_entry`, the gate's view
  of the log, and the `registered` column of `list_runs`.
- `reporting/card.py`: `render_card` and `render_card_page`, which render the registered card's
  two pages again.
- `__main__.py`: the CLI's `register` and `registered` commands.
- `transport.py`: every read, write, copy and rename on the shared root, and the two publish
  steps `versions.py` calls: `move_into_place` (the exclusive rename) and `discard` (the
  removal of the folder a publish or fetch made, after a failure), which scoring batches share
  ([environment](environment.md#the-contract-of-m24-keys-paths-transport)).
- `notebooks/06_register.ipynb`: the guided notebook for `register`, the listing and a fetch.

### How it is checked
With the shared root on a second local folder (`tests/test_register.py`,
`tests/test_versions.py`):
- the gate's refusals: an untrained run, an unevaluated one, an Evaluation of another model, an
  unsigned run, a changed resolved config, another framework version, a note of several
  lines;
- a run registered twice and the model of another run of the workspace are refused;
- an exclusion and a flag written after the sign-off refuse the run; signed off again it
  registers with both named, and with the labels at registration; a regression run registers;
- the version holds exactly the contract's files and no run number outside `decisions.json`;
  its card is filled and the run folder's card is unchanged; the scoring reference comes from
  the run folder;
- `open_version` gives the registered version and refuses a changed file, a record whose
  entity or task was changed by hand, and a version copied under another use case with only
  its record renamed; a lost `register` entry is written on registering again, and a lost
  entry of another run is refused;
- a published version is listed and fetched byte for byte; one changed byte in any file, or a
  file added or missing, is refused;
- a number taken between the choice and the rename fails the registration, naming the number,
  and the next call takes the next one; a number the log names is not reused after its folder
  is removed;
- a staging folder left behind is listed and kept; a record of another format is refused and
  listed.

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
   features at scoring come from that file, and every fetch checks the files. `register` checks
   every file once more after the copy to the shared root, before the publishing rename.
5. **Plain data only:** the bundle is plain data from Training on and is copied byte for byte,
   so every version stays promotable without unpickling (D-051).
6. **Task-agnostic:** one flow for binary and regression.
7. **Versioned records** (`CLAUDE.md` §2): `registration_schema_version`, and
   `log_export_schema_version` for the version's `decisions.json`; the `register` entry follows
   the audit log's `log_schema_version` ([config](config.md#one-entry)).
8. **Model key** = (entity, domain, use case, split) (D-033). `registration.json` records the
   first three, and the path only the use case; the split joins the record when per-segment
   models are built, and a record without it is the whole population.

### The gate
`_gate` reads the run once and refuses it, naming the condition and what to do, unless:
- **It is the config's:** `run.json`'s entity and data-definition hash are the config's, so the audit log the config names is the run's. Nothing else of the config is
  compared with the run.
- **Trained and evaluated:** `training/training.json` and `evaluation/evaluation.json` exist,
  and Evaluation's model hash is the bundle's. A run trained before M2.4 step 2 is refused, by
  its older formats, and trained again
  ([model bundle](model_bundle.md#the-contract-of-m24-what-changes-in-the-bundle-and-the-sign-off)).
- **Evaluation's records in this format:** a card or a drift reference's sidecar of another
  format number is refused, and so is a card that lacks the keys the one-page card reads
  (`check_page_keys`: `performance.slices`, the considerations' `text`), all before a version
  number is taken: evaluate the run again.
- **Trained by this framework version:** the manifest's `framework_version` has the running
  version's major and minor number (`0.7` of `0.7.2`); patch versions are one, another minor
  or major version is refused.
- **Unchanged input:** Training's `resolved_config.yml` still has the hash `run.json` records.
- **Signed off:** `runs.signing_entry` finds a sign-off in force whose feature signature matches
  the run's: each final feature's name in order, its kind, declared level order and monotone
  direction. A retrain that changes only hyperparameters stays covered (D-125 (c)). A
  `sign_off` entry is a person's: the log refuses one whose `by.kind` is not `person` (D-031).

Then:
- **Held features** the model did not use may stay held, undecided (D-134); the card lists them.
- **Decisions after training:** `register` compares the run's final features with the
  exclusions in force and the open flags of the log as it stands. Each such feature has one
  entry: the `exclude` in force, or for a held feature the later of the latest effective `flag`
  of an open finding naming it and its latest effective `include` (which held it again when it
  had been excluded while flagged). That entry's number is compared with the sign-off's,
  nothing else.
  - **Written after the sign-off in force:** the run is refused, naming each feature, its state
    and the entry: the person who signed has not seen it (D-031). A run is registered once the
    work on it is wrapped up, so whatever is written about its features after the sign-off
    needs a new one. That includes any `exclude` after it, a flag written again after it (by
    a stage rerun, or for a finding that closed and came back), and an `include` after it that
    holds the feature again. Signing the run off again
    registers it as trained and names the decisions made since; settling the decision
    (`include`, `keep`) lifts the refusal too; training again applies it, in a new run with its
    own sign-off.
  - **Already there at the sign-off:** one printed line each (the feature, its state, the
    entry, and "train again to apply it"). `registration.json` keeps the list as
    `later_decisions`, and so does the registered card's `sign_off` block, whose two pages show
    one line per item beside the sign-off.

### Registered once
- **A run** whose latest `register` entry exists (`runs.register_entry`) is refused, naming the
  version and the entry.
- **A model** is found by its full model hash among the records of every version of the use
  case (`registered_records`). The model hash covers the model alone, so the same config trained
  on the same data in another run or workspace has it too:
  - a version the log's `register` entries name is refused as the model registered already;
  - a version whose record is not this run's is refused, naming who registered it and when.
- **A lost entry:** a version whose record is this run's (the same entity, data definition and
  resolved input, and `trained_at` the manifest's `written_at`) while the log names it in no
  `register` entry lost its entry after publishing. `register` writes the entry, prints so,
  publishes nothing and returns the version's record.
- **No override:** `register` has no force flag, so nothing overrides a refusal.

### The version's name
- `v` and three digits or more, per use case: the next free number, one above the highest of
  the version folders and of the versions the workspace's log's `register` entries name.
- A number the workspace's log names is never given again, also after its folder is removed by
  hand; a removed version leaves a gap. Another workspace, whose log does not name it, may
  give a removed number again.
- Independent of run numbers, which each workspace counts on its own: two people on one use
  case never share a version number. An optional `note` carries one line of text; a note with
  a line break is refused.

### Publishing
1. The version is staged in a local temporary folder, `registration.json` last
   ([the contract](#the-contract-of-m24-a-registered-version)).
2. `publish_version` copies the staged folder to a temporary folder beside the versions,
   `06_models/_staging-<token>/`, a name Spark, Hive and Impala skip.
3. It copies that folder back to the workspace's disk and checks it: the record has the staged
   record's bytes, and the folder holds exactly the record's files with their SHA-256.
4. One rename that refuses an existing name moves it into place (`transport.move_into_place`):
   HDFS's one all-or-nothing step, so a version is published whole or not at all.
5. When another registration took the number meanwhile, the rename refuses and `register`
   fails naming the number; nothing is published, and running `register` again takes the next
   number. No retry is built: two registrations of one use case in the same seconds are rare.
6. The local log's `register` entry is written after the rename, at the next free entry number
   with retries, as Training's `run` entries are ([config](config.md#storage)). The version's
   copy of the log is taken before it, so the link from a version back to its run exists only
   in the workspace's log.

What a failure leaves:
- **Before the rename** (the gate, the checks, staging, the copy and its check): nothing on the shared root. The local staging folder is always removed, and
  `publish_version` removes the staging folder it made beside the versions
  (`transport.discard`); when that removal fails too, the error names the folder to remove by
  hand.
- **A killed registration** may leave its `_staging-<token>` folder: `list_registered` lists it
  as staging, and the framework never deletes it.
- **After the rename,** when the `register` entry cannot be written: the version stays
  published, and the error says where and that registering the run again writes the entry
  ([registered once](#registered-once)).

### Reading, fetching and retiring
- **`open_version`** is a `with` block: `with open_version(env, spark, use_case) as version:`
  copies the whole version to a temporary local folder at every open and verifies it there
  (every file's SHA-256, the model hash the bundle's loader recomputes, the resolved config's
  hash), since neither `pathlib` nor the bundle's loaders read HDFS. `version.folder` exists
  only inside the block, and scoring reads the bundle from `f"{version.folder}/bundle"`; the
  record, the bundle and the resolved config stay usable after it. Without a version it takes
  the latest.
- **What a refused hash means:** a file hash or the model hash that differs means the version's
  folder was changed after registration (damage or a hand edit), whatever framework version
  reads it. The resolved config's hash is the one check that depends on the reader's code: it
  refuses when this framework reads the stored config otherwise than the version that
  registered it. In 0.x Inference refuses a version of another major or minor number before it
  opens it ([inference](inference.md#choosing-the-versions)); `open_version` itself checks no
  framework version. From release 1.0 an older version is verified through its files and the
  scheme numbers it stores and migrated on read ([limits](#limits)). A damaged or refused
  version is never repaired: the run is trained again and the new run registered, since the
  workspace's log still names the old run as registered.
- **The record is bound to the verified content** at every open: `open_version` refuses a
  record, naming both values, unless
  - its use case is the resolved config's, ignoring case;
  - its entity is the resolved config's, and the data-definition hash recomputed from
    the resolved config equals the bundle's recipe's and the record's
    `data_definition_hash` (the model hash covers the recipe, so this ties the record's entity
    and task to the model);
  - its task is the bundle's;
  - its `recipe_hash` and `feature_signature` are the ones recomputed from the bundle's recipe
    and encoder, as the bundle's manifest takes them
    ([model bundle](model_bundle.md));
  - its `observation_window` is the resolved config's `time.observation_window` in its period
    labels.

  Every other key stays unbound: nothing compares it with the content. That includes `domain`,
  the labels `product` and `activity`, `framework_version`, `validation_period`, `metrics`,
  `scoring_reference` (which Inference reads) and the other identities the record repeats
  (`config_hash`, `sources_digest`, `hash_version`).
- **`list_registered`** reads the records under the shared root: one row per version, from its
  record, in the order of the version numbers, then the staging folders. A version whose record
  is missing or that this framework cannot read is a row saying why in `status`. A named use
  case with no version gets one printed line asking whether the name is right, since a mistyped
  name otherwise lists nothing.
- **`fetch_registered`** copies a version to a new local folder and checks every file there, so
  its reports open in a browser, which cannot open a file on HDFS; a copy that fails the check
  is removed again, and an existing folder is refused. Notebook `06_register` fetches to
  `<roots.data>/<use_case>/08_reporting/<version>`, away from `06_models`, which on a laptop is
  the shared root itself, and shows the card's two registered parts, `lifecycle` and `sign_off`,
  with the path of the one-page card.
- **The workspace's view:** `list_runs`' column `registered` holds the version a run became, and
  `show_run`'s `registered` line names the version and its entry
  ([model bundle](model_bundle.md#runjson)).
- **Retiring** a version is removing its folder by hand; 0.x has no command for it, and the
  workspace that registered it does not give its number again. A `retire` command is on the
  [Phase 3 wishlist](../roadmap.md#phase-3-wishlist).

### Limits
In 0.x a version is read and scored by the framework version that registered it (the same major
and minor number); from release 1.0 every later framework version reads and scores a registered
version, so a use case that stalled after its first models is picked up again without training
anew (D-047). The run folder is read at the gate and copied at staging with no check between
the two, so an Evaluation of the same run that finishes while `register` runs can put Evaluation
files of two moments into one version. `register` reads every record of the use case strictly (`registered_records`), so a version
whose `registration.json` is missing or of another format blocks every later registration of
that use case until it is dealt with: its folder removed by hand, or the use case registered
with the framework version that reads it. Every open, and every registration (the staged folder
and the copy read back), holds a whole version in the operating system's temporary folder,
reports and drift reference included: on the synthetic data a version is about 18 MB, and the
two copied reports take a run folder from 26 to 38 MB. The version's file and folder names are part of its
format and freeze from 1.0. Whatever checksum side files the run folder's `bundle/` holds are
copied with it. The record is in no file's hash, so the parts of it that opening a version
leaves unbound ([reading](#reading-fetching-and-retiring)) are protected by nothing but the
shared root's permissions. `sources_digest` hashes the source entries with their defaults; the hardening of the hashes
before 1.0 owns that (OD-29). An older framework that reads an audit log holding a newer
entry field fails on the config model's "extra inputs" message. Whether the shared root's
permissions let a second user publish into a `06_models/` folder the first one made is
unverified until tried inside the bank.

### Interface
`lifecycle/` (`register`, `list_registered` and `fetch_registered` are exported by
`core_modelling.lifecycle`; inference imports `open_version` from `lifecycle/versions.py`):

```python
register(cfg, env, spark, run, note=None) -> dict                     # the record it published
next_version(env, spark, use_case, logged) -> str                      # logged: the log's versions
publish_version(env, spark, use_case, staged, version) -> str          # the version's path
open_version(env, spark, use_case, version=None) -> Generator[RegisteredVersion, None, None]  # a with block
list_registered(env, spark, use_cases=None) -> pd.DataFrame            # None: every use case
fetch_registered(env, spark, use_case, version, to) -> str             # returns to
read_record(env, spark, use_case, version) -> dict                     # one record, from the shared root
registered_records(env, spark, use_case) -> dict[str, dict]            # every record, by read_record
file_hashes(folder) -> dict[str, str]                                  # the record's files
build_record(gated, key, cfg, event, entries, later) -> dict           # record.py: all but files
RegisteredVersion(use_case, version, folder, record, bundle, resolved) # folder: inside the block
Gated(read, evaluation, card, trained, signing)                        # what the gate read
REGISTRATION_SCHEMA_VERSION = 1; RECORD_KEYS; STAGING_PREFIX = "_staging-"
```

The CLI:
- `python -m core_modelling register <config> --run r007 [--note TEXT] [--env F]`
- `python -m core_modelling registered [use_case ...] [--env F]`: every use case on the shared
  root when none is named.

The log's side (`export_log`, `record_register`, `read_registered_versions`):
[config](config.md#interface); `signing_entry` and `register_entry`:
[model bundle](model_bundle.md#interface); `render_card_page`: [reporting](reporting.md).

## The contract of M2.4: a registered version
Built 2026-12-15 in M2.4's second major step (D-142), for the EDS's review. Inference and the
notebooks read exactly this.

**A version's folder,** `<roots.shared>/<use_case>/06_models/v003/`. It holds the model and its
documentation and no table at the grain of a client. No file in it names a run, except
`decisions.json`.

| Path in the version | Holds | Comes from |
|---|---|---|
| `registration.json` | the record and the registered event in one (below) | `register`, written last in the staged folder |
| `bundle/` | the model file, `bundle.json`, `manifest.json` | the run's `bundle/`, byte for byte |
| `resolved_config.yml` | the resolved config the model was trained from; eligibility and features at scoring come from it | the run's `training/resolved_config.yml`, the one whose hash `run.json` records |
| `model_card.json` | the card's record, with `details.model_key`, `details.product` and `details.activity` (the config's at registration), `details.framework_versions.card` (the registering framework version, which renders both pages again), `sign_off` (`signed_by`, `signed_at`, `reason`, `entry`, and the record's `later_decisions`, empty when none) and `lifecycle` (`state`: `registered`, `model_version`, `registered_at`, `registered_by`) filled | Evaluation's card; these parts are filled in this copy only, and the run folder's card keeps Evaluation's |
| `model_card.html`, `model_card_page.html` | the card's page and its one-page form | rendered again from this copy's record |
| `drift_reference/` | `drift_edges.parquet`, `drift_features.parquet`, `drift_scores.parquet`, `_drift_reference.json` | the run's `evaluation/tables/` and `evaluation/_drift_reference.json`, byte for byte |
| `reports/eda.html`, `reports/feature_checks.html` | the two reports the run was trained against | the run's `analysis/eda_report.html` and `analysis/feature_checks_report.html` |
| `reports/model_results.html` | the model results report | the run's `evaluation/report.html` |
| `decisions.json` | the audit-log entries in force for the registered run, by the rule of a [tidy](config.md#tidying-the-log) with that one run, each as stored and with the working log's number, as one document: `log_export_schema_version` 1 and `entries`; registering leaves the working log as it is | `export_log` |

**`registration.json`,** format `registration_schema_version` 1, with exactly these keys
(`RECORD_KEYS`). It names no run: the link from a version back to its run exists only in the
workspace's audit log (its `register` entry).

| Key | Holds |
|---|---|
| `registration_schema_version` | `1` |
| `event`, `event_id` | `registered` and the event's UUID (D-111): the record is the event, published in the same rename as the version |
| `use_case`, `entity`, `domain` | the model key: the use case and entity as `run.json` records them, the domain of Training's resolved config; its fourth part, the split (D-033), is added when per-segment models are built (a record without it is the whole population) |
| `product`, `activity` | the config's labels as they stand at registration, null when unset (D-128); the version's card carries the same; scoring takes them from here |
| `model_version`, `note` | `v003`, the name the batch's record and the score rows use; an optional line of text |
| `registered_at`, `registered_by` | UTC time; the session's Hadoop user name. The log's `register` entry records the operating system's user as its `by` |
| `framework_version` | the version that registered. `register` refuses a run trained by a version of another major or minor number (the manifest's `framework_version`), so it is also the version that trained; scoring refuses a version registered by another major or minor number, patch versions being one (D-143 (a), [inference](inference.md#the-framework-version)) |
| `task` | the task of Training's resolved config |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `sources_digest`, `hash_version` | every identity, under the names the run's records use: the model hash the bundle's, `sources_digest` `run.json`'s, the rest the manifest's |
| `observation_window`, `validation_period`, `trained_at` | the window of Training's resolved config as `{first, last}` period labels, the validation period `evaluation.json` scored, and the manifest's `written_at` |
| `log_entries` | the run's own entries, by the working log's numbers, which the version's `decisions.json` keeps: `{replayed_to, training, evaluation, sign_off}`; `replayed_to` may name an entry the copy does not hold (a flag a later one replaced); `training` or `evaluation` is null when the log lacks that `run` entry, which `register` prints |
| `later_decisions` | one item per final feature that the log, as it stood at registration, would exclude or hold, each decided between training and the sign-off in force (a later one refuses the run): `{feature, state, entry}`, `state` `excluded` or `held`; empty when none (D-142 (a)) |
| `metrics` | the card's pooled rows of the headline metrics (no stratum, period pooled) as long rows, `{part, period, metric, value}` (D-016 (d)); the card holds the rest |
| `scoring_reference` | what a scoring call compares against, frozen from the run folder: `sources` (`training.json`'s: each logical source's physical entry as trained); `matched_share`, `{source: {period label: share}}` for the joined feature sources only, each one's share of the spine's rows in each period of the observation window, from Training's join entries (a scoring call joins no target; the gap, validation and later periods left out); `eligible_rows` per period of the window, from `evaluation.json`, the validation period left out; `target_mean`, `evaluation.json`'s `base` (the unsampled train split's mean target: the rate for a binary task); `features`, each final feature's `null_share` and `unseen_share` on the test split, as Evaluation's feature table has them (unsampled, clients held out of fitting; `unseen_share` null for a numeric): the train frame is counted after sampling, so its null share depends on outcomes under negative downsampling, and a categorical's unseen share in train is zero by construction |
| `files` | every other file of the version (hidden ones, Spark's `.crc` and `_SUCCESS` included) by its `/`-separated path in the folder, with its SHA-256; verified at every open and fetch |

**Reading a version** (`lifecycle/versions.py`; signatures in [interface](#interface)).

| Function | Gives |
|---|---|
| `open_version` | a `with` block holding a `RegisteredVersion`: the whole version copied locally and verified (every file's SHA-256, the model hash, the resolved config's hash), the record bound to that content ([reading](#reading-fetching-and-retiring)), its `folder`, record, bundle and resolved config; the latest version when none is named; a use case with no version asks whether its name is right, and a version it lacks lists the versions it has |
| `read_record` | one version's record as published, read from the shared root alone (the files are not checked); `FileNotFoundError` when it is missing, `ValueError` when `version` is not a version name (`v003`), this framework cannot read the record or it names another version or use case |
| `registered_records` | every version's record of a use case by its name, through `read_record`, so one missing or unreadable record fails naming it |
| `list_registered` | one row per version under the shared root, from the records, in the order of the version numbers; a record that is missing or of another `registration_schema_version` and a folder left by a killed registration (`_staging-<token>`) are each a row saying so, never deleted; a named use case with no version is named in a printed line |
| `fetch_registered` | the version, found as `open_version` finds it, copied to a new local folder and every file checked, where its reports open |

**`register`** returns the record it published. Scoring takes a version's identity, `product`
and `activity` from `registration.json`, and `open_version` checks that record against the
bundle and the resolved config ([reading](#reading-fetching-and-retiring)). The audit log's
`register` entry, written after the version is published, holds the run, the version and the
model hash.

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
- A hash of the record itself, repeated in `_batch.json`, so that the keys opening a version
  leaves unbound are protected by more than the shared root's permissions ([limits](#limits)).
  Asked and not answered; the proposed default is no, since a hand edit that recomputes the
  hashes defeats any of them, and the checks are there for copies and accidents.
- Not to solve now: the code version of a run made from uncommitted code, and which repo's PR is
  the sign-off (depends on OD-02; extension code lives in the use case's repo, D-006).
