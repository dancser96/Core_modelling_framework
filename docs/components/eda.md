# EDA
**Status:** built 2026-11-04, reviews 2 and 3 applied 2026-11-05/06 (M2.2 major step 2:
`src/core_modelling/eda/`, `src/core_modelling/reporting/`, `notebooks/02_eda.ipynb`), with the
decision slices, the value profile and the sources added 2026-11-06; Feature Checks reads its
artifacts since 2026-11-06 (major step 3), and EDA computes the window's best order and its
concordance per period for it since 2026-11-09 (Q541, Q542) · **Legacy:**
`src/feature_stats.py`, `src/plots.py`, `notebooks/EDA.ipynb`
**Related:** [questions and answers](../guides/eda_fc_faq.md) · [dataset](dataset.md) (the frames) ·
[feature checks](feature_checks.md) (reads
EDA's artifacts; owns the flag and hold-out rule) · [feature ledger](feature_ledger.md) (the
ledger's columns) · [reporting](reporting.md) (the renderer, chart rules) · [config](config.md)
(fields, audit-log mechanics) · [test harness](test_harness.md) (the traps) · D-023, D-029,
D-030, D-031, D-032, D-036, D-050, D-082, D-088, D-125, D-132, D-133, D-134, D-135, D-136, D-137 ·
OD-12 is settled for EDA by this spec

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
**What it does.** The first stage after the target exists, and it has to be worth running first:
a fast, readable picture of the population, the target and the features that matter, built for
low prevalence. It informs decisions and never changes data. **Design:** one period, the
**snapshot** (default the window's last period), is collected whole to pandas for everything that
needs rows; every statistic comes from one **counts table** (the cells: rows and target sums per
feature, period, bin and target bin) that Spark aggregates over the **compared periods**, so the
window is never collected (D-135).
- **In:** the data definition (sources, eligibility, target, period, window); `eda.*`,
  `strata.*`, `features.kinds`; `evaluation.slices` and `decision` for the decision slices.
- **Out:** `eda/` (`eda.json`, the counts table and the other tables, `resolved_config.yml`,
  `report.html`), the ledger's EDA columns, a `StageResult` for the notebook.
- **Who uses it:** the DS (report, notebook 02, the four exploration functions); Feature Checks
  (reads only EDA's artifacts); Training (the ledger; the D-088 counts).
- **Key numbers:** N = 10 key features; `eda.bins` = 100 quantile bins (`null` = exact); a warning
  below 500 events in the snapshot, or below 100 converting clients or 200 positive rows over the
  window; `MIN_BIN_SUPPORT = 20` events per bin.
- **Run it:** `run_eda(cfg, env, spark)`, `python -m core_modelling run <config> --stages
  eda`, or `notebooks/02_eda.ipynb`.

## Level 2: How it fits together
### What drives what
- **Two data shapes, one engine.** The snapshot (`Frames.snapshot`, pandas, every row after the
  analysis filters) serves what needs rows: kinds, bin edges, the correlation matrix, quartiles,
  strata tables, reference groups. `Frames.rows` (Spark, never collected: the eligible rows of the
  compared periods) feeds two Spark passes that write the counts table. Every per-feature
  statistic, the snapshot's included, is a sum over cells: the snapshot's value is the snapshot
  period's cells, the `*_window` twin the window periods' cells (D-135).
- **What belongs where.** EDA *understands*: population, target, key features, strata. Feature
  Checks *gates*: findings, flags and notes, the hold-out ([feature checks](feature_checks.md)).
  Training *selects*, on the train split only, recomputing its own statistics (D-030).
- **What later stages reuse.** Feature Checks reads the counts table, the client-constant table,
  the correlation table, `tables/ranking` (`raw_sign_window`, `concordance_best_order_window`),
  `tables/concordance_per_period`, the ledger and `eda.json` (with `clients`); it collects
  nothing and refuses to run when EDA's settings digest differs from the current resolved config,
  when the ledger is another EDA run's (its run token), or when an older EDA run lacks one of
  those tables or columns. Training reads the ledger
  (`kind`, `levels`, both concordances) and compares its per-period counts with `eda.json`
  (D-088). Whatever buckets new rows as EDA did (a training run's `analysis/` copy, Evaluation's
  drift reference, the effect charts' groups) reads the numeric edges from `tables/edges`, never
  the cells' rounded `bin` labels. An EDA rerun removes Feature Checks' folder and ledger columns.
- **The per-task spec** (`tasks.py`, D-050) supplies every task-specific piece: the target bins,
  the group summary (rate or mean, interval, lift), the rare effect, the standard error, the
  events warning and the base-rate views. Binary and regression share every shape.

### How one run flows
1. Resolve the config (audit log replayed, D-125) and check the column names it holds against
   the saved model input's candidates, never the ledger this run refreshes
   ([config](config.md#phase-2-requirements), requirement 7).
2. Build the frames (`build_frames(..., stage="eda")`): the snapshot collected with the D-133
   printout; `Frames.rows` left in Spark; the funnel and population counts from Spark. Then one
   check of the strata and `include` names against the snapshot (requirement 12).
3. Read the kinds from the frames' meta (Spark schema plus `features.kinds`).
4. From the snapshot: the bin edges per numeric, the levels per categorical, the target bins.
5. Spark pass 1: bucket, explode, aggregate: the cells. Spark pass 2: lagged cells and the
   client-constant table.
6. Collect the cells (a few MB) and fit the level encoding on the pooled window cells.
7. Compute every statistic per feature from the cells: snapshot and window twins.
8. Compute the association matrix on the snapshot (one seeded sample of 50,000 rows).
9. Rank; choose the key features with the correlation skip; then every candidate's concordance
   per window period, read in the ranking's window direction.
10. The population views (funnel, sources per period, target per period, by stratum, reference
    groups); the key features at the decision's slices and the value profile; deep dives for the
    key features, each with its strata pivots.
11. Render the report, then write: Feature Checks' folder removed, the ledger saved with EDA's
    columns, `eda/` written through a temporary folder with `report.html` in it. A render error
    thus leaves the previous `eda/` and ledger untouched.

### Function structure in brief
`core_modelling/eda/` only orchestrates: `population.py` (headline, funnel, sources, target
views, reference groups), `ranking.py` (ranking, key features), `slices.py` (the decision
slices), `profile.py` (the value profile), `deep_dives.py` (deep dives, strata pivots), `report.py` (the views, the four parts, the warnings), `run.py` (`run_eda`), `explore.py`
(the four exploration functions a reader calls on the result). It imports the statistics from
`statistics/`, the Spark passes from `dataset/counts.py`, the frames from `dataset/frames.py`, the
report pieces from `reporting/`, the folder handling from `artifacts.py` and the ledger from
`ledger.py` (D-137).

### How it is checked
- **Statistics against exact oracles:** `roc_auc_score`, `kendalltau`; the binned value within
  0.005 of the exact one on the synthetic snapshot, equal for discrete and categorical features;
  `eda.bins: null` equal to the exact value; a 300-level random code below 0.52 on the canonical
  window and a 50-level one near 0.50 at 190 events per period with the encoding cross-fitted by
  client fold, also on a panel where the same clients and persistent labels sit in every period
  (in sample they read 0.54–0.60, by period still 0.57 on the panel: 2026-11-03/04); a null
  numeric at 500 events is marked `non_monotone` in at most 1 of 50 seeds with the SE-scaled
  margin (24 of 50 with a fixed 0.03); η = |Spearman|
  for two levels; a unit test on an inverted-U column built in the test (the loan target, which
  carries the synthetic inverted-U age, has no acceptance config): best-order concordance ≥ plain
  + 0.05; a null control's below 0.55.
- **The counts passes:** no label on gap and latest rows, no validation-period row.
- **Artifacts and report:** temporary folder renamed on success; plotly.js embedded once; unique
  `div_id`s; the notebook imports the Public API only.
- **The trap acceptance test** (`dev` preset, D-064): EDA's part is the `*_window` columns the
  findings cite, null controls below 0.55 and never key features, lineage excluded, and the D-088
  population counts, read from `eda.json`. A unit test checks that they equal Target Factory's
  summary where both exist; Target Factory counts every row before eligibility, so only the
  rows-after-filters figure compares.

## Level 3: Details
### Requirements and design constraints
1. **Standalone.** Runs alone from a config and writes its report through
   [reporting](reporting.md) (D-036). `autonomous` runs it automatically with the default
   content (D-031, D-132 (1)). Training refuses without EDA's artifacts for the same
   data-definition hash (`CLAUDE.md` §4.13).
2. **Population and target** (base-rate views from the per-task spec, D-050):
   - the funnel per window period: the analysis filters' drops and, per modelling filter, the
     rows it tags (D-129);
   - **reference groups:** each modelling tag's rows compared with the modelling population,
     label-free (a tag that is the rule's own precondition has a rate of 0 by construction);
   - the base rate per period over the whole window, whatever the snapshot, with positive rows
     beside positive events (D-082);
   - the population counts per compared period saved in `eda.json` (D-088): the rows after the
     analysis filters and the eligible rows for every compared period, the labelled counts inside
     the window only; a later run on the same data definition thus shows a restated source period
     (`CLAUDE.md` §4.10);
   - the base rate by each stratum variable.
3. **Populations** (`CLAUDE.md` §4.4, D-030). The snapshot holds every row after the analysis
   filters, labels included; every label statistic uses the eligible rows only. The train/test
   split happens after Feature Checks; the report states that feature decisions taken from it
   have seen test clients' labels.
4. **Time discipline.** Outside the window the label is dropped before any aggregation; the
   validation period is never read. A test asserts that no label and no validation row reaches
   the passes.
5. **Univariate ranking** of every supported candidate (lineage and unsupported columns excluded
   automatically), snapshot and window twins, written to the ledger.
6. **Key features:** the top `eda.key_features.top_n` (10, both levels, D-132 (2)) with the
   correlation skip, plus the listed ones; each gets a deep dive.
7. **Low prevalence by design:** rates as lift vs base rate with intervals and counts; support
   rules from the statistics section; a cell below support is greyed as "insufficient", its
   interval still drawn, never hidden; the chart rules of [reporting](reporting.md) (T16).
8. **Iterative analysis:** the exploration functions (`pivot_target`, `lift_by_group`,
   `compare_sides`, `rate_by_period`) answer the next question on the stage result; the report
   itself stays tight.
9. **Fast at bank size:** the window is never collected; the passes use Spark SQL and JVM
   transformers only (no pandas UDFs); only result tables come to pandas; timings in `eda.json`.
10. **Task-agnostic:** one counts-table shape, one statistics engine; every task-specific choice
    from `tasks.py`; no binary assumption in a table or column name.
11. **Exact for small populations:** `eda.bins: null` makes every statistic exact.
12. **Strata validation,** one check right after the snapshot is collected: a stratum that is
    not a snapshot column (a lineage or unsupported column is dropped before the collect) or is
    named like a framework column (`unit_id`, `period`, `target`, `split`, `eligible`) is refused,
    naming the snapshot's columns and the `source_<name>` hint; a numeric stratum with more than
    `strata.max_levels` distinct values is refused, "bin it upstream or list the levels"; every
    `eda.key_features.include` name must be a supported candidate. A stratum that is not a candidate has no kind and is judged numeric by its dtype
    (numeric, not boolean): a stratum is not a feature, so N13 does not bind it. A modelling tag
    listed as a stratum is refused: it is constant on the eligible rows, and its two sides are
    in the reference groups (D-129).
13. **Kinds** shown, validated and overridable (`features.kinds`); an override of a
    non-candidate fails loud.
14. **Reproducible:** every number follows from the resolved config and the data-definition
    hash; `eda.json` carries the hashes and the settings digest; a rerun rewrites `eda/` whole.
15. **Informs only:** EDA drops no row and no feature and writes no audit-log entry.

Design constraints: report content comes from functions, notebooks display `StageResult.views`
and never assemble a report; no mutual information; no row-level chart: every chart is drawn from cells or quartiles, so no
client is ever plotted and nothing needs sampling ([reporting](reporting.md) requirement 5).

### The snapshot and the compared periods
- **`eda.snapshot`:** `last` (default, the window's last period: the most recent features with
  matured labels) or a period date inside the observation window, checked at load. Frames:
  [dataset](dataset.md).
- **The snapshot's columns:** the keys (`unit_id`, `period`), the supported candidates (a
  stratum is one of them), the modelling tag columns, `eligible` (0/1), `target` and `split`.
  Lineage and unsupported columns are dropped before the collect. The D-133 printout and budget callout apply;
  the callout names `training.sampling` for the training frames only.
- **The compared periods** (`Frames.rows`, eligible rows only): every window period, the gap
  periods between the window and the validation period, and the latest period the data holds;
  never the validation period. With `time.validation_period: null` there is no gap: the window
  periods and the latest period. The latest period is included only when it lies after the
  validation period; without one the two latest-period notes (`psi_latest`, `new_levels`) are
  "not available: no period after the validation period" (D-035).
- **Sizing:** the Mac's 100,000-client canonical snapshot (about 0.2 GB in pandas, 0.4 GB at the
  conversion peak) stands for the bank's full retail snapshot.

### The counts table
**Columns** (`CELL_COLUMNS`, details in [dataset](dataset.md)): `feature, period, lagged,
fold, bin, bin_order, is_null, target_bin, n, sum_y, sum_y2`; one row per cell. `sum_y2`, the
target's sum of squares, gives a regression mean its interval from the counts.

**Edges and levels** (from the snapshot's eligible rows):
- **Numeric** (`quantile_edges(values, bins)`, T25): first the **mass points**, the non-null values
  whose share is at least `1 / bins` (0 and the dominant value among them whenever they reach it),
  each a singleton bin; 0 is a singleton bin whenever it occurs at all, so `zero_share` is read from
  the `= 0` cell; then the remaining values are cut into `bins − n_mass` equal-share bins (quantile
  edges, deduplicated), so a continuous column gets exactly `bins` bins (`bins` is a target, a
  column may get one or two more). ±infinity is a value: it takes no edge and lands in the outer
  bins (N2). Plain quantile edges collapse on a zero-inflated or discrete column (90% zeros put
  ninety edges on 0 and leave one bucket for the rest, the legacy symptom), and fixed-width edges
  put a skewed column into its first bucket; the rule guarantees that no bin except a singleton
  holds more than about `2 / bins` of the non-null rows. A numeric with at most `eda.bins` distinct
  values uses its values as bins. `eda.bins: null` turns the binning off: every distinct value is a
  bin. A test asserts the bin count on constructed columns and the acceptance test on every numeric
  candidate of the synthetic data. The setting is meant for small populations: with it, and only
  then, EDA estimates the cell count before the pass (a cell is one row of the counts table) from
  `approx_count_distinct` per column over `rows` and fails loud above `MAX_CELLS = 50_000_000`,
  naming `eda.bins`; with bins set the cells are bounded and the estimate's scan of `rows`, about as
  long as a counts pass, is not run. **Range labels:** a bin reads `< e`, `[e, e')`, `≥ e` or, a
  singleton, `= v` (`bin_labels`); merged bins read their outer range (`range_label`: `[374, 419)`,
  `[13, 15]`, `< 50`, `≥ 900`, `(0, 7)`). No thousands separator (a comma would read like the
  bounds' separator); integral values below 1e15 print whole, others to six significant digits; when
  that would make two of a feature's labels read alike or out of order, all of its labels use the
  shortest exact text. The labels are for reading; the edges themselves are stored in
  `tables/edges`: one row per numeric and interior edge, `feature`, `position` (0-based,
  ascending) and `edge` (float, full precision). A numeric without a non-null eligible value has
  no row, and a categorical has none.
- **Categorical:** the levels seen in any window period, the 50 most frequent kept
  (`LEVEL_CAP = 50`), the rest `__other__`; a level unseen in the window is `__new__`; null is a
  level (a NaN in a numeric column declared categorical is null too). `window_levels` returns the
  levels per categorical and the categoricals with more than `POOLED_LEVEL_CAP = 10_000` window
  levels: for those only the kept levels are listed, every other level is `__other__` and
  `new_levels` is "not available: more than 10,000 window levels", decided up front. A level's
  text is Spark's cast to string (a boolean `true` / `false`, an integral value without `.0`), in
  the cells and the snapshot tables alike. A real level named like a reserved bin (`null`,
  `__other__`, `__new__`) is quoted in its label (`'null'`), and so is an empty or
  whitespace-only string (ASCII whitespace, `counts.BLANK_LEVEL`): it is a level, never trimmed,
  shown `''` or `' '`. A deep dive's level table lists the snapshot's 50 most frequent levels
  (`LEVEL_CAP`; the cells keep the window's 50), then `__other__`, then `null`.
- **Target bins:** binary, the two values; regression, 20 quantile bins of the snapshot's known
  targets with 0 its own bin (with `eda.bins: null` the target keeps its values); null where the
  label is dropped (gap and latest periods) or the target is null.

**Pass 1:** every numeric bucketed by one `pyspark.ml.feature.Bucketizer` over all columns
(`handleInvalid="keep"`: a NaN lands in the extra bucket, a null input gives a null bucket, and the
pass maps both to the one null bin, `is_null`, T26; `-0.0` is normalised to `0.0` first); then
`explode(array(struct(feature, bin)))` and `groupBy(feature, period, bin, target_bin).agg(count, sum(target))`. Spark's partial
aggregation collapses the exploded rows inside each partition, so the shuffle carries at most
features × bins × target bins rows per partition.

**Pass 2:** the same rows over `Window.partitionBy(unit_id).orderBy(period)`: `F.lag` values on
the same edges become `lagged = true` cells with the current period's target, for the window
periods after the first (the first has no previous period in the rows; a one-period window has
no lagged cells); `min == max` per
client and feature gives the **client-constant table** (`feature, constant_share, clients`: the
share of clients with at least two non-null values whose values never change; a NaN counts as
null, N2; the aggregates run in chunks of 50 columns, T27).

**Population counts per period** (Spark, on the panel after the analysis filters; D-088): rows,
eligible rows, eligible rows with a known target, positive rows, positive events (distinct units
with a positive label; regression: with a non-zero target), non-event units. The label counts
exist for window periods only: nullable integers (`Int64`), null outside the window, written as
integers in `eda.json` and `tables/population`.

**Sizes:** under 600,000 cells for a binary task on the synthetic canonical data (150 features ×
9 compared periods × ~102 bins × 2 target bins, lagged included); about twenty times that for
regression; a few MB of parquet; the passes shuffle kilobytes. Local timing is measured in the
plan's first spike; bank timing is unverified.

### The statistics
Every statistical calculation lives in `core_modelling/statistics/` and works on cells: a
statistic is a function of one feature's cells over a set of periods (the snapshot period, the
window pooled, one period, the lagged cells), computed by summing cells. This section owns the
definitions; Feature Checks uses the ones marked FC.

| Statistic | Definition |
|---|---|
| `missing_share` | null rows / rows |
| `zero_share` | rows equal to 0 / non-null rows (the `= 0` bin's rows: exact when 0 is its own bin) |
| `dominant_share`, `dominant_value` | the most common value's share, null counting as a value |
| `levels` | distinct non-null values on the snapshot rows, before the level cap (not from the cells) |
| `concordance` | Somers' D rescaled to [0.5, 1], direction taken out; a categorical's is cross-fitted and read in the encoding's direction, so it may read below 0.5 |
| `direction` | `+`, `-`, or none below 0.5 + 2 SE; a categorical's is `+` when its concordance reaches 0.5 + 2 SE, else none |
| `null_concordance` | the null indicator's concordance; missing share in [0.005, 0.995] |
| `concordance_best_order` | bins merged to ten, ordered by shrunk rate, then the concordance; not computed for categoricals (equal to the plain value by definition) |
| `non_monotone` | best-order ≥ plain + max(0.03, 4 · SE), all three on the snapshot period's cells (the SE on its own rows) |

- **Concordance** (`concordance_from_table(table, sign=None)` on `two_way_table(cells)`: bins in
  `bin_order` × target bins ordered by their mean target `sum_y / n`, null excluded;
  `pool_periods(cells, periods, lagged=False)` sums the periods first). D = (concordant −
  discordant) / pairs in different target bins; concordance = (1 + |D|) / 2, direction = sign of D
  (`scope.concordance_direction(value, signed, se)`, none below 0.5 + 2 SE); with `sign` (the
  window's direction) a per-period or lagged value is read in that direction, `(1 + sign · D) / 2`,
  so a flip reads below 0.5. For a 0/1 target this is exactly the AUC of the binned feature (pairs
  inside one bin count half); for a binned regression target the pairs tied on the target bin are
  left out (exact on the binned rows, about 0.01 from the raw rows' value against the 20 target
  bins, T32); with `eda.bins: null` and a regression target `concordance_exact(cells)` expands the
  cells and computes Somers' D from Kendall's τ-b and the tie counts (`scipy.stats.kendalltau`,
  Q427), equal to the table's value without the dense table.
- **The binning, stated honestly:** at 100 quantile bins a continuous feature's concordance is
  pulled towards 0.5 by at most 1% of its distance from 0.5 (a true 0.70 reads no lower than
  0.698), usually far less; it is exact for numerics with at most 100 distinct values, for
  categoricals and with `eda.bins: null`. The singleton bins hold real ties only.
- **Standard error:** `concordance_se(value, events, non_events)`, Hanley–McNeil in events
  (D-082): SE² = [A(1 − A) + (n₁ − 1)(A/(2 − A) − A²) + (n₀ − 1)(2A²/(1 + A) − A²)] / (n₁n₀).
  It is the sampling noise of the concordance; near 0.5 with far more non-events than events it
  is about 1/√(12 n₁): 0.013 at 500 events, 0.009 at 1,000. A value read below 0.5 (a flipped
  period, a categorical) takes the SE at max(A, 1 − A), since the formula is not symmetric, so it
  is not shown as more certain than its mirror image. Regression: `kendall_null_se(units,
  target_shares)` = √(2(2n + 5) / (9n(n − 1))), halved for the concordance scale (A29), times
  √(1 − Σp³) / (1 − Σp²) over the target-bin shares p: Somers' D drops the pairs tied on the
  target, so a zero-inflated target's null spread is wider (×1.3 at 50% zeros, ×2.7 at 90%; the
  M2.3 review's simulation, 2026-11-05); the feature's own ties are left out, which errs wide,
  as Hanley–McNeil does on a tied feature. The SE is floored at `SE_FLOOR = 0.005` after that
  factor (a concordance of 1 would otherwise get an infinite weight in Cochran's Q).
  A single period has one row per client, so its events are its rows; a window's are not: the
  same client is labelled in every period, mostly with the same label under overlapping target
  windows, so every window SE (the window's direction, the null concordance) takes its
  support in effective clients: `concordance_se(value, *client_support(events, non_events,
  clients), target_shares)` with `TASK_SPECS[task]["client_support"]`, the pooled counts scaled by the
  effective clients per labelled row (`clients` from `counts.window_clients`: Kish's `(Σ m)² /
  Σ m²` over the clients' row counts `m`, the clients themselves when each has as many rows;
  binary by class; regression scales the labelled total once by the window's one ratio
  (`effective / rows`), floors it at two units (the rows when fewer) and splits it by the
  non-zero and zero shares, since a regression target need not take 0), never below one row's
  worth. One ratio per run errs both ways for a feature filled on
  a subset of clients: conservative when they are present in few periods, about 1.3× too small
  an SE when they are the ones present throughout while half the others come and go. On the
  rows' count a null numeric on a panel was marked `non_monotone` 12–18% of the time, on the
  clients' none (2026-11-04).
- **Level encoding** (`encode_levels(cells, k_rows)`, Micci-Barreca): a level's value is
  (sum_y + k × base) / (n + k), shrinkage in pseudo-events: the prior weight in rows `k_rows =
  strata.min_events / base_rate` at the window's base (regression: `strata.min_events` rows;
  `scope.encoding_prior_rows`), null excluded. Read on the rows it was fitted
  on, the order flatters noise: a null 20–50-level code reads 0.53–0.57 at about 190 events a
  period, above Training's floor, and 0.60 on a panel where the same clients keep their labels.
  Fitting it on the other periods does not help on a panel (0.57): they hold the same clients.
  So a categorical's concordance is **cross-fitted by client fold**
  (`cross_fitted_concordance(cells, periods, k_rows, read=None, lagged=False)`): the counts
  table gives a categorical's cells the client's fold (`ENCODING_FOLDS = 5`, a hash of
  `unit_id`), each fold's levels are ordered by the encoding fitted on the other folds' current
  cells over the window (a level unseen there scores their base), and Somers' D sums the pairs
  inside each fold only, read in the encoding's direction (sign +1), so no client informs its
  own order; a client fold with no labelled rows in the read periods is skipped. The window's
  value reads every window period; the snapshot's and each period's
  value is `read=[that period]`; the lagged value `lagged=True`, against the same encoding. A
  null 50-level code then reads 0.50 on average, a predictive one loses under 0.01. Its spread
  under no signal is about 1.35–1.5× its SE even on effective clients (SD 0.020 against 0.013 on
  a panel with about 500 event clients), because each fold's order is fitted partly on the other
  folds' noise, which the SE (noise for a fixed order) leaves out: a null code cleared 0.5 + 2
  SE, the line below which `direction` reads none, in about 12% of runs instead of 2% (measured
  2026-11-04; 1.3–1.4× on independent rows). So a cross-fitted value's SE is the task's SE on
  the same support times `CROSS_FIT_SE_INFLATION = 1.5`, the measured upper end (the EDS,
  2026-11-04). A fixed factor is an approximation; a permutation null per feature is on the
  Phase 3 wishlist. The best-order value is not computed for a categorical: in its encoding order it
  equals the plain value by definition.
- **Best-order concordance** (`best_order_concordance(cells, k_rows)`): the non-null bins merged
  into ten groups by `merge_bins` (a mass point its own group), ordered by their shrunk target
  mean, then the concordance: what a ten-leaf tree on the feature would reach, so an inverted U
  ranks where its information puts it. The merge to ten keeps the in-sample gain of ordering by
  the data small, but a null control still gains about 2 SE on average (0.014 at 2,000 events,
  0.028 at 500), so a fixed margin marks many of them at small sizes (0.03 marked 24 of 50 null
  numerics at 500 events). The margin scales with the SE: `is_non_monotone(plain, best_order,
  se)` and `ranking_value(plain, best_order, se)` mark a feature when best-order ≥ plain +
  max(`NON_MONOTONE_MARGIN` = 0.03, `NON_MONOTONE_SE_MULTIPLE` = 4 × SE). Plain, best order and
  `se` are all read on the snapshot period's cells, the SE on the snapshot's own rows (one per
  client), so the three share one support; that marks 0–2% of null numerics at every size, on a
  panel too, and every inverted U of the tests. The margin is 4·SE at under about 1,500 events
  (0.052 at 500) and 0.03 above. More groups would not help: the noise gain grows with
  the groups the data may reorder (at 100 bins it is the in-sample encoding's problem). Not
  computed for a categorical.
- **Twins:** `concordance_window`, `missing_share_window`, `null_concordance_window`,
  `zero_share_window`, `dominant_share_window` are the same functions on the window periods' cells;
  so is `concordance_best_order_window` (a numeric's best order on the pooled window, NaN for a
  categorical; `tables/ranking` only, not the ledger), which Feature Checks' `too_strong` reads:
  a U-shaped leak is strong only in best order (Q541).
- **Concordance per period (FC)** (`deep_dives.concordance_per_period(cells, ranking, task,
  window_periods, prior_rows, min_events, exact)`, stacking `per_period_concordance` per ranked
  candidate in rank order; `tables/concordance_per_period`): each window period's concordance
  read in the window's raw sign (`raw_sign_window`), a categorical's cross-fitted `read=[period]`;
  its SE on the period's own rows (one per client) at max(A, 1 − A), a categorical's times
  `CROSS_FIT_SE_INFLATION`; `insufficient` below `strata.min_events` support, a display mark only:
  every period with a value is computed and Feature Checks tests it (Q540, Q542). Columns:
  `feature, period, rows` (labelled non-null rows), `support, concordance, se, insufficient,
  unavailable`. `cochran_q(values, ses) -> p` (FC), weights 1/SE² (Feature Checks passes binary
  SEs taken at the window's concordance, [feature checks](feature_checks.md#stability)), χ² with
  k − 1 degrees of freedom, needs two periods with a value. The periods share clients, so Q is conservative.
- **Distributions:** `quantile_edges(values, bins)` (the edges rule above), `merge_bins(cells,
  groups, edges)` (one feature's cells, one row per `bin_order` summed over periods and target bins, merged
  in `bin_order` by cumulative row share into about `groups` groups; a bin whose share reaches
  `1 / groups` stays its own group, never widened into a neighbour, so an interior mass point adds
  a group; each group labelled by its outer range on `edges`; only `n` and `sum_y` are summed, any
  other numeric column is refused); `psi(
  expected_shares, actual_shares)` (FC) over ten bins merged from the cells plus the null bin
  (categoricals: the window's levels with `__other__`), each share floored at 1e-4 before the log, the
  0.10 / 0.25 bands as labels, not tests; `new_level_share(cells, window_levels, period)` (FC);
  `standardised_difference(a, b)`: Cohen's d on non-null values, (mean_a − mean_b) /
  √((sd_a² + sd_b²) / 2); for a categorical the largest level-share difference
  (`level_share_difference(a_cells, b_cells)`, null a level). `group_shares(cells, groups)` reads
  one period's shares over the groups `merge_bins` cut on another (by `bin_order` range, the null
  bin last), so the two PSI vectors align bin for bin. `shares(cells)` gives `rows`,
  `missing_share`, `zero_share`, `dominant_share`, `dominant_value`, `bins` (the non-null bins
  holding rows; the ledger's `levels` come from the snapshot) and the concordance's support,
  `events` and `non_events` (labelled non-null rows; a zero target bin is the one whose target
  sums to 0); `support_by_bin(pooled)` gives the same events rule bin by bin (the decision
  slices' support). The `= 0` bin is found by the label `bin_labels` gives the 0 singleton, in
  both its number formats (`= 0`, and `= 0.0` when the labels take the exact text).
  `pool_periods` keeps an unlabelled cell's `sum_y` null.
- **Intervals:** `wilson_interval(k, n)` (closed form, 95%, vectorised); `t_interval(mean, sd,
  n)`.
- **Association** (on the snapshot's eligible rows, a seeded cap of 50,000 rows, `PAIRWISE_ROWS`,
  for the pairwise matrix only, stated in the report: a ρ's noise at 50,000 rows is about 0.004
  against the 0.9 cut; `pairwise_sample(frame)` draws it with
  `PAIRWISE_SEED`, once in `run_eda`, which counts the numerics' null masks, the timings line, on
  it): `spearman_matrix(frame)` (the exact pairwise-complete Spearman: columns grouped by null mask,
  ranked once inside a group and once per group pair across groups, T28; at least 500 shared rows
  else "not compared", NaN), Cramér's V (plain, null a level, "not compared" with one level, T29)
  and the correlation ratio η (on ranks over the numeric's filled rows, null a level), all three in
  `association_table(frame, kinds)` (it applies `pairwise_sample`, a no-op on a capped frame) → long
  table `a, b, statistic, method (spearman | cramers_v | eta), rows` (a mixed pair has its numeric
  as `a`); `cluster_features(table, max_assoc)` (average linkage on 1 − |statistic|, a "not
  compared" pair at distance 1, members of clusters of two or more only) and
  `explained_by_others(table, members)` (FC): per member the R² on the other numeric members from
  their Spearman pairs alone, by least squares so an exact identity reads 1. NaN, "not available",
  for a member without a Spearman pair among the members ("mixed kinds": a categorical, or the one
  numeric of a mixed cluster) and for every member when a Spearman pair among them is not compared
  (NaN in the table), decided before solving; the caller names the reason from the pairs' methods.
  An R² beyond 1e-9 of [0, 1] (pairwise-complete correlations, each on its own rows, need not form a
  positive semi-definite matrix) is refused, not clipped.
- **Support rules:** `strata.min_events` for strata tables and every per-period statistic (events
  for binary, units with a non-zero target for regression); `MIN_BIN_SUPPORT = 20` for bins and
  levels in the deep dives. Below support a cell is greyed as insufficient, never dropped, and
  Feature Checks computes on whatever support there is
  ([feature checks](feature_checks.md#the-finding-table)).
- **Per-task spec entries:** `target_bins(known, exact)` (binary: none, the two values are the bins;
  regression: the edges of 20 quantile bins, every value with `eda.bins: null`, 0 always its own
  bin); `summarise_group(target, base)` on a group's known targets (binary: support = positive
  events, estimate = rate, Wilson interval, lift = rate / base rate; regression: support = units
  with a non-zero target, estimate = mean, t-interval, lift = mean / overall mean, median beside it,
  and the non-zero share with a Wilson interval and the mean and median of the non-zero values);
  `summary_columns`, a group table's columns (binary: `rows`, `support`, `estimate`, `low`, `high`,
  `lift`, `insufficient`; regression adds `median`, `nonzero_share`, `nonzero_low`, `nonzero_high`,
  `nonzero_mean`, `nonzero_median`), so `tables/bins`, `levels` and `strata` keep their columns
  whatever the data; `rare_effect(minority, dominant, sizes) -> (effect, se)` on two sides' labelled
  cells, `sizes` their rows in effective clients (binary: **Cohen's h**, 2·asin√p₁ − 2·asin√p₂, SE
  √(1/n₁ + 1/n₂); regression: **Cohen's d**, the mean difference over the SD pooled by degrees of
  freedom from the cells' `sum_y2`, SE √((n₁ + n₂)/(n₁n₂) + d²/(2(n₁ + n₂))); both in
  `statistics/distributions.py`), `rare_effect_unavailable(minority, dominant)` (why it cannot
  exist, '' when it can: a side without labelled rows; for d fewer than two a side or no spread, so
  the caller decides "not available" before calling) and `rare_effect_name`; Feature Checks'
  `rare_value_leak` reads them. The regression lift is a mean ratio and is computed only when the
  overall mean is positive; for a signed or zero-mean amount it is "not available: mean not
  positive" (D-035), decided by the per-task spec before running (`lift_available(base)`;
  `summarise_group` leaves `lift` out then); `concordance_se(value, events, non_events,
  target_shares)` (the shares from `cells.target_shares`, read by regression only);
  `events_warning(events)` and `support_name` (one support name per task, used by both);
  `base_rate_views(target)` (the headline: binary rows, positives, rate and Wilson interval;
  regression rows, mean, median, p10, p90, zero share, units with a non-zero target);
  `shrinkage_rows(min_events, base)` (the level encoding's `k_rows`). EDA's tables add nine entries:
  `cells_concordance(cells, exact, sign)` (a feature's concordance from its pooled cells: the
  two-way table for binary; for regression `concordance_exact` when `eda.bins` is null);
  `period_estimate(known, positive_rows, sum_y, sum_y2)` (the estimate per window period from the
  counts: binary the rate with its Wilson interval, regression the mean with its t-interval from the
  sum of squares and the non-zero share with its Wilson interval); `target_class(target)` (`'0'` /
  `'1'`, or `'zero'` / `'non-zero'`, which the box plots group by); `estimate_format` (how an
  estimate is printed); `axis_format` (the d3 format of an estimate's axis and hover: binary
  percent, regression plotly's default; lift and concordance axes stay plain); `estimate_noun`
  (`rate` / `mean`, which names the y axes and the how-to-read notes); `target_distribution`
  (whether the target is shown per group: regression yes); `capture_noun` (`positives` / `amount`:
  what a slice captures, the share of `sum_y`, a 0/1 target summing to its positives);
  `perfect_list(n, support)` (the decision paragraph's sentence on a perfect list of `n` rows;
  regression none: an amount's perfect list depends on the amounts' spread, which the counts lack).

### The views
Report order (A25 in the record; structure owned by [reporting](reporting.md)): summary → core →
extended → appendix. Snapshot views use the snapshot period's cells and rows; window views (the
funnel, the target per period) the whole window. Every chart is pre-aggregated; plotly.js is
embedded once.

**Summary**
- **Choices** (next section but one), then **How to read**: five short notes (concordance, lift,
  intervals, grey, null), worded in [reporting](reporting.md) requirement 8.
- **Headline:** the snapshot's eligible rows, clients, eligible share, positive events and base
  rate with its Wilson interval (regression: mean, median, p10, p90, zero share); the window's
  rows, positive rows, positive events and rows per event (at most `w`).
- **Warnings** (next section but one).

**Core**
- **Funnel per window period** (from `Frames.log`): spine rows → after each analysis filter →
  tagged per modelling filter → eligible; one column per step, plus `all`.
- **Sources per period** (`population.sources_per_period(log, periods)`, from the join entries,
  `tables/sources`): one row per compared period (window, gap, latest) plus `all` over them; the
  spine's `rows`, then per joined feature source the share of those rows it matched. A share
  well below 1 means that source's columns are null for the rest; a drop in the latest periods,
  a source that arrives late. "Not available: the spine is the only source" when nothing is
  joined.
- **Target per period** (whole window): rows, positive rows, positive events, the estimate with
  its 95% interval (binary: the rate, Wilson; regression: the mean with a t-interval from the
  cells' `sum_y` and `sum_y2`, and the non-zero share with its Wilson interval), plus the pooled
  `all` row (its interval on effective clients); chart: the estimate per period with error bars,
  the support as bars on a second axis. Gap and latest periods carry no label and are not shown.
- **Target by stratum** (snapshot, per variable): the top `strata.max_levels` levels by rows, the
  rest `__other__`, `null` a level, in that order (levels by rows, `null` last); estimate,
  interval, lift, insufficient greyed; chart: the estimate by level with intervals. This order
  is the stratum's level order everywhere (the strata charts' lines, the pivots' columns), so a
  level keeps its colour across the report. The modelling tags get no table here (they are
  constant 1 on the eligible rows); they appear in the reference groups.
- **Univariate ranking**, one row per supported candidate, a lean view: `rank`, `feature`,
  `kind`, `concordance` (the ranking value: the plain concordance, or `concordance_best_order`
  when the feature is marked `non_monotone`, best-order ≥ plain + max(0.03, 4 · SE)),
  `concordance_plain` (the plain value, on the non-monotone rows only), `direction`,
  `concordance_window`, `missing_share`, `null_concordance`, `zero_share`, `dominant_share`,
  `levels`, `key_feature` (`top_n | listed | ''`), `represented_by`, `unavailable` (why a
  statistic is missing); a bar on `concordance` starting at 0.5. `tables/ranking` keeps every
  column (the ledger its EDA columns), among them `concordance_se`, `concordance_best_order`,
  `non_monotone`, `ranking_value`, `concordance_best_order_window`, `direction_window`,
  `raw_sign` and `raw_sign_window` (the
  sign of the snapshot's and the window's D without the 2-SE threshold, + on an exact 0, 0
  without a concordance: the direction a one-feature list takes, and the sign the per-period
  values are read in) and the other `*_window` twins.
  Ordered by the ranking value, so a noise feature never gains from the best order's small
  in-sample optimism; M2.3's floor uses the same rule; ties by name. Below it, **Excluded
  automatically**: the lineage and unsupported columns.
- **Key features:** walk the ranking (by the ranking value above); skip a candidate whose |association| with an already chosen
  key feature exceeds `eda.key_features.max_correlation` (0.9) and list it with `represented_by`;
  stop at `top_n`. The `include` features are chosen first, never skipped, and come on top of N. A
  pair "not compared" never skips.
- **At the decision's slices** (`eda/slices.py`; `tables/slices`, `tables/capture_curve`): what
  one key feature alone reaches as a list on the snapshot's labelled rows (one per client) at
  each slice. In sample (the key features and a numeric's direction are read on these rows; the
  interval treats the order as fixed) and descriptive: never a baseline or a metric (§4.3), a
  model is judged against `decision.baselines`, and Evaluation never reads these tables.
  - **The slices** (`slice_shares`, also `eda.json` `slices`, label → share): `decision n = …`
    first for a `top_n` decision (a count equal to it is not repeated), then
    `evaluation.slices.top_pct` (`top 1%`) and `top_n` (`n = 10,000`), as shares of the
    snapshot's labelled rows; a count above those rows is skipped and named in the caption.
  - **The list order**, the rule a person could apply, the null bin last in every list: a numeric by
    value in its snapshot raw sign (`tables/ranking` `raw_sign`; a non-monotone feature's list takes
    one end only); a categorical per client fold by the shrunk level encoding fitted on the other
    folds' window cells (`fold_encodings`, with the run's prior, so the list follows the order the
    concordance read; a level unseen there at their base), each fold cut at the share on its own and
    the counts summed: cross-fitted as the ranking's categorical concordance, so a one-period window
    works. A key feature without a snapshot concordance (`raw_sign` 0) has one row with the
    ranking's reason.
  - **Per slice** (`statistics/capture.py`'s `capture_table`): `rows`, `support`, the task's
    estimate with its interval (`period_estimate`), `lift` over the snapshot's base, and `capture`,
    the slice's share of `sum_y` (the positives, or the amount), all cut linearly inside the
    boundary bin; `insufficient` below `MIN_BIN_SUPPORT` (EDA's, set by `slice_tables`). No capture
    or lift without a positive base; no capture (lift stays) when a target bin sums below 0, an
    amount that can be negative.
  - **The views:** the decision paragraph (a `top_n` decision's share of the labelled rows, the
    task's perfect list and a random one; other decision types "no fixed list size; the
    evaluation slices stand in"; what the view is and is not; the leak cue: a key feature whose
    slices capture far more than the others' is a leak candidate for Feature Checks, while a
    null that stands for the outcome shows in the null concordance, since the null bin is
    last); the table (key features in rank order × slices: `capture`, `estimate` coloured by lift, `lift`,
    `support`, greyed below support); the capture curve (`SLICE_GRID`, 1% … 100%, one line per
    key feature and the `random` diagonal dashed and muted). "Not available" without a key
    feature; the curve not available when capture is not.
- **Deep dive** per key feature in rank order (snapshot cells and rows):
  1. **The group table**, only for a by-level feature (a categorical, or a numeric with at most
     `strata.max_levels` distinct values) or an amount target: `group`, `rows`, `support`,
     `estimate` (coloured by lift), `lift`, plus `median` and `nonzero_share` for regression; no
     interval columns (the charts draw them; `tables/bins` and `tables/levels` keep `low` and
     `high`).
  2. **The group chart** beside **the first strata chart**, one figure of two panels
     (`side_by_side`). The group chart: lift by group with intervals in lift units, support as
     bar text, `null` last (a numeric's bins merged into about `strata.max_levels` groups by
     `merge_bins`, a mass
     point such as 0 its own bar; a numeric shown by level reads its values, `0`, `1`, `2`,
     everywhere, `deep_dives.value_labels`, while ranges and a mass point among them keep
     `[a, b)` and `= v`); the estimate's bars only when no lift exists (a non-positive
     base, decided up front). A strata chart: the same groups, one line per level of a stratum
     variable in its level order (`null` in the null colour), insufficient points greyed.
     Every further strata chart stands alone (one figure holds one legend). A stratum that is the feature itself gets no strata chart and no pivot
     (it would be a diagonal).
  3. A numeric's **box plots by target class** from quartiles (a log axis only when the skew is
     above 2 and every whisker positive) beside **the per-period concordance** (the feature's
     rows of `concordance_per_period`, read in the raw sign of the window's D,
     `raw_sign_window`, which is the window's direction where it has one, so a flip shows below
     0.5; support bars, insufficient periods greyed; "Not available: <reasons>" when no period
     has a value); a categorical's per-period chart alone.
  4. Regression: **the target's boxes per group** (`target_distribution`, table
     `target_quartiles`), alone.
  5. **One pivot table per stratum variable** (the strata pivots, for every key feature): the
     feature's groups down, the stratum's levels across in its level order, the estimate
     coloured by lift, a cell below `strata.min_events` or without rows greyed; stored in
     `tables/strata` with `feature` set.

**Extended**
- **Reference groups**, per modelling tag, label-free; the two sides are the rows the tag
  excludes (tag = 0) and the eligible rows. Each tag's views open with a per-window-period table
  (plus `all`) from the funnel: rows kept, rows excluded and the excluded share; then the
  snapshot's sizes, the composition per stratum side by side, and per key feature the median,
  p10, p90 and non-null share on each side and the standardised mean difference, sorted by its
  absolute value, |SMD| ≥ 0.25 marked "differs" (a description, not a test). A categorical's
  "SMD" is its largest level-share difference, null counted as a level. The stored table is long
  (sections `size`, `composition`, `feature`; the shape is in `eda/population.py`'s docstring).
- **Correlation overview:** the association heatmap of the key features only (no pair among them
  above `max_correlation`, by the selection rule), the method per pair on hover; a key feature
  without any compared pair among them is left out and counted in the subtitle. Beneath it, a
  short table of the candidates each key feature represents (`represented_by`, with their
  association and method). Every candidate pair is in `tables/correlation`; the redundancy
  reading (clusters with concordance and `explained_by_others`) is Feature Checks'.
- **Value profile** (`eda/profile.py::value_profile`, one stored table `tables/profile`):
  every supported candidate in rank order on the snapshot's eligible rows, shown as two tables.
  Numerics: `min`, `p1`, `median`, `p99`, `max` over the finite non-null values (one vectorised
  `quantile` call), the ±infinity share and `missing_share`; a sentinel (−1, 999, 9 999 999)
  shows as a mass point at `min` or `max`. Categoricals: the three largest levels with their
  shares (from the snapshot's cells, blank levels quoted). A kind without a candidate reads "Not
  available". It describes values, not a feature's path, so it is not in the ledger.
- **Concordance per period** (last; `tables/concordance_per_period`): every candidate × window
  period in rank order, read in the window's direction (a flip reads below 0.5), greyed below
  `strata.min_events`, blank where not available (the table's `unavailable` says why). Feature
  Checks' report points here and charts only the features `concordance_unstable` raised.

**Appendix:** the kinds table with the overrides and each column's source; the ledger; the
resolved config (each entry-written value's origin is the header of the file
`resolve_config(save_to=…)` writes, not the report's); the decisions (`show_decisions`); the
collect log; timings (a table: phase, seconds).

**Kinds** (decided in the dataset from the Spark schema, frames' meta): `numeric` (any numeric
type, decimals included), `categorical` (string, boolean), `unsupported` (date, timestamp, array,
map, struct, binary: excluded automatically like lineage, listed in the report, ledger column
`unsupported`). `features.kinds` overrides named candidates. The kinds summary is printed and
shown in the choices block.

**The exploration functions** (`eda/explore.py`) read a `StageResult` only and change nothing.
They cut groups by the deep dive's rules on the snapshot's eligible rows (a numeric by level when
it has at most `strata.max_levels` values, else merged into about `strata.max_levels` groups over
the stage's edges, `deep_dives.dive_group_count`; a categorical's most frequent levels, the rest
`__other__`; null its own group, last), read every label statistic
on the snapshot's eligible rows with a known target and draw with the report's chart builders.
- `pivot_target(result, rows, columns=None, where=None)`: the group summary (estimate, lift,
  counts) by the `rows` dimensions, optionally against `columns`, after a `DataFrame.query`
  filter (bank-style names need backticks); a numeric dimension cut into ten quantile bins, a
  categorical capped at `strata.max_levels` (a candidate's kind from the ledger, any other
  column's from its dtype); bins in bin order, levels by rows, `null` last; coloured by lift
  against the snapshot's base taken before `where`, cells below `strata.min_events` greyed; an
  empty `rows` is refused.
- `lift_by_group(result, feature, by=None)`: a snapshot column's lift by group (the estimate when
  no lift exists), a categorical capped at `LEVEL_CAP` as its level table, greyed below
  `MIN_BIN_SUPPORT`; with `by`, one line per group of `by` (cut as a stratum: `strata.max_levels`
  levels) over the feature's groups (a categorical capped at `strata.max_levels`, as the strata
  chart and pivot), greyed below `strata.min_events`; `by` equal to `feature` is refused.
- `compare_sides(result, feature, tag)`: a modelling filter's excluded rows (`tag == 0`) against
  the modelling population, on every snapshot row (e.g. holders against non-holders), the sides
  as the reference groups take them: a numeric's boxes per side of its finite values, a
  categorical's level shares per side (`strata.max_levels` levels); refused when a side has no
  row, or for a numeric no finite value.
- `rate_by_period(result, feature)`: a candidate's target per window period by its groups, from
  the stage's cells, so the window stays uncollected; greyed below `MIN_BIN_SUPPORT` events. A
  numeric's groups are cut on the snapshot period's cells; a bucket empty there joins the group
  below. Each group is labelled by the buckets it receives across the window, so a label can be
  wider than the deep dive's for the same group. A categorical keeps the snapshot's
  `strata.max_levels` largest levels (one line each), the rest `__other__`.

**Notebook 02** displays `result.views` and never assembles a report: the summary, the
population, the sources and the target, the ranking and the decision slices, the deep dives, one
call of each exploration function, the report's path and what to decide. The how-to-read notes
are in step 3's text and the slices' decision paragraph in step 5's (the report keeps both as
views); it shows no machine-specific numbers. The reference
groups, the correlation overview, the value profile and the appendix are in the report only, which opens in a browser, not inline ([reporting](reporting.md)
open questions).

### Nulls
The rules EDA owns (the null-value register in the record, N-numbers):
1. The framework never fills a null; every statistic treats null as a state of its own (N1).
2. A Spark null and a float NaN are the same null bin; ±infinity is a value (N2).
3. The empty and whitespace-only strings (ASCII whitespace, `counts.BLANK_LEVEL`) are levels,
   shown quoted (`''`, `' '`) like the reserved names; nothing is trimmed. A level's text is
   Spark's cast to string, in the cells and the snapshot tables alike (N3).
4. Shares are over all eligible rows; `dominant_share` counts null as a value (N4).
5. Null is its own bin for every feature, so PSI includes it (N5).
6. Every concordance uses the non-null rows, its support counts those rows only; the nulls'
   information is `null_concordance` (N6).
7. The level encoding is fitted without the null level; the null bin takes no place in the best
   order (N7).
8. Null is a level for Cramér's V and η; Spearman is pairwise-complete with at least 500 shared
   rows, else "not compared" (N8).
9. Standardised mean differences use non-null values, the null share beside them (N9).
10. Kinds detection counts distinct values without null and never reads the pandas dtype (N13).
11. Bin edges come from the non-null snapshot values; the null bin is never merged (N14).
12. `nulls_may_be_zeros` reads `missing_share` over all rows and `zero_share` over non-null rows;
    `nulls_informative` and `missingness_leak` read `null_concordance` (N15; thresholds in
    [feature checks](feature_checks.md)).
13. Every per-feature table shows `missing_share` beside the statistic; a chart shows `null` as
    its own bar; a level table lists `null` (N16).
14. With `eda.bins: null` the null bin stays its own cell and the concordance still excludes it
    (N19).

### The choices block and the warnings
**Choices** (one `CHOICES` table of 31 rows, of which EDA shows 22; three columns: Choice, Value, Alternatives; when
to move to an alternative is the reference template's and these docs' to explain; D-032): automation
level; task and decision (no metric: EDA reads none, and its settings digest does not cover
it, so a stored report could show a stale one); the decision slices (their labels); the
period, the observation window, `w`, the validation
period (shown, never used); the eligibility steps with kind and reason; the candidate count and
patterns; the kinds summary and overrides; the snapshot period; `eda.bins`; the key-feature rule
(`top_n`, `max_correlation`, `include`); the strata variables; the pairwise cap; `replayed_to`
and the hashes.

**Warnings**, numbered, each a rule:
1. Events, one warning with two parts. Fewer than 500 positive events in the snapshot
   (regression: units with a non-zero target): the concordance's third decimal is noise. Fewer
   than 100 converting clients or 200 positive rows over the window: Training's fold metric is
   noisy at this size, so the text advises `training.fold_repeats: 3`, a small trial budget and
   reading differences between runs against their intervals, never fewer folds.
2. A window period below `strata.min_events`: its per-period statistics are insufficient.
3. A stratum level below `strata.min_events`.
4. The contract's null callout: a share of target windows held a null.
5. The snapshot collect above the budget (D-133).
6. All-client EDA (D-030): feature decisions taken from this report have seen test clients'
   labels.

### Code map
- `eda/run.py`: `run_eda(cfg, env, spark) -> StageResult`: resolve, frames, the one
  strata and `include` check on the snapshot (`_check_frame_names`), counts, statistics, views,
  report, ledger, artifacts.
- `eda/population.py`: the headline, funnel, `sources_per_period`, target per period, target by
  stratum and reference groups, from `Frames.log`, the population counts and the snapshot.
- `eda/ranking.py`: `count_levels`, `feature_statistics` (on `statistics/scope.py`'s
  `scope_statistics`), `rank_features` (the ranking table from the cells) and
  `select_key_features(ranking, association, rule)`; `list_key_features(ranking)` is the order
  every view shows the key features in: the listed ones first, then the top-N, each by rank.
- `eda/deep_dives.py`: `MIN_BIN_SUPPORT = 20`; one deep dive per key feature (`group_table`,
  quartiles, `target_quartiles_by_group`, the per-period concordance);
  `concordance_per_period` (every ranked candidate's, stored); `strata_pivots`
  (every key feature × each stratum variable but itself); `dive_group_count` (by level or about
  `strata.max_levels` groups), `numeric_groups`, `merged_groups`, `value_labels`, `box_table`.
- `eda/slices.py`: `slice_shares`, `skipped_slices`, `ordered_numeric_bins`,
  `ordered_categorical_bins`, `slice_tables` (the decision slices over the key features, cut by
  `statistics/capture.py`).
- `eda/profile.py`: `value_profile` (the value profile).
- `eda/report.py`: `build_views`, `report_sections` (the four parts), `eda_warnings`; the chart
  builders the exploration functions share (`group_chart`, `strata_chart`, `boxes`).
- `eda/explore.py`: `pivot_target`, `lift_by_group`, `compare_sides`, `rate_by_period`.
- Imported: `dataset/frames.py` (`build_frames`), `dataset/counts.py` (edges and levels, the two
  passes, the population counts), `statistics/` (`cells.py`, `concordance.py`, `scope.py`,
  `capture.py`, `distributions.py`, `intervals.py`, `association.py`), `tasks.py`, `reporting/`
  (`html.py`, `charts.py`, `blocks.py`, `theme.py`), `artifacts.py`, `ledger.py`.

Call flow: Level 2's numbered list. Reading order for review: `statistics/concordance.py` →
`statistics/cells.py` → `statistics/scope.py` → `dataset/counts.py` → `eda/ranking.py` →
`eda/slices.py` → `eda/run.py` → `eda/report.py` → `eda/deep_dives.py` → `eda/population.py` →
`eda/explore.py`.

### Interface
- **Public** (`core_modelling.eda`; the exploration functions are described under "The views",
  `result` is a `StageResult`): `run_eda(cfg: UseCaseConfig, env:
  EnvironmentConfig, spark: SparkSession) -> StageResult` (resolves the config itself);
  `pivot_target(result, rows: str | list[str], columns: str | None = None, where: str | None =
  None) -> Styler`; `lift_by_group(result, feature: str, by: str | None = None) -> go.Figure`;
  `compare_sides(result, feature: str, tag: str) -> go.Figure`; `rate_by_period(result, feature:
  str) -> go.Figure`; the result is a `StageResult` (`core_modelling.artifacts`, D-137).
- **CLI:** `python -m core_modelling run <config> [<config> …] --stages eda` (`--stages eda
  feature_checks` runs Feature Checks after it).
- **`StageResult(tables, ledger, log, meta, paths, views, frame, config)`:** `views` the Stylers
  and figures the report embeds (the keys and what each holds: `eda/report.py`'s module
  docstring);
  `frame` the collected snapshot; `config` the resolved config.
- **Config** (fields owned by [config](config.md); every field loggable at stage `eda`, outside
  the data-definition hash):

| Field | Default | Meaning |
|---|---|---|
| `eda.snapshot` | `last` | the window's last period, or a window period date |
| `eda.bins` | `100` | quantile bins per numeric; `null` = every value a bin (exact) |
| `eda.key_features.top_n` | `10` | key features from the ranking, both levels |
| `eda.key_features.include` | `[]` | candidates always deep-dived, on top of N |
| `eda.key_features.max_correlation` | `0.9` | the skip threshold on \|association\| |
| `features.kinds` | `{}` | `{column: numeric \| categorical}` overrides |

  EDA also reads `strata.variables`, `strata.max_levels` and `strata.min_events`, and for the
  decision slices `evaluation.slices` and `decision` (`type`, `n`); all of them are in EDA's
  settings digest, so a change to any makes `eda/` stale and its report is never out of date
  with the config.
- **Artifacts** under `<use_case>/04_feature/<ddh>/eda/` (`environment.feature_dir(env, cfg,
  "eda")`, D-136), written by `artifacts.write_stage` to a temporary folder renamed on
  success (leftover `.tmp-*` / `.old-*` siblings from a crash make it fail loud). The report is
  rendered before anything is written; then Feature Checks' folder is removed, the ledger saved
  (`save_ledger(ledger, folder, {"data_definition_hash": ddh, "runs": {"eda": run_token}})`, a
  fresh sidecar) and the stage folder written last, `report.html` passed as one of
  `write_stage`'s `texts` so the rename commits it with the rest; `eda.json` is the commit
  marker:
  - `eda.json` (`schema_version: 6`: the json carries the sources' digest, its settings digest
    covers `decision.type` and `decision.n`, not the whole `decision`, its tables include
    `edges`, and the report's audit-log appendix names no run, so a registered version can hold
    the report; another version is refused by `read_stage`: rerun EDA, then Feature Checks, once per
    use case; `stage`, `tables`, plus the stamped framework
    version and time): `artifacts.stage_identity(resolved, "eda", env)`, that is `entity`,
    `config_hash`, `data_definition_hash`, `resolved_input_hash`, `hash_version`, `replayed_to`, `settings_digest`
    and `settings` (the digested values at `SETTINGS_PATHS_BY_STAGE["eda"]`: `features.kinds`,
    `strata`, `eda`, `time.validation_period`, `decision`, `evaluation.slices`; the validation
    period decides the compared periods and the D-088 counts yet sits outside the data-definition
    hash, so a changed one makes EDA stale for Feature Checks); `sources_digest` and `sources`
    (each logical source the config reads, with its environment entry: format and
    path or table; the data-definition hash names sources by logical name only, so pointing one
    at other data makes EDA stale for Feature Checks, naming the source); `run_token`
    (`artifacts.new_run_token`, also in the ledger's sidecar), `snapshot_period`, `compared_periods`
    (`window`, `gap`, `latest`), `population` (the counts per period), `window_levels`,
    `over_ceiling`, `clients`, `key_features` (`{feature: top_n | listed}`), `represented_by`,
    `candidates`, `kinds`, `kind_overrides`, `unsupported`, `lineage`, `collect`, `snapshot_base`,
    `slices` (label → share of the snapshot's labelled rows), `warnings`, `headline`, `timings`
    (seconds per phase, `concordance_per_period` its own; `cells`, the cells counted;
    `cells_estimate`, the estimate before the passes, null unless `eda.bins` is null); `log.json`
    beside it holds the run's log entries;
  - `tables/*.parquet`: `cells` (`CELL_COLUMNS`, `sum_y2` among them), `client_constant`,
    `edges` (the numeric bin edges at full precision), `population`, `funnel`, `sources`,
    `target_per_period`, `ranking`, `correlation`,
    `concordance_per_period` (every candidate), `slices`, `capture_curve`, `profile`, `bins`,
    `levels`, `quartiles`, `per_period` (the key features' rows of it), `strata`,
    `reference_groups`, and `target_quartiles` when the task has a target distribution
    (regression); the deep-dive and slices tables keep their columns when empty (the clusters are Feature
    Checks', cut at its `redundancy.correlation_max`);
  - `resolved_config.yml`, `report.html`;
  - beside it, `ledger.parquet` + `_ledger.json`, created by EDA ([feature
    ledger](feature_ledger.md)).

### Lessons from the crunch
- Charts that showed nothing at low prevalence (T16): lift, intervals, axes from the data.
- Mutual information was useless at 0.04–0.2% prevalence and took 30–40 min
  ([lessons](../context/lessons.md), statistical lessons): not built; concordance instead.
- The 30–40 min runtime: Spark aggregates and one collected period; timings recorded.
- Notebooks copied per product: one config-driven notebook, shipped in the wheel (notebook 02).
- EDA was run last because it gave no insight: the content is fixed, not the order.
- Sampling the analysis population would have made the statistics approximate (T24).

## Open questions
- **Unverified:** the bank-side timing of the two Spark passes (CPU in proportion to rows ×
  features); measure at the December pre-release.
- Whether the per-feature pandas work (quartiles, strata pivots, reference groups) at 300 features
  × a 5M-row snapshot needs a cap beyond the 50,000-row pairwise cap: measure in the bank.
- The theme file from `conf/local/` (M4).
- For M4, noted and not built: a two-part ranking for zero-inflated amounts (the concordance
  of zero against non-zero, then the concordance on the non-zero rows); views that compare two
  data definitions of one use case (eligibility variants).
- Waiting: EDA repeating Target Factory's occurrences per period for a framework-built
  target (agreed at review 3; only Target Factory's part is built).
- Considered at review 3 and left out, all four: strata by compared period, stored counts for
  the gap and latest periods, entries and exits, unlabelled rows per period.
- **Not tested end to end:** `run_eda` on a one-period window, which the schema allows. The
  lagged pass's refusal and Feature Checks' "not available" for it are tested separately.
