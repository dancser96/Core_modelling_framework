# Inference
**Status:** built (2026-12-22), light depth · **Legacy:** `src/inference.py`,
`notebooks/Inference.ipynb`
**Related:** [lifecycle](lifecycle.md) (the registered version it scores) ·
[model bundle](model_bundle.md) (the encoder, the calibration, the scoring path) ·
[environment](environment.md) (sources, roots, `spark.python_on`, the transport) ·
[dataset](dataset.md) (the join and the eligibility) · [evaluation](evaluation.md) (scores an
unregistered run) · [monitoring](monitoring.md) (judges what a batch records) ·
[bank build FAQ](../guides/bank_build_faq.md) · [getting started](../guides/getting_started.md) ·
[the move into the bank](../guides/bank_move.md) · D-007, D-016, D-034, D-047, D-049, D-051,
D-052, D-088, D-128, D-136, D-137, D-142, D-143, D-144 · OD-27, OD-28, OD-30

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Inference scores registered model versions on one named period and publishes the scores, one
table per use case, for others to build on. It registers, promotes and deploys nothing.

- **Registered versions only.** Models are named by use case; the latest version scores unless
  the call names another. No config is read: a version carries its own resolved config. An
  unregistered run is scored only by [Evaluation](evaluation.md#scoring-and-the-scores-table).
- **One call** is one named period and the use cases it names, on the environment file's entity.
  Each version scores its own definition: eligibility and features from its resolved config, the
  sources as the environment file has them that day.
- **Checks in three kinds:** what makes a score wrong is refused, a type that converts without
  loss is converted and warned about, and what makes a score questionable is recorded and
  printed. Judging the recorded ones is Monitoring's (M3).
- **Published whole or not at all,** per use case, into
  `<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`. A rerun is a
  new batch and history is kept. A failing use case leaves the others published, and the call
  ends as an error.
- **How to run it:** `run_inference` and `read_scores` in Python, the CLI's `infer`, or notebook
  `07_inference` ([interface](#interface)).

## Level 2: How it fits together

### What drives what
- **The registered version** ([lifecycle](lifecycle.md#a-registered-version)): its bundle, its
  resolved config and `registration.json`, which carries `product`, `activity`, the framework
  version that registered it and the `scoring_reference` the checks compare against. Inference
  never reads the use case's config, its run folders or the model input.
- **The environment file** ([environment](environment.md#the-environment-file-d-130)): the physical
  source behind each logical name, `roots.shared`, the scores' `id_column` and `source`, and
  `spark.python_on`.
- **The dataset's join and eligibility** ([dataset](dataset.md)): the same functions the panel
  uses, so a period gets exactly the rows Training and Evaluation get (`CLAUDE.md` §4.9).
- **The bundle's scoring path**
  ([model bundle](model_bundle.md#how-one-bundle-is-written-loaded-and-scored)): the encoder, the
  calibration and the prior-shift offset are the bundle's, and nothing at scoring changes them.
- **Downstream:** `read_scores`, any engine pointed at a use case's folder, and the consumable
  tables others build from it (D-016). Monitoring (M3) judges what `_batch.json` records.

### How one call flows
1. **The call's arguments** are checked: a period that is not a `datetime.date`, a
   `scores.id_column` named like another scores column and an invalid `sources` entry are refused.
2. **Choosing the versions** (`choose_versions`) reads each use case's version and its record from
   the shared root. What cannot be scored is refused here, every refusal named in one error, and
   nothing is scored ([choosing the versions](#choosing-the-versions)).
3. **What is to be scored is printed,** opening with `To score:`: the period, the entity, the
   call's time, where the Python steps run, each source the call overrides, and per use case its
   version, how it was chosen, when and by whom it was registered, and where the period lies for
   it.
4. **Per use case,** inside `open_version`, which copies the version and verifies it (a record that
   changed since the version was chosen is refused):
   1. the period's eligible feature rows (`build_scoring_rows`);
   2. the warnings the rows and the bundle give: the period's position, the sources, the model
      libraries and, on a reinference, what differs from the stored batch;
   3. the final features' types, converted or refused (`convert_types`);
   4. the scores (`score_rows`);
   5. the checks of the scores and the comparisons beside training;
   6. the scores table, then the batch published whole (`publish_batch`);
   7. one printed line with the rows, the scores' range and the batch's folder, then the five
      largest moves beside training.

   Each warning is printed when it is found and kept in the batch's record, so a use case that
   fails later still shows it.
5. **A use case that fails** is caught and printed with its error; the others go on
   ([when a use case fails](#when-a-use-case-fails)).
6. **The outcome table** is printed and returned. When a use case failed, the call raises an
   `ExceptionGroup` instead, naming the failed and the published ones.

### The function structure in brief
- `inference/run.py`: the call, one use case, the batch's record and the warnings.
- `inference/choice.py`: which version scores, and what is refused before anything is scored.
- `dataset/scoring_rows.py`: one period's eligible feature rows and their log.
- `inference/checks.py`: the type conversions, the period's position, the scores' description and
  the comparisons.
- `inference/batch.py`: the scores table, publishing a batch and reading batches back.
- Notebook `07_inference`: one call, the scores read back, and in an appendix, as text to copy into
  a new cell, the lines that score the call again from its batch.

### How it is checked
- **`tests/test_inference.py`,** on a shared root of three use cases: a call scores every eligible
  client once and gives every labelled one the score Evaluation stored for that run, in both modes
  of `spark.python_on`; a failing use case leaves the others published; the refusals; a
  reinference and its warnings.
- **`tests/test_scoring_rows.py`:** a period's rows equal those the modelling stages read.
- **`tests/test_inference_checks.py`:** the conversions, the position and the comparisons.
- **`tests/test_inference_batch.py`:** the pinned columns, the folder names as Spark reads them, the
  newest batch, damaged batches refused, and what a failed publish leaves.

## Level 3: Details

### Choosing the versions
- **The use cases are always named,** or taken from a stored call by `from_batch`. Names are read
  ignoring case, lower-cased as their folders are; one given twice is refused.
- **`versions`** is a mapping `{use case: version}`, never a positional list; a use case it leaves
  out takes its latest version, and one the call does not score is refused.
- **The latest is the highest number,** whatever its record holds. Only the chosen version's record
  has to be readable: another version's damaged record blocks nothing, and an unreadable latest one
  refuses the call instead of falling back to an earlier version.
- **Refused per use case,** each with what to do: nothing registered; a run number (`r007`, `7`)
  where a version is expected; a version that does not exist; an unreadable record; another
  entity's version; a version registered by another major or minor framework number; a reinference
  whose model is gone.
- **Refused for the call:** a `sources` override that names a source none of the chosen versions was
  trained on, since a mistyped name would otherwise score the uncorrected table.
- **Why registered only:** registering costs a sign-off, not a promotion, so a model is registered
  before it scores. There is no dev mode, and the config has no `inference` section.
- **A version that fails its hash check** was changed after registration
  ([lifecycle](lifecycle.md#reading-fetching-and-retiring)).

### The period
- **The inference period is always named;** there is no "latest period" default (D-088). It is a
  `datetime.date` on the period's last day. The last-day check runs per use case, since the period
  kind is the version's.
- **Any period the sources hold may be scored.** `period_position` states where it lies for the
  model:

  | Value | The period lies |
  |---|---|
  | `before_window` | before the observation window |
  | `in_window` | inside the window (train clients are then scored in-sample) |
  | `after_window` | after the window, before the validation period |
  | `validation` | on the validation period |
  | `after_validation` | after the validation period |

  Every value but `after_validation` is a warning, and none is refused (the no-policing rule,
  `CLAUDE.md` §3).
- **A backfill** is one call per period.

### The sources
- **A version names its sources by logical name;** scoring resolves them through the environment
  file as it is that day. Scoring November with a model trained in August reads November from that
  day's table.
- **`sources`** replaces a source for one call (a corrected copy, a one-off extract) without
  editing the environment file: `{"<logical name>": {format: table, table: <name>}}` or
  `{format: parquet, path: …}`. Editing the file's entry instead makes it other data (D-137), so
  every earlier EDA, Feature Checks and run would be refused.
- **A source that is not the one the model was trained on is a warning,** never refused: at scoring,
  newer data is the point. Evaluation refuses it, since there it means other data for the same run.
  An override of a source that scoring does not read (the target source, the model input) is a
  warning too.
- **The target source** is read only where it is a feature source, and then at the period, never
  over its forward window (`CLAUDE.md` §4.1).

### The rows scored
`build_scoring_rows` joins the version's feature sources and applies its eligibility through the
panel's own functions, never a second implementation. It joins no target, checks no window and
assigns no split.
- **It returns** one row per spine row of the period that passes every eligibility filter:
  `unit_id`, `period`, then every feature-source column. A batch therefore holds every eligible
  client of the period, with or without a known label; Evaluation's stored validation scores are the
  labelled ones only.
- **Refused, naming the source or the step:** a feature source with no row at the period, since an
  all-null source gives scores that look valid and are not; duplicate keys or a null unit id in a
  source; a joined source matching no spine row at the period; and a period with no eligible row. A
  partial drop shows in the matched share.
- **Its cost:** each feature source's keys are checked over the whole source before the period is
  filtered, so every call scans those columns whole, once per use case.
- **The rows are not stored:** they are rebuilt from the sources, which assumes a source period
  never changes once loaded (`CLAUDE.md` §4.10).

### The checks
| Check | Kind |
|---|---|
| A final feature's column is missing from the period's rows | refused |
| A source or an eligibility step leaves nothing sound to score ([the rows scored](#the-rows-scored)) | refused |
| A version's file, model or config hash differs, or its record changed since it was chosen | refused |
| A score that is null, NaN or infinite, or outside the task's prediction range (0 to 1 for a binary task; a regression has none) | refused |
| The rows scored differ from the eligible rows counted when the sources were read (a source changed during the call) | refused; run it again |
| A feature's raw type (text, number, boolean) differs from training's | converted and warned when nothing is lost; else refused |
| A model library installed in another version than the bundle was saved with | warned |
| Eligible rows and each joined source's matched share against the window's per-period range | recorded and printed |
| Each final feature's null and unseen-level share against those on the test split | recorded and printed |
| The mean score against the train split's mean target (the rate for a binary task) | recorded and printed |

- **The conversion** compares each final feature's Spark type with the encoder's `raw_type`
  ([model bundle](model_bundle.md#the-encoder)); a feature whose `raw_type` is null is not compared.
  - Text becomes a number when every non-null value parses under Spark's cast. That cast also
    accepts "NaN", "Infinity" and Java forms such as "1.5d", and rounds beyond about 15 digits; none
    of these counts as lost.
  - A whole number becomes the text the trained levels are written in ("3", never "3.0").
  - Any other type difference, a date's included, and a value the conversion would lose are refused,
    naming the features.
- **Unseen levels** are scored as the encoder codes them and counted, even when no value of a
  feature matches a trained level: judging the share is Monitoring's.
- **The comparisons** set the batch beside the version's `scoring_reference`, one row
  `{measure, name, batch, training, move}` each:

  | `measure` | `name` | `training` | `move` |
  |---|---|---|---|
  | `null_share`, `unseen_share` | the feature | its share on the test split | the absolute difference |
  | `matched_share` | the joined source | `[min, max]` over the window's periods in which the source matched any row; `[0, 0]` when it matched in none | the absolute distance outside the range, 0 inside |
  | `eligible_rows` | null | `[min, max]` over the window's periods | the distance outside the range over its nearer end, 0 inside |
  | `mean_score` | null | the train split's mean target | the absolute difference over the training mean (absolute when that is 0) |

  - They form one list, the largest move first. Shares move by an absolute amount and the rows and
    the mean by a relative one, so read the measure beside the move.
  - A share that applies to neither side (a numeric's unseen share) is left out.
  - Thresholds and PSI per feature and of the score are Monitoring's (M3).

### Scoring, and where the Python steps run
Where `score_rows` runs is the environment file's `spark.python_on`
([environment](environment.md#where-the-python-steps-run), D-144 (d)): `driver`, the default,
scores in chunks on the driver; `executors` scores inside Spark's partitions. Both give the same
scores to the last bit, and the key enters no hash.

### When a use case fails
Each use case has its own folder, so nothing on the shared root spans use cases. A failed one has
no batch, and is recorded only in the printed outcome table and the raised `ExceptionGroup`, which
neither a script nor a notebook cell can miss. Two late errors can leave a batch published all the
same: one inside the rename, which a note then says, and one after the publish returned.

### The folders, and why
`<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/` holds a batch's
parquet files and `_batch.json`. `<date>` is the period's last day as `yyyy-MM-dd` (D-129). A batch
id is the call's UTC time to the second, a hyphen and the version that scored
(`20261217T010203Z-v001`), of the shape `\d{8}T\d{6}Z-v\d{3,}`.

**The conventions,** the contract for every engine and every later framework version:
- Under `07_model_output/` there are only `period=<yyyy-MM-dd>` folders, and under a period only
  `scoring_batch_id=<id>` folders. Any other name starts with `.`, or with `_` and holds no `=`:
  the readers and the engines skip those, and Spark reads a `_name=value` folder as data.
  `read_scores` refuses any other name, a batch id of another shape included; `find_batch` skips it.
- The id column's name is fixed per use case's folder. Nothing checks `scores.id_column` against
  earlier batches, so a rename means a new folder; otherwise an engine sees two id columns.
- Columns are only ever added at the end of the twelve inside the files.

**Why this layout:**
- **One use case's folder is one table.** Spark, Hive and Impala read the two folder levels as
  columns, so an engine pointed at `07_model_output/` gets every period and batch with both filled.
  The framework builds no Hive table: it does not own how scores are consumed. The statement is in
  [the move into the bank](../guides/bank_move.md#the-scores-table).
- **Both partition columns live in the folder names only.** A period or a batch is found, archived
  or removed as a folder, without opening a file. Keeping the period in the files too makes pandas
  and pyarrow fail on the folder (a date in the file, text in the path).
- **The id's time comes first at a fixed width,** so the newest batch of a period is its largest id,
  and the batches of one call share its time: `find_batch` and `from_batch` find all of them by the
  time or by any one id.
- **History is kept.** Nothing is replaced or deleted. The newest batch is whichever call published
  last, a reinference, an older version or a source override included; a reader who wants regular
  calls only filters on the record's `from_batch`, `version_chosen` and each source's `overridden`.
- **Entities never share a table** (D-034): the shared root is one entity's area.
- **A row carries** what a consumer needs to use a score and to trace it; everything else about a
  batch is in its record. A row names a version, never a run (D-142 (c)).

**Published by an exclusive rename,** HDFS's one all-or-nothing step (`publish_batch`):
1. Staging folders already under the use case's scores are printed, never refused or deleted.
2. One Spark write into `07_model_output/_staging-<batch id>/`.
3. The rows read back and counted against `rows_scored`; unequal counts publish nothing.
4. `_batch.json` written inside it.
5. The rename into the batch's folder; a taken name is refused, so a published batch is never
   overwritten.

A publish that fails removes the staging folder this call made, and nothing else.

**A period's folder is shared by its users:** the first who scores a period creates it. Whether the
shared area's permissions let a second user publish into it is unverified until tried inside the
bank, as for the versions' folder ([lifecycle](lifecycle.md#limits)).

### The scores and the batch's record
The notebooks and whoever builds on the scores read exactly this, in the folders and by the
conventions [above](#the-folders-and-why).

**The columns,** one row per scored unit, `schema_version` 1. The first twelve are inside the files,
in this order; the last two come from the folder names.

| # | Column | Type | Holds |
|---|---|---|---|
| 1 | the id, named by `scores.id_column` (default `cif_id`) | text | the scored unit; `unit_id` inside the framework |
| 2 | `product` | text | the version's label, null when unset |
| 3 | `activity` | text | the version's label, null when unset |
| 4 | `score` | double | the calibrated probability; for a regression the predicted value |
| 5 | `source` | text | the environment file's `scores.source` |
| 6 | `date_refreshed` | date | the day the call started, in UTC |
| 7 | `use_case` | text | the model's name as registered, in its own case; the folder is that name lower-cased |
| 8 | `model_version` | text | `v003` |
| 9 | `model_hash` | text | the exact model |
| 10 | `margin` | double | the model's output before calibration |
| 11 | `framework_version` | text | the package version that wrote the row |
| 12 | `schema_version` | 32-bit integer | `1` |
| 13 | `period` | date | the scored period, from the folder name |
| 14 | `scoring_batch_id` | text | the batch, from the folder name |

- **No column is a timestamp,** since Hive and Impala read timestamps differently; the batch id and
  `_batch.json` carry the time.
- **An id column named like another of the fourteen,** ignoring case, is refused before anything is
  scored.
- **One row per unit** holds while a task gives one number per unit; a later task with several adds
  `score_component` at the end, and the row's key gains it (D-016 (d)).

**`_batch.json`,** one per use case and batch, `batch_schema_version` 1:

| Key | Holds |
|---|---|
| `batch_schema_version`, `scores_schema_version` | `1`, and the scores table's `schema_version` |
| `scoring_batch_id`, `started_at`, `scored_by` | the batch id; the call's start, UTC to the second; the session's Hadoop user name |
| `framework_version`, `spark_version`, `python_on` | what scored, and in which mode |
| `model_library` | `{library: installed version}` for each library the bundle was saved with |
| `entity`, `period`, `from_batch` | the call's entity and period; the time of the call it was reinferred from, else null |
| `use_case`, `domain`, `product`, `activity`, `task` | whose scores these are, from the version's record |
| `model_version`, `version_chosen` | `v003`, and `latest`, `named` or `from_batch` |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `hash_version`, `registered_with` | the version's identities and the framework version that registered it |
| `period_position` | where the period lies for the model ([the period](#the-period)) |
| `sources` | per feature source its physical entry as read, `period_tag`, `id_type`, `overridden` (the call named another table) and `as_trained` (it is the entry the model was trained on) |
| `matched_share` | each joined source's matched share of the spine's rows at the period |
| `eligibility` | the eligibility filters in order, each `{name, kind, rows_in, rows_out}`; rows out are cumulative |
| `id_column` | the name the id column has in this batch's files |
| `conversions` | each type conversion made: `{feature, from, to}` |
| `features` | each final feature's `null_share` and `unseen_share` in the batch |
| `score`, `rows_scored` | the score's `mean`, `min`, `max` and nine approximate `deciles`; the rows scored |
| `comparisons` | the batch beside the version's `scoring_reference`, largest move first ([the checks](#the-checks)) |
| `warnings` | the use case's warnings, in the order found |
| `rows_read_back`, `finished_at` | the rows counted in the staged files, equal to `rows_scored`; when the record was written, UTC |

### Reading batches back
- **`read_scores`** gives, per use case and period, the newest batch, with the id under the reading
  environment's `scores.id_column`. It refuses a use case with no batch, a batch whose record is
  missing, unreadable or another folder's, and one whose files hold another number of rows than
  `rows_read_back` (one Spark count per batch, answered from the parquet footers).
- **Across versions:** a batch of another `batch_schema_version` is refused. A later
  `scores_schema_version` only adds columns, so its batches are read and the added columns left out.
- **`find_batch`** gives one call's stored records by use case, from every use case folder under the
  shared root, for a reinference.

### The first known consumer format
The table the retail platform team expects for propensity scores. It is why `product`, `activity`,
`source` and `date_refreshed` are columns of the scores table and why the id column's name is a
setting; mapping the framework's values to a consumer's labels is the consumer's job (D-128,
D-016). Other entities and domains may expect other formats.

| Column | Type | Meaning |
|---|---|---|
| CustomerID | string | The customer's pseudonymised id |
| Product | string | The product, e.g. Forex, Credit Cards, Wealth |
| Activity | string | The model's activity: Retention, Activation or Build |
| Score | decimal | The model's output, between 0 and 1 |
| Source | string | The producing team or system (its value lives in the environment file's `scores.source` only) |
| Date_Refreshed | date | The date the score was refreshed |

The consumer's one table holds every product's scores, so they are compared across products
downstream. The retail examples therefore default to the `probability` decision through a comment
in the example config, and correct calibration is a release requirement (D-049).

### Reinference
`from_batch`, a stored call's time or any of its batch ids, scores that call's use cases again with
the versions that scored them. It serves a source corrected upstream and the question whether a
batch reproduces. It needs no config and no local run.
- **On the stored batch's own period** and sources, a reinference without a warning reproduces the
  batch as far as the code checks: the same source entries, row count, model libraries and framework
  version. Equal values are not checked. With another period or a `sources` override it scores the
  same models on new data.
- **What it scores:** the use cases of the stored call's records; naming `use_cases` or `versions`
  beside it is refused. A use case that failed in the original call has no record and is left out.
- **Refused:** a version that now holds another model hash than the stored batch's; that model is
  gone.
- **Warned, recorded and printed:** a source read from another physical entry than the stored batch
  read (no override of the stored batch is reused); on the stored period, another number of rows
  scored; another version of a model library or of the framework.
- **The new record** holds the stored call's time in `from_batch`, and `version_chosen` is
  `from_batch`.

### The framework version
A version is scored by a framework version of the major and minor number that registered it (D-007
(c), D-047); another is refused while the versions are chosen, naming both, and patch versions score
freely. Every zip that goes into the bank carries its own version number, so `framework_version`
says which code wrote a row (D-144 (f);
[the move into the bank](../guides/bank_move.md#4-what-to-feed-back)). What changes from release
1.0: [lifecycle](lifecycle.md#limits).

### What is M3's and later
- **The production tier:** scoring production models from the CLI under the production setup, never
  from a DS notebook. The scheduling setup inside the bank is unverified.
- **Production retraining** (D-052, OD-27): a batch's `model_hash` would then name the model
  retrained in production, and the drift reference may need recomputing there.
- **Monitoring:** thresholds on the recorded measures, PSI per feature and of the score.
- **More columns:** `task` and `score_component` when a task with several outputs per unit is built
  (D-016 (d)); a rank score beside the probability (OD-28).

### Code map
In reading order:
- `inference/run.py`: `run_inference`, one call: the loop over use cases, the batch's record, the
  warnings and the outcome table.
- `inference/choice.py`: `choose_versions` and `print_choice`; `Call`, what a call fixes for every
  use case, and `Chosen`, one use case's version.
- `dataset/scoring_rows.py`: `build_scoring_rows`, on the panel's join and eligibility functions.
- `inference/checks.py`: `convert_types`, `period_position`, `describe_scores`, `encoding_shares`
  and `compare_with_training`.
- `inference/batch.py`: `scores_table`, `publish_batch`, `read_scores` and `find_batch`.

### Interface
Public (`core_modelling.inference`, D-024):
- `run_inference(env, spark, period, use_cases=None, versions=None, sources=None, from_batch=None)`:
  scores and publishes; returns the outcome table, one row per use case with `use_case`, `version`,
  `rows`, `outcome` (`published` or `failed`), `detail` (the batch's folder, or why it failed) and
  `scoring_batch_id`.
- `read_scores(env, spark, use_cases, period=None)`: the fourteen columns of each use case's newest
  batch per period.

The CLI: `python -m core_modelling infer USE_CASE… --period YYYY-MM-DD [--version USE_CASE=VERSION]
[--source NAME=TABLE] [--env FILE]`, where `--version` and `--source` repeat, each name once;
`--from-batch BATCH` takes the place of the use cases.

### Lessons from the crunch
T2–T7. The batch publish answers T6 and T7 (an overwrite inside a loop, and one across runs).

## Open questions
- Whether production has the data and compute to retrain before it scores, and what a batch then
  records (OD-27).
- Whether a rank score should sit beside the probability in the long run (OD-28, D-049).
- When one use case of a call fails, whether the others are still published or nothing is (OD-30).
