# EDA
**Status:** built (2026-12-22) · **Legacy:** `src/feature_stats.py`, `src/plots.py`, `notebooks/EDA.ipynb`
**Related:** [questions and answers](../guides/eda_fc_faq.md) · [dataset](dataset.md) (the frames) ·
[feature checks](feature_checks.md) (reads EDA's artifacts; owns the flag and hold-out rule) ·
[feature ledger](feature_ledger.md) (the ledger's columns) · [training](training.md) ·
[reporting](reporting.md) (the renderer, the chart rules) · [config](config.md) (the fields) ·
[audit log](audit_log.md) · [test harness](test_harness.md) (the traps) · D-023, D-029, D-030,
D-031, D-032, D-035, D-036, D-050, D-082, D-088, D-125, D-129, D-132, D-133, D-134, D-135, D-136,
D-137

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
  (reads only EDA's artifacts); Training (the ledger; the population counts).
- **Key numbers:** N = 10 key features; `eda.bins` = 100 quantile bins; a warning below 500 events
  in the snapshot, or below 100 converting clients or 200 positive rows over the window;
  `MIN_BIN_SUPPORT` = 20 events per bin.
- **Run it:** `run_eda(cfg, env, spark)`, `python -m core_modelling run <config> --stages
  eda`, or `notebooks/02_eda.ipynb`.

## Level 2: How it fits together
### What drives what
- **Two data shapes, one engine.** The snapshot (pandas, every row after the analysis filters)
  serves what needs rows: bin edges, the correlation matrix, quartiles, strata tables, reference
  groups. `Frames.rows` (Spark, never collected: the eligible rows of the compared periods) feeds
  the passes that write the counts table. Every per-feature statistic is a sum over cells: the
  snapshot's value reads the snapshot period's cells, its `*_window` twin the window periods'.
- **What belongs where.** EDA *understands*: population, target, key features, strata. Feature
  Checks *gates*: findings, flags and notes, the hold-out ([feature checks](feature_checks.md)).
  Training *selects*, on the train split only, recomputing its own statistics (D-030).
- **What later stages reuse.** Feature Checks reads the tables, the ledger and `eda.json`, and
  refuses a run whose EDA settings changed or whose ledger is another EDA run's. Training reads the
  ledger and compares its per-period counts with `eda.json`'s (D-088). Whatever buckets new rows as
  EDA did reads the numeric edges from `tables/edges`, never the cells' rounded labels.
- **An EDA rerun** removes Feature Checks' folder and ledger columns.
- **The per-task spec** (`tasks.py`, D-050) supplies every task-specific piece: the target bins,
  the group summary (rate or mean, interval, lift), the rare effect, the standard error, the
  events warning, the headline. Binary and regression share every shape.

### How one run flows
1. Resolve the config (the audit log replayed), check the column names it holds against the saved
   model input's candidates, and refuse a leftover folder of an interrupted write, all before any
   Spark work.
2. Build the frames: the snapshot collected with its size printed (D-133), `Frames.rows` left in
   Spark, the funnel and population counts from Spark. Check the strata and `include` names
   (requirement 12).
3. Read the kinds from the frames' meta (Spark schema plus `features.kinds`).
4. Cut the bins: the edges per numeric and the target's bins from the snapshot, the levels per
   categorical from the window.
5. Spark passes: the current cells, then the lagged cells.
6. The client-constant table and the window's effective clients; only result tables leave Spark.
7. Compute every statistic per feature from the cells, snapshot and window twins, and the
   association matrix on the snapshot.
8. Rank; choose the key features with the correlation skip; then every candidate's concordance
   per window period.
9. Build the population views, the key features at the decision's slices, the value profile, the
   deep dives with their strata pivots, and the warnings.
10. Render the report, then write: Feature Checks' folder removed, the ledger saved with EDA's
    columns, `eda/` written last through a temporary folder. A render error thus leaves the
    previous `eda/` and ledger untouched.

### Function structure in brief
`core_modelling/eda/` orchestrates and shows; the calculations are in `statistics/`:
- **Counting:** `counts.py` (the Spark passes, the edges and levels).
- **Tables:** `population.py`, `ranking.py`, `slices.py` with `capture.py`, `profile.py`,
  `deep_dives.py`.
- **Showing:** `charts.py`, `warnings.py`, `report.py` (the views and the report's parts).
- **Entry points:** `run.py` (`run_eda`) and `explore.py` (the four exploration functions).

The frames come from `dataset/`, the report pieces from `reporting/`, the folder handling from
`artifacts.py` and the ledger from `ledger.py` (D-137).

### How it is checked
- **Statistics against exact oracles** (`roc_auc_score`, `kendalltau`) and on simulated null
  features (`tests/test_statistics.py`, `tests/test_statistics_distributions.py`).
- **The counts passes** against a pandas recount, no label or validation row reaching them
  (`tests/test_counts.py`).
- **The stage and its report,** binary and regression, on the synthetic data (`tests/test_eda.py`,
  `tests/test_eda_modules.py`).
- **The trap acceptance test** (`tests/test_traps.py`, [test harness](test_harness.md)): the window
  statistics the findings cite, the bins, the population counts.

## Level 3: Details
### Requirements and design constraints
1. **Standalone.** Runs alone from a config and writes its report (D-036). `autonomous` runs it
   automatically (D-031). Training refuses without EDA's artifacts for the same data-definition
   hash (`CLAUDE.md` §4.13).
2. **Population and target:** the funnel per window period; the reference groups (each modelling
   tag's rows against the modelling population, label-free, D-129); the base rate per period over
   the whole window, whatever the snapshot, with positive rows beside positive events (D-082); the
   base rate by each stratum variable.
3. **Population counts per compared period** in `eda.json` (D-088). Training refuses a panel whose
   eligible, known-target or positive rows in a window period differ from them, so a restated
   source period in the window stops it until EDA and Feature Checks are rerun (`CLAUDE.md` §4.10).
   The gap and latest periods are not compared.
4. **Populations** (`CLAUDE.md` §4.4, D-030). The snapshot holds every row after the analysis
   filters, labels included; every label statistic uses the eligible rows only. The train/test
   split happens after Feature Checks; the report states that feature decisions taken from it
   have seen test clients' labels.
5. **Time discipline.** Outside the window the label is dropped before any aggregation; the
   validation period is never read.
6. **Univariate ranking** of every supported candidate, snapshot and window twins, written to the
   ledger.
7. **Low prevalence by design:** rates as lift against the base rate, with intervals and counts; a
   cell below support is greyed as insufficient, its interval still drawn, never hidden (T16).
8. **Iterative analysis:** the exploration functions answer the next question on the stage result;
   the report itself stays tight.
9. **Fast at bank size:** the window is never collected; the passes use Spark SQL and JVM
   transformers only, no pandas UDF, since nothing Python-side is proven on the bank's executors;
   timings in `eda.json`.
10. **Task-agnostic:** one counts-table shape, one statistics engine, no binary assumption in a
    table or column name.
11. **Reproducible:** every number follows from the resolved config and the data-definition hash; a
    rerun rewrites `eda/` whole.
12. **Names checked right after the snapshot is collected.**
    - Every name in `strata.variables` and `eda.key_features.include` must be a supported candidate;
      the error names the closest ones.
    - A modelling tag as a stratum is refused: it is 1 on every eligible row, and its two sides
      are in the reference groups (D-129).
    - A numeric stratum with more than `strata.max_levels` distinct values is refused with the
      ways out: raise `strata.max_levels`, declare the column `categorical` in `features.kinds`
      (its most frequent levels are kept), or bin it upstream.
13. **Informs only:** EDA drops no row and no feature and writes no audit-log entry.
14. **No row-level chart:** every chart is drawn from cells or quartiles, so no client is ever
    plotted and nothing needs sampling. Report content comes from functions; a notebook displays
    `StageResult.views` and never assembles a report.

### The snapshot and the compared periods
- **`eda.snapshot`:** `last` (the window's last period: the most recent features with matured
  labels) or a period date inside the observation window.
- **The snapshot's columns:** the keys, the supported candidates, the modelling tag columns,
  `eligible`, `target` and `split`. Lineage and unsupported columns are dropped before the collect.
- **The compared periods** (eligible rows only): every window period, the gap periods between the
  window and the validation period, and the latest period the data holds; never the validation
  period. The latest period is included only when it lies after the validation period. With
  `time.validation_period: null` there is no gap, and the latest period is the last one after the
  window. Without a latest period Feature Checks' latest-period findings are "not available"
  ([feature checks](feature_checks.md#the-compared-periods)).
- **Kinds,** decided from the Spark schema: `numeric` (any numeric type, decimals included),
  `categorical` (string, boolean), `unsupported` (date, timestamp, array, map, struct, binary:
  excluded automatically like lineage, and listed). `features.kinds` overrides named candidates, in
  practice a numeric read as `categorical`: setting a string or boolean to `numeric` is refused
  (nothing is cast), and so is any override of an unsupported type; convert those upstream.
- **Population counts** (Spark, after the analysis filters), per compared period: `rows`,
  `eligible_rows`, `known_target` (eligible rows with a known target) and `positive_rows` (a
  non-zero target, for both tasks). A unit has one row per period, so these also count units. The
  labelled counts (`known_target`, `positive_rows`) exist for window periods only.

### The counts table
**One row per cell:** `feature, period, lagged, fold, bin, bin_order, is_null, target_bin, n, sum_y,
sum_y2`. `n` counts rows, `sum_y` and `sum_y2` the target and its square (a regression mean's
interval), both null where there is no label. `fold` is a categorical's client fold, a hash of the
client into 5, set on the window's cells for the cross-fitted encoding.

**Two passes** over the eligible rows, each one explode and one group-by, so the shuffle carries
cells, not rows:
- **Current:** each feature's value against its own period's target.
- **Lagged:** each feature's value one period back against the current period's target, for the
  window periods after the first. A one-period window has no lagged cells.

Beside them, the **client-constant table** gives, per feature, the share of clients with at least two
non-null values whose value never changes in the window (in chunks of 50 columns, T27).

**A numeric's bins** (T25), cut on the snapshot's eligible rows:
- a **mass point**, a value holding at least `1 / eda.bins` of the non-null rows, is its own bin,
  and so is 0 whenever it occurs, since the zero share is read from that cell;
- the remaining values are cut into equal-share bins, so no other bin holds more than about
  `2 / eda.bins` of the rows, where plain quantile edges collapse on a zero-inflated column;
- a numeric with at most `eda.bins` distinct values uses its values; ±infinity takes no edge and
  lands in the outer bins;
- a finer reading is a higher `eda.bins`, a whole number of at least 2.

**A numeric's labels** read `< e`, `[e, e')`, `≥ e` or, for one value, `= v`, and next to a
single-value bin the bracket shows which side holds the value; merged bins read their outer range.
There is no thousands separator; a whole number below 1e15 prints whole, any other number to six
significant digits, or all of them exactly when the short texts would read alike or out of order.
The edges themselves are in `tables/edges` at full precision.

**A categorical's bins:** the window's 50 most frequent levels (`LEVEL_CAP`), the rest
`__other__`, a level unseen in the window `__new__`. For a categorical with more than 10,000 window
levels (`POOLED_LEVEL_CAP`) every level not kept is `__other__`, and `new_levels` is "not
available". A level's text is its value as a string, an integral number as its integer (`1`, `3`,
for doubles and decimals alike), the same in the cells, the snapshot tables and Training's encoder.

**Null** is its own bin for every feature. **Target bins:** binary, the two values; regression, 20
quantile bins of the snapshot's known targets with 0 its own.

**Sizes:** under 600,000 cells for a binary task on the canonical synthetic data, about twenty
times that for regression; a few MB of parquet.

### The statistics
Every statistic is a function in `core_modelling/statistics/` of one feature's cells over a set of
periods: the snapshot, the window pooled, one period, the lagged cells. This section owns the
definitions.

| Statistic | Definition |
|---|---|
| `missing_share` | null rows / rows |
| `zero_share` | rows equal to 0 / non-null rows |
| `dominant_share` | the most common value's share, null counted as a value |
| `levels` | distinct non-null values on the snapshot rows, before the level cap |
| `concordance` | Somers' D rescaled to [0.5, 1], direction taken out; a categorical's is cross-fitted and read in the encoding's direction, so it may read below 0.5 |
| `direction` | `+`, `-`, or none below 0.5 + 2 SE; a categorical's is `+` or none |
| `null_concordance` | the null indicator's concordance, for a missing share in [0.005, 0.995] |
| `concordance_best_order` | bins merged to ten, ordered by shrunk rate, then the concordance; numerics only |
| `non_monotone` | best order ≥ plain + max(0.03, 4 · SE) |

**Concordance.** D = (concordant − discordant) / pairs in different target bins, on the table of
bins × target bins, nulls left out; concordance = (1 + |D|) / 2.
- For a 0/1 target it is the AUC of the binned feature. At 100 bins a continuous feature's is pulled
  towards 0.5 by at most 1% of its distance from it; a feature with at most `eda.bins` distinct
  values is exact. For an amount, the 20 target bins move it by about 0.01 (T32).
- A per-period or lagged value is read in the window's direction, (1 + sign · D) / 2, so a flip
  reads below 0.5.
- **Per period** (`tables/concordance_per_period`): every candidate's, read in the window's raw sign
  with its SE on the period's own rows. A period below `strata.min_events` is marked
  `insufficient`, a display mark only: Feature Checks tests it all the same.

**Standard error** (D-082). Binary, Hanley–McNeil in events: SE² = [A(1 − A) + (n₁ − 1)(A/(2 − A) −
A²) + (n₀ − 1)(2A²/(1 + A) − A²)] / (n₁n₀), at max(A, 1 − A); near 0.5 about 1/√(12 n₁), so 0.013 at
500 events. Regression, Kendall's null SE, ½ √(2(2n + 5) / (9n(n − 1))) · √(1 − Σp³) / (1 − Σp²) over
the target-bin shares p, since a zero-inflated target widens the spread. Both are floored at 0.005.
In the audit's simulations (2026-12-22) both ran up to 25% too wide on a strong feature (AUC 0.86)
and 5% too narrow at 90% zeros.
- **Effective clients.** The same client is labelled in every window period, mostly with the same
  label, so a window SE counts clients, not rows: the pooled counts are scaled by Kish's
  (Σ m)² / Σ m² over the clients' row counts m (T33). One ratio serves the whole run, so for a
  feature filled only for the clients present throughout the SE is up to about 1.3× too small.
- **The null indicator** has two values, so its concordance varies less: binary, ½ √(t₁(1 − t₁)/n₁ +
  t₀(1 − t₀)/n₀), with t the null share among events and non-events and n their effective clients;
  regression, Kendall's null SE times √(3p(1 − p)), p the null share. Same floor. Feature Checks
  takes it at a finding's threshold, Training's floor at 0.5.

**Level encoding.** A level's score is (`sum_y` + k · base) / (n + k): shrinkage towards the
window's base by a prior of `ENCODING_PRIOR` = 50 pseudo-events (k = 50 / base rate rows; regression:
50 rows), one constant that EDA, Feature Checks and Training share. `strata.min_events` moves no
concordance.
- **Cross-fitted by client fold.** An order read on the rows it was fitted on flatters noise, and
  fitting on other periods does not help, since they hold the same clients. So each fold's levels are
  ordered by the encoding fitted on the other folds' window cells, and only pairs inside a fold count
  (T33).
- **Its SE is multiplied by 1.5** (`CROSS_FIT_SE_INFLATION`), the upper end of the spread measured
  without signal (1.35–1.5×, 2026-11-04): each fold's order carries the other folds' noise.

**Best order.** What a ten-leaf tree on the feature would reach, so an inverted U ranks where its
information puts it. Ordering by the data gains about 2 SE on a null feature, hence the margin of
4 SE: it marks 0–2% of null numerics at every size (2026-11-04). A categorical needs none: its
encoding order is its best order. The window's twin is in `tables/ranking` only; Feature Checks'
`too_strong` reads it.

**Across periods.** Cochran's Q with weights 1/SE² and k − 1 degrees of freedom; the periods share
clients, so it is conservative.

**Distributions.** PSI, new levels and the rare effect are used by Feature Checks alone and described
with its [findings](feature_checks.md#the-finding-table). The standardised difference is Cohen's d
on non-null values; for a categorical, the largest level-share difference, null a level. Where fine
bins are merged into about ten groups, a mass point keeps its own group.

**Association** (T28, T29), on a seeded sample of 50,000 snapshot rows: Spearman, pairwise complete;
Cramér's V; the correlation ratio η on ranks for a mixed pair; null a level of a categorical. A pair is
**"not compared"** (NaN) with fewer than 500 shared filled rows, with a constant side, or with a
categorical of fewer than 10 rows per level, where V and η of unrelated columns read about √(levels /
rows). Clusters and `explained_by_others` are [Feature
Checks'](feature_checks.md#redundancy).

**Intervals.** Wilson for a rate, t for a mean, both 95%. **Lift** is the group's rate (mean) over the
base; it needs a positive base, else it is "not available" and the estimate is shown.

**Support.** Events for binary, units with a non-zero target for regression: `strata.min_events` for
strata tables and per-period statistics, `MIN_BIN_SUPPORT` = 20 for bins and levels in the deep
dives. Below it a cell is greyed, never dropped. A statistic that cannot exist is decided before
computing and named in the ranking's `unavailable` (D-035).

### The views
Report order: summary → core → extended → appendix. Snapshot views use the snapshot period; the
funnel, the sources and the target per period the compared or window periods. The chart rules are
[reporting](reporting.md)'s.

**Summary**
- **Choices** (D-032): the automation level, task and decision, the decision slices, the time
  fields, the eligibility steps with their reasons, the candidates and kinds, the snapshot, the bins,
  the key-feature rule, the strata, the pairwise cap, the hashes. No metric: EDA reads none.
- **How to read:** concordance, lift, intervals, grey, null.
- **Headline:** the snapshot's eligible rows, clients, events and base rate with its interval
  (regression: mean, median, p10, p90, zero share); the window's rows, positive rows and events.
- **[Warnings](#the-warnings).**

**Core**
- **Funnel per window period:** spine rows, after each analysis filter, tagged per modelling filter,
  eligible.
- **Sources per period** (`tables/sources`): the spine's rows, then per joined feature source the
  share of them it matched. A share well below 1 means that source's columns are null for the rest;
  a drop in the latest periods, a source that arrives late.
- **Target per period:** rows, positive rows and events, the estimate with its interval, plus the
  pooled row, its interval on effective clients.
- **Target by stratum:** the top `strata.max_levels` levels by rows, the rest `__other__`, `null` last.
  This is the stratum's order everywhere, so a level keeps its colour across the report.
- **Univariate ranking,** one row per supported candidate, by the **ranking value**: the plain
  concordance, or the best order for a `non_monotone` feature. `tables/ranking` keeps every column,
  among them `raw_sign` and `raw_sign_window`, the direction without the 2-SE threshold. Below it,
  the columns excluded automatically.
- **Key features:** walk the ranking and skip a candidate whose |association| with a key feature
  already chosen exceeds `eda.key_features.max_correlation` (listed with `represented_by`); stop at
  `top_n`. The `include` features are chosen first, never skipped, and come on top of N. Every view
  shows the listed ones first, then the top N, each by rank. A pair not compared never skips.
- **[At the decision's slices](#at-the-decisions-slices).**
- **Deep dive** per key feature:
  1. the group table, for a by-level feature (a categorical, or a numeric with at most
     `strata.max_levels` values) or an amount target;
  2. the lift by group with intervals, a numeric merged into about `strata.max_levels` groups,
     beside the first strata chart (the same groups, a line per level of the stratum); further
     strata charts alone;
  3. a numeric's box plots by target class beside its concordance per period; a categorical's
     per-period chart alone;
  4. regression: the target's boxes per group;
  5. one pivot per stratum variable: groups down, levels across, coloured by lift.

  A stratum that is the feature itself gets no strata chart and no pivot.

**Extended**
- **Reference groups,** per modelling tag, label-free: the rows kept and excluded per window
  period; the sizes and the composition per stratum of the two sides; per key feature its median,
  p10, p90 and non-null share on each side with the standardised difference, "differs" from 0.25 (a
  description, not a test).
- **Correlation overview:** the association heatmap of the key features, then the candidates each one
  represents. Every pair is in `tables/correlation`.
- **Value profile** (`tables/profile`): a numeric's `min`, `p1`, `median`, `p99`, `max` and ±infinity
  share, a categorical's three largest levels. A sentinel (−1, 999) shows at `min` or `max`.
- **Concordance per period:** every candidate × window period in rank order.

**Appendix:** the kinds with the overrides and sources, the ledger, the resolved config, the
decisions, the collect log, the timings (seconds per phase and the cells counted).

### At the decision's slices
What one key feature alone reaches as a list on the snapshot's labelled rows (one per client). It is
in sample and descriptive: never a baseline or a metric (`CLAUDE.md` §4.3). It is also a leak cue: a
key feature whose slices capture far more than the others' is a candidate for Feature Checks.
- **The slices:** `decision.n` first for a `top_n` decision, then `evaluation.slices`, as shares of
  the labelled rows. A count above those rows is left out and named in the caption.
- **The list's order** is the rule a person could apply, the null bin last: a numeric by value in its
  raw sign (a non-monotone feature's list takes one end only); a categorical per client fold by the
  encoding fitted on the other folds, as its concordance.
- **Per slice** (`tables/slices`): rows, support, the estimate with its interval (the order treated
  as fixed), the lift and the **capture**, the slice's share of the positives or of the amount.
  Capture and lift need a positive base; capture also a target that is never negative.
- **The views:** a paragraph on the decision (what a perfect and a random list would reach), the table
  and the capture curve. "Not available" without a key feature, and when no slice is configured or
  every count is above the labelled rows.

### The warnings
In the report's order, each a rule:
1. **Few events:** fewer than 500 in the snapshot (the concordance's third decimal is noise), or
   fewer than 100 converting clients or 200 positive rows over the window (Training's fold metric is
   noisy: use `training.fold_repeats: 3` and a small trial budget, never fewer folds).
2. **A window period** below `strata.min_events`.
3. **A stratum level** below `strata.min_events`.
4. **Nulls in target windows:** the contract check's share.
5. **Joins,** one line each: a source that has rows in a period but matched none of the spine's, and
   an upstream target whose last labels may be immature or cannot be checked.
6. **The snapshot's collect** above the budget (D-133).
7. **Always:** feature decisions taken from this report have seen test clients' labels (D-030).

### Nulls
The null rules of EDA and Feature Checks, cited elsewhere by their N-number:

| Rule | What holds |
|---|---|
| N1 | The framework never fills a null; every statistic treats null as a state of its own. |
| N2 | A Spark null and a float NaN are the same null, in the bins and in the eligibility steps; ±infinity is a value. |
| N3 | An empty or whitespace-only string is a level, never trimmed; it is shown quoted (`''`, `' '`), and so is a real level named like a reserved bin (`'null'`). |
| N4 | Shares are over all eligible rows; `dominant_share` counts null as a value, so one value plus nulls is not constant. |
| N5 | Null is its own bin for every feature: PSI includes it, and a null share that appears only in the latest period counts towards `new_levels`. |
| N6 | Every concordance and its support use the non-null rows; the nulls' own signal is `null_concordance`. |
| N7 | The level encoding is fitted without null; the null bin takes no place in the best order. |
| N8 | Null is a level for Cramér's V and η; Spearman is pairwise complete. |
| N9 | Standardised differences use non-null values, the null share beside them. |
| N10 | A row with a null target is counted as eligible and is out of every labelled statistic. |
| N11 | A lagged value is null when the client has no eligible row in the previous period or that value was null; such rows are out of the lagged concordance, and `lagged_signal_drop` states their share. |
| N12 | `client_constant` ignores nulls: a client whose non-null values are all equal is constant, whatever nulls lie between them. |
| N13 | Kinds come from the Spark schema, never from the pandas dtype. |
| N14 | Bin edges come from the non-null values; the null bin is never merged. |
| N15 | `nulls_may_be_zeros` reads the missing share over all rows and the zero share over the values; `rare_value_leak` and `near_constant`'s detail read the filled rows only. |
| N16 | Every per-feature table shows the missing share beside the statistic; a chart shows `null` as its own bar, a level table as its own row. |
| N18 | No row is ever dropped for a null; `high_missing` is a flag like any other. |

### Code map
- `eda/run.py`: `run_eda`. `eda/counts.py`: `bin_edges`, `window_levels`, `count_cells`,
  `count_lagged_cells`, `client_constant_shares`, `window_clients`.
- `eda/population.py`: the headline, funnel, sources, target tables and reference groups.
  `eda/ranking.py`: `feature_statistics`, `rank_features`, `select_key_features`,
  `list_key_features`.
- `eda/slices.py`: the decision slices, cut by `eda/capture.py`. `eda/profile.py`: the value profile.
  `eda/deep_dives.py`: the deep dives' tables, `concordance_per_period`, `strata_pivots`.
- `eda/charts.py`: `group_chart`, `strata_chart`, `boxes`, shared with `eda/explore.py`.
  `eda/warnings.py`: `eda_warnings`. `eda/report.py`: `build_views`, `report_sections`.
- `statistics/`: `cells.py` (pooling, shares), `concordance.py` (the concordance, its SEs, the
  encoding, the best order, Cochran's Q), `scope.py` (a feature's concordance over a scope and the
  rules every stage shares; the one module here that reads the per-task spec), `levels.py` (the
  level labels and caps), `distributions.py`, `intervals.py`, `association.py`.
- **Reading order for review:** `statistics/concordance.py` → `cells.py` → `scope.py` →
  `eda/counts.py` → `eda/ranking.py` → `eda/slices.py` → `eda/run.py` → `eda/report.py`.

### Interface
- **Public** (`core_modelling.eda`, [architecture](../architecture.md#public-api)):
  - `run_eda(cfg, env, spark) -> StageResult`: resolves the config itself; `frame` is the collected
    snapshot, `views` what the report embeds.
  - `pivot_target(result, rows, columns=None, where=None)`: the group summary by any snapshot
    columns after a `DataFrame.query` filter, a numeric cut into ten quantile bins.
  - `lift_by_group(result, feature, by=None)`: a column's lift by group, or one line per group of `by`.
  - `compare_sides(result, feature, tag)`: a modelling filter's excluded rows against the modelling
    population, on every snapshot row.
  - `rate_by_period(result, feature)`: the target per window period by the feature's groups, from
    the cells.

  The four read the stage result only and change nothing. They cut groups as the deep dives do; which
  level cap applies where is in `eda/explore.py`'s docstring.
- **CLI:** `python -m core_modelling run <config> [<config> …] --stages eda`.
- **Config** ([config](config.md) owns the fields):

| Field | Default | Meaning |
|---|---|---|
| `eda.snapshot` | `last` | the window's last period, or a window period date |
| `eda.bins` | `100` | quantile bins per numeric, at least 2 |
| `eda.key_features.top_n` | `10` | key features from the ranking, both levels |
| `eda.key_features.include` | `[]` | candidates always deep-dived, on top of N |
| `eda.key_features.max_correlation` | `0.9` | the skip threshold on \|association\| |
| `features.kinds` | `{}` | `{column: numeric \| categorical}` overrides |

  EDA also reads `strata.*`, `time.validation_period`, and for the slices `evaluation.slices`,
  `decision.type` and `decision.n`. All of these are in its settings digest, so a change to any
  makes `eda/` stale for the stages after it.
- **Artifacts** under `<use_case>/04_feature/<ddh>/eda/` (D-136), written to a temporary folder and
  renamed; a leftover `eda.tmp-*` or `eda.old-*` from a crash is refused at the next run's start.
  `eda.json` is the commit marker.
  - `eda.json` (`schema_version` 6; another version is refused, rerun EDA):
    - the stamp: `stage`, `framework_version`, `written_at`, `tables`;
    - the identity: `entity`, `config_hash`, `data_definition_hash`, `resolved_input_hash`,
      `hash_version`, `replayed_to`, `settings_digest` and `settings` (the digested values),
      `sources_digest` and `sources` (each source's environment entry, so pointing a source at
      other data makes EDA stale), `run_token` (also in the ledger's sidecar);
    - the content: `snapshot_period`, `compared_periods` (`window`, `gap`, `latest`), `population`,
      `window_levels`, `over_ceiling`, `clients`, `key_features`, `represented_by`, `candidates`,
      `kinds`, `kind_overrides`, `unsupported`, `lineage`, `collect`, `snapshot_base`, `slices`,
      `warnings`, `headline`, `timings` (`seconds` per phase, `cells`, `association_seconds`).
  - `tables/*.parquet`: `cells`, `client_constant`, `edges`, `population`, `funnel`, `sources`,
    `target_per_period`, `ranking`, `correlation`, `concordance_per_period`, `slices`,
    `capture_curve`, `profile`, `bins`, `levels`, `quartiles`, `strata`, `reference_groups`, and
    `target_quartiles` for regression. The deep-dive and slices tables keep their columns when
    empty.
  - `log.json`, `resolved_config.yml`, `report.html`; beside the folder, the
    [ledger](feature_ledger.md).

### Lessons from the crunch
- Charts that showed nothing at low prevalence (T16): lift, intervals, axes from the data.
- Mutual information was useless at 0.04–0.2% prevalence and took 30–40 minutes
  ([lessons](../context/lessons.md)): concordance instead, on Spark aggregates and one collected
  period.
- Notebooks were copied per product: one config-driven notebook, copied from the clone by `init`
  (D-137).
- EDA was run last because it gave no insight: the content is fixed, not the order.
- Sampling the analysis population would have made the statistics approximate (T24).

## Open questions
- **Unverified:** the bank-side timing of the Spark passes (CPU in proportion to rows × features).
- Whether the per-feature pandas work (quartiles, strata pivots, reference groups) at 300 features
  × a 5M-row snapshot needs a cap beyond the 50,000-row pairwise one: measure in the bank.
- A two-part ranking for zero-inflated amounts (zero against non-zero, then the non-zero rows), and
  views that compare two data definitions of one use case (eligibility variants).
- EDA repeating Target Factory's occurrences per period for a framework-built target.
- `run_eda` on a one-period window, which the schema allows, is not tested end to end.
