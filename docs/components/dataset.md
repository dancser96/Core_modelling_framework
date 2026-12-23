# Dataset: observation window, frames, splits, sampling
**Status:** built (2026-12-22) · **Legacy:** `src/io.py` (load + prune in Spark), `src/dataset.py` (labelled frames, downsampling)
**Related:** [config](config.md) (the `data`, `time` and `features` sections, `training.folds`,
`training.sampling`) · [environment](environment.md) (sources, the collect budget) ·
[target factory](target_factory.md) (the targets, `sources.py`) · [EDA](eda.md) (the counts table) ·
[feature checks](feature_checks.md) · [training](training.md) · [evaluation](evaluation.md) ·
[inference](inference.md) (the scoring rows) · [model bundle](model_bundle.md) (`score_rows`) ·
[audit log](audit_log.md) · [test harness](test_harness.md) · D-030, D-049, D-052, D-054, D-082, D-083, D-088, D-091,
D-098, D-106, D-117, D-129, D-131, D-133, D-135, D-136, D-139, D-140, D-141 · OD-17

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Builds the frame every stage works on, from one data definition: the sources joined, eligibility
applied, the target attached, the contract checked, the clients split into train and test. Stages
never assemble a frame of their own.

- **In:** the feature sources (the first is the **governing spine**), the target
  ([target factory](target_factory.md)) and the config's `data`, `time` and `features` sections.
- **Out:** `build_frames(cfg, env, spark, stage)` returns `Frames` with what the stage gets:

  | Stage | Gets |
  |---|---|
  | EDA | `snapshot`, one period collected whole; `rows`, the eligible rows of the compared periods, in Spark |
  | Training | `train`: the window's train clients, sampled when declared, with their client folds |
  | Evaluation | `rows`: the test clients' window rows and the validation period, in Spark |

  Feature Checks reads EDA's artifacts and gets no frame. Inference gets one period's rows from
  the sources (`build_scoring_rows`).
- **One row per unit per period** (`time.period`: month, week or day), held as the period's last
  day.
- **Time:** an observation window `t1 … tk`, targets over the next `w` periods, one out-of-time
  validation period `v ≥ tk + w`. The examples use 6 periods and `w = 3`; both are required
  fields.
- **Eligibility** is two ordered lists: an *analysis* filter drops its rows before EDA, a
  *modelling* filter tags them, so EDA can show the excluded group while no choice uses it.
- **Split:** by client, 30% test, a hash of the client id, so it repeats on every rerun.
- **The model input** (optional): the sources joined plus one target column per use case, saved
  once for several use cases with `save_model_input`. Everything the config decides after the
  join is derived on read, so changing it needs no rebuild.
- **Nothing is sampled unless the config says so,** and every collect prints its size first.

To run it: every stage calls it. By hand: `build_frames(cfg, env, spark, "eda")`; the notebook
`01_target_factory` shows it.

## Level 2: How it fits together

### What drives what
| Config | Decides | A change needs |
|---|---|---|
| `data.sources`, `data.keys`, `time.period`, `data.target`, `time.target_window` | the join and the target column | a new save of the model input |
| `data.eligibility`, `time.observation_window`, `features.candidates` | who is in, which periods, which columns | EDA onwards |
| `time.validation_period` | the out-of-time period | EDA onwards |
| `data.split` | which clients are test | Training onwards |
| `training.sampling`, `training.folds`, `training.fold_repeats` | the train frame | Training onwards |

The reruns and the hashes behind them: [identities](../guides/identities.md).

### How one build runs
1. **Check the request:** the stage, its `features` and `carry`, before any Spark work.
2. **Get the panel.** With `data.model_input` set, the saved table is read and its sidecar checked
   against the config; without it, the sources are joined in memory. Both give the same frames
   and the same logs.
3. **Read side:** the other use cases' targets and upstream labels are dropped, source columns
   named like the framework's are renamed `source_<name>`.
