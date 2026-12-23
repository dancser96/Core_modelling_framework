# Model bundle, manifest and run record
**Status:** built (2026-12-22) · **Legacy:** none ported: the crunch pickled the whole `AutoML`
object and named runs by a long manifest
**Related:** [training](training.md) (writes a run) · [evaluation](evaluation.md) (reads one) ·
[config](config.md) (the identities) · [audit log](audit_log.md) (the sign-off and the register
entry) · [feature ledger](feature_ledger.md) (the per-run part) · [lifecycle](lifecycle.md) (copies
the bundle into a version) · [inference](inference.md) (scores with it) ·
[monitoring](monitoring.md) (the drift reference) ·
[test harness](test_harness.md#the-run-folders-contract) (the run folder's contract tests) ·
[the hashes](../guides/identities.md) · D-037, D-051, D-052, D-088, D-094, D-136, D-139, D-142,
D-144

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
A **run** is one Training call and its Evaluation. It lives in one numbered folder,
`<use_case>/06_models/r007/`, and is complete in itself: everything a later reader needs is
inside it. The **bundle** is the trained model as plain data, three files and never a pickle:
the model library's native file, `bundle.json` (the encoder, the calibration, the recipe) and
`manifest.json`.

- **Three names for people:** the data definition (its 12-character hash), the run (`r007`) and
  a registered version (`v003`, [lifecycle](lifecycle.md)). A run's number never leaves the
  workspace. Every other identifier is bookkeeping, kept in `run.json`, `training.json` and the
  manifest.
- **One hash names the model.** `model_hash` is one SHA-256 over the model file and
  `bundle.json`. Every loader recomputes it first, refuses a difference and builds the model
  from the very bytes it verified; two runs of one resolved config give the same hash in every
  family.
- **One scoring path.** `score_frame` turns a frame of raw feature values into `margin`,
  `score_raw` and `score`, in pandas and, through `score_rows`, on a Spark frame. Training's
  self-check, Evaluation and Inference all use it.
- **Who writes and reads.** Training writes the run folder and the bundle; Evaluation,
  `list_runs`, `show_run`, `compare_runs` and the sign-off read them; `register` copies the
  bundle byte for byte into a version, which Inference scores.
- **One contract for a run folder.** `open_run_folder` reads each piece once and refuses one of
  another format version, so a run a reader cannot use is refused before any Spark work, naming
  the file and what to do.

## Level 2: How it fits together

### What drives what
- The **encoder** (plain data, fitted on train) fixes the model's column order and every code.
  The model file is meaningless without it, so both are under one hash.
- The **calibration** (plain numbers) turns the model's margin into the score. Training fits it;
  `apply_calibration` applies it, the same code at every scoring.
- The **recipe** is everything a retrain needs to repeat the model on new data. It is inside
  `bundle.json` and has its own `recipe_hash`, which leaves the fitted numbers out.
- **`run.json`** is written first and never again: it reserves the run number and records what
  the run was built from. What the run produced is in `training.json` and the manifest.
- **The feature signature** ties a person's sign-off to every run with the same features, kinds,
  level orders and monotone directions ([below](#the-feature-signature-and-the-sign-off)).

### The run folder
`<use_case>/06_models/r007/`, the runs of every data definition of a use case side by side:
- `run.json`: the identity record;
- `bundle/`
  - the model file (`model.txt`, `model.json` or `model.cbm`),
  - `bundle.json`,
  - `manifest.json`;
- `ledger_run.parquet` with its sidecar: the per-run
  [feature ledger](feature_ledger.md#the-per-run-part);
- `analysis/`: the run's own copy of what it needs from EDA and Feature Checks, their findings and
  two reports included ([training](training.md#what-training-writes));
- `training/`: written last, the commit marker of a trained run
  ([training](training.md#what-training-writes));
- `evaluation/`: written whole by each Evaluation ([evaluation](evaluation.md)).

A folder without `training/` is a crashed run: it is listed as incomplete, and its number stays
taken while the folder exists. `training/` and `evaluation/` are each written to a temporary
sibling and swapped in whole. An `.old-<token>` sibling without its stage folder is the last
committed one: the stage's next write refuses until it is renamed back.

### The run folder's contract
Evaluation, `compare_runs` and `register` open a run folder through `open_run_folder` in
`run_artifacts.py`, which needs neither FLAML nor Training's code:
1. **It reads each piece once:** `run.json`, the bundle with `model_hash` recomputed,
   `training.json`, the per-run ledger and the `analysis/` copy.
2. **It refuses a piece of another format version,** naming the fix. The versions are exact and a
   format that changes takes a new one, so the keys and columns of `training.json`, the per-run
   ledger and the `analysis/` copy are not checked one by one; `run.json`'s and the manifest's
   keys are.
3. **It refuses a missing file:** `training/resolved_config.yml`, Training's tables
   (`TRAINING_TABLES`), the copy's tables and its two reports.
4. **It refuses pieces of two runs.** The bundle names no run, so `training.json`'s
   `summary.model_hash` must be the bundle's.
5. **It returns a `RunFolder`,** from which `read_training_tables` reads the tables a reader
   needs. The model results report draws Training's `REPORT_TABLES` from there, and Evaluation
   stores no copy of them.

### How one bundle is written, loaded and scored
1. `create_run` takes the next number, creates the folder exclusively and writes `run.json`.
2. Training fits the encoder, selects, searches, fits the final model and the calibration.
3. `write_bundle` checks the encoder, the calibration and the recipe before anything is on disk,
   saves the model through the family's `save`, writes `bundle.json`, computes `model_hash` over
   the two files and writes `manifest.json`.
4. Training loads the bundle back from disk and `check_bundle` scores a fixed sample of train
   rows with it; any difference from the scores of the model in memory fails loud.
5. `load_bundle` reads the files as bytes, recomputes `model_hash`, refuses a difference from the
   manifest, and returns a `Bundle` built from those bytes: the booster, the encoder, the
   calibration and the feature list.
6. `score_frame` encodes the frame, predicts the margin through the family's `predict` and
   applies the calibration. `score_rows` scores a Spark frame with the same function, in chunks
   on the driver or on Spark's Python workers, as `spark.python_on` says
   ([environment](environment.md#where-the-python-steps-run)), and counts the encoder's nulls and
   unseen levels beside. It takes the bundle's folder and verifies its bytes itself.

### How it is checked
- **The model** (`test_families.py`, `test_encoder.py`, `test_bundle.py`): a saved model scores
  as the one in memory, per family and task; two fits give one hash; a changed byte, a wrong
  column order and a recipe with an unknown key are refused.
- **Scoring** (`test_scoring.py`): both modes give the scores and counts of `score_frame`.
- **Runs** (`test_runs.py`): the numbering, the listing with damaged folders, the run a later
  stage finds and the sign-off's cover.
- **The formats** (`test_run_contract.py`, `test_stored_formats.py`): the folder this version
  writes is accepted, damaged copies are refused, and no file `register` copies names the run.

## Level 3: Details

### Requirements and design constraints
1. **Plain data, never pickle** (D-051): the model in its library's lossless native format,
   everything else JSON: LightGBM text (`model.txt`), XGBoost JSON (`model.json`, both XGBoost
   families), CatBoost `.cbm` (`model.cbm`). A format used only in memory while running (Spark
   broadcasting a model) is outside this rule.
2. **`bundle.json` holds no time, run or person,** so the same model always has the same
   `model_hash`; the manifest carries the time and sits outside the hash. Run numbers are counted
   per workspace, so no file a version copies names one. Only local records do: `run.json`, the
   stage jsons, the per-run ledger's sidecar and the audit log (D-142 (c)). Reports and the card name a model by the use case, the entity, the model's short
   hash and when it was trained.
3. **A loader verifies before it reads:** a family's `load` takes the verified bytes, not a path,
   so what was verified is what scores.
4. **The loader pins what the libraries leave open:** the frame is put in the encoder's column
   order (LightGBM accepts a wrong order silently), numerics are float64, XGBoost predicts with
   its explicit tree range, CatBoost's declared categoricals are integers. A feature missing from
   the frame fails loud. The margins are the same at any thread count (measured).
5. **One `model_hash` per model in every family, on every machine:** CatBoost's run-specific
   metadata entries are deleted before saving and LightGBM's text model is saved without its
   thread-count line; the models score the same without them.
6. **Versioned** (`CLAUDE.md` §2): `bundle_schema_version`, `manifest_schema_version`, the
   encoder's `schema_version` and `run_schema_version`, each 2. A reader refuses another version
   and names the fix, never migrating (D-007 (c)). The folder's other pieces carry their own:
   `training.json` 6 and the `analysis/` copy 2 ([training](training.md#what-training-writes)), the
   per-run ledger 6 ([feature ledger](feature_ledger.md#the-per-run-part)), and under
   `evaluation/` the stage json 5 ([evaluation](evaluation.md)), the model card 4
   ([reporting](reporting.md#the-model-card)) and the drift reference 3
   ([monitoring](monitoring.md#the-drift-reference-written-by-evaluation-d-054)). From 1.0 a frozen
   run folder per format version is stored with the tests
   ([test harness](test_harness.md#the-run-folders-contract)).
7. **Task-agnostic shapes:** the output columns and the calibration have one shape for both tasks.
8. **The run folder stays on the workspace's disk** (D-136); only a registered version goes to the
   shared root (D-144). Under `executors`, `score_rows` ships the bundle's bytes, never a path, so
   a worker needs no access to the folder.

### Run numbers
- **The next number** is one above the highest among the use case's run folders and the runs its
  audit logs name. Only a `sign_off` and a `register` entry name a run, so a signed-off or
  registered run's number is never given again. Any other run whose folder is deleted leaves no
  trace: its number is free once no higher one exists.
- **The folder is created exclusively,** so two people training at once get two numbers. A data
  root is one entity's area, so the numbers run per use case.
- **The logs are read leniently for this** (`read_run_ids`: only each entry's run), so an entry a
  newer framework version wrote stops no Training. A file that is not JSON, or a run that is no
  run number, still fails: a number in use must never be given twice.

### `run.json`
| Key | Holds |
|---|---|
| `run_schema_version` | `2` |
| `run_id` | the run number, `r007` |
| `use_case`, `entity` | whose run it is |
| `started_at`, `started_by` | UTC time and the person, as the audit log names one |
| `config_hash`, `data_definition_hash`, `resolved_input_hash`, `replayed_to`, `hash_version` | the resolved config's identity, the same keys every stage json carries |
| `training_settings_digest`, `training_settings` | the digest of the settings Training reads and their values ([config](config.md#the-modelling-fields)) |
| `analysis` | the run tokens of the EDA and Feature Checks runs it was trained against |
| `sources_digest` | where the data physically was, as in every stage json (D-137) |
| `framework_version` | the version that trained |

`read_run_record` is its one reader. It refuses a missing file (a crash), one that is no JSON
object (a truncated write), another version and a missing key, each with the path and the fix.

### Listing and finding runs
- **`list_runs`** gives one row per run folder: the fixed columns, every key of Training's and
  Evaluation's `summary`, the states `trained`, `evaluated` and `signed_off`, `registered` (the
  version the run became, by the audit log) and `unreadable`.
- **A file it cannot read never stops the listing:** `unreadable` says why, and the row goes
  without what that file gives. `show_run` fails instead, naming the file.
- **`signed_off` is verified:** a trained run's files are read and `model_hash` recomputed,
  without building the model, so a run whose bundle was changed is neither shown as signed off
  nor signed off (`verify_bundle`).
- **`find_run`** takes the latest run that fits the config and prints the newer ones it passed
  over, with why ([evaluation](evaluation.md#finding-the-run)).
- **`check_trained_by`** refuses, for Evaluation, `compare_runs` and `register`, a run trained by
  another major or minor number of the framework.

### The feature signature and the sign-off
The signature covers, per final feature and in the model's order, what `signed_features` takes from
the bundle's encoder and recipe (`SIGNED_KEYS`): its `name`, its `kind` as the encoder has it
(`numeric`, `ordered`, `unordered`), its declared level order `levels` (an ordered categorical's,
else null) and its `monotone` direction (`increasing`, `decreasing` or null).
- **A sign-off covers** every run of the data definition with the same signature, earlier ones
  included: a retrain that changes only hyperparameters stays covered, and a run in which a
  feature became another kind, order or direction does not.
- **It does not cover** the unordered mode (`native` or `codes`), an unordered feature's kept and
  pooled levels, or `raw_type`.
- **`sign_off`** reads the features from the run's bundle, whose manifest must hold the same
  signature, and the entry stores `feature_signature`, `signed_features` and their names
  (`features`). The log's reader recomputes the signature from `signed_features` alone and refuses
  an entry without them or with another signature ([audit log](audit_log.md)).

### `bundle.json`
| Key | Holds |
|---|---|
| `bundle_schema_version` | `2` |
| `task` | `binary` or `regression` |
| `family` | `lgbm`, `xgboost`, `xgb_limitdepth` or `catboost` |
| `model_file` | the model file's name |
| `features` | the final features, in the model's column order |
| `encoder` | [the encoder](#the-encoder) |
| `calibration` | `{link, method, parameters, offset}` ([below](#the-calibration-and-the-output-columns)) |
| `recipe` | exactly `parameters`, `monotone`, `calibration` (the method and the folds, never the fitted numbers), `sampling`, `split` (the client split) and `data_definition_hash` (`RECIPE_KEYS`) |
| `library_version` | the model library and its version; a loader running another version warns, naming both, and loads |

- **The recipe repeats nothing:** the task, the family, the features and the encoder are part of
  it, and stand once, at the top level. `full_recipe` joins the two, and `recipe_hash` is taken
  over that.
- **`write_bundle` refuses a recipe with any other key,** so nothing run-specific enters a hash.
- **`parameters`** are what the family's `fit` takes: the fixed ones, the search space's constants
  and the best trial's values, with the tree count and the seed, under FLAML's names where the
  family takes them (LightGBM's `log_max_bin`), null ones included. A thread count is refused: it
  would give one model two hashes on two machines. A later version keeps every name a stored
  recipe holds accepted by `fit`.

### `manifest.json`
| Key | Holds |
|---|---|
| `manifest_schema_version` | `2` |
| `files` | the two hashed file names, in name order |
| `model_hash` | one SHA-256 over those files in name order, each as its name, its length and its bytes, so bytes moved between the two files cannot give the same hash |
| `hash_version` | the version of the canonical form behind `recipe_hash` and the feature signature; another one is refused |
| `recipe_hash`, `feature_signature` | [the hashes](#the-hashes) |
| `data_definition_hash`, `config_hash`, `resolved_input_hash` | the identity of the inputs the model was trained from; no run |
| `framework_version`, `written_at` | provenance |

### The hashes
| Hash | Covers | Changes when |
|---|---|---|
| `model_hash` | the model file and `bundle.json` | the trees, the encoder, the calibration numbers or the recipe change: every retrain on other data |
| `recipe_hash` | the full recipe: the recipe's six keys with the task, the family, the final features in order and the encoder with its frozen levels | the recipe changes, the search space's constants included. A production retrain keeps it and recomputes the calibration numbers (D-052) |
| feature signature | [the signed features](#the-feature-signature-and-the-sign-off) | a feature enters or leaves, or one changes kind, level order or direction |

A production retrain keeps the encoder's levels, so a level new in production data maps to
`__other__` and a code never changes meaning under a live model.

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

| Kind | Code | Null | Unseen level |
|---|---|---|---|
| `numeric` | float64, clipped to ±1e30 (so ±inf stays apart from null) | stays null | — |
| `ordered` (a categorical named in `features.order`) | its position in the declared list, as float64 | stays null | null, counted |
| `unordered` (every other categorical) | 1 … K for the kept levels, most frequent in train first; K + 1 for `__other__` | 0 | K + 1, counted |

- **`raw_type`** is the type the column had in the train frame: `text`, `number` or `boolean`; a
  numeric is always `number`. Inference compares the arriving column with it
  ([inference](inference.md#the-checks)). It is null when train held no value of the feature, and
  then nothing is compared. A date column is never a feature, and a categorical of any other type
  fails at fit, naming the fix upstream.
- **Kept levels:** a level is kept when at least `min_level_client_count` distinct train clients
  have it; the others are listed under `pooled` and share the `__other__` code. A feature with no
  kept level is still encoded, null against `__other__`.
- **Levels are compared as text** (`level_text` in `statistics/distributions.py`): a boolean in
  lower case, an integral number as its integer whether it arrives as integer, float or decimal
  (`3`, never `3.0`). A declared order is written in that form. The rule is part of the encoder's
  `schema_version`: changing it changes every code's meaning.
- **A train level missing from a declared order** fails loud at fit: the list is a contract.
- **`unordered: native`** declares the integer codes categorical to the library; `codes` passes
  the same values as numbers.
- **Nothing is imputed,** and no statistic other than the levels is fitted.
- **`encode_frame`** also returns, per feature, the null, infinite, `__other__` and unseen shares
  of the frame it encoded.
- **`select_encoder`** restricts a fitted encoder to a list of features in the encoder's own order,
  each entry unchanged, so a code keeps its meaning. The bundle holds the final features' only.

### The families
`FAMILIES` maps a family's name to its module, and the two XGBoost names share one. Each module
has the same functions, `fit`, `predict` (the margin), `contributions` (one column per feature and
the base value), `describe` (the features with their gain and splits), `save`, `load` and
`fixed_params`, and the constants `FILE_NAME`, `LIBRARY`, `ALLOWED_PARAMS` and `OWNED_PARAMS`.
- **`check_params`** refuses a parameter the family does not take, since LightGBM and XGBoost
  ignore a misspelt one silently; `check_searched` refuses one the framework sets itself.
- **`check_order`** refuses a frame whose columns are not in the encoder's order: the monotone
  constraints and the feature types go in by position. Training calls it on the encoded frame and
  again when the `unused` rule or drop and refit narrows the frame ([training](training.md)).
- **`check_monotone`** sweeps each constrained feature over a grid on 200 rows and refuses a model
  that breaks a declared direction.

### The calibration and the output columns
The link comes from `training.objective` (`LINK_BY_OBJECTIVE`): `logit` for binary (`log_loss`),
`log` for `tweedie` and `poisson`, `identity` for the other regression objectives. With `m` the
margin:

| Link | `score_raw` | `score` |
|---|---|---|
| `logit` | `sigmoid(m)` | `none`: `sigmoid(m + offset)`; `platt`: `sigmoid(a · m + b + offset)`; `beta`: `sigmoid(a · ln(p) − b · ln(1 − p) + c + offset)` with `p = sigmoid(m)` |
| `identity` | `m` | `m × factor` |
| `log` | `exp(m)` | `exp(m) × factor` |

- **`parameters`** holds `{a, b}` for `platt`, `{a, b, c}` for `beta`, `{factor}` for `mean`, and
  nothing for `none` (the factor is then 1).
- **A calibration that would reverse or flatten the model's order is refused,** at save and at load
  (`check_order_kept`): Platt needs `a > 0`, beta `a ≥ 0` and `b ≥ 0` with one of them positive,
  the factor `> 0`. Rank metrics are therefore the same on `score` and on `score_raw`.
- **`score_raw`** leaves out the calibration and the offset. Under `negative_downsampling` it is a
  probability at the sampled rate: its order is usable, its level is not.
- **`offset`** is the prior-shift offset, `logit(true rate) − logit(sampled rate)`, for a binary
  target under every sampling method; under `client_sample` it undoes the sample's own noise. It is
  zero without sampling and for regression (`CLAUDE.md` §4.7). At a true rate of 0.2%, keeping
  every positive and 5% of the negatives trains on about 4% positives, so the scores come out
  about 20 times too high; subtracting `log(20) ≈ 3.0` from every score's log-odds puts them back
  on the true scale and leaves the ranking untouched.
- **`uncalibrated`** is the calibration that changes nothing, with the objective's link: Training
  uses it wherever a margin must be read as `score_raw`.
- **The evidence behind the numbers** is in Training's `calibration` table, not in the bundle.
- **A score is never NaN or infinite:** `score_frame` refuses one, naming the column and the count.
  A probability of exactly 0 or 1 can occur at an extreme margin (float64's limit), so a log loss
  clips before it takes a logarithm.

### Code map
In reading order:
- `model/encoder.py`: the encoder as plain data (`fit_encoder`, `encode_frame`, `select_encoder`,
  `check_encoder`).
- `model/families.py`: `FAMILIES` and the checks on parameters and constraints; one module per
  library beside it (`lgbm_family.py`, `xgb_family.py`, `catboost_family.py`), and
  `family_inputs.py`, what they share.
- `model/calibration.py`: the links, `apply_calibration` and the calibration's checks.
- `model/bundle.py`: writing, verifying and building a bundle (`write_bundle`, `verify_bundle`,
  `build_bundle`, `load_bundle`).
- `model/scoring.py`: `score_frame`, `check_bundle` and `score_rows`.
- `config/identities.py`: `recipe_hash`, `signed_features` and `feature_signature`, so the audit
  log and the runs need no model library for them.
- `runs.py`: the run folder's record, its number, listing and finding runs, the sign-off.
- `run_artifacts.py`: the run folder's contract, its readers and the names Training's writers and
  every reader share.

### Interface
Public:
- `load_bundle(folder)`: the verified `Bundle` (`core_modelling.model`, with `Bundle` itself).
- `score_frame(bundle, frame, threads=None)`: the frame's `margin`, `score_raw` and `score`.
- `list_runs(cfg, env)`: one row per run; the CLI's `runs`.
- `show_run(cfg, env, run)`: one run as text; the CLI's `show-run`.
- `sign_off(cfg, env, run, reason)`: the person's sign-off, written to the audit log.

What other packages call:
- Training: `create_run`, `fit_encoder`, `encode_frame`, `select_encoder`, `FAMILIES`,
  `check_order`, `check_monotone`, `uncalibrated`, `write_bundle`, `check_bundle`.
- Evaluation: `find_run`, `open_run_folder`, `read_training_tables`, `score_rows` and
  `FAMILIES`' `contributions`; `compare_runs` also `check_trained_by`.
- `register`: `open_run_folder`, `check_trained_by`, `signing_entry` (the sign-off covering a run)
  and `register_entry` (a run's latest `register` entry).
- Inference: `score_rows` and `check_raw_types`.

## Open questions
- Inside the bank, unverified: CatBoost's null handling under a monotone constraint on the
  bank's build; the model libraries on a Spark executor; the same model scoring identically on
  the bank's machines. Security's view of `.cbm` and LightGBM's text model:
  [lifecycle](lifecycle.md#open-questions).
- XGBoost's JSON writer under another locale (its docs warn of locale-dependent floats).
- A probe that scores a fixed table at every load, to catch a library upgrade that changes the
  scores: Phase 3 wishlist (D-051).
