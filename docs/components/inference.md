# Inference
**Status:** built 2026-12-16, light depth (D-143) · **Legacy:** `src/inference.py`, `notebooks/Inference.ipynb`
**Related:** [lifecycle](lifecycle.md) (the registered version it scores) · [model bundle](model_bundle.md)
(the encoder, the calibration, the scoring path) · [environment](environment.md) (sources,
roots, `spark.python_on`, the transport) · [dataset](dataset.md) (the join and the eligibility) ·
[evaluation](evaluation.md) (scores an unregistered run) · [monitoring](monitoring.md) (judges what
a batch records) · [bank build FAQ](../guides/bank_build_faq.md) ·
[getting started](../guides/getting_started.md) · [the move into the bank](../guides/bank_move.md) · D-007, D-016, D-034, D-047, D-049, D-051, D-052, D-088, D-128, D-136, D-137,
D-142, D-143, D-144 · OD-27, OD-28, OD-30

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Inference scores registered model versions on one named period and publishes the scores, one
table per use case, for others to build on. It registers, promotes and deploys nothing.

- **Registered versions only.** Models are named by use case; the latest version scores unless a
  mapping names another. No config is read: a version carries its own resolved config. An
  unregistered run is scored only by [Evaluation](evaluation.md#scoring-and-the-scores-table).
- **One call** is one named period and the use cases it names, on the environment file's entity. Each use case's batch
  id is the call's time and the version that scored (`20261217T010203Z-v001`). Use-case names
  are read ignoring case. Each version scores its own definition: eligibility and
  features from its resolved config, the sources as the environment file has them that day.
- **Checks in three kinds:** what makes a score wrong is refused, a type that converts without
  loss is converted and warned about, and what makes a score questionable is recorded and
  printed. Judging the recorded ones is Monitoring's (M3).
- **Published whole or not at all,** per use case, into
  `<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`. A rerun is a
  new batch and history is kept. A failing use case leaves the others published, and the call
  ends as an error.
- **How to run it:** `run_inference` and `read_scores` (`core_modelling.inference`), or
  `python -m core_modelling infer USE_CASE… --period YYYY-MM-DD
  [--version USE_CASE=VERSION] [--source NAME=TABLE] [--env FILE]`, where `--version` and
  `--source` repeat; `--from-batch BATCH` takes the place of the use cases.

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
  tables others build from it (D-016). Monitoring (M3) judges what `_batch.json` records.

### How one call flows
1. **The call's arguments** are checked first, each raising on its own: a period that is not a
   `datetime.date`, a `scores.id_column` named like another scores column, and a `sources`
   entry that is not a valid source. Whether the period is its last day is checked per use case
   ([the period](#the-period)).
2. **Choosing the versions** (`choose_versions`) reads each use case's records from the shared
   root: the use cases the call names, or a stored call's; each one's version and how it was
   chosen ([choosing the versions](#choosing-the-versions)). Use-case names are lower-cased, as
   their folders are, here and in the outcome table.
   - Raising on its own, when found: a use case named twice in `use_cases` or in `versions`,
     ignoring case; `use_cases` or `versions` beside `from_batch`; a `from_batch` that
     `find_batch` refuses; `use_cases` None or empty without `from_batch`; and `versions` naming
     a use case the call does not score.
   - The refusals per use case and version are named in one error, and nothing is scored: a
     version that is not text, a use case with nothing registered, a run number where a version
     is expected, a version that does not exist, a chosen version whose record is missing or
     unreadable, another entity's version, a version registered by another major or minor
     framework number, a reinference whose model is gone, and an override naming a source none
     of the chosen versions was trained on.
3. **What is to be scored is printed** (`print_choice`), opening with `To score:`: the period,
   the entity (the environment file's), the call's time (and on a reinference the stored call's), where the Python steps
   run, each source the call overrides, and per use case its version, how it was chosen, when
   and by whom it was registered, and where the period lies for it.
4. **Per use case,** inside `open_version`, which copies the version and verifies it:
   1. the period's eligible feature rows (`build_scoring_rows`);
   2. the warnings the rows and the bundle give, printed before scoring: the period's position,
      the sources, on a reinference the sources the stored batch read elsewhere, and the model
      libraries;
   3. the model's final features present among the rows;
   4. the type conversions (`convert_types`), each printed as a warning;
   5. the scores (`score_rows`);
   6. the checks of the scores, on a reinference the rows warning, and the comparisons beside
      the version's scoring reference;
   7. the scores table, then the batch published whole (`publish_batch`);
   8. one printed line with the rows, the mean, min and max score and the batch's folder, then
      one line per largest move (up to five), each with its batch and training values.

   Each warning is printed when it is found and kept in the batch's record, so a use case that
   fails later still shows it.
5. **A use case that fails** is caught and printed as `<use_case>: failed: <detail>`, the detail
   being the error's type, message and notes; the others go on. Nothing is published for it,
   with two exceptions: an error inside the rename that may have come after it, which a note
   then says, and an error after `publish_batch` returned (the cleanup, the printing), which
   leaves a published batch with outcome `failed` and no note.
6. **The outcome table** is printed and returned, six columns (`OUTCOME_COLUMNS`): `use_case`,
   `version`, `rows`, `outcome` (`published` or `failed`), `detail` (the batch's folder, or the
   failure's detail) and `scoring_batch_id`, each use case's own. When a use case failed, the
   call raises an `ExceptionGroup` instead, one exception per failed use case, its message
   naming the failed and the published ones and the call's time.

### The function structure in brief
- `run_inference` (`inference/run.py`) runs the call; the CLI's `infer` command wraps it. Its
  argument parser refuses, before a Spark session starts, a call with no use case and no
  `--from-batch`; it also refuses a name repeated in `--version` or `--source`, ignoring case. Notebook `07_inference`
  calls it: the period scored (read from `To score:`), the outcome table, the scores read back
  with the score's distribution per use case as a table, the batch in short, and in an appendix
  the call scored again from its batch, compared with it row by row.
- `choose_versions` and `print_choice` (`inference/choice.py`) choose the versions and print
  what is to be scored.
- `build_scoring_rows` (`dataset/scoring_rows.py`) gives one period's eligible feature rows and
  their log.
- `inference/checks.py` converts types, places the period, describes the scores, turns the
  encoder's counts into shares and compares the batch with training.
- `inference/batch.py` builds the scores table, publishes a batch and reads batches back
  (`read_scores`, `find_batch`).
- It calls `open_version` ([lifecycle](lifecycle.md#the-contract-of-m24-a-registered-version))
  and `score_rows` ([model bundle](model_bundle.md#how-one-bundle-is-written-loaded-and-scored)).

### How it is checked
- `tests/test_inference.py`, on a shared root of three use cases (a binary version, a copy of
  it and a regression version): one call publishes all three, each batch id the call's time
  and its version, every eligible client of the validation period is scored once, and every
  labelled one gets the score and margin Evaluation stored for that run;
  `from_batch` with the Python steps on the executors gives the same scores as the first batch
  on the driver; a use case whose version fails its hash check leaves the other published and
  the call raising; the refusals in choosing the versions, a call naming no use case among
  them, add no batch; an unreadable latest version refuses a call that names the use case
  alone, never falling back, while naming the earlier version scores it; a reinference
  whose model is gone is refused; a reinference warns when the model libraries or the framework
  differ from the stored batch's; an override scores and is recorded with its warning; the CLI
  refuses a name given twice.
- `tests/test_scoring_rows.py`: a window period's rows equal those the modelling stages read; the
  newest period is scored without its forward window; a period not held as a date, and a
  source without the period, are refused; an override reads the table it names.
- `tests/test_inference_checks.py`: the conversions and their refusals, the score description
  and its refusals, the period's position, the shares, and the comparisons' order and refusals.
- `tests/test_inference_batch.py`: the column order is pinned and a clashing id column refused;
  the batch id's form and `call_time`; a foreign folder name is refused; Spark reads a use
  case's folder back with `period` as a date and the batch id as text; a rerun is a second
  batch and `read_scores` reads the newest; `find_batch` finds a batch by its id or by its
  call's time; a batch of another `batch_schema_version` or `scores_schema_version` is refused
  by both readers; `find_batch` refuses a record of another use case and skips a stray name in
  another use case's folder; a failed publish removes its own staging and keeps one left
  behind; `read_scores` refuses a batch that lost some or all of its files, and one moved under
  another period's folder; a publish onto a batch folder that exists is refused, leaving the
  first batch whole.
- In review, the ML-correctness audit covers the chain from the bundle through a version to the
  scores, and `compat-guardian` covers the columns and `_batch.json`.

## Level 3: Details

### Choosing the versions
- A call names the use cases it scores: `use_cases` None or empty is refused unless
  `from_batch` gives them. A folder left by a killed registration holds no version.
- Use-case names are read ignoring case, lower-cased as their folders are; a name given twice in
  `use_cases` or in `versions` is refused.
- `versions` is a mapping `{use case: version}`, never a positional list (the crunch's lesson);
  an unnamed use case takes its latest version. The batch's record states what was chosen
  (`version_chosen`: `latest`, `named` or `from_batch`).
- The versions are named from the listing of the use case's version folders. The latest is the
  highest number, whatever its record holds, and only the chosen version's record has to be
  readable: another version's record, damaged or of a newer format, blocks nothing. A latest
  version whose record is unreadable refuses a call that names no version for its use case; it
  never falls back to an earlier one.
- A version that is not text is refused. A run number (`r007`, `7`) where a version is expected
  is refused with the fix: register the run, then name its version. A version the use case
  lacks is refused, listing its versions.
- Why registered only: registering costs a sign-off, not a promotion, so a model is registered
  before it scores. There is no dev mode, and the config has no `inference` section.
- `open_version` copies the whole version to a temporary local folder and checks its hashes
  there before it is loaded, since neither `pathlib` nor the bundle's loaders read HDFS (T3;
  [lifecycle](lifecycle.md#the-contract-of-m24-a-registered-version)).
- **A refused file or model hash** means the version's folder was changed after registration,
  by damage or a hand edit, whatever framework version reads it. Whether a later framework can
  score an earlier version is the version gate's question
  ([the framework version](#the-framework-version)): in 0.x another major or minor number is
  refused, and from release 1.0 every later framework version reads and scores every
  registered version ([lifecycle](lifecycle.md#reading-fetching-and-retiring)). The gate sits
  in `inference/choice.py`, in front of `open_version`'s resolved-config hash check;
  `open_version` called directly has no version gate.

### The period
- The **inference period** is always named; there is no "latest period" default (D-088). It is
  a `datetime.date` on the period's last day. A datetime or a pandas timestamp is refused before
  the versions are chosen. The last-day check runs per use case when its rows are read, since the period kind
  is the version's: a wrong day fails each use case it is wrong for, naming the last day, and
  the call ends in the `ExceptionGroup`.
- Any period the sources hold may be scored. `period_position` states where it lies for the
  model, comparing its label with the record's window and validation labels:

  | Value | The period lies |
  |---|---|
  | `before_window` | before the observation window |
  | `in_window` | inside the window (train clients are then scored in-sample) |
  | `after_window` | after the window, before the validation period |
  | `validation` | on the validation period |
  | `after_validation` | after the validation period |

  Every value but `after_validation` (`OUT_OF_SAMPLE`) is recorded as a warning and printed
  right after the rows are read; `To score:` prints every use case's position. Nothing is refused
  on this ground (the no-policing rule, `CLAUDE.md` §3).
- A backfill is one call per period.

### The sources
- A version names its sources by logical name; scoring resolves them through the environment
  file as it is that day. Scoring November with a model trained in August reads November from
  that day's table.
- `sources={"<logical name>": {format: table, table: <name>}}` (or `{format: parquet, path: …}`)
  replaces one source for one call (a corrected copy, a one-off extract) without editing the
  environment file; the CLI's `--source NAME=TABLE` gives the table form. Editing a source's
  entry makes it other data (D-137), so EDA, Feature Checks and every run made so far would then
  be refused ([environment](environment.md#the-environment-file-d-130)).
- What is printed and where:
  - `To score:` prints each override of the call;
  - "source X is read from … not where it was trained", saying whether the call named it or the
    environment file has it so, is a warning of the use case, recorded in `_batch.json` and
    printed right after the rows are read, before scoring;
  - an override of a source that scoring does not read (the target source, the model input) is
    a recorded warning of the use case;
  - an override naming a source none of the chosen versions was trained on is refused while
    the versions are chosen, and one naming a logical name the environment file lacks is refused
    when the rows are read.
- A source that differs from the one the model was trained on is never refused: at scoring,
  newer data is the point. Evaluation refuses it, since there it means other data for the same
  run.
- The target source is read only where it is a feature source, and then at the period, never
  over its forward window (`CLAUDE.md` §4.1).

### The rows scored
`build_scoring_rows` joins the version's feature sources and applies its eligibility through the
panel's own functions (`join_feature_sources`, `apply_read_side` and `apply_eligibility`), never
a second implementation: the keys renamed, `unit_id` as text, the period at its last day, the
read side's drops and renames, the same eligibility steps in the same order. It joins no target,
checks no window and assigns no split.
- **It returns** a lazy Spark frame, one row per spine row of the period that passes every
  eligibility filter: `unit_id`, `period`, then every feature-source column as read. A batch
  therefore holds every eligible client of the period, with or without a known label;
  Evaluation's stored validation scores are the labelled ones only.
- **Its log** gives `sources` (per feature source its physical entry, `overridden`, `period_tag`
  and `id_type`), `rows` per feature source, `matched_share` per joined source, `eligibility`
  and `eligible_rows` (the field meanings: [the contract](#the-contract-of-m24-the-scores-and-the-batchs-record)).
- **Refused, naming the source or the step:** a version's config of another entity than the environment file's;
  a feature source with no row at the period, every such source named, since an all-null source
  gives scores that look valid and are not; duplicate keys or a null unit id in a source; a
  joined source matching no spine row at the period; and a period with no eligible row, naming
  the first filter that kept none. A partial drop shows in the matched share.
- **Its cost:** `read_keyed_source` lists each feature source's periods and checks its keys for
  duplicates over the whole source, before the period is filtered, so every call scans each
  feature source's key columns whole, once per use case.
- The rows a batch scored are not stored: they are rebuilt from the sources, which assumes a
  source period never changes once loaded (`CLAUDE.md` §4.10).

### The checks
| Check | Kind |
|---|---|
| A final feature's column is missing from the period's rows | refused |
| A source with duplicate keys or a null unit id; a feature source with no row at the period; a joined source matching no spine row; no eligible row | refused ([the rows scored](#the-rows-scored)) |
| A version's file, model or config hash differs | refused (`open_version`; [what it means](#choosing-the-versions)) |
| A score that is null, NaN or infinite, or outside the task's prediction range (0 to 1 for a binary task; a regression has none) | refused |
| The rows scored differ from the eligible rows counted when the sources were read (a source changed during the call) | refused; run it again |
| A feature's raw type (text, number, boolean, date) differs from training's | converted and warned when nothing is lost; else refused |
| A model library installed in another version than the bundle was saved with | warned |
| Eligible rows against the window's per-period range | recorded and printed |
| Each joined source's matched share against the window's per-period range | recorded and printed |
| Each final feature's null and unseen-level share against those on the test split | recorded and printed |
| The mean score against the train split's mean target (the rate for a binary task) | recorded and printed |

- **The conversion** (`convert_types`, one Spark aggregate) compares each final feature's Spark
  type family with the encoder's `raw_type` ([model bundle](model_bundle.md#the-encoder)); a
  timestamp counts as a date, and a feature whose `raw_type` is null is not compared.
  - Text becomes a double when every non-null value parses under Spark's non-ANSI cast. That
    cast also accepts "NaN", "Infinity" and Java forms such as "1.5d", and rounds beyond about
    15 digits; none of these counts as lost.
  - A whole number becomes the text the trained levels are written in ("3", never "3.0"); a
    number that is not whole, or beyond 38 digits, would be lost.
  - Refused, naming the features: any other type difference and a value the conversion would
    lose. Each conversion made is a warning and a `conversions` item.
  - A categorical's values that match no trained level, kept or pooled, are unseen levels,
    converted or not: even when none matches, its unseen share is recorded like any feature's
    and ranked in the comparisons, and judging it is Monitoring's.
- **Unseen levels** of a categorical map to `__other__` when it is unordered and to null when it
  is ordered, and are counted ([model bundle](model_bundle.md#the-encoder)). `encoding_shares`
  turns `score_rows`' counts into each final feature's `null_share` and `unseen_share`
  (`unseen_share` null for a numeric).
- **The score's description** (`describe_scores`, one aggregate): the rows, the mean, min, max
  and nine deciles (`percentile_approx`, a rank error of at most 1/10 000 of the rows).
- **The comparisons** (`compare_with_training`) set the batch beside the version's
  `scoring_reference` ([lifecycle](lifecycle.md#the-contract-of-m24-a-registered-version)), one
  row `{measure, name, batch, training, move}` each:

  | `measure` | `name` | `training` | `move` |
  |---|---|---|---|
  | `null_share`, `unseen_share` | the feature | its share on the test split | the absolute difference |
  | `matched_share` | the joined source | `[min, max]` over the window's periods | the absolute distance outside the range, 0 inside |
  | `eligible_rows` | null | `[min, max]` over the window's periods | the distance outside the range over its nearer end, 0 inside |
  | `mean_score` | null | the train split's mean target | the absolute difference over the training mean (absolute when that is 0) |

  - `batch` is the batch's value; for `eligible_rows` it is the rows scored. Every move is
    non-negative, and all of them form one list sorted by the move, largest first. Shares move
    by an absolute amount and the rows and the mean by a relative one, so the list mixes two
    scales: read the measure beside the move. The five largest are printed; the record holds
    every row.
  - A share null on both sides (a numeric's unseen share) is left out. A feature or source one
    side lacks, a share null on one side only, or a source with no period in the reference
    raises: the batch and the reference are the same version's, so each is a fault in the code,
    never a data issue.
  - Thresholds and PSI per feature and of the score are Monitoring's (M3).
- **Both tasks** write one `score` column; only the range check looks at the task.

### Scoring, and where the Python steps run
`score_rows` returns `margin`, `score_raw` and `score`, and the encoder's null and unseen counts;
the scores table keeps `score` and `margin`. Where it runs is the environment file's
`spark.python_on` (D-144 (d);
[environment](environment.md#the-contract-of-m24-keys-paths-transport)): `driver`, the default,
scores in chunks on the driver and writes the scores back through one Spark write; `executors`
scores inside Spark's partitions. Both give the same scores to the last bit, and the key enters
no hash. The scored rows are persisted once, since they are described, written and counted.
Inside the bank Spark runs with a local master on the workspace machine (D-144 (e)).

### When a use case fails
Each use case has its own folder, so nothing on the shared root spans use cases. A failed one
has no batch folder for that period, except after an error late in the publish
([how one call flows](#how-one-call-flows), step 5), and is not recorded on the shared root;
the printed outcome
table and the raised `ExceptionGroup`, which neither a script nor a notebook cell can miss, name
it. The alternative, all or nothing with every refusal named before any scoring, stays open
(OD-30).

### The folders, and why
- **One use case's folder is one table.** Spark, Hive and Impala read `period=` and
  `scoring_batch_id=` folders as two columns, so an engine pointed at
  `<roots.shared>/<use_case>/07_model_output/` gets every period and batch with both filled.
  The framework builds no Hive table: it does not own how scores are consumed. The statement,
  `PARTITIONED BY (period, scoring_batch_id)`:
  [the move into the bank](../guides/bank_move.md#the-scores-table).
- **Both partition columns live in the folder names only.** A reader of one period opens one
  folder; listing a use case's folder shows its periods, and listing a period its batches,
  without opening a file; a period is archived or removed as one folder. Keeping the period in
  the files too makes pandas and pyarrow fail on the folder (a date in the file, text in the
  path). Someone who opens one file by path alone has the two values in the path they typed.
- **Only the framework's names in the table's folders** ([the conventions](#the-contract-of-m24-the-scores-and-the-batchs-record)).
  The engines would read any other name as part of the table, so `read_scores` refuses it;
  `find_batch`, which looks one call up, skips it.
- **History is kept.** A rerun of a period is a new batch folder beside the old one; nothing is
  replaced or deleted. `read_scores` returns the newest batch per use case and period; whoever
  reads the folder directly picks the batch, the newest being the largest `scoring_batch_id`. The newest is whichever call published last, a
  reinference, a call naming an older version or one with a source override included; a reader
  who wants regular calls only filters on the record's `from_batch`, `version_chosen` and each
  source's `overridden`.
- **A period's folder is shared by its users.** The first user who scores a period creates its
  `period=<date>` folder, and every later batch of that period, by any user, is written into
  it. Whether the shared area's permissions let a second user publish into a folder the first
  one made is unverified until tried inside the bank, as for the versions' folder
  ([lifecycle](lifecycle.md)).
- **A batch id is the call's time and the version.** The folder name then says which model gave
  the batch, and a period scored again with the same version sits beside the earlier batch
  instead of overwriting it. The batches of one call share its time, so `find_batch` and
  `from_batch` find every use case of a call by the time or by any one of its batch ids.
- **Published whole by an exclusive rename,** HDFS's one all-or-nothing step (`publish_batch`,
  through the transport's `move_into_place` and `discard`, as the version store publishes):
  1. Refused before anything is staged: a batch id that is not one, a period that is not
     exactly a date, a table without the scores table's columns in order, a record of another
     `batch_schema_version` or `scores_schema_version`, batch, period or id column, and a
     `rows_scored` that is not an int.
  2. Staging folders already under the use case's scores are printed, never refused.
  3. One Spark write into `07_model_output/_staging-<batch id>/`.
  4. The rows read back and counted against `rows_scored`; unequal counts publish nothing.
     Spark prints `WARN DataSource: All paths were ignored` for the staging folder at this
     read, since its name starts with `_`; the read still returns every row.
  5. `_batch.json` written inside it, with `rows_read_back` and `finished_at`.
  6. The exclusive rename into `period=<date>/scoring_batch_id=<id>/`; a taken name is
     refused, so a published batch is never overwritten.

  A publish that fails removes the staging folder this call made, and nothing else; an error
  that may have come after the rename carries a note saying the batch may be published. A
  staging folder left by a killed call is named by the next call and never deleted.
- **Entities never share a table** (D-034): the shared root has the data root's shape, one
  entity's area, which the environment file names (D-136, D-144 (c)).
- **What a row carries:** what a consumer needs to use a score and to trace it. Everything else
  about a batch is in its record, found by the batch id: the entity, the domain, the task and
  the version's hashes. A row names a version, never a run (D-142 (c)), and carries the
  package's version, never a git hash.

### The contract of M2.4: the scores and the batch's record
Built 2026-12-16 (D-143). The notebooks and whoever builds on the scores read exactly this.

**The folders.** `<roots.shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`
holds the batch's parquet files and `_batch.json`. `<date>` is the period's last day as
`yyyy-MM-dd`, the form the framework holds a period in (D-129). A batch id is the call's UTC
time to the second, a hyphen and the version that scored (`20261217T010203Z-v001`); the time
comes first at a fixed width, so the ids sort by time and the newest batch of a period is the
largest id ([why](#the-folders-and-why)). A batch is staged under
`07_model_output/_staging-<batch id>/`, a name that starts with `_` and holds no `=`, so
Spark, Hive, Impala and the readers skip it, and renamed in. A batch folder of the earlier id
form (a random token in place of the version) is refused by `read_scores` and skipped by
`find_batch`; a local `07_model_output` from before the change is removed by hand.

**The conventions,** the contract for every engine and every later framework version:
- Under a use case's `07_model_output/` there are only `period=<yyyy-MM-dd>` folders, and under
  a period only `scoring_batch_id=<id>` folders. Any other name starts with `.`, or with `_` and
  holds no `=`: the readers and the engines skip those, and Spark reads a `_name=value` folder
  as data.
- A batch id has the shape `\d{8}T\d{6}Z-v\d{3,}`.
- The id column's name is fixed per use case's folder. It comes from the environment file's
  `scores.id_column` at each publish and nothing checks it against earlier batches, so a rename
  means a new folder; otherwise an engine reading the folder sees two id columns.
- Columns are only ever added at the end of the twelve inside the files.

**The columns,** one row per scored unit, `schema_version` 1. The first twelve are inside the
files, in this order (`score_columns`: the id, then `COLUMNS_AFTER_ID`); the last two come from
the folder names (`PARTITION_COLUMNS`).

| # | Column | Type | Holds |
|---|---|---|---|
| 1 | the id, named by `scores.id_column` (default `cif_id`) | text | the scored unit; `unit_id` inside the framework, cast to text when the sources are read |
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

No column is a timestamp, since Hive and Impala read timestamps differently: `date_refreshed`
is a date, and the batch id and `_batch.json` carry the time. An id column named like another of the fourteen, ignoring case as Spark, Hive and Impala do, is
refused before anything is scored. One row per unit holds while a task gives one number per
unit; a later task with several adds `score_component` at the end, and the row's key gains it
(D-016 (d)).

**`_batch.json`,** the batch's record, one per use case and batch, format
`batch_schema_version` 1.

| Key | Holds |
|---|---|
| `batch_schema_version`, `scores_schema_version` | `1`, and the scores table's `schema_version` |
| `scoring_batch_id`, `started_at`, `scored_by` | the use case's own batch id; the call's start, UTC to the second; the session's Hadoop user name |
| `framework_version`, `spark_version`, `python_on` | what scored, and in which mode |
| `model_library` | `{library: installed version}` for each library the bundle was saved with; a version that differs from the bundle's is a warning |
| `entity`, `period`, `from_batch` | the call's entity and period; the time of the call it was reinferred from (`20261217T010203Z`, cut from a full batch id when one was given), else null |
| `use_case`, `domain`, `product`, `activity`, `task` | whose scores these are, from the version's record |
| `model_version`, `version_chosen` | `v003`, and `latest`, `named` or `from_batch` |
| `model_hash`, `recipe_hash`, `feature_signature`, `config_hash`, `data_definition_hash`, `resolved_input_hash`, `hash_version`, `registered_with` | the version's identities and the framework version that registered it |
| `period_position` | where the period lies for the model ([the period](#the-period)) |
| `sources` | the feature sources only, each with its physical entry as read and `period_tag`, `id_type`, `overridden` (true when the call named another table) and `as_trained` (false when it is not the entry the model was trained on) |
| `matched_share` | each joined source's matched share of the spine's rows at the period |
| `eligibility` | the eligibility filters in order, each `{name, kind, rows_in, rows_out}`; rows out are cumulative, passing every filter up to it |
| `id_column` | the name the id column has in this batch's files |
| `conversions` | each type conversion made: `{feature, from, to}` |
| `features` | each final feature's `null_share` and `unseen_share` in the batch |
| `score`, `rows_scored` | the score's `mean`, `min`, `max` and `deciles`; the rows scored, equal to the eligible rows counted when the sources were read |
| `comparisons` | the batch beside the version's `scoring_reference`, largest move first ([the checks](#the-checks)) |
| `warnings` | the warnings for this use case, in the order found: the period's position, the sources, on a reinference the stored batch's sources, the model libraries, on a reinference the stored batch's model libraries and framework version, the conversions, on a reinference the rows scored |
| `rows_read_back`, `finished_at` | stamped by `publish_batch` when it writes the record: the rows counted in the staged files, equal to `rows_scored` or nothing is published, and the time, UTC to the second |

**The functions** (`core_modelling.inference`).

| Function | Does |
|---|---|
| `run_inference(env, spark, period, use_cases=None, versions=None, sources=None, from_batch=None) -> pd.DataFrame` | refuses a call that names no use case and no `from_batch`, prints what it will score, scores each use case, publishes those that pass, prints the outcome table and returns it; when a use case failed it raises an `ExceptionGroup` instead, naming every failed one, after the others are published |
| `read_scores(env, spark, use_cases, period=None) -> DataFrame` | the fourteen columns of one or more use cases, each named once: per use case and period (`period` alone, when given) its newest batch, read from that batch's folder after its record is checked |

- `read_scores` refuses:
  - no use case, or one named twice, ignoring case;
  - a use case with no batch (for `period`);
  - a name in its folders outside [the conventions](#the-contract-of-m24-the-scores-and-the-batchs-record);
  - a record that is missing, not a JSON object, of another `batch_schema_version` or
    `scores_schema_version`, of another batch, of another use case or period than its folders
    (the use case compared ignoring case, since a use case's folder is its name lower-cased),
    or with no `id_column`;
  - a batch whose files hold another number of rows than its record's `rows_read_back`: one
    Spark count per batch read, answered from the parquet footers. A batch with its record and
    no data file is refused the same way.

  It reads the id from the column the record names and returns it under the reading
  environment's `scores.id_column`. The newest batch of a period is its largest id, a plain
  `max`.
- `find_batch(env, spark, batch)` gives one call's stored records by use case, from every use
  case folder under the shared root holding a batch of the call's time; `batch` is the call's
  time or any batch id of that call (`call_time`), and a time names every batch of that call.
  It refuses text that is neither, no batch found and a record refused on the grounds above. It skips a name under a scores or a period folder that fits no folder the framework
  publishes, since it looks one call up.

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
`from_batch`, a stored call's time or any of its batch ids, scores that call's use cases again.
It serves a source corrected upstream and the question whether a batch reproduces. On the
stored batch's own period it scores the same models on the same physical sources; when none of the warnings below and no model-library warning is printed, it
reproduces the stored batch as far as the code checks: the same entries, the same row count,
the same model libraries and the same framework version.
Equal values are not checked, so this assumes a source period never changes once loaded
(`CLAUDE.md` §4.10). With another period or a `sources` override it rescores the same models on
new data.
It needs no config and no local run.
- **What it scores:** the use cases and versions of the stored call's records (`find_batch`);
  naming `use_cases` or `versions` beside it is refused. A use case that failed in the original
  call has no record, so a reinference leaves it out.
- **Refused while the versions are chosen:** a stored use case whose version now holds another model hash than
  the stored batch's: that model is gone.
- **The sources:** no source override of the stored batch is reused; the call's `sources` is the
  only override. Every feature source read from another physical entry than the stored batch
  read it from is a warning, recorded and printed.
- **The rows:** on the stored batch's own period, a number of rows scored that differs from the
  stored batch's is a warning, recorded and printed: the sources changed since.
- **The software:** each model library installed in another version than the stored batch
  scored with, and a framework version other than the stored batch's, is a warning, recorded
  and printed: the scores may differ.
- The new batches' records hold the stored call's time in `from_batch`, and `version_chosen`
  is `from_batch`.

### The framework version
A version is scored by a framework version of the major and minor number that registered it
(D-007 (c), D-047). One registered under another (0.7 against 0.8) is refused while the versions
are chosen (`inference/choice.py`), naming both, before `open_version` checks the resolved
config's hash; patch versions score freely. Every zip that goes into the bank carries
its own version number, so `framework_version` says which code wrote a row (D-144 (f);
[the move into the bank](../guides/bank_move.md#4-what-to-feed-back)). A model
library installed in another version than the bundle was saved with is a warning, never a
refusal; `model_library` records the installed versions.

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

### Code map
Reading order for review: `inference/run.py`, `inference/choice.py`, `dataset/scoring_rows.py`,
`inference/checks.py`, `inference/batch.py`.
- `inference/__init__.py`: the public functions, `run_inference` and `read_scores` (D-024).
- `inference/run.py`: one call.
  - `run_inference`: the arguments, choosing the versions, the loop over use cases, the
    outcome table; `OUTCOME_COLUMNS`.
  - Private: `_score_use_case` (one use case inside `open_version`), `_read_rows` (the rows,
    the record and the warnings found when they are read, the conversions), `_batch_record`
    (the record as far as it is known when the rows are read), `_add_scores` (the description
    and `rows_scored`), the warnings (`_warn` prints each when found), the printing.
- `inference/choice.py`: choosing the versions, beside `run.py`.
  - `Call`: what a call fixes for every use case (the period, the source
    overrides, `from_batch` as the stored call's time, the start time); `Call.time` is the
    call's time each batch id opens with.
  - `Chosen`: one use case of the call (its version, `how` it was chosen, the version's
    record, the stored batch's record on a reinference, its batch id).
  - `choose_versions(env, spark, call, use_cases, versions) -> list[Chosen]`: the use cases
    and their versions, with what it refuses ([how one call flows](#how-one-call-flows),
    step 2).
  - `print_choice(env, chosen, call)`: what is to be scored, opening with `To score:`.
- `dataset/scoring_rows.py`: `build_scoring_rows(resolved, env, spark, period,
  sources=None) -> tuple[DataFrame, dict]`, the rows and their log. It uses the panel's
  `join_feature_sources`, `apply_read_side`, `read_side_target` and `check_sources_matched`
  (`dataset/panel.py`), and `apply_eligibility` and `modelling_tags` (`dataset/eligibility.py`).
- `inference/checks.py`: `convert_types(rows, encoder) -> tuple[DataFrame, list[dict]]`,
  `period_position(period, record) -> str`, `describe_scores(scores, task) -> dict`,
  `encoding_shares(counts) -> dict[str, dict]`, `compare_with_training(batch, record) ->
  list[dict]`; the constant `OUT_OF_SAMPLE` (`after_validation`, the one position not warned
  about).
- `inference/batch.py`: `call_time(batch) -> str` (the call's time of a call's time or a batch
  id), `score_columns(env) -> list[str]`, `scores_table(scored, version, env, refreshed) ->
  DataFrame`, `publish_batch(env, spark, use_case, period, batch_id, table, record) -> str` (the
  batch's folder), `read_scores`, `find_batch(env, spark, batch) -> dict[str, dict]`; the
  constants `TIME_FORMAT`, `COLUMNS_AFTER_ID`, `PARTITION_COLUMNS`, `SCORES_SCHEMA_VERSION` and
  `BATCH_SCHEMA_VERSION`.
- `__main__.py`: the `infer` command, parsing only.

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