4. **Eligibility:** the analysis filters drop rows, the modelling filters tag them, `eligible`
   marks the rows every modelling filter passes.
5. **Candidates** from the patterns, minus the keys, the lineage and the framework's columns.
6. **Contract checks** on the eligible window, before any sampling.
7. **Client split.**
8. **The stage's part:** cut to its rows and columns, sampled and dealt to folds for Training,
   collected with a printout, or left in Spark.

Inference takes another entry: `build_scoring_rows` joins the sources at one period and applies
steps 3 and 4 through the same functions, with no target, contract or split.

### What each stage may see
- **EDA and Feature Checks** use every client, labels included, inside the window only. The
  gap periods and the latest period come without labels, and the validation period never comes
  at all (D-030).
- **Training** gets train clients only, so it cannot receive a test or validation row (§4.4).
- **Evaluation** gets test clients in the window and every client at the validation period, never
  collected whole (D-141).
- **Monitoring**'s baseline is the drift reference Evaluation writes, on the true population and
  not on the sample (D-054).

### Where the size is handled
Spark does every row and column reduction. The window's statistics are Spark aggregates, and only
their result tables reach pandas (D-135). Two frames are collected here, EDA's snapshot and
Training's train frame; Evaluation collects its capped explanation sample through the same
function. Above the budget the printout becomes a callout, and the collect goes on (D-133).

### Function structure in brief
`dataset/` holds one module per step above, and `frames.py` calls them in order. Reading a source is
`sources.py`, the period arithmetic is `periods.py`, and everything that depends on the task comes
from `TASK_SPECS` (`tasks.py`, D-050).

### How it is checked
Unit tests on hand-made panels and one end-to-end build on the synthetic unit preset with real
local Spark: `tests/test_dataset.py`, `test_frames.py`, `test_folds.py`, `test_split.py`,
`test_contract.py`, `test_scoring_rows.py`, `test_sources.py`, `test_source_mistakes.py` (one planted
mistake per variant of a source) and `test_validation_period_null.py`. They cover the invariants:
no label outside the window and no validation row reaches EDA, no client is in both splits, and the
model input read back equals the frames built in memory.

## Level 3: Details

### Requirements and design constraints
1. **Eligibility is applied identically** to every period scored or trained on (§4.9), by one
   implementation.
2. **Every eligible unit-period row in the window is kept.** One conversion is positive in up to
   `w` consecutive periods, so **positive rows** and **positive events** (distinct units) are
   different counts. A rule that uses positives as evidence over several periods counts events, and
   bootstraps and folds take whole clients (D-082).
3. **Train and test are split by client** (§4.11).
4. **Validation never informs a choice** (§4.4): it is scored by models trained on train only.
5. **Every collect goes through the printout;** `toPandas` runs on a pruned frame or a result table.
6. **Sampling is train-only, declared, and after the split** (§4.7, §4.12, D-117).
7. **No sample weights in Phase 2** (D-117). They arrive with outcome-stratified sampling, together
   with the list of statistics that must take them.
8. **Denominators** (D-098). The true population is the eligible rows whatever their label: the
   drift reference and the contract use it. The prior-shift true rate comes from the unsampled
   train split, never train plus test. The null-label share (clients who leave inside the target
   window) is reported per period. Probabilities are conditional on staying through the target
   window.
9. **Contract checks run on the eligible population before any sampling** (§4.8), on every read of
   the model input as on a build in memory.
10. **A production retrain uses the same data definition:** same window, same clients; only the
    inference period moves (D-052, D-088).

### Time model
Every step between periods is taken on a period index, never `add_months` or added days (T19),
through one dict of period specs (`periods.PERIODS`: the index, the start and the end, in Python and
in Spark, the label, and which dates a config may write; D-129).

| `time.period` | Held as | Label | A config may write |
|---|---|---|---|
| `month` | the last day | `2025-06` | the first or the last day |
| `week` | the Sunday (ISO weeks) | `2025-W23` | any day of the week |
| `day` | itself | `2025-06-15` | the day |

