# Inference
**Status:** designing: specified 2026-12-15 (D-143), built in M2.4 major step 3; nothing of it is
built yet · **Legacy:** `src/inference.py`, `notebooks/Inference.ipynb`
**Related:** [lifecycle](lifecycle.md) (the registered version it scores) · [model bundle](model_bundle.md)
(the encoder, the calibration, the scoring path) · [environment](environment.md) (sources,
roots, `spark.python_on`, the transport) · [dataset](dataset.md) (the join and the eligibility) ·
[evaluation](evaluation.md) (scores an unregistered run) · [monitoring](monitoring.md) (judges what
a batch records) · D-007, D-016, D-034, D-047, D-049, D-051, D-052, D-088, D-128, D-136, D-137,
D-142, D-143, D-144 · OD-27, OD-28, OD-30

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Inference scores registered model versions on one named period and publishes the scores, one
table per use case, for others to build on. It registers, promotes and deploys nothing.

- **Registered versions only.** Models are named by use case; the latest version scores unless a
  mapping names another. No config is read: a version carries its own resolved config. An
  unregistered run is scored only by [Evaluation](evaluation.md#scoring-and-the-scores-table).
- **One call** is one named period, one entity and any number of use cases. Each version scores
  its own definition: eligibility and features from its resolved config, the sources as the
  environment file has them that day.
- **Checks in three kinds:** what makes a score wrong is refused, a type that converts without
  loss is converted and warned about, and what makes a score questionable is recorded and
  printed. Judging the recorded ones is Monitoring's (M3).
- **Published whole or not at all,** per use case, into
  `<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`. A rerun is a
  new batch and history is kept. A failing use case leaves the others published, and the call
  ends as an error.

## Level 2: How it fits together

### What drives what
- **The registered version** ([lifecycle](lifecycle.md#the-contract-of-m24-a-registered-version)):
  its bundle, its resolved config and `registration.json`, which carries `product`, `activity`,
  the framework version that registered it and the `scoring_reference` the checks compare
  against. Inference never reads the use case's config, its run folders or the model input.
- **The environment file** ([environment](environment.md#the-contract-of-m24-keys-paths-transport)):
  the physical source behind each logical name, `roots.shared`, the scores' `id_column` and
  `source`, and `spark.python_on`.
- **The dataset's join and eligibility** ([dataset](dataset.md)): the same functions the panel
  uses, so a period gets exactly the rows Training and Evaluation get (`CLAUDE.md` §4.9).
- **The bundle's scoring path** ([model bundle](model_bundle.md#how-one-bundle-is-written-loaded-and-scored)):
  the encoder, the calibration and the prior-shift offset are the bundle's, and nothing at
  scoring changes them (§4.7).
- **Downstream:** `read_scores`, any engine pointed at a use case's folder, and the consumable
  tables others build from it (D-016). `_batch.json` is what Monitoring will judge.

### How one call flows
1. **The plan,** printed before anything is scored: each use case (named, every one with a
   registered version, or a stored batch's), its version and how it was chosen, when it was
   registered, where the period lies for it, and each source that is not the table the model
   was trained on. Refused here: a run number where a version is expected, a version registered
   by another minor framework version, a version of another entity, and a `scores.id_column`
   that is another scores column's name.
2. **Per use case:** open the version (every hash checked), build the period's eligible feature
   rows, convert types, score, check and compare, build the scores table, publish the batch.
3. **A use case that fails** is caught and the others go on.
4. **The outcome table** (use case, version, rows, published or failed and why) is printed and
   returned; when a use case failed, the call raises instead, naming every failed one.

### The function structure in brief
- `run_inference` (`inference/run.py`) runs the call; the CLI's `infer` command wraps it and
  notebook `07_inference` (built in M2.4 step 4) calls it.
- `build_scoring_rows` (`dataset/scoring_rows.py`) gives one period's eligible feature rows.
- `inference/checks.py` converts types, places the period, describes the scores and compares
  the batch with training.
- `inference/batch.py` builds the scores table, publishes a batch and reads batches back
  (`read_scores`, `find_batch`).
- It calls `open_version` ([lifecycle](lifecycle.md), built in M2.4 step 2) and `score_rows`
  ([environment](environment.md#the-contract-of-m24-keys-paths-transport), built in M2.4 step 1).

### How it is checked
Specified tests: for a period inside the window, the rows and feature values equal Training's
and Evaluation's; for the validation period, a client's score equals the one Evaluation stored;
`from_batch` on the same period gives equal scores; both `python_on` modes give equal scores;
one failing use case leaves the others published and the call raising; Spark reads a use
case's folder back with `period` as a date and the batch id as text; the column order is
pinned. The ML-correctness audit covers the chain from the bundle through a version to the
scores; `compat-guardian` covers the columns and `_batch.json`.

## Level 3: Details

### Choosing the versions
- `use_cases=None` scores every use case with a registered version under the shared root.
- `versions` is a mapping `{use case: version}`, never a positional list (the crunch's lesson);
  an unnamed use case takes its latest version. The batch's record states what was chosen.
- Why registered only: registering costs a sign-off, not a promotion, so a model is registered
  before it scores. There is no dev mode, and the config has no `inference` section (removed in
  M2.4 step 2; the examples in `conf/base/` carry it until then).
- A version is copied from the shared root to a temporary local folder and its hashes are
  checked there before it is loaded, since neither `pathlib` nor the bundle's loaders read HDFS
  (T3).

### The period
- The **inference period** is always named; there is no "latest period" default (D-088).
- Any period the sources hold may be scored. The batch's record states where it lies for the
  model: after the validation period, on it, inside the observation window (train clients are
  then scored in-sample) or before it. A warning is printed unless it lies after the validation
  period; nothing is refused on this ground (the no-policing rule, `CLAUDE.md` §3).
- A backfill is one call per period.

### The sources
- A version names its sources by logical name; scoring resolves them through the environment
  file as it is that day. Scoring November with a model trained in August reads November from
  that day's table.
- `sources={"<logical name>": {format: table, table: <name>}}` replaces one source for one call
  (a corrected copy, a one-off extract) without editing the environment file. Editing a
  source's entry makes it other data (D-137), so EDA, Feature Checks and every run made so far
  would then be refused ([environment](environment.md#the-environment-file-d-130)).
- A source that differs from the one the model was trained on is recorded and printed, never
  refused: at scoring, newer data is the point. Evaluation refuses it, since there it means other
  data for the same run.
- A joined source with no row at the period refuses that use case, naming the source: an all-null
  source gives scores that look valid and are not. A partial drop shows in the matched share.
- The target source is read at the period only, never its forward window (`CLAUDE.md` §4.1).

### The rows scored
`build_scoring_rows` joins the feature sources at the period and applies the version's
eligibility steps, through the functions `prepare_panel` uses: no label, no window contract, no
split. Those functions are split out of `dataset/panel.py` in M2.4 step 3, and no output of the
dataset moves. The rows a batch scored are not stored: they are rebuilt from the sources, which
assumes a source period never changes once loaded (`CLAUDE.md` §4.10).

### The checks
| Check | Kind |
|---|---|
| A final feature's column is missing | refused |
| Duplicate keys in a source | refused |
| A joined source has no row at the period | refused |
| No eligible row | refused |
| A version's file, model or config hash differs | refused |
| A score that is NaN or infinite; a probability outside 0 to 1 | refused |
| A feature's raw type (text, number, boolean, date) differs from training's | converted and warned when nothing is lost; else refused |
| Eligible rows against the window's per-period range | recorded and printed |
| Each source's matched share against training's | recorded and printed |
| Each final feature's null and unseen-level share against those on the test split | recorded and printed |
| The mean score against the train split's rate, or mean for a regression | recorded and printed |

- **The conversion:** text to number when every non-null value parses; a whole number to text
  for a categorical. Refused when a value would be lost, or when a converted categorical matches
  no level the model was trained on. Training records each final feature's raw type in the
  bundle's encoder (`raw_type`, built; [model bundle](model_bundle.md#the-encoder)); the
  comparison with it is Inference's, not built.
- **Unseen levels** of a categorical map to `__other__` when it is unordered and to null when it
  is ordered, and are counted ([model bundle](model_bundle.md#the-encoder)).
- **The recorded measures** go into `_batch.json` beside the version's `scoring_reference`, and
  the largest moves are printed first. Thresholds and PSI per feature and of the score are
  Monitoring's (M3).
- **Both tasks** write one `score` column; only the range check looks at the task.

### Scoring, and where the Python steps run
`score_rows` returns `margin`, `score_raw` and `score` and the encoder's null and unseen counts.
Where it runs is the environment file's `spark.python_on` (D-144 (d);
[environment](environment.md#the-contract-of-m24-keys-paths-transport)): `driver`, the default,
scores in chunks on the driver and writes the scores back through one Spark write; `executors`
scores inside Spark's partitions. Both give the same scores to the last bit, and the key enters
no hash. Inside the bank Spark runs with a local master on the workspace machine (D-144 (e)).

### When a use case fails
Each use case has its own folder, so nothing on the shared root spans use cases. A failed one
has no batch folder for that period and is not recorded on the shared root; the printed outcome
table and the raised error, which neither a script nor a notebook cell can miss, name it. The
alternative, all or nothing with every refusal named before any scoring, stays open (OD-30).

### The folders, and why
- **One use case's folder is one table.** Spark, Hive and Impala read `period=` and
  `scoring_batch_id=` folders as two columns, so an engine pointed at
  `<roots.shared>/<use_case>/07_model_output/` gets every period and batch with both filled.
  The framework builds no Hive table: it does not own how scores are consumed. The bank setup
  guide (M2.4 step 4) gives the pattern, `PARTITIONED BY (period, scoring_batch_id)`.
- **Both partition columns live in the folder names only.** A reader of one period opens one
  folder; listing a use case's folder shows its periods, and listing a period its batches,
  without opening a file; a period is archived or removed as one folder. Keeping the period in
  the files too makes pandas and pyarrow fail on the folder (a date in the file, text in the
  path). Someone who opens one file by path alone has the two values in the path they typed.
- **History is kept.** A rerun of a period is a new batch folder beside the old one; nothing is
  replaced or deleted. `read_scores` returns the newest batch per use case and period; whoever
  reads the folder directly picks the batch.
- **One call, one batch id.** Each use case of a call is published into its own folder under
  that id, so `find_batch` and `from_batch` find every use case of a call by the id alone.
- **Published whole by an exclusive rename,** HDFS's one all-or-nothing step:
  1. one Spark write into a temporary folder beside the table;
  2. `_batch.json` written inside it (Spark, Hive, Impala and pyarrow skip names that start
     with `_`);
  3. the rows read back and counted; unequal counts publish nothing;
  4. `rename_exclusive` into `period=<date>/scoring_batch_id=<id>/`.

  A write that fails removes what the call staged. A temporary folder left by a killed call is
  named by the next call and never deleted.
- **Entities never share a table** (D-034): the shared root has the data root's shape, one
  entity's area (D-136, D-144 (c)).
- **What a row carries:** what a consumer needs to use a score and to trace it. Everything else
  about a batch is in its record, found by the batch id: the entity, the domain, the task and
  the version's hashes. A row names a version, never a run (D-142 (c)), and carries the
  package's version, never a git hash.

### The contract of M2.4: the scores and the batch's record
Specified 2026-12-15 and built in M2.4's third major step (D-143). The notebooks and whoever
builds on the scores read exactly this.

**The folders.** `<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`
holds the batch's parquet files and `_batch.json`. `<date>` is the period's last day as
`yyyy-MM-dd`, the form the framework holds a period in (D-129). A batch id is the UTC time and
a short token (`20261214T093015Z-3f9a`); the newest batch of a period is the one with the
latest time. A batch is staged under `07_model_output/_staging-<id>/`, a name Spark, Hive and
Impala skip, and renamed in.

**The columns,** one row per scored unit, `schema_version` 1. The first twelve are inside the
files, in this order; the last two come from the folder names. Columns are only ever added at
the end of the twelve.

| # | Column | Type | Holds |
|---|---|---|---|
| 1 | the id, named by `scores.id_column` (default `cif_id`) | text | the scored unit; `unit_id` inside the framework, cast to text when the sources are read |
| 2 | `product` | text | the version's label, null when unset |
| 3 | `activity` | text | the version's label, null when unset |
| 4 | `score` | double | the calibrated probability; for a regression the predicted value |
| 5 | `source` | text | the environment file's `scores.source` |
| 6 | `date_refreshed` | date | the day the batch ran, in UTC |
| 7 | `use_case` | text | the model's name |
| 8 | `model_version` | text | `v003` |
| 9 | `model_hash` | text | the exact model |
| 10 | `margin` | double | the model's output before calibration |
| 11 | `framework_version` | text | the package version that wrote the row |
| 12 | `schema_version` | 32-bit integer | `1` |
| 13 | `period` | date | the scored period, from the folder name |
| 14 | `scoring_batch_id` | text | the batch, from the folder name |

One row per unit holds while a task gives one number per unit; a later task with several adds
`score_component` at the end, and the row's key gains it (D-016 (d)).

**`_batch.json`,** the batch's record, one per use case and batch, format
`batch_schema_version` 1.

| Key | Holds |
|---|---|
| `batch_schema_version` | `1` |
| `scoring_batch_id`, `started_at`, `finished_at`, `scored_by` | the batch; UTC times; the session's Hadoop user name |
| `framework_version`, `spark_version`, `python_on` | what scored, and in which mode |
| `entity`, `period`, `from_batch` | the call's entity and period; the batch it was reinferred from, else null |
| `use_case`, `product`, `activity`, `task` | whose scores these are |
| `model_version`, `version_chosen` | `v003`, and `latest`, `named` or `from_batch` |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `registered_with` | the version's identities and the framework version that registered it |
| `period_position` | where the period lies for the model: `after_validation`, `validation`, `in_window` or `before_window` |
| `sources` | each logical source's physical entry as read, with `overridden` true when the call named another table, and `as_trained` false when it is not the one the model was trained on |
| `matched_share` | each source's matched share of the spine's rows |
| `eligibility` | the eligibility steps in order, rows in and out |
| `id_column` | the name the id column has in this batch's files |
| `rows_scored`, `rows_read_back` | the rows scored and the rows counted in the published files; they are equal or nothing is published |
| `conversions` | each type conversion made: `{feature, from, to}` |
| `features` | each final feature's `null_share` and `unseen_share` in the batch |
| `score` | the score's `mean`, `min`, `max` and `deciles` |
| `comparisons` | the batch beside the version's `scoring_reference`, the largest moves first |
| `warnings` | the warnings printed for this use case |

**The functions** (`inference/`).

| Function | Does |
|---|---|
| `run_inference(env, spark, period, entity, use_cases=None, versions=None, sources=None, from_batch=None) -> pd.DataFrame` | prints its plan, scores each use case, publishes those that pass, prints the outcome table (use case, version, rows, published or failed and why) and returns it; when a use case failed it raises instead, naming every failed one, after the others are published |
| `read_scores(env, spark, use_cases, period=None) -> DataFrame` | the newest batch per use case and period, the fourteen columns; it reads the batch folders it chose, by their records, and refuses a batch of another `batch_schema_version`, as `from_batch` does |

### The first known consumer format
The table the retail platform team expects today for propensity scores, received 2026-10-21. It
is why `product`, `activity`, `source` and `date_refreshed` are columns of the scores table and
why the id column's name is a setting; mapping the framework's values to a consumer's labels
(e.g. Forex, Activation) is the consumer's job (D-128, D-016). Other entities and domains may
expect other formats. One table holds every product's scores.

| Column | Type | Meaning |
|---|---|---|
| CustomerID | string | The customer's pseudonymised id |
| Product | string | The product, e.g. Forex, Credit Cards, Wealth |
| Activity | string | The model's activity: Retention, Activation or Build |
| Score | decimal | The model's output, between 0 and 1 |
| Source | string | The producing team or system (a bank identifier: its value lives in the environment file's `scores.source` only) |
| Date_Refreshed | date | The date the score was refreshed |

Because one table holds every product's scores, they are compared across products downstream.
The retail examples therefore default to the `probability` decision through a comment in the
example config, not a code default (calibration step on, prior shift applied), and correct
calibration is a release requirement (D-049; the calibration in
[model bundle](model_bundle.md#the-calibration-and-the-output-columns)).

### Reinference
`from_batch=<id>` takes the use cases and versions from the stored records of that batch. On the
same period it reproduces the batch; with another period or a `sources` override it rescores the
same models on new data. It needs no config and no local run.

### The framework version
A version is scored with the framework version that registered it (D-007 (c), D-047). A version
registered under another minor version (0.7 against 0.8) is refused, naming both; patch versions
score freely. Every zip that goes into the bank carries its own version number, so
`framework_version` alone says which code wrote a row (D-144 (f)).

### What is M3's and later
- **The production tier** (M3): `promote`, `deploy` and scoring production models from the CLI
  under the production setup, never from a DS notebook; `roots.production` stays reserved. The
  scheduling setup inside the bank is unverified.
- **Production retraining** (D-052, OD-27): a batch's `model_hash` would then name the model
  retrained in production, linked to its evaluated parent, and the drift reference may need
  recomputing there.
- **Monitoring** (M3): thresholds on the recorded measures, PSI per feature and of the score.
- **More columns:** `task` and `score_component` when a task with several outputs per unit is
  built (D-016 (d)); a rank score beside the probability (OD-28).

### Code map (specified; built in M2.4 step 3)
| Module | Functions |
|---|---|
| `dataset/scoring_rows.py` | `build_scoring_rows(resolved, entity, env, spark, period, sources=None) -> tuple[DataFrame, dict]`: the rows and their log (per source the rows and matched share; the eligibility steps, rows in and out) |
| `inference/checks.py` | `convert_types(rows, encoder) -> tuple[DataFrame, list[dict]]`, `period_position(period, record) -> str`, `describe_scores(scores, task) -> dict`, `compare_with_training(batch, record) -> list[dict]` |
| `inference/batch.py` | `new_batch_id() -> str`, `scores_table(scored, version, env, refreshed) -> DataFrame`, `publish_batch(env, spark, use_case, period, batch_id, table, record) -> str`, `read_scores`, `find_batch(env, spark, batch_id) -> dict[str, dict]` (the stored records of a batch by use case) |
| `inference/run.py` | `run_inference`; the CLI's `infer` command |

### Lessons from the crunch
T2–T7. The batch publish answers T6 and T7 (an overwrite inside a loop, and one across runs).
The crunch's per-use-case dict of pinned runs became the `versions` mapping, and its reinference
already worked without local runs.

## Open questions
- Whether production has the data and compute to retrain before it scores, and what a batch
  then records (OD-27).
- Whether a rank score should sit beside the probability in the long run (OD-28, D-049).
- When one use case of a call fails, whether the others are still published or nothing is
  (OD-30).
