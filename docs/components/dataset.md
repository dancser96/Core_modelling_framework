# Dataset: observation window, frames, splits, sampling
**Status:** built thin (M2.1, 2026-10-27); M2.2's frames (`snapshot`, `rows`, the kinds), the counts passes and the callout per frame built and reviewed (M2.2 m1.3, 2026-11-03, D-135); M2.3's parts (the client folds, Training's train frame, Evaluation's `rows`) built in M2.3 major step 1 (2026-11-13/14), for the EDS's review; Inference's scoring rows built in M2.4 step 3 (2026-12-16), for the EDS's review · **Legacy:** `src/io.py` (load + prune in Spark), `src/dataset.py` (labelled frames, downsampling)
**Related:** [config](config.md) (the `data` and `time` sections, `training.folds`) · [environment](environment.md) (sources, the collect budget) ·
[target factory](target_factory.md) · [training](training.md) · [evaluation](evaluation.md) ·
[inference](inference.md) (the scoring rows) · [model bundle](model_bundle.md) (scoring in Spark or, in driver mode, on the driver) · [feature checks](feature_checks.md) · [EDA](eda.md) ·
[test harness](test_harness.md) · D-030, D-049, D-052, D-054, D-082, D-083, D-088, D-091, D-098, D-106,
D-117, D-129, D-130, D-131, D-133, D-135, D-136, D-139, D-140, D-141 · OD-17