The spans, earliest to latest:
1. **Backward windows:** the history upstream features look back over, before `t1`. The framework
   doesn't check them: features come from upstream (D-129).
2. **Observation window `t1 … tk`:** train and test. Features are as of each period, the target
   looks at `t+1 … t+w` (§4.1).
3. **Target windows:** the last one ends at `tk + w`.
4. **Validation period `v ≥ tk + w`:** its target window starts after the last training one ends.
5. **Inference:** later periods.

- The **last labelled period** is `v`, or `tk` in an EDA-only config (`time.validation_period: null`,
  which Training and Evaluation refuse).
- **What the sources must hold,** checked by one function (`check_periods_covered`), which names
  the missing periods. The spine: every period from `t1` to the last labelled period. The target
  source: the same, and `w` more when a rule builds the target
  ([target factory](target_factory.md#requirements-and-design-constraints)).
- **Moving the validation period** never moves the data-definition hash, but reruns from EDA, which
  leaves that period out of what it compares. After the config freezes it is an audit-log entry,
  refused when a Feature Checks run compared that period (D-088, [audit log](audit_log.md)).
- Validation is one period for panel tasks; series tasks will need rolling validation.

### Sources and joins (D-129)
- `data.sources.features` is an ordered list: the first source is the spine, the others are
  left-joined to it on the keys. `data.sources.targets` is one source, left-joined, contributing
  only the target; omitted, the target is a column of the spine. A source listed twice is refused.
- **Key names.** The spine's key columns are named by `data.keys`. A source whose keys are named
  otherwise is listed as `{source: <name>, keys: {unit_id: <column>, period: <column>}}`; a key left
  out falls back to `data.keys`. The spine itself is always listed by its plain name; a
  `{source, keys}` entry in first place is refused. A target source that is also a feature source
  must be keyed exactly as its feature entry: another period column would shift the target against
  the features (§4.1).
  An entry is hashed as written, so write only the keys that differ.
- **Reading a source** (`read_keyed_source`). The keys become `unit_id` and `period`; `unit_id` is
  cast to string, so an upstream change of its type cannot move the client split (T22); the period
  moves to its last day, so a source tagged on the first day joins one tagged on the last. Refused,
  naming the source:
  - a missing key column, an empty source, a null period or a null unit id;
  - a period column that is not a date or timestamp, or a timestamp not at 00:00 in the session's
    time zone (it may land in another period);
  - a repeated key after the period move. When the periods fall on other days than the first or
    last, the message adds that the source probably holds a finer period to aggregate upstream.
- **Reserved names.** Matched ignoring case, as Spark compares names, and always printed and
  logged:
  - a non-key column named `unit_id` or `period`, or like the spine's key columns in a source with
    its own key names, is read as `source_<name>` when the source is read;
  - a column named like one the dataset adds (`HELPER_COLUMNS`: `target`, `split`, `eligible`,
    `part`, `cv_fold`) keeps its name in the source and in the saved table, so
    `data.target.column: target` works, and becomes `source_<name>` on the read side;
  - from there on a data scientist writes `source_<name>` in eligibility, strata and decisions.
    Where the framework's own name is written instead, the error names the `source_<name>` to use;
  - a candidate pattern is checked on the names as saved and applied to the names as read, so for a
    column renamed on the read side it must fit both: `*split` excludes `source_split`, while
    `source_split` is refused as matching no column and `split` excludes nothing;
  - a `source_<name>` that already exists is refused, naming both.
- **Shared columns.** A non-key column in two feature sources, ignoring case, is refused: rename it
  upstream.
- **What a joined source may lack.** The left join leaves its columns null, and the share of spine
  rows it matches is printed:
  - periods it has no rows in are named and kept as `missing_periods`, so a missing validation
    period never shifts validation silently against test;
  - periods where it has rows but none matched the spine are a warning, kept as
    `unmatched_periods`;
  - a source that matches no spine row at all is refused, naming both raw id types: the ids are
    compared as strings, so an empty match means two id systems.
- **A window period without a known target** is refused: the target source matched no spine row
  there.
- **The join log** has one entry per source: its role (`spine`, `joined`, `targets`), its non-key
  columns as read, its rows or matched rows per period, how it tagged its periods (`period start`,
  `period end`, `first and last days`, `other days`) and, only when present, `renamed`, `keys`,
  `missing_periods`, `unmatched_periods`, `nan_as_null` and `upstream_tail` (the last two from
  [target factory](target_factory.md)). Each candidate's source in the feature ledger comes from
  these entries.

### Model input (D-131)
One saved table per name (`data.model_input`, a logical name the environment file maps to a parquet
path), for one or several use cases of one entity that share the feature sources, `data.keys` and
`time.period`. It holds **the sources joined plus one target column per use case, nothing else**:
- the spine's rows from the earliest observation window's first period to the spine's last;
- every column of every feature source, under its source name;
- `target_<use_case>` in lower case per use case (the names must differ ignoring case), labelled
  wherever the target could be built, the gap periods and the periods after `v` included.

There is no separate targets table. Labels for scored periods will build their own (M4).

**The sidecar** `_model_input.json` (`schema_version` 5) sits in the same folder: the framework
version, `written_at`, the entity, the use cases, the shared definition (feature sources, keys,
period, periods covered), the columns, the join log and per use case under `targets`:
- its column, target-spec hash, lineage, source, whether it is `upstream`, and its windows;
- `target_last`: the target source's last period, or for an upstream target the last period with a
  known label;
- `null_in_window`: per period, the spine's rows whose target window is complete in the target
  source (`complete`) and those whose window held a null (`with_null`), before eligibility. The
  reader derives the share over its own window from them.

The version is bumped when a key a reader needs, a column's meaning or the split's draw changes, so
an older table is refused by name. An optional log key does not move it. Until release 1.0 the
migration is a rebuild from the sources.

**Saving** (`save_model_input`, from the notebook or `run`) rewrites the folder whole, so no period
of an earlier definition stays behind, and freezes each config's data part (D-125). When `run`
saves and when it keeps a saved table: [run modes](run_modes.md). Refused before anything is
written:
- configs that differ in the shared definition or the entity;
- a table that also holds a use case the configs lack: save with every config that shares it, or
  remove the folder when a use case leaves it;
- a table of another entity (D-034), or of a newer `schema_version`: raise the pin, or map another
  path;
- a non-empty folder without a sidecar: another dataset, or a save that failed, whose folder is
  removed by hand;
- a column clash that the read side would meet later.

**Reading** is refused, naming the fix, on: no table; another schema or hash version; another
entity; other feature sources, keys or period; a use case or a target spec the table lacks; labels
that do not reach the last labelled period (a built target's source must also hold the `w` periods
after it); periods that do not cover the window's first to the last labelled period. A changed
eligibility, window, split or candidate list is **not** refused: the table outlives those choices. A
damaged sidecar is refused naming the file.

**The read side** (`read_side_columns`), on the saved table and in memory alike, in this order:
1. drops the other use cases' target columns and upstream labels: forward-looking, so never
   candidates;
2. drops the use case's own upstream label column when it came in with a feature source: its values
   are `target`'s. A label from a separate target source is not in the panel, and a spine column of
   the same name stays an ordinary column, out of the candidates by the lineage;
3. renames the reserved names, the lineage following the renames;
4. names the use case's own `target_<use_case>` column `target`.

- Another use case's label is dropped only when the two share a model input. A backward-looking flag
  of another product is an ordinary candidate; a column that looks forward is excluded by the data
  scientist in `features.candidates.exclude` (§4.1).
- Two configs on one table get independent client splits, each from its own `data.split`.
- The saved table's candidate list is what the names a person types are checked against
  (`saved_candidates`). It reads the sidecar through the transport, so recording a feature decision
  starts or reuses a Spark session.
- The path may carry a scheme (`hdfs://`, `file://`): Spark reads the table through `spark_path`,
  the sidecar goes through the transport, never `pathlib` (T2, [environment](environment.md)). The
  sidecar's name never starts with `_metadata`, which Spark reads as a parquet summary (T21).

### Eligibility
Two ordered lists of steps in Spark SQL, `analysis` then `modelling`, applied alike to every period:
- a `define` adds a named boolean column for later steps, in either list, dropped at the end;
- an **analysis filter** drops its rows;
- a **modelling filter** keeps its rows and adds a 0/1 column named after the step (the *tag*, 1 =
  the row passes). `eligible` is 1 where every modelling filter passes, and the contract checks,
  Feature Checks, Training, Evaluation and Inference use those rows only.

A NaN in a float column is read as a null first, in the panel returned too: Spark orders NaN above
every number, so a missing balance would pass `balance > 1000`. A null condition counts as false.
Each filter logs per period its `rows`, the rows with a `null_condition`, `rows_out` (the rows every
filter up to it passes) and, for a modelling filter, `tagged_1`, with the step's reason.

**What a condition may hold.** Eligibility SQL is a leakage surface outside the screens, so a
condition is a plain boolean expression over the row's own source columns and earlier defines:
- refused names: the keys, `target`, `split`, `eligible`, `part`, `cv_fold` and another filter's
  tag;
- refused SQL: a comment, a star in a call, a subquery, a window function, a function whose value
  depends on the run or the session (`rand`, `current_date`, `current_user`, …; the list is
  `NON_DETERMINISTIC` in `eligibility.py`) and a date relative to today (`date'today'`), which would
  change the population between two reads;
- the screen reads string literals too, so a value such as `'today'` is refused as well;
- a step named like a source column or one the dataset adds, ignoring case, is refused.

**Candidates** (`resolve_candidates`): the columns that match an include pattern and no exclude
pattern, minus the keys, the helper columns, the lineage (ignoring case, T12) and the step names.
None left is refused. A pattern that matches no column is refused with the closest names
(`check_patterns_match`): a skipped pattern would leave a column it meant to exclude a candidate.
Patterns are case-sensitive. That each matches a column is checked before the read side, so
excluding another use case's target is fine; the candidates are resolved after it. A name in
`features.excluded` or `features.kept`, or a baseline column, that the sources lack is refused; a
held name is not, since it comes from the last Feature Checks run and a rerun renews it.

**Baseline columns.** A column declared in `decision.baselines` that the patterns leave out is
allowed. The panel keeps it (`meta["baselines"]`) for Evaluation to carry, and EDA's frames drop
it.

### The contract checks
On the eligible rows; a failure raises with its numbers:

| Check | Task | Rule |
|---|---|---|
| `eligible_rows` | all | every window period, and `v` when set, has eligible rows |
| `positive_rate` | binary | both classes present; the window's pooled positive rate at or below `data.rate_band.max` (0.5 when null); no floor |
| `target_range` | regression | a finite, non-constant target |
| `null_in_window` | all | never stops: a callout when some target window held a null |

The **null callout** gives the share of the spine's rows in the window with a complete target
window, before eligibility, that held a null in the target column. A null never counts as an
event, so it may hide one, or a negative that the modelling frames drop. A source that codes a value
as null (0 for a non-holder) fills it upstream; the framework does not. It is unknown for an
upstream target. Repeated keys need no check here: reading a source refuses them.

### Split and sampling
- **The draw** (`hash_uniform`): `pmod(xxhash64(salt, columns, seed), 10⁶) / 10⁶`, a number in
  [0, 1) that is the same on every rerun and partition (across machines expected, unverified).
  Every use has its own salt (`split`, `sample`, `fold_<n>`), so equal seeds never make one a slice
  of another (T20).
- **The split:** a client is `test` when its draw is below `data.split.test_share` (0.3, D-091),
  every period alike. On structured ids it behaves like a random draw (checked 2026-10-28). It does
  not stratify (a 500-client segment gets 30% ± 4 points), and it does not know dependent clients:
  a household with two ids needs the household as `unit_id`.
- **Sampling** (`training.sampling`) draws with `training.seed`:

  | Method | Suits | Keeps |
  |---|---|---|
  | `negative_downsampling` | rare binary targets | every positive row and the negative rows whose draw is below `keep_fraction` |
  | `client_sample` | common targets, regression | every row of the clients whose draw is below `share` |

- One keep fraction holds for the whole window, without stratifying by period, so one offset is
  valid for every period (D-117).
- The record holds the true (unsampled train) and the sampled rate. For a binary target the
  prior-shift offset is `logit(true rate) − logit(sampled rate)` under either method: under
  `client_sample` it undoes the sample's own noise (in a simulation of 600,000 train clients at 1.2%
  and a 10% sample, the level error on test was 4.0% RMS without it and 1.4% with it). It is zero without sampling and for regression
  (D-049, [training](training.md)).

### Frames (D-030, D-131, D-135)
`Frames(snapshot, rows, train, log, meta)`: a part the stage doesn't get is `None`. Every frame
carries `unit_id` (a string) and `period` (a date).

**EDA's `snapshot`** (pandas): every row of the `eda.snapshot` period (default the window's last)
after the analysis filters, every client, with the supported candidates, the modelling tags,
`eligible`, `target` and `split`. The lineage and the unsupported columns are dropped before the
collect; no supported candidate at all is refused.

