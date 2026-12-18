# Model bundle, manifest and run record
**Status:** built in M2.3 major step 1 (2026-11-13/14); the documents without the run's number,
the encoder's raw types and the wider sign-off signature built 2026-12-15 (M2.4 step 2), for
the EDS's review · **Legacy:** none
ported: the crunch pickled the whole `AutoML` object and named runs by a long manifest
**Related:** [training](training.md) (writes a run) · [evaluation](evaluation.md) (reads one) ·
[config](config.md) (the identities, the audit log's `run` and `sign_off` entries) ·
[feature ledger](feature_ledger.md) (the per-run part) · [inference](inference.md) and
[lifecycle](lifecycle.md) (the bundle's later readers) · [monitoring](monitoring.md) (the drift
reference) · [test harness](test_harness.md#the-run-folders-contract) (the run folder's contract tests) · D-037, D-051, D-052, D-088, D-094, D-136, D-139, D-142, D-144

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
A **run** is one Training call and its Evaluation. It lives in one numbered folder,
`<use_case>/06_models/r007/`, and is complete in itself: everything a later reader needs is
inside it. The **bundle** is the trained model as plain data, three files and never a pickle:
the model library's native file, `bundle.json` (the encoder, the calibration, the recipe) and
`manifest.json`.

- **Three names for people:** the data definition (its 12-character hash), the run (`r007`) and
  a registered version (`v003`, [lifecycle](lifecycle.md)). A run's
  number never leaves the workspace. Every other identifier is bookkeeping, kept in `run.json`,
  `training.json` and the manifest.
- **One hash names the model.** `model_hash` is one SHA-256 over the model file and
  `bundle.json`. Every loader recomputes it first, refuses a difference and builds the model
  from the very bytes it verified; two runs of one resolved config give the same hash in every
  family.
- **One scoring path.** `score_frame` turns a frame of raw feature values into `margin`,
  `score_raw` and `score`, in pandas and, through `score_rows`, on a Spark frame. Training's
  self-check, Evaluation and later Inference all use it.
- **Who writes and reads.** Training writes the run folder and the bundle; Evaluation,
  `list_runs`, `show_run`, `compare_runs` and the sign-off read them; `register` copies the
  bundle byte for byte into a version.
- **One contract for a run folder.** `open_run_folder` reads `run.json`, the bundle,
  `training.json`, the per-run ledger and the `analysis/` copy once and checks them against
  plain data before any Spark work, so a run a reader cannot use is refused at the start,
  naming the file, what it lacks and what to do.

## Level 2: How it fits together

### What depends on what
- The **encoder** (plain data, fitted on train) fixes the model's column order and every code.
  The model file is meaningless without it, so both are under one hash.
- The **calibration** (plain numbers) turns the model's margin into the score. It is fitted by
  Training and applied by `apply_calibration`, the same code at every scoring.
- The **recipe** is everything a retrain needs to repeat the model on new data: it is inside
  `bundle.json` and has its own `recipe_hash`, which leaves the fitted numbers out.
- `run.json` is written **first** and never again: it reserves the run number and records what
  the run was built from. What the run produced is in `training.json` and the manifest.

### The run folder
`<use_case>/06_models/r007/`, the runs of every data definition of a use case side by side:
- `run.json`: the identity record, written first, never rewritten;
- `bundle/`
  - the model file (`model.txt`, `model.json` or `model.cbm`),
  - `bundle.json`,
  - `manifest.json`;
- `ledger_run.parquet` with its sidecar: the per-run feature ledger ([feature ledger](feature_ledger.md));
- `analysis/`: the run's own copy of what it needs from EDA and Feature Checks: every
  candidate's ledger rows (without the ledger's sidecar), EDA's `cells`, `edges`, `bins` and
  `levels` tables of the final features, the two stages' reports as `eda_report.html` and
  `feature_checks_report.html`, and `_analysis.json`, the copy's own
  `analysis_copy_schema_version` and which versions and runs it copied
  ([training](training.md#what-training-writes));
- `training/`: written last, the commit marker of a trained run ([training](training.md));
- `evaluation/`: written whole by each Evaluation ([evaluation](evaluation.md)).

A folder without `training/` is a crashed run: it is listed as incomplete, and its number
stays taken while the folder exists. `training/` and `evaluation/` are each written into a
temporary sibling and swapped in (`write_stage`); the siblings are named `.tmp-<token>` and
`.old-<token>` with a random token, so two sessions or hosts never share one. A write that
stopped between the two moves leaves an `.old-<token>` sibling and no target: the stage's
next write refuses (`check_siblings`), saying that folder is the last committed one and must be renamed back. Once the new
folder is in, the stage is committed: an aside folder that cannot be removed is a printed note,
and the stage goes on to write its `run` entry.

### The run folder's contract
Every later reader opens a run folder through `open_run_folder` in `run_artifacts.py`, which
needs neither FLAML nor Training's code (two tests in `tests/test_code_rules.py` enforce it).
1. It reads `run.json` (its version, `RUN_KEYS`), builds the bundle from its files with
   `model_hash` recomputed, and reads `training.json`, the per-run ledger and the `analysis/`
   copy, each once; `training/resolved_config.yml`, which `compare_runs` reads, must exist.
   Every JSON it opens is checked as it is parsed: `run.json` by `_readable_record`, the stage
   json, the per-run ledger's sidecar and `_analysis.json` by `artifacts.read_json(path, fix)`.
   A truncated file, or one that holds no JSON object, is refused naming the path and what to
   do.
2. It checks them against the contract: the keys and nested keys a later stage reads, and
   Training's tables with their columns, read from the parquet footers without a row.
3. It refuses pieces of different runs (`_check_run_pieces`). The bundle names no run, so the
   pieces are tied in a chain:
   - `run.json` and `training.json` by the run number, the one tie between them, since a
     retrain of one config has the same resolved inputs;
   - one `resolved_input_hash` across `run.json`, the manifest and `training.json`;
   - `training.json`'s `summary.model_hash` (the 12-character form) equal to the bundle's
     `model_hash`, which `build_bundle` recomputed;
   - `training.json`'s `final_features` equal to the bundle's features.

   A mismatch is refused with "train again".
4. It returns a `RunFolder`; `read_training_tables` then reads the tables a reader needs from
   it, and `train_level` takes it too.

Evaluation's opening (through `check_card_inputs`, before any Spark work) and `compare_runs` go
through it, as does `register`'s gate; Monitoring will when it is built. The contract's names are in
[Level 3](#the-contract-in-detail).

### How one bundle is written, loaded and scored
1. `create_run` takes the next number, creates the folder exclusively and writes `run.json`.
2. Training fits the encoder, selects, searches, fits the final model and the calibration.
3. `write_bundle` checks the encoder, the calibration and the recipe before anything is on
   disk, saves the model through the family's `save`, writes `bundle.json`, computes
   `model_hash` over the two files and writes `manifest.json`.
4. Training reloads the bundle from disk (`load_bundle`) and `check_bundle` scores a fixed
   sample of 1,000 train rows with it; any difference from the scores of the model in memory
   fails loud (the self-check at save).
5. `load_bundle` reads the files as bytes, recomputes `model_hash`, refuses a difference from
   the manifest, and returns a `Bundle` built from those bytes: the booster, the encoder, the
   calibration and the feature list.
6. `score_frame(bundle, frame, threads=None)` encodes the frame, predicts the margin through
   the family's `predict` and applies the calibration. `score_rows` scores a Spark frame with
   the same function, in chunks on the driver or on Spark's Python workers as
   `spark.python_on` says, and counts the encoder's nulls and unseen levels beside
   ([environment](environment.md#where-the-python-steps-run)). It takes the bundle's folder and
   reads and verifies its bytes itself, so Evaluation reads the bundle twice: once to open the
   run, once to score.

### The functions in brief
- `model/encoder.py`: `fit_encoder`, `encode_frame`, `select_encoder`, `check_raw_types`.
- `model/families.py` and one module per library: `FAMILIES` (`fit`, `predict`, `describe`,
  `save`, `load`, `contributions`, `fixed_params`, `file_name`, `allowed_params`),
  `check_params`, `check_monotone`; `model/family_inputs.py`: the checks the families share,
  `check_order` among them.
- `model/calibration.py`: `LINK_BY_OBJECTIVE`, `uncalibrated`, `apply_calibration`,
  `check_order_kept`.
- `model/bundle.py`: `write_bundle`, `read_bundle_files`, `build_bundle` (the `Bundle` from the
  files' bytes, `model_hash` verified), `load_bundle`.
- `model/scoring.py`: `score_frame`, `check_bundle`, `score_rows`.
- `config/identities.py`: `signed_features`, `feature_signature` and `recipe_hash`, beside the
  config's hashes, so the audit log and the runs read them without loading a model library.
- `runs.py`: `create_run`, `read_run`, `read_run_record` (`RECORD_FIX`), `find_run`,
  `list_runs`, `show_run`, `sign_off`, `signing_entry` (the sign-off in force for a run),
  `register_entry` (a run's latest `register` entry) and `tidy_log` (the log's tidy,
  [config](config.md#tidying-the-log)).
- `model/__init__.py` exports only the public `Bundle`, `load_bundle` and `score_frame`; the
  rest is imported from its module.
- `run_artifacts.py`: `open_run_folder` (`RunFolder`), `read_training_tables`, and the
  contract as plain data ([Level 3](#the-contract-in-detail)).

### How it is checked
- Per family and task: save, load, identical margins; a shuffled frame scores the same; two
  fits give one file hash.
- The bundle: `model_hash` repeats over two writes and moves with one changed byte; a tampered
  file is refused at load; the self-check fails loud; no time, run or person in `bundle.json`;
  an older manifest and an encoder without its raw types are refused naming the fix.
- Scoring: `score_rows` equals `score_frame` on the same rows, and both modes score and count
  alike; a missing feature fails loud.
- Runs: the next number when the folder exists and after a deletion, and when a newer entry
  names a run; `run.json` cannot be written twice; a folder without `training/` lists as
  incomplete; an unreadable `run.json` is listed and passed over; an older run taken names the
  newer runs passed over.
- The contract: a folder Training wrote is accepted, a missing nested key is refused by name;
  the `analysis/` copy reads back and a copy of another version is refused.
- The run folder's contract (`tests/test_run_contract.py`): the run folder the suite writes is
  accepted, its per-run ledger and `analysis/` copy read, and damaged copies are refused by name;
  a folder holding another run's bundle is refused; no file `register` copies holds the run's
  number, searched in its bytes ([test harness](test_harness.md#the-run-folders-contract)).

## Level 3: Details

### Requirements and design constraints
1. **Plain data, never pickle** (D-051): the model in its library's lossless native format,
   everything else JSON. The formats: LightGBM text (`model.txt`), XGBoost JSON (`model.json`,
   both XGBoost families), CatBoost `.cbm` (`model.cbm`). A format used only in memory while
   running (Spark broadcasting a model) is outside this rule.
2. **`bundle.json` holds no time, run or person**, so the same model always has the same
   `model_hash`. The manifest and the resolved config carry the time and sit outside the hash.
   Neither `bundle.json` nor the manifest names the run: run numbers are counted per
   workspace, so a bundle copied into a registered version is byte-stable whatever the run was
   called. The run is named by the local records only (`run.json`, the stage jsons, the per-run
   ledger's sidecar, the audit log).
3. **A loader verifies before it reads:** `model_hash` is recomputed from the two files'
   bytes and compared with the manifest; a difference is refused, naming the folder. The model
   is then built from those same bytes (a family's `load` takes bytes, not a path), so what
   was verified is what scores.
4. **The loader pins what the libraries leave open:** the frame is put in the encoder's column
   order (LightGBM accepts a wrong order silently), numerics are float64, XGBoost predicts with
   its explicit tree range, CatBoost's declared categoricals are integers. A feature missing
   from the frame fails loud. A family's `predict` takes an optional thread count (None: the
   library's default, every core); the margins are the same at any count (measured), and
   XGBoost's booster gets its own thread setting back after the call.
5. **One `model_hash` per model in every family, on every machine:** CatBoost's five
   run-specific metadata entries are deleted before saving and LightGBM's text model is saved
   without its thread-count line; the models score the same without them.
6. **`run.json` is written once.** The folder is created exclusively, so two people training at
   once get two numbers. The next number is one above the highest among the existing folders
   and the runs any audit log of the use case names, so a number is not given twice while its
   run is on disk, registered or named in the log. A [tidy](config.md#tidying-the-log) removes
   the entries of deleted, unregistered runs, so their numbers are free again: delete r001 to
   r006, tidy, and the next run of an empty use case is r001. A crashed run that wrote no entry
   and whose folder was deleted by hand leaves no trace, so its number may be given again too.
   Inside the bank one data root is one entity, so the numbers run per use case and entity. The
   audit logs are read leniently for this (`audit_log.read_run_ids`: only each entry's
   `run_id`), so an entry a newer framework version wrote stops no Training; a file that is not
   JSON, or a `run_id` that is no run number, still fails, since a number in use must never be
   given twice.
7. **Versioned** (`CLAUDE.md` §2): `bundle_schema_version`, `manifest_schema_version` and the
   encoder's `schema_version`, each 2, and `run_schema_version` 2. A reader refuses another
   version and names the fix (train again), never migrating (D-007 (c)). The run folder's other
   pieces carry their own versions, owned by the docs that describe them: `training.json` at
   Training's stage format 6 and the `analysis/` copy at `analysis_copy_schema_version` 2
   ([training](training.md#what-training-writes)), the per-run ledger at
   `ledger_run_schema_version` 6 ([feature ledger](feature_ledger.md#the-per-run-part)), and
   under `evaluation/` the model card at 4 ([reporting](reporting.md#the-model-card)) and the
   drift reference at 3 ([monitoring](monitoring.md#the-drift-reference-written-by-evaluation-d-054)).
   `open_run_folder` refuses each of the first three at another version, so a run trained
   before Training's format 6 is trained again. Until 1.0 the tests open the run folder this version writes;
   from 1.0 a frozen run folder per format version is stored with the tests and every later
   version must read it ([test harness](test_harness.md#the-run-folders-contract)).
8. **Task-agnostic shapes:** the output columns are `margin`, `score_raw` and `score` for both
   tasks; the calibration has one shape for both.
9. **The run folder stays on the workspace's disk** (D-136). What leaves it, a registered
   version, goes to the shared root through the transport (D-144) when it is registered.
   `score_rows` reads the folder on the driver; under `executors` it
   ships the bytes, never a path, so a worker needs no access to the folder.

### `run.json`
| Key | Holds |
|---|---|
| `run_schema_version` | `2` |
| `run_id` | the run number, `r007` |
| `use_case`, `entity` | whose run it is |
| `started_at`, `started_by` | UTC time and the person, as the audit log names one |
| `config_hash`, `data_definition_hash`, `resolved_input_hash`, `replayed_to`, `hash_version` | the resolved config's identity, the same keys every stage json carries |
| `training_settings_digest`, `training_settings` | the digest of the settings Training reads and their values ([config](config.md#the-modelling-fields)); Evaluation finds its run by this and the data-definition hash |
| `analysis` | the run tokens of the EDA and Feature Checks runs it was trained against |
| `sources_digest` | where the data physically was, as in every stage json (D-137) |
| `framework_version` | the version that trained |

What the run produced is not here, because the file is written before anything is trained: the
feature signature, `recipe_hash`, `model_hash`, the family, the counts and the seconds are in
`training.json`'s `summary` and in the manifest. Whether a run is evaluated or signed off is
read from its folder and the audit log when runs are listed.

`runs._readable_record` is the one parse-and-check of `run.json`: none (a crash), not valid
JSON (a truncated write), no JSON object, another `run_schema_version`, or a key of `RUN_KEYS`
missing each gives a reason; `read_run_record` raises on it with the fix (`RECORD_FIX`).

`list_runs` lists one row per run folder: the fixed columns, every key of Training's and
Evaluation's `summary`, the states (`trained`, `evaluated`, `signed_off`), `registered` (the
version the run became, from the audit log's latest `register` entry of the run, empty when
none; `show_run` prints it among the states), then `unreadable`,
why this version cannot read the folder's `run.json`, or a trained run's bundle or manifest,
empty when it can. Such a folder is listed for every entity and never breaks the listing. A
trained run's bundle is read by `_readable_bundle`, which recomputes the feature signature
from `bundle.json`; it gives a reason, and the run is not signed off, for a bundle json that
cannot be read, a manifest of another `manifest_schema_version` (naming `RECORD_FIX`), a
bundle without its encoder or the recipe's monotone directions, a manifest without its
`feature_signature` or of another `hash_version`, an encoder `check_encoder` refuses (checked
before the signature is recomputed), or a recorded signature that is not the recomputed one.
A truncated stage json does fail the listing, naming the file: the stage folder is swapped in
whole, so that means damage from outside. `find_run` passes over an unreadable folder. It
returns the run it takes and the newer runs it passed over, with why; it prints them, and
Evaluation stores their count as the warning `newer_runs_passed_over`
([evaluation](evaluation.md#finding-the-run)).

### The contract in detail
The contract is plain data in `run_artifacts.py`; a key path is a tuple of keys, since a
settings key may hold a dot (`features.order`).

| Name | What it requires |
|---|---|
| `RUN_KEYS` (`runs.py`), `RUN_PATHS` | every key of `run.json`, and `training_settings/training/objective` and `training_settings/features.order` |
| `TRAINING_PATHS` | the keys of `training.json` a later stage reads, nested ones included (`run_id`, `resolved_input_hash`, `summary/model_hash`, `best/family`, `timings/seconds`, the train metrics) |
| `SAMPLED_PATH` | `sampling/true_rate`, when `sampling.method` is not null |
| `SEARCH_KEYS` | `family`, `trials` and `seconds` in each family's record of `search` |
| `TRAINING_TABLE_COLUMNS` | each of Training's tables with the columns a later stage reads; the explanation sample also each final feature's value and contribution |
| `ANALYSIS_COPY_SCHEMA_VERSION`, `ANALYSIS_COLUMNS`, `ANALYSIS_REPORTS` | the `analysis/` copy's version, its frozen columns per table and the two reports it must hold (`read_analysis_copy`; [training](training.md#what-training-writes)) |
| `LEDGER_RUN_SCHEMA_VERSION` | the per-run ledger's version (`read_run_ledger`; [feature ledger](feature_ledger.md)) |

A table is checked from its parquet footer, so no row is read. `CARRIED_TABLES` names the
four tables Evaluation stores again under `evaluation/tables/` (`training_signoff`,
`training_trials`, `training_explanation_sample`, `training_drop_refit`).

### The contract of M2.4: what changes in the bundle and the sign-off
No file a registered version copies names the run (D-142 (a), (c)): the manifest, `bundle.json`,
the model card, the drift reference's sidecar and the `analysis/` copy. Their formats and the
owner of each are in [requirement 7](#requirements-and-design-constraints); the run folder's
pieces are tied by hashes instead ([the run folder's contract](#the-run-folders-contract),
item 3).

**The feature signature** covers, per final feature and in the model's order, the four
`SIGNED_KEYS` that `signed_features(encoder, monotone)` gives from the bundle's encoder and
recipe: its `name`, its `kind` as the encoder has it (`numeric`, `ordered`, `unordered`), its
declared level order `levels` (an ordered categorical's; null otherwise) and its `monotone`
direction (`increasing`, `decreasing` or null, as `training.monotone` declares it). A
sign-off therefore covers a retrain that changes only hyperparameters, and stops covering a
run in which a feature of the same name became another kind, order or direction. It does not
cover the unordered mode (`native` or `codes`), an unordered feature's kept and pooled levels,
or `raw_type`.
- `sign_off` reads the signed features from the run's bundle, which the manifest's
  `feature_signature` must match, and `record_sign_off` stores them in the entry
  (`signed_features`) with their names (`features`) and the signature it computes from them.
- The entry's validator recomputes the signature from `signed_features` alone and refuses an
  entry whose signature or names differ, so the log's reader needs no bundle.
- A `sign_off` entry without `signed_features` still loads, but `signed_off` never matches it:
  it covers no run, so a run with only such an entry needs a new sign-off.

Reports, the card and their summary lines name a model by the use case, the entity, the
model's short hash and when it was trained, locally too. Locally a run's number is its
folder's name, what `list_runs` shows and what `run.json`, the stage records and the audit log
keep.

### `bundle.json`
| Key | Holds |
|---|---|
| `bundle_schema_version` | `2` |
| `task` | `binary` or `regression` |
| `family` | `lgbm`, `xgboost`, `xgb_limitdepth` or `catboost` |
| `model_file` | the model file's name |
| `features` | the final features, in the model's column order |
| `encoder` | the encoder, below |
| `calibration` | `{link, method, parameters, offset}`, below |
| `recipe` | the recipe, below; exactly its listed keys, so nothing run-specific can enter a hash |
| `library_version` | the model library and its version; a loader running another version warns, naming both, and loads (a native model file is built to load across versions) |

### `manifest.json`
| Key | Holds |
|---|---|
| `manifest_schema_version` | `2` |
| `files` | the two hashed file names, in name order |
| `model_hash` | one SHA-256 over those files in name order, each as its name, its length and its bytes, so bytes moved between the two files cannot give the same hash |
| `hash_version` | the version of the canonical form behind `recipe_hash` and the feature signature, as beside every hash the package stores. It does not tell what the feature signature covers: `manifest_schema_version` 2 and a sign-off's `signed_features` do. A manifest of an older format and a sign-off without `signed_features` hold a signature over the names alone; the first is refused, the second never matches |
| `recipe_hash`, `feature_signature` | below |
| `data_definition_hash`, `config_hash`, `resolved_input_hash` | the identity of the inputs the model was trained from; no run |
| `framework_version`, `written_at` | provenance |

### The encoder
Fitted on the train frame only (`CLAUDE.md` §4.4), plain data, `schema_version` 2:

```json
{"schema_version": 2, "unordered": "native", "min_level_client_count": 50,
 "features": [
   {"name": "income",  "kind": "numeric", "raw_type": "number"},
   {"name": "rating",  "kind": "ordered",   "levels": ["C", "B", "A"], "raw_type": "text"},
   {"name": "channel", "kind": "unordered", "levels": ["branch", "online"], "pooled": ["fax"],
    "raw_type": "text"}]}
```

Each feature's `raw_type` is the type its column had in the train frame: `text`, `number`,
`boolean` or `date` (a timestamp counts as `date`); a numeric is always `number`, and a
categorical of any other type fails at fit, naming the fix upstream. Inference compares the
arriving column's type with it ([inference](inference.md), D-143 (c)). It is null when the
train frame held no value of the feature (a categorical of nulls only): the type is then
unknown, and scoring makes no type comparison for it. `check_raw_types` refuses a feature
without a `raw_type` of those four or null, when the bundle is written and in `build_bundle`,
so a bundle whose encoder lacks the types never loads.

| Kind | Code | Null | Unseen level |
|---|---|---|---|
| `numeric` | float64, clipped to ±1e30 (so ±inf stays apart from null) | stays null | — |
| `ordered` (a categorical named in `features.order`) | its position in the declared list, as float64 | stays null | null, counted |
| `unordered` (every other categorical) | 1 … K for the kept levels, most frequent in train first; K + 1 for `__other__` | 0 | K + 1, counted |

- A level is kept when at least `min_level_client_count` distinct train clients have it; the
  others are listed under `pooled` and share the `__other__` code.
- Levels are compared as text, by EDA's rule (`level_text` in `statistics/distributions.py`: a
  boolean in lower case, an integral number without `.0`), so an integer column that arrives as
  float in one frame and as integer in another gives the same levels.
- With `unordered: native` the codes are integers and the family declares the column
  categorical to its library; with `codes` the same values are passed as numbers.
- The text rule is part of the encoder's `schema_version`: changing it changes every code's meaning. It
  differs from Spark's own string cast for a float (`3`, where Spark writes `3.0`), so a
  declared order is written in the encoder's form; a level written otherwise fails loud at fit.
- An unordered feature of which no level reaches the client count, or that is all null, is
  still encoded: it carries only null against `__other__`, and the per-run ledger's shares show
  it.
- A train level missing from a declared order fails loud at fit: the list is a contract.
- Nothing is imputed, and no statistic other than the levels is fitted.
- `encode_frame` also returns one row per feature with the null, infinite, `__other__` and
  unseen shares of the frame it encoded.
- `select_encoder(encoder, features)` restricts the fitted encoder to `features`, in the
  encoder's own order, each entry unchanged so a code keeps its meaning; a name the encoder lacks
  fails loud. It gives what selection leaves, and the bundle holds the final features' encoder
  only.

### The calibration and the output columns
`calibration` is `{link, method, parameters, offset}`. The link comes from `training.objective`
(`LINK_BY_OBJECTIVE`): `logit` for binary (`log_loss`), `log` for `tweedie` and `poisson`,
`identity` for the other regression objectives. With `m` the margin:

| Link | `score_raw` | `score` |
|---|---|---|
| `logit` | `sigmoid(m)` | `none`: `sigmoid(m + offset)`; `platt`: `sigmoid(a · m + b + offset)`; `beta`: `sigmoid(a · ln(p) − b · ln(1 − p) + c + offset)` with `p = sigmoid(m)` |
| `identity` | `m` | `m × factor` |
| `log` | `exp(m)` | `exp(m) × factor` |

- `parameters` holds `{a, b}` for `platt`, `{a, b, c}` for `beta`, `{factor}` for `mean`, and
  nothing for `none` (the factor is then 1).
- A calibration that would reverse or flatten the model's order is refused, at save and at
  load (`check_order_kept`): Platt needs `a > 0`, beta `a ≥ 0` and `b ≥ 0` with one of them
  positive, the factor `> 0`. Training applies the same check to every method it fits, whatever
  the method chosen. Every calibration map is then increasing, so rank metrics are the same on
  `score` and on `score_raw`.
- `score_raw` leaves out both the calibration and the offset. Under `negative_downsampling` it
  is a probability at the sampled rate: its order is usable, its level is not.
- `uncalibrated(objective)` is the calibration that changes nothing, `{link, method: "none",
  parameters: {}, offset: 0.0}` with the objective's link. Training passes it to
  `apply_calibration` wherever a margin must be read as `score_raw` outside the fitted
  calibration: the judged-model check, drop and refit's loss and the calibration fits
  themselves.
- `offset` is the prior-shift offset, `logit(true rate) − logit(sampled rate)`: zero without
  sampling and under `client_sample`, and always zero for regression (`CLAUDE.md` §4.7). An
  example: at a true rate of 0.2%, keeping every positive and 5% of the negatives trains on
  about 4% positives, so the scores come out about 20 times too high; subtracting
  `log(20) ≈ 3.0` from every score's log-odds puts them back on the true scale and leaves the
  ranking untouched.
- The evidence behind the numbers (the two rates, the out-of-fold log loss of each method, the
  factor's interval) is in Training's `calibration` table, not in the bundle.
- A score is never NaN or infinite: `score_frame` refuses one, naming the column and the
  count. A probability of exactly 0 or 1 can occur at an extreme margin (float64's limit), so
  a log loss clips before it takes a logarithm.

### The hashes
| Hash | Covers | Changes when |
|---|---|---|
| `model_hash` | the model file and `bundle.json` | the trees, the encoder, the calibration numbers or the recipe change: every retrain |
| `recipe_hash` | the recipe, exactly the keys `task`, `family`, `parameters`, `features` (the final ones, in order), `encoder` (with its frozen levels), `monotone`, `calibration` (the spec: exactly the method and the folds), `split` (the client split), `sampling`, `data_definition_hash`; its task, family, features and encoder must equal the bundle's own. `parameters` are the family `fit`'s as it takes them: the fixed ones, the search space's constants and the best trial's values, with the tree count and the seed, under FLAML's names where the family takes them (LightGBM's `log_max_bin`), constants and null ones included (CatBoost's `early_stopping_rounds: null`); they hold no thread count, which would give one model two hashes on two machines. A later version keeps every name a stored recipe holds accepted by `fit` | the recipe changes, so also a change to the search space's constants; a production retrain keeps it and recomputes the calibration numbers (D-052) |
| feature signature | the final features in the model's order, each with its kind, declared level order and monotone direction (`signed_features`, [above](#the-contract-of-m24-what-changes-in-the-bundle-and-the-sign-off)) | a feature enters or leaves, or one changes kind, level order or direction; never with the hyperparameters. A sign-off covers every run of the same data definition with the same signature, earlier ones included |

A retrain keeps the encoder's levels, so a level new in production data maps to `__other__` and
a code never changes meaning under a live model.

### Code map
- `model/encoder.py`, `model/families.py`, `model/family_inputs.py`, `model/lgbm_family.py`, `model/xgb_family.py`,
  `model/catboost_family.py`, `model/calibration.py`, `model/bundle.py`, `model/scoring.py`:
  what every user of a trained model shares.
- `runs.py`: the run folder, `run.json`, listing and showing runs, the sign-off.
- `run_artifacts.py`: the run folder's contract and its readers, and the names Training's
  writers and every reader share ([training](training.md#code-map) lists them).
- `environment.py`: `models_dir(env, cfg, *parts)`, the path of `06_models/` and what is under it.

### Interface
```python
fit_encoder(train, features, kinds, order, min_level_client_count, unordered) -> dict
encode_frame(frame, encoder) -> tuple[pd.DataFrame, pd.DataFrame]
select_encoder(encoder, features) -> dict
check_raw_types(encoder) -> None                                 # every feature's raw_type, or null

FAMILIES[name].fit(X, y, params, task) -> object
FAMILIES[name].predict(booster, X, threads=None) -> np.ndarray   # the margin, float64
FAMILIES[name].describe(booster) -> dict
FAMILIES[name].save(booster, path) -> None
FAMILIES[name].load(data) -> object                              # the model file's bytes
FAMILIES[name].contributions(booster, X) -> np.ndarray           # n × (features + 1)
FAMILIES[name].fixed_params(task, objective, encoder, monotone, seed, threads,
                            tweedie_variance_power) -> dict
check_monotone(family, booster, X, monotone, rows=200, threads=None) -> None

write_bundle(folder, family, booster, content, identity) -> str  # the model_hash
load_bundle(folder) -> Bundle                                    # public, as is Bundle
read_bundle_files(folder) -> dict[str, bytes]
build_bundle(files, folder) -> Bundle                            # model_hash verified first
check_bundle(bundle, sample, expected, threads=None) -> None     # model/scoring.py; a loaded Bundle
recipe_hash(recipe) -> str                                       # config/identities.py
signed_features(encoder, monotone) -> list[dict]                 # config/identities.py; SIGNED_KEYS per feature
feature_signature(features: list[dict]) -> str                   # config/identities.py; signed_features' records
check_order(X, encoder) -> None                                  # model/family_inputs.py; before every fit
check_params(family, params) -> None                             # before the first trial
LINK_BY_OBJECTIVE: dict[str, str]                                # training.objective → link
uncalibrated(objective) -> dict                                  # the calibration that changes nothing
apply_calibration(margin, calibration, task) -> tuple[np.ndarray, np.ndarray]
score_frame(bundle, frame, threads=None) -> pd.DataFrame         # public: margin, score_raw, score
score_rows(env, spark, folder, rows, keep, group=None) -> tuple[DataFrame, pd.DataFrame]  # scores, counts

models_dir(env, cfg, *parts) -> str
create_run(env, resolved, entity, analysis) -> str               # analysis: the EDA and Feature Checks run tokens
read_run(env, cfg, run) -> dict
read_run_record(folder) -> dict                                  # fails with why and RECORD_FIX
find_run(env, resolved, entity, run=None) -> tuple[str, list[str]]  # the run, the runs passed over
list_runs(cfg, entity, env) -> pd.DataFrame                      # public; last column `unreadable`
show_run(cfg, entity, env, run) -> str                           # public
sign_off(cfg, entity, env, run, reason) -> Entry                 # public
signing_entry(cfg, entity, env, run) -> Entry | None             # the sign-off covering the run
register_entry(cfg, entity, env, run) -> Entry | None            # the run's latest register entry
tidy_log(cfg, entity, env) -> list[Entry]                        # public; the kept entries
record_sign_off(cfg, entity, env, *, run_id, signed_features, reason) -> Entry  # config/audit_log.py

open_run_folder(run_folder) -> RunFolder                         # run_artifacts.py: the contract
read_training_tables(read, names) -> dict[str, pd.DataFrame]     # read: the RunFolder
```

### Open questions
- Inside the bank, unverified: CatBoost's null handling under a monotone constraint on the
  bank's build; the model libraries on a Spark executor; the same model scoring
  identically on the bank's machines; security's view of `.cbm` and LightGBM's text model.
- XGBoost's JSON writer under another locale (its docs warn of locale-dependent floats).
- A probe that scores a fixed table at every load, to catch a library upgrade that changes the
  scores: Phase 3 wishlist (D-051).