## Purpose
Builds the frames every stage works on, from one data definition: the governing spine and the other
sources joined, eligibility applied, the target attached, the client split assigned, then collected
from Spark with a printout of what is about to leave it. Eligibility is two ordered lists (D-129):
an **analysis filter** drops its rows before EDA; a **modelling filter** keeps them for EDA, tagged
by the step's name, so EDA can compare the excluded group (e.g. current holders) with the modelling
population, and leaves them out of every statistic that feeds a choice and of the modelling frames.
The frames come from the same definition (D-030, D-135): for EDA the **snapshot** (one period
collected whole: every row after the analysis filters, the modelling tags as columns, labels
included) and **`rows`** (the Spark frame of the eligible rows of the compared periods, never
collected, which EDA's counts passes aggregate); for Training **train** only, with its **client
folds** (`cv_fold`, balanced on converting clients for a binary task); for Evaluation **`rows`**,
one Spark frame of the test split's rows and every validation-period row, scored by `score_rows`
and aggregated in Spark, never collected whole (eligible rows only; the features the stage passes and the strata variables); for
Inference the **scoring rows**, one period's eligible feature rows read from the sources, never
the model input (`build_scoring_rows`). Feature Checks reads EDA's artifacts and gets no frame. The frames can be built in memory on every call or read
from the saved **model input** that Target Factory's notebook writes, one table for one or several
use cases (D-131). The unit of analysis is a **period** (`time.period`: month, week or day; one row
per unit per period, held as its last day, D-129). Training on a window of periods instead of a
single one is a Phase 2 big-ticket item (D-030). This doc owns its downstream effects.

## Time model

The unit of analysis is the **period** set by `time.period` (`month`, `week` or `day`): one row
per unit per period, every period held as its last day (a month's last day, a week's Sunday, the
day itself), every step between periods taken on a period index, never `add_months` or added days
(T19), through one dict of period specs (`periods.PERIODS`: the index, the start and the end, in
Python and in Spark, the label, and which dates a config may write; D-129). The spans, earliest
to latest:

1. **Backward windows**: the history upstream rollup features look back over, reaching before
   `t1`. The framework doesn't check them: features come from upstream (D-129).
2. **Observation window `t1 … tk`**: train + test, every eligible unit-period in it, split by
   client.
3. **Target windows**: the forward periods the window's targets look into; the last one ends at
   `tk + w`.
4. **Validation period `v ≥ tk + w`** (OOT): its target window (`v+1 … v+w`) starts after the
   last training target window ends (`tk + w`).
5. **Inference**: later periods, after `v`.

- Features are as-of each observation period; targets look forward `(1, w)` (§4.1).
- The observation window (`time.observation_window`), `w` (`time.target_window`, in periods, one
  number shared by the target builder and the time checks) and the validation period
  (`time.validation_period`) are set in the config (D-129); the validation period may be null in
  a config that only runs EDA and Feature Checks (Training refuses it, [config](config.md)). The
  validation period sits outside the data-definition hash: EDA reads it only to leave it out of
  the compared periods (`Frames.rows`), and Feature Checks records the periods it compared in its
  stage `run` entry (D-088, D-135). Moving it changes the config hash before
  the config freezes and the resolved-input hash after (an audit-log entry), never the
  data-definition hash, and reruns from EDA, whose settings digest covers it. The inference
  period is a run argument. Changing the validation period
  after the config freezes is an audit-log entry, refused when any Feature Checks run compared
  that period (D-088). A Phase 2 production retrain keeps the window and the clients; only the
  inference period moves, since inference scores the period it is given (D-088, D-052, [inference](inference.md)).
- Checked at load: `first ≤ last` and `v ≥ tk + w` by period index; checked when the panel is
  built, by one function (`check_periods_covered`, `sources.py`): the spine has every period
  from the window's first to `v`, the target source to `v + w`; with a null `v`, the spine to the
  window's last period and the target source to `tk + w` (D-129; [config](config.md) req. 8).
- Default window: 6 periods with `w = 3`, in the examples and as level defaults (D-091).
- Validation is a single period for panel tasks. Series tasks will need rolling validation
  (later).
- Example on the 24-month synthetic panel (monthly, so period = month) with 6-month upstream
  rollups, `w = 3` (an illustration: the window is chosen per use case, and the synthetic data
  is built for none in particular, D-064):
  - window = months 6–11;
  - validation month = 14, labels mature by 17;
  - months 18–21 are free to test scoring plus monitoring with matured labels.

## Frames (D-030, D-131, D-135)
`Frames(snapshot, rows, train, log, meta)`, built by `build_frames(cfg,
env, spark, stage, features, carry)` for `stage` `eda`, `training` or `evaluation`, which builds only
the parts the stage gets (`STAGE_PARTS`: `eda` the snapshot and `rows`, `training` train,
`evaluation` `rows`; Feature Checks is no frame stage: it reads EDA's artifacts only, [feature
checks](feature_checks.md)):
- `snapshot` (`eda`): the one period EDA collects, `eda.snapshot` (default `last`, the window's
  last period; else a window period, checked at load): every row of that period after the
  analysis filters, with the modelling tag columns, `eligible` (every modelling filter passed),
  `target` and `split`, every client, labels included (D-030), so EDA's population,
  reference-group and pairwise views use every row and the tags as strata. `split` is
  label-free (the seed's draw, prepared on read); a notebook may slice by it, which D-030's
  note on EDA seeing test clients covers. Only the supported candidates come along: the lineage
  and the unsupported columns (date, timestamp and nested types, [EDA](eda.md)) are dropped
  before the collect. An `eda` build whose candidates are all unsupported fails loud naming
  their types and `features.candidates`, and one without a row of the snapshot period fails
  naming `eda.snapshot` and the analysis filters, before the collect (the contract's
  `eligible_rows` check already requires eligible rows in every window period).
- `rows` (`eda`): a Spark frame, never collected, of the **eligible** rows of the **compared
  periods**: every window period, the gap periods (after the window, before the validation
  period) and the latest period the data holds (the spine's last, only when it lies after the
  validation period); never the validation period. It carries the keys, the supported candidates
  and `target`, which is set to null outside the window: the label is dropped before any
  aggregation, since the gap periods' target windows overlap the validation period's and no
  label after the window may inform a choice (D-030). It is a lazy plan over the panel: the EDA
  stage persists it for its passes (m2.3's call). EDA's two counts passes run on it
  ([below](#counts-passes-d-135)); what they compute and what the statistics mean is
  [EDA](eda.md)'s.
- `train` (`training`): the window's rows of the train split, one row per train client and
  period, with the fold columns `cv_fold` (and `cv_fold_2`, … under `training.fold_repeats`;
  [client folds](#client-folds-d-106-d-140)), the keys, the `features` passed, `target` and
  `split`, selected in Spark before the collect. It is the only frame Training gets, so Training
  cannot receive a test or validation row (§4.4; the test split is first scored by Evaluation).
  `features` is Training's feature set, `resolve_features(ledger, resolved)`
  ([training](training.md)): a name that is no candidate (a lineage column, a tag, a framework
  column) is refused, and for `training`, which needs the resolved config, so is one that config
  holds or excludes: a held or excluded feature never reaches Training. An unsupported column is kept
  out by `resolve_features` alone. `train` is sampled when the config declares sampling (req. 6),
  after the contract checks and the split, on the same rows whatever the features passed; the
  folds are dealt after the sampling, on the rows as trained.
- `rows` (`evaluation`): one Spark frame, collected nowhere, of the test split's window rows
  (null targets included) and the eligible rows of the validation period `v` with a known target,
  with `part` (`test` | `validation`) beside the
  client's `split`: validation rows hold clients of both splits, so Evaluation can also show
  validation on test clients only. It carries the keys, `part`, the `features` passed (the run's
  final list), the `strata.variables` and then `carry` not already among them, `target` and
  `split`; the strata and the `carry` columns (a baseline's column, the single feature the model
  lacks) ride along for the stratified tables and the baselines and never join the feature
  list, and each must be a candidate. It carries no modelling tag: every row is eligible, so each tag would be 1 (EDA
  refuses a tag as a stratum for the same reason). Evaluation scores it through
  `score_rows` ([model bundle](model_bundle.md); in chunks on the driver or on Spark's workers:
  [environment](environment.md#where-the-python-steps-run)) and aggregates its metrics in Spark
  (D-141); it needs no train row.
- Null targets: the share of eligible rows is logged per period, and `NULL_TARGETS`
  (`dataset/frames.py`) says per stage what happens to them. Training drops them from the train
  frame, and so does Evaluation at the validation period. Evaluation's test part keeps them: they
  are scored and count only in the drift reference's score side ([monitoring](monitoring.md)),
  never in a metric, slice, baseline or sample. Evaluation's `meta["eligible_rows"]` is
  `{period label: eligible rows}` for the window's periods
  and `v`, over both splits and from the same pass, null targets counted: a `top_n` list is cut
  from every eligible client before any target is known, so the slice is a share of this count,
  not of the rows scored ([evaluation](evaluation.md)).
- `log`: the join, eligibility, contract, compared-periods (`eda`: the labels per group, and
  `missing_window` when the panel lacks a window period, T19), null-target, sampling (`training`)
  and collect logs, in order.
- `meta`: the hashes, the lineage, the candidates, the tags, the sampling record, `kinds`
  (feature → `numeric` / `categorical`, from the panel's Spark schema with the `features.kinds`
  overrides, `detect_kinds`: for `eda` every supported candidate, for the modelling frames each
  feature passed), for `training` the fold counts (`folds`, the table of `fold_counts`) and
  the collect estimate and measured size per frame (D-133); for `eda` also `unsupported` (column
  → type) and `snapshot_period` (the label); for `eda` and `training`, `population` (the D-088
  counts table of [`counts.population_counts`](#counts-passes-d-135), computed here since only
  the frames hold the panel). EDA's covers its compared periods; Training's covers the window's
  periods, on every client of the panel, before the client split and any sampling. Training's
  gate compares its
  `eligible_rows`, `known_target` and `positive_rows` per window period with the counts EDA
  stored in `eda.json` and refuses a panel that changed under an unchanged data definition; it
  compares `kinds` with the ledger's `kind` and fails loud on a changed type
  ([training](training.md#the-gate)). Target Factory's summary counts every row of the target
  source before eligibility; `population` counts the panel after the analysis filters (its
  labelled counts the eligible rows), so the two agree on the window periods' positive rows and
  events only where no analysis or modelling filter drops rows.

The sizing rule (D-135): the window's statistics are Spark aggregates and only their result
tables reach pandas, while the snapshot analysis runs on every client in pandas; Training
collects its train frame (sampled when declared), and Evaluation collects no frame (its capped
explanation sample is its own, D-141). The Mac's
100,000-client snapshot (about 0.2 GB in pandas, 0.4 GB at the conversion peak) stands for the
bank's full retail snapshot.

Whether the panel is read from the model input or built in memory, the frames are the same: the
saved table holds only the sources joined plus the target columns, and everything the config
derives from them (eligibility, the candidates, the contract checks, the split) is computed on
read by the same functions (D-131, the section below). The panel runs from the window's first
period to the spine's last and carries `target` wherever the forward window was complete; EDA's
`rows` keeps the label of the window periods only, by construction (above), not by discipline.

### Client folds (D-106, D-140)
Every cross-validation inside train (the search, the selection rules, the calibration's
out-of-fold predictions; [training](training.md), where FLAML gets the folds as a splitter
object) runs on one fold assignment, made in Spark on the train rows as trained, after
`training.sampling` and before the collect, so the balance holds on what the model sees; under
`negative_downsampling` every converting client stays and keeps its fold (`dataset/folds.py`).
A fold holds whole clients: every row of a client takes its fold, so no fold mixes a client's
rows (§4.11).
- **The dealing rule.** For a binary task the converting train clients (those with a positive
  row in the train frame) are put in the order of a salted hash of their id (the id breaks a
  tie) and dealt to the K folds in turn, so the folds' converting-client counts differ by at most
  one; every other client takes the salted hash cut into K. For regression every client takes
  the hash cut. The draw is the client split's hash of the id under the salt `fold_<dealing>`
  and `training.seed`, so it is independent of the split's draw (salt `split`) and the
  sampling's (`sample`, T20), two dealings differ and a rerun repeats. Only the converting
  clients are dealt, because dealing in turn needs one global order: cheap for a few thousand
  converting clients, a single-partition sort for millions of others.
- **K and the repeats.** `training.folds` (5) is K; `training.fold_repeats` (1) adds further
  dealings as the columns `cv_fold_2`, `cv_fold_3`, …, and every trial is judged on all of them;
  the calibration's out-of-fold predictions use the first ([training](training.md)). The column
  is `cv_fold`, apart from EDA's encoding folds (the counts cells' `fold`, below). A source
  column named `cv_fold` is read as `source_cv_fold`, like `target`; a feature or stratum named
  like a further dealing's column (`cv_fold_2`, …) fails loud, since those names depend on
  `training.fold_repeats`.
- **Counted and checked.** `fold_counts` counts each dealing's folds (the rows, the clients, the
  converting clients and the positive rows), and the frames keep the table in `meta["folds"]`.
  `check_folds` stops Training, naming each dealing and fold, on a fold with no train row (both
  tasks) and, for a binary task, on a fold with no positive row. Dealt folds leave the second
  possible only when the train frame holds fewer converting clients than folds; EDA's events
  warning, below 100 converting clients or 200 events, comes first ([EDA](eda.md)).
- **Why balanced.** At 100 converting clients a plain hash gives a fold anything from about 12 to
  28 of them; dealt, each holds 20, so the fold metric of a few events is steadier.
- **Train labels arrange train folds only** (§4.4): the frame dealt holds train rows alone, and
  the folds are used inside train only.

### Counts passes (D-135)
`dataset/counts.py` holds the Spark side of EDA's counts table: two passes over `Frames.rows`
that leave Spark only as result tables. EDA calls them and writes the tables; the statistics read
from them are [EDA](eda.md)'s (its statistics section). The functions:
- `compared_periods(cfg, available: list[date]) -> dict[str, list[date]]`: `window` (the
  available periods inside the observation window, by period index), `gap` (after the window and
  strictly before the validation period; empty without one) and `latest` (at most one: the
  latest available period when it lies after the validation period, or after the window when
  there is none); the validation period itself never appears. `build_frames` calls it on the
  periods the prepared panel holds, filters `rows` to these periods and logs the labels per group
  (`compared_periods` entry); a window period the panel lacks is absent and named in the entry's
  `missing_window` (T19). EDA records the groups in `eda.json`.
- `bin_edges(snapshot, kinds, bins: int | None) -> dict[str, np.ndarray | None]`: per numeric
  candidate, the interior edges `Bucketizer` splits on, taken from the non-null values of the
  collected snapshot's **eligible** rows (`eligible == 1`: the cells count eligible rows, so the
  mass points and the `2 / bins` guarantee are cut on them; [EDA](eda.md)) through the
  statistics package's `quantile_edges` (default 100 bins: the mass points, values holding at
  least `1 / bins` of the rows, as singleton bins, quantile edges over the remaining values; a
  numeric with at most `eda.bins` distinct values uses its values; `eda.bins: null` calls it
  with the number of distinct values, so every value is a bin; the rule and why: [EDA](eda.md),
  T25). Whenever 0 occurs among the values it is its own `= 0` singleton,
  mass point or not, since the zero share is read from that cell. A column without a non-null
  eligible snapshot value gets `None`: its rows fall in the null bin, and a value seen in a
  later period in one `all` bin.
- `window_levels(rows, categoricals, window_periods) -> tuple[dict[str, list[str]],
  list[str]]`: first, per categorical, the non-null levels seen in any window period as their
  bin labels, the most frequent first (ties by label), from one exploded pass ranked in Spark;
  the passes keep the first `LEVEL_CAP = 50` and pool the rest as `__other__`, a level unseen in
  the window is `__new__`, and null is always its own bin (it takes no place in the list). The
  pooled set has to be known to tell a pooled level from an unseen one, so the list holds every
  window level up to a ceiling, `POOLED_LEVEL_CAP = 10_000`. Second, the categoricals past that
  ceiling (an id-like string): each lists its kept levels only, and both passes count every
  other level of it as `__other__`, never `__new__`, since seen and unseen can't be told apart
  without the full list; EDA records the list in `eda.json` and Feature Checks shows their
  `new_levels` as "not available: more than 10,000 window levels" (decided up front, §1.8);
  `quality.max_levels` flags such a column anyway. A level is a string; a float NaN (a float
  column counted as categorical through `features.kinds`) is null (N2); a real level named like
  a reserved bin (`null`, `__other__`, `__new__`; `RESERVED_BINS`) is quoted in the list and
  in its bin (`'null'`), so every bin label is distinct. An empty `window_periods` fails loud,
  here and in both passes.
- `count_cells(rows, edges, levels, over_ceiling, target_edges, window_periods, spec) ->
  pd.DataFrame`: pass 1 (`levels` and `over_ceiling` are `window_levels`' pair). The label is
  read for the window periods only (belt and braces to `rows`, §4.4); passes with no feature
  fail loud. Every numeric with edges is bucketed by one `pyspark.ml.feature.Bucketizer` over
  all columns (`handleInvalid="keep"`: a NaN lands in the extra bucket and a null gives a null
  bucket, measured on 3.4.3; both are the null bin, N2), the values normalised with `+ 0.0`
  first, since Java orders `-0.0` below `0.0` and it would miss the `= 0` singleton (measured);
  every categorical is mapped to its level (a kept level at its frequency rank, `__other__`,
  `__new__`, null last; a NaN and the quoted reserved names as in `window_levels`); the target
  to `"0"` / `"1"` (`target_edges` None: a binary target, a 0 or 1 read as an int first; any
  other value makes the pass fail loud after the collect) or to the label of its bucket on
  `target_edges` (regression; the caller builds them with
  `TASK_SPECS[task]["target_bins"](known_targets, exact)` of `tasks.py`: 20 quantile bins with
  0 its own); then `explode(array(struct(feature, bin, bin_order, is_null)))` and one
  `groupBy(feature, period, bin, bin_order, is_null, target_bin).agg(count, sum(target))`, whose
  partial aggregation keeps the shuffle to cells, not rows. The numerics' `bin` labels join in
  pandas from `bin_labels` by bucket index; `period` is the label of `spec`.
- `count_lagged_cells(rows, edges, levels, over_ceiling, target_edges, window_periods, spec)
  -> pd.DataFrame`: pass 2. Over the window rows ordered by client (`Window.partitionBy("unit_id")`
  by period index), each feature's value one period back (`F.lag`), binned on the same edges and
  levels, counted against the current period's target as `lagged = true` cells. The lag is by
  period index and runs on `rows`, the eligible rows: the previous row counts only when its
  period index is the current one minus one, so a client with no eligible row in the previous
  period (eligible at t but not at t − 1) has a null lagged value (N11). The window's first
  period has no previous period in `rows`, so it gets no lagged cells, and a one-period window
  none at all (`count_lagged_cells` refuses it; `run_eda` skips the pass).
- `client_constant_shares(rows, features, window_periods) -> pd.DataFrame`: `min == max` per
  client and feature over the window periods: `feature, constant_share, clients` (the share of
  clients with at least two non-null values whose value never changes, and their count; a float
  NaN counts as null, N2, since Spark's `max` would read it as the largest value). A
  `groupBy(unit_id)` in chunks of `CONSTANT_CHUNK = 50` columns, one job each: one job over 139
  columns spilled 2.2 GB and filled the 2 GB heap in the plan's spike, so the cost grows as one
  window scan per 50 columns (six at 300 bank columns).
- `population_counts(panel, cfg, periods) -> pd.DataFrame`: the D-088 counts per compared period
  (the labelled counts inside the window only, null elsewhere) on the full population, before any
  sample: `period` (label), `rows` after the analysis filters, `eligible_rows`, `known_target`,
  `positive_rows`, `positive_events` (distinct units with a positive label), `non_event_units`;
  positive is a non-zero label, for a flag and an amount alike. The unit counts are plain counts:
  one row per unit and period (`read_keyed_source` refuses a repeated key), so within a period a row
  is a unit; the labelled counts are set to null in pandas outside the window. The labelled counts
  are nullable integers (`Int64`). `build_frames` computes it as `Frames.meta["population"]` for
  `eda` (the compared periods) and `training` (the window's periods); EDA puts it in `eda.json`,
  where the trap acceptance test reads it and Training's count check compares its own with it.
  A row whose target is null (the forward window not matured, or the
  client gone before it closed) is in the eligible counts and out of every labelled statistic; the
  gap and latest periods are label-free by construction (N10 of the M2.2 record; D-131, D-030).
- `estimate_cells(rows, kinds, window_periods) -> int`: the cell count of both passes with
  `eda.bins: null`, from `approx_count_distinct` per candidate and for the target (a numeric's
  distinct values, a categorical's capped at `LEVEL_CAP` plus the pooled bins, each plus the
  null bin, times the target's distinct values, times the periods of pass 1 plus the window
  periods of pass 2, a categorical's window periods once per `ENCODING_FOLDS` fold); above `MAX_CELLS = 50_000_000` it fails loud naming `eda.bins`, so
  the template's "refused above 50 million cells" is about the cells written. EDA calls it
  with `eda.bins: null` only: with bins set the cells are bounded, and it is one more full
  scan of `rows`.

The counts table's columns are `feature, period, lagged, fold, bin, bin_order, is_null,
target_bin, n, sum_y, sum_y2` (`CELL_COLUMNS`), one row per cell; `fold` is a categorical's client fold
(`pmod(xxhash64(unit_id), ENCODING_FOLDS)`, 5 folds, the same in every run; null for a numeric),
which EDA's cross-fitted level encoding needs, set on the window's cells only (null in the gap
and latest periods); `period` is the period's label, `bin` the
`bin_labels` text, a level (a reserved name or a blank level quoted) or `null`, `bin_order` the bucket index or
the level's rank (the null bin last), `target_bin` a string or null, `sum_y` the target's sum
and `sum_y2` its sum of squares (a regression mean's interval per period), both null where no
label. The passes use Spark SQL
functions and JVM transformers (`Bucketizer`) only, never a pandas UDF: the legacy crunch never
ran Python on the executors, so nothing else is proven inside the bank (bank parity; the passes'
runtime on real sizes is unverified; on the Mac 15–18 s for the six-month canonical window). A
test asserts that no label outside the window and no validation-period row reaches the passes,
and that `eda.bins: null` gives the exact values.

## Sources and joins (D-129)
- `data.sources.features` is an ordered list; the first source is the **governing spine**
  and the others are left-joined to it on the keys. `data.sources.targets` is one source,
  left-joined, contributing only the target; when it is omitted the target is a column of a
  feature source.
  A source listed twice is refused.
- **Key names.** The spine's key columns are named by `data.keys`. Another source (a joined
  feature source or the target source) whose keys are named otherwise is listed as
  `{source: <name>, keys: {unit_id: <column>, period: <column>}}`; a key left out falls back to
  `data.keys`. The spine is always a plain name, since its names are `data.keys`.
  A target source that is also a feature source is keyed exactly as its feature entry: the same
  rows under another period column would shift the target against the features (§4.1). In a
  source with its own key names, a column named like the spine's key columns (`client_id`,
  `snapshot_month`) is read as `source_<name>` and printed: a second id or date. The join entry
  of such a source records the key columns it was read with (`keys`). A plain name dumps as a plain string, so the hashes of a config without own key names don't
  move. An entry is hashed as written: `{unit_id: X}` and `{unit_id: X, period: <data.keys'
  period>}` load the same source but are two data definitions, so write only the keys that
  differ. A field added to a source entry later moves every entry config's hash, so it bumps
  `HASH_VERSION` (D-088).
- The keys are renamed to `unit_id` and `period` at load (`sources.KEYS`), and
  `unit_id` is cast to string, so an upstream change of the id column's type cannot move every
  client's split (the hash draw is over the column's bytes, T22); the source's raw id type goes
  into its log as `id_type`. A non-key source column named `unit_id` or `period` would clash
  with the renamed keys, so the reader reads it as `source_unit_id` / `source_period`, prints it
  and records it in the source log's `renamed`. A source column named like one the dataset adds
  (`sources.HELPER_COLUMNS`: `target`, `split`, `eligible`, `part`, `cv_fold`) keeps its name at the reader, so the
  target spec names an upstream column as the data scientist knows it (`data.target.column:
  target` works); the read side renames whatever of them remains ([model
  input](#model-input-d-131)). One helper, `sources.rename_reserved`, makes the `source_<name>`
  in both places, and a `source_<name>` that is already a column fails loud naming both.
- On reading, each source's period column moves to the period's end for `time.period` (a month
  to its last day, a week to its Sunday, a day stays), the framework's one period convention, so
  a source tagged on the first day joins one tagged on the last. A period column that is not a
  date or timestamp fails loud naming its type (a format setting waits for a real source that
  needs one). The join log says how each source tagged its periods (`period start`, `period
  end`, `first and last days` or `other days`; D-129). Every source is read this way through `read_keyed_source`
  (`sources.py`, built with Target Factory), which also refuses a null unit id and a repeated key.
- Duplicate keys in any source fail loud, naming the source and a few keys; the check runs after
  the period move, so a source carrying both tags for one period fails it. When the source's
  periods are tagged on other days, the message adds that it probably holds a finer period than
  `time.period` (weekly rows on a monthly spine) to aggregate upstream. A non-key column present
  in two feature sources fails loud, compared ignoring case as Spark does (`Income` and
  `income` clash); it is renamed upstream.
- A joined feature source needs no full coverage: clients or periods it lacks get nulls in its
  columns from the left join (the EDS). The periods it lacks, from the window's
  first to the latest validation period, are printed by name and kept in its join entry
  (`missing_periods`), so a missing validation period never shifts validation silently against
  test (ML audit). The join prints, per source, the share of spine rows it matches,
  and the join log keeps its matched rows per period (EDA's "Sources per period" reads them).
  Every join entry, every role's, lists the source's non-key columns as read (`columns`, after
  `renamed`), and copies from the source's log, only when present, `renamed`, `keys`,
  `missing_periods` and `nan_as_null` (a target source's count of NaN read as null in its
  target column, [target factory](target_factory.md#interface)); `build_frames` maps each
  candidate and lineage column to its source from them (`meta["column_sources"]`, the ledger's `source`; the feature sources first, so a column is a
  target source's only when no feature source has it). A candidate in no entry fails loud; a
  lineage column of an upstream target may have none. A feature source that matches no spine row at all is refused, naming the source and
  both raw id types: the ids are compared as strings, so an empty match means two id systems,
  never a type mismatch.
- Periods run from `observation_window.first` (the earliest, when several configs share a model
  input) to the spine's last period. One function, `check_periods_covered` (`sources.py`),
  checks that a source has every period a caller needs, naming the missing ones by label: the
  spine every period from the window's first to the validation period (a gap would drop a
  period of rows quietly, and the validation period must exist to be scored), the target source
  every period to the validation period + `w` ([target factory](target_factory.md)).

## Model input (D-131)
One saved table per name (`data.model_input`, a logical name the environment file maps to a path
or table), for one or several use cases of one entity that share the feature sources,
`data.keys` and `time.period`; their names must differ ignoring case (Spark compares column
names that way), and a target column uses the name's lower-case form, `target_cc_acquisition`. A source column named
like one the framework adds is matched ignoring case too (`Target` is read as `source_Target`).
The examples: `cc_acquisition` and `td_acquisition` share `retail_acquisition_input`, and the
Target Factory notebook saves both in one table. It holds the **sources joined plus one target column per use case, nothing
else**: the governing spine's rows from the earliest observation window's first period to the
spine's last, every column of every feature source, and `target_<use_case>` per use case (every
period Target Factory could build it: wherever the forward window is complete, so the gap periods
and the periods after the validation period are labelled too, as an upstream target would be;
null only at the panel edge, for leavers and across gaps). Everything config-driven after the
join is **derived on read** from the reader's config, deterministic SQL and a hash draw
recomputed exactly: eligibility (the analysis filters, the modelling tags, `eligible`), the
candidates, the contract checks and the client split. A single config is the one-element list:
one shape, whether one use case or several share the table.

In the same folder, `_model_input.json` (sidecar schema 4) holds `schema_version`, the framework
version and when it was built, the entity, the name, the use cases in order, the shared
definition (`hash_version`, the feature sources, the keys, the period, the periods covered as
labels), per use case its target column, target-spec hash, lineage, target source, observation
window, target window, validation period, the target source's last period (`target_last`),
whether the target is read from an upstream column (`upstream`) and the share of the target
source's rows in the window with a complete target window, before eligibility, that held a
null (`null_in_window_share`), the columns and the join log. It is keyed by the shared sources,
keys and period plus each use case's target-spec hash, never by the data-definition hash (D-088).
One function, `panel.join_definition`, writes that shared definition: the sidecar spreads it, and
both the build's check that the configs share it and the reader's check compare it.
The path may carry a scheme (`hdfs://`, `file://`): Spark reads and writes the table through
`spark_path`, and the sidecar is written and read through the transport, never `pathlib` (T2,
D-144; [environment](environment.md#the-contract-of-m24-keys-paths-transport)). The sidecar is
therefore read through a Spark session also where no table is read: recording a feature decision,
or a `set` on a field that holds column names, on a config that names a model input starts or
reuses one (`saved_candidates`), saved or not.
- `save_model_input(cfgs)` writes it, for one config or a list, from the Target Factory notebook
  or `run a.yml b.yml --stages target_factory`. Saving freezes each config's data part (sources,
  keys, period, target spec, target window; D-125). The folder is rewritten whole, so a save
  without a use case the saved sidecar lists is refused before anything is written, naming it:
  save with every config that shares the table, or remove the folder when a use case leaves it.
- The read side (`prepare_panel`, on the saved table and in memory alike), where the dataset adds
  its own `target`, `split` and `eligible`, in order:
  1. drops the other use cases' target columns and their **upstream** target columns (a use case
     with `rule: null`), forward-looking, never candidates, by construction;
  2. drops the use case's **own upstream target column** too: its values are exactly
     `target`'s and it is the label, so it is never a candidate and no eligibility condition can
     name it. An upstream label (own or another's) is dropped only when its target source is
     one of the feature sources, so the label itself is in the panel; with a separate
     `data.sources.targets`, a spine column of the same name is an ordinary column (still kept out
     of the candidates by the lineage, by name). The drops are printed and logged as one
     `drop` entry, each column with its reason;
  3. reads any remaining source column named `target`, `split`, `eligible`, `part` or `cv_fold` as
     `source_<name>`, printed and logged as one `rename` entry (for `target`, the printout adds
     "if it is a label, list it in data.target.lineage"); the lineage follows the renames, so a
     built target over a column named `target` keeps it excluded as `source_target`;
  4. keeps its own `target_<use_case>` as `target`.

  After the join a data scientist names a renamed column `source_<name>` everywhere: eligibility
  SQL, candidate patterns, strata, decisions. The saved table itself is the sources joined: a
  `target`, `split`, `eligible`, `part` or `cv_fold` column keeps its name there. One pure function,
  `panel.read_side_columns`, owns this plan, for `prepare_panel`, `saved_candidates` and
  `save_model_input` alike: the save runs it for every config before writing, so a clash (a
  `target` beside a `source_target`) fails at save, not at every later read. A name the
  framework uses is refused where a data scientist would mean the source's column: in
  `data.target.column` or `lineage` a key name (`unit_id`, `period`), in `features.excluded`,
  `kept` or `held` a key or helper name; each message names the `source_<name>` to write. A
  `data.target.lineage` entry that names no column of the feature sources or the target source
  is refused too (`panel._check_lineage_names`, ignoring case).
- A reader is refused, naming `save_model_input`, on: no table or
  sidecar; another schema or hash version; another entity than the config's (also refused
  before a save overwrites the table: two entities never share a model input, D-034); other
  feature sources, keys or period; a use case the
  table lacks; another target-spec hash for its use case; periods that don't cover
  `observation_window.first … validation_period`; a `validation_period + target_window` that
  reaches beyond the saved target source's last period (`target_last`), since a later
  validation period would leave the validation rows or a window period unlabelled. A changed
  eligibility, observation window, split or candidate list is **not** refused: that is the
  point, the table outlives those choices, and a new config with one of them changed reruns EDA
  onwards on the same table. Two configs on one table get independent client splits, each from
  its own `data.split`; nothing downstream assumes they match. Without the field the same
  frames are built in memory, with the same logs. Once it is saved, its candidate list is what
  the names a person types are checked against ([config](config.md#phase-2-requirements),
  requirement 7).
- No separate targets table: the model input carries the targets. Labels for scored periods
  (M4) build their own.
- Another use case's label is dropped on read only when that use case shares the model input.
  Built alone, a backward-looking event flag of another use case ("took a term deposit this
  period") is an ordinary candidate; a forward-looking column is excluded by the DS's
  `features.candidates.exclude`, whose template comment asks for every column that looks
  forward from the period (§4.1; [config](config.md)).
- Inference reads the **sources**, never the model input, and applies the model's own
  eligibility, both lists, to the inference period (§4.9): it scores the eligible units
  (`build_scoring_rows`, [interface](#interface)).

## Phase 2 requirements
1. Eligibility (two ordered lists of config steps, `analysis` then `modelling`, each step a
   `define` or a `filter` in Spark SQL, D-129) is applied identically to every period of
   train/test, validation and inference (§4.9), on read from the model input as in memory, and
   by the same code: the scoring rows join the sources and apply the read side and eligibility
   through the modelling panel's own functions (`join_feature_sources`, `apply_read_side`,
   `apply_eligibility`), never a second implementation. An
   analysis filter drops its rows and logs rows in → out per period with its reason; a modelling
   filter keeps its rows, adds a 0/1 column named after the step (1 = the row passes) and logs
   how many it tagged 1 per period; `eligible` is 1 where every modelling filter passes, and the
   contract checks, Feature Checks, Training, Evaluation and Inference use those rows only. A
   `define` may sit in either list, adds a named boolean column for the steps after it and is
   dropped before the candidates are resolved; a null condition counts as false. Step names are
   unique across both lists; a step named like a source column, or like one the dataset adds
   (`sources.HELPER_COLUMNS`), fails loud. A condition may reference the sources' columns
   (a renamed one as `source_<name>`) and earlier define names only: the keys, `target`,
   `split`, `eligible`, `part`, `cv_fold` and another filter's tag are refused, and so are a comment, a star in a call, a
   subquery, a window function, a function whose value depends on the run (`rand`,
   `current_date`, `current_user`, …) and a date relative to today (`date'today'`), which would
   change the population between two reads of the model input, since eligibility
   SQL is a leakage surface outside the screens. The use case's own upstream target column is
   gone by then: it is the label, dropped on the read side. The log counts, per period, the
   rows whose condition was null.
2. Keep every eligible unit-period row in the window. Report both **positive rows** and
   **positive events**, because one conversion is positive in up to `w` consecutive periods.
   Every rule that uses a count of positives as evidence (minimum support per stratum, standard
   errors, the AUC floor, per-period statistics) counts events, and bootstraps and CV folds
   resample clients (D-082). The model itself keeps every row: correlated rows cost variance,
   not bias (below).
3. Split train/test by client (§4.11): a client goes to `test` when its draw is below
   `test_share`, the draw being a number in [0, 1) hashed from `unit_id` with the salt `'split'`
   and `data.split.seed` (`pmod(xxhash64(…), 10⁶) / 10⁶`, Interface); `test_share` is 0.3 at
   both levels (D-091), and the assignment is stable across periods, reruns and machines (across
   machines unverified; Spark's own XXH64 is expected to match); `unit_id` is a string by the
   time it is hashed, so the draw survives an upstream change of the id's type (T22). Checked
   on 100,000 structured ids (segment digits, an age block and a counter, nothing random): the
   test share, each segment's and block's deviation, the autocorrelation along the counter and
   a chi-square over 100 bins all sit where a random draw's would. Like any random split it
   does not stratify (a 500-client segment gets 30% ± 4 points) and does not know dependent
   clients: a household with two ids needs the household as `unit_id`. The
   sampling draws carry the salt `'sample'` instead, so equal seeds never make the sample a
   slice of the split (T20). Every
   cross-validation inside train (the search, the selection rules, the calibration step's
   out-of-fold predictions) runs on the [client folds](#client-folds-d-106-d-140), so no fold
   mixes a client's rows ([training](training.md), D-094, D-106). EDA uses every client of its snapshot after the analysis filters and every eligible
   client of the compared periods in its counts passes, labels included in the window only, and
   Feature Checks reads EDA's artifacts; the split applies from Training on, where fitting,
   automated selection, calibration and every choice use train-split clients only (D-030).
4. Validation is the OOT period, scored by models trained on train only. It never informs
   selection or tuning (§4.4).
5. **The collect printout** (D-133). Prune columns and rows, and sample where the config
   declares it, in Spark before collecting. Before a frame leaves Spark the dataset counts its
   rows exactly, measures bytes per row on a 10,000-row sample (`memory_usage(deep=True)`), doubles the product for the
   conversion peak, and prints rows, columns and the estimate, in a notebook and from a function
   call alike. Above `collect_budget_gb` from the environment file the printout becomes a
   **callout** that names the budget, worded for the frame (the budget is the environment's, so
   it is named only there). For the train frame: declare
   `training.sampling` (`negative_downsampling` for rare binary targets, `client_sample` for
   common targets and regression) or raise the budget and the Spark settings
   (`spark.driver.maxResultSize`, which caps the Arrow collect, and the driver memory). For the
   snapshot: raise the budget and the Spark settings, or pick a smaller `eda.snapshot` population
   through eligibility (which changes the data-definition hash and reruns EDA); the framework never samples the analysis population (D-135), since a sample defeats some of
   EDA's views. The collect proceeds; there is no fail-loud on the budget, since inside the bank one simply raises the
   Spark settings. The estimate and the measured size both go into `meta`, so every run checks the
   estimate. The adapter does not derive `maxResultSize` from the budget.
6. Sampling happens only when the config declares it (`training.sampling`): a person's choice,
   made for a rare target or for the collect budget alike; the framework never samples on its own
   (D-117). It is train-only, recorded with the true (unsampled train) and the sampled rate, and
   happens after the client split. The options, with when-to-use guidance (guidance, not
   automatic triggers):
   - **`negative_downsampling`.** Suits rare binary targets. Keeps every positive row and the
     negatives whose draw (on `unit_id, period`, salt `'sample'`) is below `keep_fraction`, one
     keep fraction for the whole window, without stratifying by period: periods are large,
     similar slices, and one fraction keeps one prior-shift offset valid for every period
     (D-117). The offset corrects the class balance.
   - **`client_sample`.** Suits common targets and regression. Keeps all rows of the clients
     whose draw (on `unit_id`, salt `'sample'`) is below `share`. The offset comes out ≈ 0.
   - **no sampling,** whenever the config declares none.

   Outcome-stratified client sampling with weights, downsampling low-value rows and smarter
   downsampling in general come later (D-117).

   Whatever the option, the prior-shift offset uses the effective training rate (D-049): in
   Phase 2, with no sample weights, the sampled rate; once weights arrive, the weighted rate, since
   the unweighted rate would correct twice.
7. **No sample weights in Phase 2** (D-117). They arrive with outcome-stratified sampling, together
   with the per-task spec's list of statistics that must take them.
8. **Denominators** (D-098): the "true population" is the eligible rows regardless of label (the
   drift reference and the contract band use it); the prior-shift true rate comes from the
   unsampled train split, never train plus test; the null-label share (clients who leave inside
   the target window, panel-edge rows) is reported per period and per scoring batch;
   probabilities are conditional on staying through the target window.
9. **Contract checks** on the eligible population before any sampling (§4.8), run on every read
   of the model input as on an in-memory build: three shared checks and the task's own from the
   per-task spec (D-050); a failure raises with the numbers. Shared: every window period and the
   validation period has eligible rows, a unique `(unit_id, period)`, and the **null callout**,
   never a stop: the share of the target source's rows in the window with a complete target
   window, **before eligibility**, that held a null in the target column, a NaN read as null
   included (the log entry names that `population`), computed by Target Factory and stored per use case in the model input's
   sidecar (no `null_in_window` column reaches the panel) and, above 0, a callout starting "x%
   of the target source's rows in the window with a complete target window (before
   eligibility) had a null in …": a null never counts as an event, so the nulls may hide
   negatives, which the modelling frames drop; a source that
   codes a value as null (0 for a non-holder) fills it upstream, the framework does not. Binary:
   both classes present, and the window's pooled positive rate at or below `data.rate_band.max`
   (0.5 in the example; no floor), reported per period. Regression: a finite, non-constant
   target.
10. No refit frames in the sandpit in Phase 2 (D-052): the production retrain builds its frames on
    the same data definition: same window, same clients; only the inference period moves (D-088).
    Frames on moved or extended data (later periods, all clients, a longer window) come later
    (D-052).

## Downstream effects of the window

| Area | Effect |
|---|---|
| EDA | Snapshot views on every client of one window period after the analysis filters, labels included (D-030); the window's statistics, the lag and the client-constant shares as Spark aggregates over the eligible rows of the compared periods, the label kept in the window only (D-135); base rate per period (population level, for seasonality) over the window periods only, because later periods' target windows overlap the validation period's (D-030) |
| Feature Checks | Reads EDA's artifacts only, every eligible client, labels included in the window (D-030); stability across the window's periods; label-free PSI between named periods (the window's first and last; the window's last and the latest), never `v`; the periods compared are recorded in its stage `run` entry (D-088, D-135) |
| Training | The train split only, after Feature Checks (D-030); the client folds, balanced on converting clients for a binary task, for the search, the selection and the calibration's out-of-fold predictions (D-106, D-140); the collect printout and declared sampling |
| Calibration | Prior shift from the effective training rate (the sampled rate in Phase 2, D-049) to the unsampled train split's true rate (D-098); per-period base rates reported (seasonality); optional general calibration step out-of-fold inside train (D-049) |
| Evaluation | Test (unseen clients, same periods) vs validation (OOT), scored on one frame and aggregated in Spark, never collected whole (D-141): for a run nothing was picked on, the gap separates overfitting from decay over time, apart from the cost of EDA and Feature Checks on every client (D-030); a sweep's winner states that its gap mixes overfitting with selection (D-083). Also: validation on test clients only (unseen clients and an unseen period) |
| Inference | Unchanged: one period at a time, from the sources, never the model input (D-131) |
| Monitoring | Drift baselines = the drift reference Evaluation writes per run, computed on the true population, not the sample (D-054) |
| Synthetic data | 24 months, so window + validation + inference + label maturation all fit |

## Design analysis (questions raised in review)

### Why train in pandas, and when that stops being enough
- Every engine in scope (FLAML, LightGBM, XGBoost, CatBoost, scikit-learn) trains in memory on one
  machine, and so do the explainers and the calibration. Spark's job is to prune and sample before
  anything is collected.
- For rare binary targets this costs little. Almost all the information sits in the positives, and
  once every positive is kept, negatives beyond a few tens per positive add little (the
  case-control sampling argument). Example: 24M client-months at 0.1% positives is ~24k positive
  rows; 20 negatives per positive gives ~500k rows, which fits comfortably.
- It stops being enough when:
  - (a) the target is common or continuous, so there is no minority class to keep whole;
  - (b) the grain gets finer: weekly data has ~4.3× the rows of monthly, and consecutive weeks are
    even more correlated, so the real information grows much more slowly than the row count;
  - (c) the feature set is very wide (~400 columns).

  The collect printout measures the frame (D-133); the engine builds its own structures on top,
  roughly 2–4× the frame at peak.
- Responses, in this order:
  1. Prune features first (Feature Checks).
  2. Sample clients rather than rows.
  3. Keep the training grain as coarse as the use case allows (`time.period`, monthly where it
     can be) and aggregate finer or transactional data to it upstream. Modelling raw
     transactions is a different problem (sequence models) and outside the panel family.
  4. Only then, a Spark-native engine (e.g. XGBoost's PySpark estimator) as another entry behind
     the model interface. Unverified on the bank cluster and not built in Phase 2.
- Scoring has no such ceiling: Evaluation and inference score through one path, in Spark executors or, in driver mode, on the driver in chunks (D-141, D-144; [environment](environment.md)).
- **To tell whether sampling costs accuracy,** run a learning-curve check: train on 25 / 50 / 100%
  of the sampled rows and score the same test split. If the curve is still rising, raise the
  budget or change the sampling. The choice is made on test, never on the validation period
  (D-083).

### Is downsampling safe when a client's rows are correlated?
- Random negative sampling (independent of the features, within each class) is unbiased. It keeps
  each class's feature distribution and only shifts the class balance, which the prior-shift offset
  undoes. Correlation between a client's rows doesn't bias it. The rows simply carry less independent
  information than their count suggests, so dropping some costs less than it looks.
- **Converting clients** matter. A client who converts in period `m` is positive at observation
  periods `m−w … m−1` and negative before, with nearly identical features at `m−w−1` and `m−w`. Those
  pre-conversion negatives are the most informative negatives, and random row sampling keeps only a
  fraction of them.
  - That is lost variance, not bias.
  - It is mostly about timing, which is inherently hard to learn. Regularisation stops the model
    from memorising individual clients, and the test split on unseen clients shows when it does
    (FLAML's trial selection is grouped by client too, D-106).
- **What would bias the model:** sampling based on a client's outcomes across periods (e.g. keep every
  converting client's full history plus a sample of the rest) *without weights*. With
  inverse-probability weights it is unbiased again; that option comes later (D-117).
- **Two practical traps:**
  - Sample *after* assigning clients to train/test, so no client straddles both.
  - Use one keep fraction for the whole window, so the window's period mix isn't distorted and
    one prior-shift offset holds for every period (D-117).
- Phase 2 (D-117): sampling only when the config declares it; `negative_downsampling` suits rare
  binary targets, `client_sample` common targets and regression. A check against the synthetic
  oracle (reliability curves) is planned to show whether the downsampling offset brings scores
  back to the true level ([training](training.md) Open questions); comparing every option against
  the oracle comes later.
- The LDS dislikes sampling because it distorts distributions, so Phase 2 samples only when the
  config declares it (D-117).

### Does a multi-period window actually beat a single period?
This is answered by a **window ablation**, a nice to have in M4, not a Phase 2 requirement
(OD-17):
- Train the same config with windows of 1, 3, 6… periods, all ending in the same period. Keep
  everything else fixed (eligibility, candidates, budget, seeds, sampling rule), and score all of
  them on the identical validation period.
- Compare them with a **paired bootstrap** over validation clients (mechanics owned by
  [evaluation](evaluation.md)).
- **Separate volume from variety.** Add a k-period run subsampled to the single period's row
  count. If it still wins, the gain comes from variety across periods (robustness to
  period-specific conditions), not just from more rows.
- **Show period-to-period luck.** Train single-period models on each period of the window and
  score them on the same validation period.
- No second validation period: it would push the training window further into the past (D-083).
  The choice weighs train and test metrics, e.g. the test metric penalised by the train–test gap;
  the validation period is reported for every variant and never chooses (D-083).
- The mechanism (vary one config field, compare on a fixed validation set) is also the bounded-axis
  loop the original roadmap planned for the LLM branch. It is built once in Phase 2 as an
  experiment-sweep function (name to be decided; see [run modes](run_modes.md)); the LLM drives it
  later. This section owns the ablation design. A sweep that *picks* a window for a use case picks
  the same way: on train and test, never on validation (D-083).

## Design constraints
- Spark does every row and column reduction. `toPandas` runs only on the pruned frame (sampled
  where the config declares it) and on the counts passes' result tables, never on the window
  (`CLAUDE.md` §5; a full-width `toPandas` was the crunch's main OOM risk, see
  `docs/context/environment.md`), and never without the collect printout (D-133).
- One function builds each frame from the config; stages never assemble their own.
- The framework never samples on its own (D-117).

## Interface
The items marked "M2.3" are the folds, Training's train frame and Evaluation's `rows`.
Package: `core_modelling/dataset/` (`panel.py`, `eligibility.py`, `split.py`,
`folds.py`, `contract.py`, `frames.py`, `counts.py`, `model_input.py`, `scoring_rows.py`); the keys and the helper columns are `sources.py`'s;
the contract checks' task-specific functions sit in the per-task spec (`tasks.py`, D-050). The
dataset writes no artifact under `roots.data`: the model input goes where the environment's
source entry for `data.model_input` points, and EDA writes the counts tables under
`<roots.data>/<use_case>/04_feature/<ddh>/eda/tables/`, with no entity segment, since the root
is the environment file's entity's area and the data-definition hash carries the entity
(D-136; [EDA](eda.md)).
- `build_frames(cfg, env, spark, stage: str, features: list[str] | None = None, carry:
  list[str] | None = None) -> Frames` (public, D-024; `carry` is `evaluation`'s only and any
  other stage with it fails): `stage` is `eda` (`snapshot` collected, `rows` left in Spark), `training`
  (train, with its folds, collected) or `evaluation` (`rows`: test and validation, left in Spark;
  M2.3), the `STAGE_PARTS` dict; anything else fails naming the three. Before the panel is built: `training` / `evaluation` with a null
  `time.validation_period` (an EDA-only config) fail, so do they without `features`, with an empty
  list or with a repeated name (naming `resolve_features(ledger, resolved)`), `training` with a
  feature the resolved config holds or excludes, and `eda` with `features`. Once the panel is
  prepared, a name in `features` that is no candidate fails naming it, so does a feature or
  stratum named like a further dealing's fold column (`cv_fold_2`, …) and, for `evaluation`, a
  stratum that is no candidate; `eda` with no supported candidate or no row of the snapshot
  period fails before the collect. With `data.model_input` set the panel is the saved
  model input read through `read_model_input` (checked, below), else it is built in memory
  (`panel.build_panel`); either way the derived part is `prepare_panel`: `apply_eligibility` → the
  candidates → `check_contract` → `assign_split`; `target` stays wherever Target Factory could build
  it. The snapshot is every row of the `eda.snapshot` period after the analysis filters, the lineage
  and unsupported columns (`detect_kinds` over the Spark schema) dropped before the collect; `rows`
  is the eligible rows of `counts.compared_periods` with the keys, the supported candidates and
  `target`, null outside the window. `train` is the eligible window rows with a known target and
  Evaluation's `rows` its test part's eligible rows, null targets included, plus the validation
  period's with a known target (`NULL_TARGETS`), the null-target share per period logged and
  printed. For `training` (M2.3): the window's train-split rows pruned to the keys,
  `features`, `target` and `split`, sampled when declared (`sample_train`), then the fold columns
  of `assign_folds` on the rows as sampled; `fold_counts` goes into `meta["folds"]` and
  `check_folds` runs on it before the frame leaves Spark through `collect_frame`. For
  `evaluation` (M2.3): the window's test-split rows, null targets included, with `part =
  "test"`, then every eligible row of the validation period with a known target, both splits,
  with `part = "validation"`, selected as `unit_id,
  period, part`, `features`, the strata variables and then the `carry` columns not among them
  (each once), `target`, `split`, returned as `rows`, uncollected; no modelling tag (every row
  is eligible). The same eligibility as Training's frame; `meta` gains `eligible_rows`.
- `@dataclass Frames(snapshot, rows, train, log, meta)`, in that order (M2.3: no `test` or
  `validation` field): `snapshot` and `train` are pandas frames and `rows` a Spark `DataFrame`
  (EDA's compared periods for `eda`, test and validation for `evaluation`), each `None` when the
  stage didn't ask for it; the frames carry `unit_id` (a string) and `period` (a date, the
  period's last day). After them the snapshot holds the supported candidates, the modelling tags,
  `eligible`, `target` and `split`; train holds the `features` passed, `target`, `split` and the
  fold columns; Evaluation's `rows` `part`, the `features` passed, the strata and `carry`
  columns not among them, `target` and `split`. `period` stays a date; the counts tables and
  the log carry the period's label instead (`spec.label`). A future frame goes last, since the
  fields are positional. `log` is the list of entries in order, each with a fixed `step`: `join`
  (one per source: the spine's rows per
  period, or the rows a source matched per period and the share; its non-key `columns`, every
  role's; plus, per target column, the
  null share with its `population`: the target source's rows in the window with a complete
  target window, before eligibility), `rename` (one per source column read as `source_<name>`
  on the read side), `eligibility` (one per filter: its `name`,
  `kind` (`analysis` / `modelling`), the reason, rows per period, the rows whose condition was
  null and the rows out or tagged 1), `contract` (one per check), then for `eda`
  `compared_periods` (`window`, `gap`, `latest` as labels, `missing_window` when any) and for
  the modelling frames `null_target` (the window's periods, plus `v` for `evaluation`) and, for
  `training`, `sampling`, and one `collect` per collected frame (`frame`: `snapshot`, `train`;
  Evaluation's `rows` writes none). Per-period values are
  dicts keyed by the period's label (`2025-06`, `2025-W23` or `2025-06-15`, by `time.period`),
  built by `periods.label_by_period(rows, field, spec)` and `periods.period_labels(first, last,
  spec)`, the two functions every log entry uses.
  `meta`: the data-definition and target-spec hashes with `hash_version`, the lineage, the
  candidates, the tags, `column_sources` (column → source, every stage), the kinds, for `eda`
  the unsupported columns and the snapshot period, for `eda` and `training` the population counts
  ([Frames](#frames-d-030-d-131-d-135)), the sampling record and the collect entries.
- `save_model_input(cfgs: UseCaseConfig | list[UseCaseConfig], env, spark) -> str`
  (public, `model_input.py`): one config is the one-element list, an empty list is refused;
  the panel of `load_panel` (the sources joined plus the target columns) written to the path
  the environment file maps for `data.model_input` (a parquet source; the path may carry a
  scheme and goes through `spark_path`), partitioned by `period`, the folder rewritten whole (the write pins Spark's static partition
  overwrite, whatever the session's mode) so a rerun never leaves periods or the sidecar of an
  earlier definition behind, with `_model_input.json` in the same folder, written through the
  transport (`schema_version`,
  `framework_version`, `built_at`, `entity`, `model_input`, `use_cases` in order, the meta of
  `load_panel`, `columns`, `log`: the join log). The file's name starts with `_` so Spark's
  listing skips it, and never with `_metadata`, which Spark reads as a parquet summary (T21).
  Prints the path and returns it. `MODEL_INPUT_SCHEMA_VERSION` (4) is bumped when a key a reader needs, a column's meaning or
  the split's draw changes, so an older table is refused by name; an optional log key whose
  absence means what every older table holds (`nan_as_null`) does not move it; until release 1.0 the migration of a model
  input is its rebuild from the sources, which `read_model_input_metadata` asks for, and
  `record_decision` refuses feature decisions until it is rebuilt (the artifact inventory in
  [architecture](../architecture.md#artifact-inventory)).
- `sources.py`: `KEYS = ["unit_id", "period"]` and `HELPER_COLUMNS = ["target", "split",
  "eligible", "part", "cv_fold"]`; `rename_reserved(columns, reserved, where)` gives each of `columns` in
  `reserved` the name `source_<name>`, failing loud naming both when `source_<name>` is already
  among `columns` (`where` places the clash in the message); `read_keyed_source` names the keys
  and reads a non-key column named `unit_id` or `period` through it, printed and in the log's
  `renamed`, and leaves the `HELPER_COLUMNS` as they are ([target
  factory](target_factory.md)).
- `panel.py`: `target_column(use_case) -> str` (`target_<use_case>`).
  `join_definition(cfg) -> dict`, the definition the panel is joined from as the sidecar
  records it (`sources` with the feature sources, `keys`, `period`).
  `read_side_columns(columns, targets, use_case, features) -> tuple[dict[str, str], dict[str, str],
  list[str], list[str]]`, pure, the read-side plan ([model input](#model-input-d-131)): the columns
  dropped with their reason (`DROP_REASONS`: every use case's target column but the own one; every
  upstream label, the own one included, when its target source is among `features`), the renames, in
  order (a remaining `target`, `split`, `eligible`, `part` or `cv_fold` → `source_<name>` through `rename_reserved`;
  then `target_<use_case>` → `target`), the columns as read and the own lineage under its read
  names.
  Four functions the modelling panel shares with the scoring rows:
  `join_feature_sources(cfg, env, spark) -> tuple[DataFrame, list[JoinedSource]]`, the
  config's feature sources joined lazily, one row per spine row over every period the spine
  holds: the spine's columns, then each other feature source left-joined on the keys with its
  `_from_<source>` marker column (True where it matched), every source through
  `read_keyed_source`, and the joined sources in order, the spine first; a non-key column in two
  feature sources fails loud. `apply_read_side(panel, targets, use_case, features) ->
  tuple[DataFrame, list[dict], list[str], list[str]]`, the read-side plan applied lazily: the
  drops, the renames in order, the `drop` and `rename` log entries (printed), the columns as read
  and the own lineage under its read names. `read_side_target(cfg) -> dict`, the fields
  of a use case's target the read side reads (`column`, `lineage`, `source`, `upstream`), which
  the panel's meta records and the scoring rows' read side uses, so both drop the same columns.
  `check_sources_matched(joined, all_rows)
  -> None`, the refusal of a joined feature source that matches no spine row, naming both raw
  id types.
  `load_panel(cfgs: list[UseCaseConfig], env, spark) -> tuple[DataFrame, list[dict], dict]`,
  the build side: the use cases must be distinct and of one entity (else a `ValueError`
  naming each use case and its entity), and every config must declare the same `join_definition`
  and `data.model_input` (else a `ValueError` naming the two use cases and the config field: the feature
  `sources`, `data.keys`, `time.period` or `data.model_input`); the spine from the first config, checked to cover the earliest
  `observation_window.first` to the latest of the configs' last labelled periods
  (`last_labelled_period`; `check_periods_covered`,
  `sources.py`) and each joined source's missing periods in that range noted; the feature sources
  joined by `join_feature_sources`, each joined one held as a frozen
  `JoinedSource(log, marker, role, use_case)`; a feature source that matches no spine row is
  refused (`check_sources_matched`, with the source log's `id_type`); per config `load_targets`, its column `target_<use_case>` (a source
  column of that name fails loud) left-joined as the use case's target; rows from the earliest
  window's first period to the spine's last; a window period with no known value in a use case's
  target column fails loud naming it; returns the panel (the keys, every feature column, the target
  columns), the join log (one rollup per period, with the null share per target and its
  `population`) and the meta: `hash_version`, the feature sources, the keys, the period, the periods
  covered (first and last, as labels) and per use case its column, target-spec hash, lineage,
  source, `upstream`, observation window, target window, validation period, `target_last` and
  `null_in_window_share`.
  `prepare_panel(panel, cfg, targets: dict) -> tuple[DataFrame, list[dict], dict]`, the read
  side: applies `read_side_columns` through `apply_read_side` (a `cfg.use_case` missing from
  `targets` fails naming the saved use cases), `check_patterns_match` on the columns before the
  read side, the drops and the `source_<name>` renames printed
  and logged as one `drop` and one `rename` entry (each only when non-empty), then the named-feature check (a name in
  `features.excluded`, `kept` or `held` that is not a read column, or is a key or helper name, fails
  loud), `apply_eligibility`, `resolve_candidates` over the columns as read with the lineage from
  `targets` under its read names, `modelling_tags`, `check_contract` with the use case's null share,
  `assign_split`, and the select `[*KEYS, *candidates, *tags, "eligible", "target", "split"]`; the
  meta's keys are `data_definition_hash`, `target_spec_hash`, `hash_version`, `lineage` under the
  read names, `candidates`, `tags`.
  `build_panel(cfg, env, spark) -> tuple[DataFrame, list[dict], dict]` =
  `load_panel([cfg], …)` then `prepare_panel`: the in-memory one-config path, its return shape
  unchanged.
- `eligibility.py`, who is in: `apply_eligibility(panel, eligibility: Eligibility, spec: Period) ->
  tuple[DataFrame, list[dict]]` (the `analysis` steps then the `modelling` steps, every period
  alike; a condition (`_condition`) is resolved against the sources' columns and earlier defines
  only, and `_check_plain_sql` screens it, backticks removed, before Spark sees it: no comment
  (`/* */`, `--`, anywhere, a string included), no star in a call, subquery or window function (`UNSAFE_SQL`), no function
  whose value depends on the run (`NON_DETERMINISTIC`: the random ones, `uuid`, the clock ones
  such as `current_date`, `now` and an argument-less `unix_timestamp()`, the session's
  `current_user`, `user`, `current_timezone`, `current_database`, `current_schema`,
  `current_catalog`, the input file's `input_file_name`, `input_file_block_start` and
  `input_file_block_length`, `monotonically_increasing_id`, `spark_partition_id`, and the Java
  calls `reflect` and `java_method`, each as a call; the bare `current_date` and
  `current_timestamp`, and the bare `current_user` and `user` unless a column has that name,
  which Spark 3.5 resolves first; the screen reads no string literal apart, so `'user'` is
  refused too), and no quoted literal opening with the word `now`, `today`,
  `yesterday` or `tomorrow` in any case, since Spark reads a zone after it (`date'today'`,
  `cast('today' as date)`, `timestamp'yesterday Europe/Paris'`; a string value opening so is
  refused too); the condition must be boolean, and
  a step named like a column, in any case, or like `target`, `split`, `eligible`, `part` or `cv_fold` fails; a null
  condition counts as false and is counted per period (`_rows_per_period`); the defines are dropped
  at the end); `modelling_tags(cfg)` (one tag per modelling filter, named after the step);
  `step_names(cfg)` (both lists' names); `resolve_candidates(columns, cfg, lineage) -> list[str]`
  (`fnmatch` include then exclude, minus the keys, the `HELPER_COLUMNS`, the lineage,
  matched ignoring case, and both lists' step names; none left fails loud);
  `check_patterns_match(columns, cfg) -> None` refuses, in one error, every include or exclude
  pattern of `features.candidates` that matches no column, each with the closest names. It
  matches case-sensitively against the columns as read, before the read side drops and renames
  any, so excluding another use case's target column in a shared model input is fine.
  `prepare_panel` and `saved_candidates` run it: a pattern that matches nothing would leave a
  column it meant to exclude a candidate without a word.
- `split.py`: `hash_uniform(columns, salt, seed) -> Column` (the folds draw with it too), a number in [0, 1) that is a fixed
  function of the columns, the salt and the seed, `pmod(xxhash64(salt, columns…, seed), 10⁶) /
  10⁶`, the same on every machine, rerun and partition (the pinned draw: unit id `'12345'`,
  salt `split`, seed 42 → 0.322993); `assign_split(panel, cfg) -> DataFrame` (`test` for the
  clients whose draw on `unit_id` with the salt `'split'` is below `test_share`, else `train`,
  every period of a client alike); `sample_train(train, cfg) -> tuple[DataFrame, dict]`
  (`negative_downsampling`: every positive row and the negatives whose draw on `unit_id,
  period` with the salt `'sample'` is below `keep_fraction`; `client_sample`:
  the clients whose draw on `unit_id` with the salt `'sample'` is below `share`; the salts keep
  the two draws apart (T20); an empty train split after sampling fails loud; the record:
  the method, its parameter, the seed, the rows and the target's mean before and after, the true
  and the sampled rate of D-049; without sampling the identity, recorded as `method: None`).
- `contract.py`: `check_contract(panel, cfg, null_in_window_share: float | None) ->
  list[dict]` on the eligible rows: every window period and the validation period has some
  (shared), then on the window's: unique keys (shared), the task's checks (binary: both classes
  and the pooled positive rate ≤ `data.rate_band.max`, `positive_rows` and the rate per period
  in the entry; regression: a finite, non-constant target), then the null callout (shared) from
  the share it is given, no column scan: above 0, the callout text (a null never counts as an
  event; fill nulls that mean a value upstream); `None` with a note for an upstream target. A
  failing check raises with its numbers; each entry prints one line.
- `folds.py` (M2.3, [client folds](#client-folds-d-106-d-140)):
  `fold_columns(repeats: int) -> list[str]` (`cv_fold`, then `cv_fold_2` … `cv_fold_<repeats>`);
  `assign_folds(train: DataFrame, cfg) -> DataFrame` takes the train rows as sampled (one per
  client and period, with `unit_id` and `target`) and returns them, lazily, with one int column
  per dealing, 0 … K − 1, the same on every row of a client: the converting clients dealt in turn
  in the order of the draw under the salt `fold_<dealing>` and `training.seed` (the id breaks a
  tie) for a binary task, every other client (every client for regression) the draw cut into K;
  `fold_counts(train: DataFrame, cfg) -> pd.DataFrame`, one row per dealing (1 … R) and fold
  (0 … K − 1), every fold listed and an empty one at zero, with `FOLD_COUNT_COLUMNS = ["dealing",
  "fold", "rows", "clients", "converting_clients", "positive_rows"]` (the last two null for
  regression), from one Spark aggregate; `check_folds(counts: pd.DataFrame) -> None` fails loud,
  naming each (dealing, fold), on a fold with no train row and, for a binary task, on a fold with
  no positive row.
- `frames.py`: `STAGE_PARTS = {"eda": ["snapshot", "rows"], "training": ["train"], "evaluation":
  ["rows"]}` (M2.3); `detect_kinds(schema: StructType, candidates,
  overrides) -> dict[str, str]` (`numeric` for every Spark numeric type, decimals included,
  `categorical` for a string or a boolean, `unsupported` for the rest, then the `features.kinds`
  overrides: a key naming no candidate, an override to `numeric` on a non-numeric column (nothing is
  cast) and an override on an unsupported column fail loud naming the column; never a pandas dtype,
  N13); `estimate_collect(frame, name, rows=None) -> dict` (the exact rows, counted unless the caller
  passes them, bytes per row from a 10,000-row sample's `memory_usage(deep=True)`, the estimate at
  twice the product; an empty frame fails loud naming it); `count_chunks(spark, env,
  estimate_bytes) -> int` (how many chunks driver-mode scoring splits a frame into, from
  `estimate_collect`'s estimate: the estimate over the smaller of the collect budget and the
  running session's `spark.driver.maxResultSize` (Spark's `1g` when unset, `0` for no limit),
  rounded up, at least 1; the limit is read, never set (D-133); a budget below one byte fails
  loud; [environment](environment.md#requirements-and-design-constraints), req. 6);
  `collect_frame(frame, name, env,
  rows=None) -> tuple[pd.DataFrame, dict]` (a `rows` the caller already knows saves the count, and
  a collect of another size fails loud; every collected frame
  is sorted in Spark, `orderBy("unit_id", "period")` before `toPandas()`, so pandas holds no second
  copy at the peak; `toPandas()` after joins and shuffles has no set row order and a seeded cap or a
  rerun must pick the same rows, T34; the printout, above the budget the callout of `CALLOUTS[name]`
  (req. 5: the snapshot's names the budget, the Spark settings and a smaller `eda.snapshot`
  population through eligibility, never sampling; the train frame's names `training.sampling`),
  the collect, the measured size).
- `counts.py`, the Spark side of EDA's counts table ([counts passes](#counts-passes-d-135)):
  `LEVEL_CAP = 50`, `MAX_CELLS = 50_000_000`, `OTHER = "__other__"`, `NEW = "__new__"`, `NULL_BIN =
  "null"`, `RESERVED_BINS`, `POOLED_LEVEL_CAP = 10_000`, `CONSTANT_CHUNK = 50`, `ENCODING_FOLDS =
  5`, `CELL_COLUMNS`; `compared_periods(cfg, available) -> dict[str, list[date]]`;
  `window_clients(rows, window_periods) -> dict[str, float]` (the window's labelled rows and Kish's
  effective clients, by class and in all, for the window's SE, and `event_clients`, the distinct
  clients with an event: the pooled window's positive events); `bin_edges(snapshot, kinds, bins) ->
  dict[str, np.ndarray | None]` (the eligible rows); `window_levels(rows, categoricals,
  window_periods) -> tuple[dict[str, list[str]], list[str]]` (the levels, and the categoricals over
  `POOLED_LEVEL_CAP`); `count_cells(rows, edges, levels, over_ceiling, target_edges, window_periods,
  spec) -> pd.DataFrame` (pass 1); `count_lagged_cells(rows, edges, levels, over_ceiling,
  target_edges, window_periods, spec) -> pd.DataFrame` (pass 2); `client_constant_shares(rows,
  features, window_periods) -> pd.DataFrame`; `population_counts(panel, cfg, periods) ->
  pd.DataFrame` (the D-088 counts per compared period; the labelled counts inside the window only);
  `estimate_cells(rows, kinds, window_periods) -> int` (both passes, `eda.bins: null`). Each returns
  a result table, never rows.
- `model_input.py`: `read_model_input_metadata(cfg, env, spark) -> dict` (the
  sidecar read through the transport on `spark`; refuses, in order
  and each naming `save_model_input`: no table or sidecar; another `schema_version`, naming the
  framework version that wrote it (a model input is shared, so a use case on an older pin is
  told to raise its pin rather than rebuild over a newer table); another `hash_version`; other feature sources, keys or period; a use case the
  sidecar's `targets` lacks; another `target_spec_hash` for it; a `validation_period +
  target_window` beyond the use case's saved `target_last`; `periods` not covering
  `observation_window.first … validation_period`; never a changed eligibility, window, split or candidate
  list); `read_model_input(cfg, env, spark) -> tuple[DataFrame, list[dict],
  dict]` (the saved table's `period` cast to a date on read, so a session without Spark's
  partition type inference gives the same frames; the saved columns selected; then
  `prepare_panel` with the sidecar's `targets`: returns the prepared panel, the join log plus
  the preparation's log, and the preparation's meta); `saved_candidates(cfg, env) ->
  list[str] | None` for the name checks (`config/names.py`'s `known_columns`; `check_patterns_match`
  then `resolve_candidates` over the sidecar's columns and lineage as `read_side_columns` reads them, so the names match the
  frames'; no Spark job, the sidecar read through the transport on `get_spark_session(env)`, so
  it starts or reuses a session; `None` when
  the config names no model input or none is saved yet; a mapping the environment lacks fails
  loud).
- `scoring_rows.py`, for Inference ([inference](inference.md)): `build_scoring_rows(resolved,
  env, spark, period, sources=None) -> tuple[DataFrame, dict]`, a registered version's
  eligible rows at `period` (a `datetime.date`, the period's last day), from its resolved config,
  read from the sources, never the model input. It joins the feature sources
  (`join_feature_sources`), keeps the period, applies the read side (`apply_read_side`, the
  target's fields from `read_side_target`) and then `apply_eligibility`; it joins no target,
  checks no window and assigns no split. The frame is lazy: `unit_id` (a string), `period` (a
  date), then every feature-source column as read, with no tag, `eligible`, target or split.
  `sources` maps a logical name to the physical entry read in its place, for this call alone
  (`{"format": "table", "table": <name>}`). The log's keys:
  - `sources`: per feature source, in order, its physical entry as read, `overridden`, and its
    read log's `period_tag` and `id_type`;
  - `rows`: per feature source the rows it gives the period (the spine's rows, a joined source's
    matched rows);
  - `matched_share`: per joined feature source its matched share of the spine's rows at the
    period;
  - `eligibility`: the filters in order, each `{name, kind, rows_in, rows_out}`, rows out
    cumulative;
  - `eligible_rows`: the rows every filter passes.

  Refused, naming the source, the step or the right value: a config of another entity than the
  environment file's (`check_entity`, through `read_keyed_source`), a period that is not a
  `date` or not a period's last day, a `sources` name the environment file lacks
  (`find_source`), a `sources` entry that is not a physical source, a feature source with no
  row at the period, duplicate keys in a source (`read_keyed_source`), a joined
  source matching no spine row at it (`check_sources_matched`), and a period with no eligible
  row.
- Tested on the unit preset end to end (the snapshot with the holders tagged and the lineage
  dropped, `rows` holding no label outside the window and no validation-period row, the
  compared periods logged, pass 1 equal to a pandas groupby and pass 2 to a shift by client on
  the collected rows, the client-constant shares, the population counts equal to Target
  Factory's summary where both exist, the snapshot's rows equal to the last analysis step's rows
  out and to the population's rows, an EDA-only config comparing the window and the latest
  period, `eda.bins: null` giving one bin per value and refusing a
  planted cell cap, the kinds from the Spark schema, the modelling frames split by client, the
  model input round trip equal to the frames built in memory, also on a `file://` path, the
  stale-input refusals, the
  callout per frame above a tiny budget, regression with client sampling) and on hand-made
  panels for the join, every eligibility rule, the split and sampling statistics, each contract
  refusal, the lag by period index, the level pooling and its ceiling, reserved level names, a
  NaN in a categorical and in the client-constant shares, the edges rule through the
  `Bucketizer` on the eligible rows (T25), `-0.0` (measured through the `Bucketizer` unnormalised,
  then normalised), null and NaN, a regression target's bins, a non-binary flag, the empty-window,
  no-feature, no-supported-candidate and empty-snapshot refusals and an unsupported date column.

## Open questions
- Performance on real sizes: the in-memory panel is a lazy plan over the sources, so every
  action (the join log, each filter's counts, each contract check, each collect) recomputes the
  joins and the target's window function; a read of the model input recomputes the derived
  part (eligibility, contract, split) on every read. On the unit preset a stage's frames take
  about ten seconds; whether to persist the panel inside the bank is decided when a real source
  is read (M2.4). The counts passes' runtime on local Spark is measured in M2.2's first spike;
  on real sizes it is unverified (Spark CPU in proportion to rows × features, no new primitive).
- The window ablation details (OD-17; a nice to have in M4). Sampling is settled for Phase 2
  (D-117); smarter downsampling, including low-value rows with weights that calibrate back, comes
  later.