**EDA's `rows`** (Spark): the eligible rows of the **compared periods** with the supported
candidates and `target`. `compared_periods` gives them by group: `window`; `gap`, after the window
and before `v`; `latest`, the last period the data holds, when it lies after `v` (or after the
window without one). The validation period is never among them. The target is null outside the
window: a gap period's target window overlaps the validation period's. The counts EDA takes from
these rows are [EDA](eda.md)'s, code included (`eda/counts.py`).

**Training's `train`** (pandas): the window's eligible train-split rows with a known target, with
the `features` passed, `target`, `split` and the fold columns. The rows are the same whatever the
features passed.

**Evaluation's `rows`** (Spark): one row per unit, period and `part`:
- `test`: the test clients' eligible window rows. A null target stays: it is scored for the drift
  reference and enters no metric;
- `validation`: the eligible rows at `v` with a known target, clients of both splits, so
  validation can also be shown on test clients only.

It holds `part`, the `features` passed (the run's final list), then the strata variables and the
`carry` columns not among them, `target` and `split`. The strata and `carry` ride along for the
tables and the baselines and never join the features. Each must be a candidate; `carry` may also
name a declared baseline column.

**What a request is refused for:**
- `features` with `eda`; no, empty or repeated `features` for the modelling stages (pass
  `resolve_features(ledger, resolved)`); a name that is no candidate;
- for Training, a config that is loaded but not resolved (pass `resolve_config`'s result, whose
  lists of held and excluded features are filled); a name that the resolved config holds or
  excludes, or a declared baseline;
- `carry` outside Evaluation; a modelling stage with a null `time.validation_period`;
- a feature or stratum named like a further dealing's fold column (`cv_fold_2`, …).

**`log`:** the entries in order, each with a `step`: `join`, `drop`, `rename`, `eligibility`,
`contract`, then `compared_periods` for EDA, `null_target` for the modelling stages (the share of
eligible rows without a target, per period), `sampling` for Training, and one `collect` per
collected frame. Per-period values are keyed by the period's label.

**`meta`:** the hashes, `lineage`, `candidates`, `baselines`, `tags`, `column_sources` (column →
source), `kinds` and `collect`, plus:
- EDA: `unsupported` (column → type), `snapshot_period` and `population`;
- Training: `population`, `sampling` and `folds` (the table of `fold_counts`);
- Evaluation: `eligible_rows` per period over both splits, null targets counted. A `top_n` list is
  cut from every eligible client before any target is known, so a slice is a share of this count.

**Kinds** (`detect_kinds`) come from the Spark schema, never a pandas dtype (N13): `numeric` for a
numeric type, `categorical` for a string or a boolean, `unsupported` for the rest. A
`features.kinds` override may not make a non-numeric column numeric, since nothing is cast.
`features.order` may name categorical candidates only.

**Population counts** (`population_counts`, D-088), per period on the panel before any sampling:
`rows` after the analysis filters, `eligible_rows` and, in the window only, `known_target` and
`positive_rows` (a non-zero label, for a flag and an amount alike). A unit has one row per period,
so rows are units. EDA stores them; Training compares its own window counts with them and refuses a
panel that changed under an unchanged data definition ([training](training.md)). They equal Target
Factory's summary only where no filter drops a row, since that counts every row of the target
source.

### Client folds (D-106, D-140)
Every cross-validation inside train (the search, the selection, the calibration's out-of-fold
predictions; [training](training.md)) runs on one fold assignment. It is made in Spark on the train
rows as sampled, before the collect. A fold holds whole clients (§4.11).
- **The dealing rule.** For a binary task the converting train clients (those with a positive row)
  are put in the order of their draw and dealt to the K folds in turn, so the folds' counts of them
  differ by at most one: at 100 converting clients and 5 folds each holds 20, where a plain hash
  gives about 12 to 28. Every other client, and every client of a regression, takes the draw cut
  into K. Only the few converting clients are dealt, because dealing needs one global order.
- **K and the repeats.** `training.folds` (5) is K. `training.fold_repeats` (1) adds further
  dealings as `cv_fold_2`, `cv_fold_3`, …; every trial is judged on all of them, and the
  calibration uses the first, `cv_fold`.
- **Checked** (`check_folds`, on the counts of `fold_counts`). Training stops, naming each dealing
  and fold, on a fold without a train row, a fold without a positive row (binary) or a fold whose
  targets take one value: no metric can judge a trial there.
- Train labels arrange train folds only (§4.4). EDA's encoding folds are another draw
  ([EDA](eda.md)).

### The collect (D-133)
Before a frame leaves Spark, `collect_frame` counts its rows, measures bytes per row on a 10,000-row
sample, doubles the product for the conversion peak and prints rows, columns and the estimate. The
rows are sorted by the keys in Spark, so a seeded cap picks the same rows on a rerun (T34). The
measured size joins the estimate in `meta["collect"]`.

Above `collect_budget_gb` (the environment file) the printout names the budget and what to do, and
the collect goes on:
- the train frame: declare `training.sampling`, or raise the budget and the Spark settings
  (`spark.driver.maxResultSize`, `spark.driver.memory`);
- the snapshot: raise them, or choose a smaller population through eligibility, which reruns EDA.
  The analysis population is never sampled (D-135);
- Evaluation's explanation sample: raise them; its size follows the feature count.

`count_chunks` sizes driver-mode scoring from the same estimate: the estimate over the smaller of
the budget and the session's `spark.driver.maxResultSize` (`1g` when unset, `0` for no limit),
rounded up, at least 1. The limit is read, never set.

### Why these choices hold
**Training in pandas on one machine.** Every engine in scope and the explainers train in memory, so
Spark prunes and samples first.
- For a rare target this costs little: the information sits in the positives, and beyond a few tens
  of negatives per positive more rows add little. 24M client-months at 0.1% positives is about 24k
  positive rows; 20 negatives per positive gives about 500k rows.
- It stops being enough when the target is common or continuous, the grain gets finer (weekly data
  has about 4.3 times the rows of monthly) or the feature set is very wide. The engine's own
  structures take roughly 2–4 times the frame.
- Then, in this order: prune features; sample clients; keep the grain as coarse as the use case
  allows and aggregate upstream; only then a Spark-native engine (not built, unverified on the
  bank's cluster).
- **Learning-curve check,** to tell whether sampling costs accuracy: train on 25, 50 and 100% of the
  sampled rows and score the same test split. A curve still rising asks for more rows. The choice is
  made on test, never on validation (D-083).

**Downsampling with correlated rows.** Random sampling of negatives keeps each class's feature
distribution and shifts only the class balance, which the offset undoes. The correlation between a
client's rows costs variance, not bias. It also thins a converting client's rows from before the
target window, the most informative negatives: variance again. Sampling on a client's outcomes across
periods *would* bias the model without weights (§4.12).

**The window ablation** (OD-17, a nice to have in M4), "does a multi-period window beat one period?":
- train one config with windows of 1, 3, 6 … periods ending in the same period, everything else
  fixed, and score them on the same validation period with a paired bootstrap over clients;
- add a run subsampled to the single period's row count: if it still wins, the gain is variety
  across periods and not volume;
- train single-period models on each period of the window, to show period-to-period luck;
- choose on train and test metrics; validation is reported for every variant and never chooses
  (D-083). It is an experiment sweep ([run modes](run_modes.md)).

### Code map
In reading order, `sources.py` first and then the modules of `dataset/`:
- `sources.py`: reads a source with its keys and periods (`read_keyed_source`); owns the reserved
  names (`KEYS`, `HELPER_COLUMNS`) and the period coverage (`check_periods_covered`).
- `panel.py`: `load_panel` joins the sources and the targets, `prepare_panel` is the read side for
  one config, `build_panel` is both in memory.
- `eligibility.py`: `apply_eligibility`, `resolve_candidates`, `check_patterns_match`.
- `contract.py`: `check_contract`; the task's own checks are in `TASK_SPECS`.
- `split.py`: `hash_uniform`, `assign_split`, `sample_train`.
- `folds.py`: `assign_folds`, `fold_counts`, `check_folds`.
- `kinds.py`: `detect_kinds`, `check_level_orders`.
- `collect.py`: `estimate_collect`, `collect_frame`, `count_chunks`.
- `frames.py`: `build_frames`, `STAGE_PARTS` (what each stage gets), `NULL_TARGETS` (what it does
  with a null target), `compared_periods`, `population_counts`.
- `model_input.py`: `save_model_input`, `read_model_input`, `read_model_input_metadata` (the
  sidecar's checks), `find_saved_model_input` (the table `run` keeps), `saved_candidates`.
- `scoring_rows.py`: `build_scoring_rows`, on the same join, read side and eligibility functions.

### Interface
Public (D-024, the table in [architecture](../architecture.md#public-api)):
- `build_frames(cfg, env, spark, stage, features=None, carry=None) -> Frames`: the frames of `eda`,
  `training` or `evaluation`.
- `Frames`: the dataclass above.
- `save_model_input(cfgs, env, spark) -> str`: the model input of one config or a list, saved; the
  path.

Called by Inference: `build_scoring_rows(resolved, env, spark, period, sources=None)`, a registered
version's eligible rows at one period. `sources` maps a logical name to the `Source` (the
environment file's validated entry type) read in its place for this call. Its frame, log and
refusals: [inference](inference.md#the-rows-scored).

CLI: `run <config>… --stages target_factory` saves the model input ([run modes](run_modes.md)).
Config: `data`, `time`, `features` and `training.sampling` / `folds` ([config](config.md)). The
dataset writes nothing under `roots.data`: the model input goes where the environment file maps its
name.

### Lessons from the crunch
T2, T8, T12, T13, T19–T22, T34 ([lessons](../context/lessons.md)).

## Open questions
- The panel is a lazy plan over the sources, so every action (each log count, each contract check,
  each collect) recomputes the joins and the target's window function. Whether to persist it is
  decided when a real source is first read inside the bank (an earlier review measured
  persisting slower on synthetic data).
- The window ablation (OD-17).
