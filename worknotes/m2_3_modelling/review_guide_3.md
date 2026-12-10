# Stage 3 major step 3 (Evaluation): review guide
_For the EDS · the state of 0.5.0 after the review's second iteration, 2026-12-09 · read
after guide 2
([`review_guide.md`](review_guide.md)) · the records behind it:
[`audit_steps_2_3.md`](audit_steps_2_3.md), [`audit_answers.md`](audit_answers.md) · this file
holds the current review only_

**In short.** Evaluation judges one trained run on clients and a period it never saw, outside
the engine and against the declared baselines, and writes `evaluation/` into the run folder.
`run_evaluation`, in run order:
1. opens a trained run through the run folder's contract check, before any Spark work;
2. scores the test split and the validation period inside Spark and writes the scores table;
3. aggregates the scores into score cells, with client-bootstrap weights for the intervals;
4. computes every metric, stratum and slice from the cells;
5. compares the model with the declared baselines, with no gates;
6. builds the drift reference from every scored test row;
7. builds the explanation tables on two seeded test samples;
8. builds the report's views and the model card, and writes `evaluation/` whole.
9. Afterwards, `compare_runs` sets two evaluated runs side by side, with differences on test
   only.

The package is 0.5.0. An independent audit of Training and Evaluation ran on 2026-11-22 and
its approved items are built; the review's first iteration (2026-11-24) is committed and the
second (2026-12-09) is built on top and not committed yet
([`review_iteration.md`](review_iteration.md) §2). No review found a leak or a split or time
violation. There is no stored run folder until 1.0: the run folder's
contract is tested on the run the suite writes (`tests/test_run_contract.py`).

## 1. Open questions
Both iterations' questions on Evaluation are answered and built; none is open. The second
iteration changed views only ([`review_iteration.md`](review_iteration.md) §2.6 item 4): the
capture view's two tables, the strata caption, one line on the ROC curve against capture, the
waterfalls on one scale, the effect charts' labels, the metric names spelled out. The curves
view stays in the core (Q712) and the importance chart's whiskers stay at one standard
deviation (Q713). Its defaults to veto on Evaluation are A176, A178 and A179
(`review_iteration.md` §2.7).

## 2. The review route
The joint route for both steps is guide 2 §2. Evaluation's part of it:
1. **Decide first** the defaults that change what a number means or what is shown: **A151**
   (the narrow-slice guard, §3.4), **A152** (the score bins, §3.3), **A153** (the null-target
   test rows, §3.2), **A154** (permutation importance's sample, §3.7), **A155** (the
   train-to-test gap, §3.6), **A156** (rerun tolerance, §3.3), and from the first iteration
   **A167** (what the importance view calls measurable) and **A168** (when an effect is
   against EDA), both §3.7.
2. **Notebook `05_evaluation.ipynb`, run right after `04_training` on the same run** (35 cells,
   17 of them code). Read its guide cells as code, then `report.html` section by section.
   **Right:** a person who ran 04 can evaluate, read every view, compare and sign off without
   opening a doc. Its guide cells were rewritten in the first iteration. Step by step:
   - step 1: `RUN = None` takes the latest trained run;
   - step 2: a failure leaves the run as it was;
   - step 3: the summary opens with what was chosen before any result, shows the baselines
     without "passed", the limits of these numbers (one line each, with this run's numbers)
     and each warning with why it matters and what to do, Training's under "From Training";
   - step 4: grey is shown, never hidden, and the `mean` row sits beside `pooled`;
   - steps 5 to 7: the slices cut per period, a narrow slice's `note`, the score distribution
     as a ratio to chance, each stratum level with its support;
   - step 8: importance three ways (the contribution share, shuffled, dropped and
     refitted), then only the effects that run against EDA; every effect and partial
     dependence follow in the extended part;
   - step 11: the comparison on test only;
   - step 12: the sign-off gate with Training's view; then the closing checklist.
3. **Levels 1 and 2** of [`evaluation.md`](../../docs/components/evaluation.md), and
   [`model_bundle.md`](../../docs/components/model_bundle.md) → "The run folder's contract".
4. **The code with §3**, part by part in run order.
5. **On a first pass, skip** §3.8 and §3.9 (the views, the page, the card, `compare_runs` and
   the drift reference): the page is the evidence for the views, and nothing reads the drift
   reference until Monitoring exists.
6. **Two tests to read:**
   - `tests/test_modelling_acceptance.py`, lines 211 to 247: the model's validation AUC is above
     the single-feature baseline's and never above the oracle's on the same rows by more than
     two standard errors; with a leak kept it does exceed it, so the bound can fail.
   - `tests/test_evaluation_tables.py::test_spark_null_target_rows_change_no_cell_and_count_in_the_reference`.

## 3. Evaluation in run order: what to read and the defaults to veto
Files are under `src/core_modelling/`, with their line counts. Section names are
`evaluation.md`'s unless another doc is named.

### 3.1 Opening a run
Finds the run, refuses whatever would otherwise fail late, and reads the run folder once
through its contract, all before any Spark work.

**Read:** "Finding the run"; `model_bundle.md` → "The run folder's contract";
`evaluation/run.py` (410: `run_evaluation`, `_open_run`), `runs.py` (477: `find_run`),
`run_artifacts.py` (306), `evaluation/meta.py` (147). **Right:** `run.py` only orchestrates;
`_open_run` holds every refusal before Spark. **With suspicion:** any read of test or validation
that feeds a choice.

What Evaluation reads from Training, all checked when the run is opened (guide 2, A142):
- `run.json`: the run's `training.objective` and `features.order` (`RUN_PATHS`);
- `training.json` (schema version 2): the keys and nested keys in `TRAINING_PATHS`, with
  `SAMPLED_PATH` when Training sampled and `SEARCH_KEYS` in each family's search record;
- Training's tables with the columns in `TRAINING_TABLE_COLUMNS`: `signoff`, `calibration` (with
  `oof_loss`), `selection`, `trials`, `explanation_sample`, and `oof` with `target` and
  `score_in_sample`;
- the per-run ledger (version 2) and the `analysis/` copy (its own version 1, guide 2, A143).

A missing piece is refused naming the file. `list_runs(cfg, entity, env)` and
`show_run(cfg, entity, env, run)` list and show the runs; `find_run` also returns the newer runs
it passed over (guide 2, A145).

**Defaults**
- **A100** `run_evaluation(…, run="r007")`, `run(…, run="r007")` and the CLI's
  `run <config> --stages evaluation --run r007` evaluate a named run with today's evaluation
  settings. `run` is accepted only with Evaluation as the only stage and one config, and is
  refused otherwise before anything runs. No other stage function takes it.
- **A109** `find_run` takes the latest run whose data-definition hash, Training settings digest
  and sources digest equal the config's, so changing an evaluation setting or a baseline never
  orphans a trained run. A named run is refused when its data definition, its client split
  (`data.split`) or its sources differ, or when it has no `training/`.
- **A110, A111** Every refusal comes before Spark: an unknown name in `evaluation.skip_views`, a
  run of another data definition, a `.tmp-*`, `.old-*` or staged `.scores-*` folder left beside
  `evaluation/` (`check_siblings`), and a run folder that breaks its contract
  (`check_card_inputs`, through `open_run_folder`). `evaluation.json` is schema version 3;
  besides the stamp and the run's identity it holds `training_config_hash` (the run's own
  config hash, beside the evaluating config's), `row_loss`, `eligible_rows`, `choices` (with
  `objective` and `permutation_rows`), `unavailable` (with `partial_dependence`),
  `in_sample_concordance_cells`, `training_warnings`, `earlier_validations`, `timings.seconds`
  (`open`, `scoring`, `tables`, `explanation`, `views`, `card`) and `warnings` as records
  `{code, values, text, why, what_to_do}` (Q695), the only place Evaluation's are written; the
  six codes: `evaluation.md` → "Evaluation's warnings". The full list: "What Evaluation
  writes".
- **A99** `read_analysis_copy` (`run_artifacts.py`) is the only reader of a run's `analysis/`. It
  reads `_analysis.json` first and refuses a copy whose `analysis_copy_schema_version` is not 1,
  or a table without its frozen columns.
- **A121** The base of the skill scores and of `population_base_rate` is the unsampled train
  level, `train_level` on the opened run folder: `training.json`'s `sampling.true_rate` when
  Training sampled, else the mean target of `training/tables/oof.parquet`. No key is added to
  `training.json` for it.
- **A112** A config whose `decision.baselines` names one form twice is refused at load. No
  config `schema_version` changes for it.

### 3.2 The rows and the scoring
Builds the evaluation rows with the bundle's features, adds the baselines' score columns, scores
both parts in Spark once and writes the scores table, which every later step reads back.

**Read:** "Scoring and the scores table"; `evaluation/scores.py` (106), `dataset/frames.py`
(`build_frames(…, carry=)`, `NULL_TARGETS`), `model/scoring.py` (`score_spark`). **Right:** it
scores once, writes first and reads the scores back; every metric input goes through
`KNOWN_TARGET` (`evaluation/run.py`); `score` is `score_frame`'s, with the calibration and the
prior-shift offset applied, so observed to expected reads the true rate.

**Defaults**
- **A97** `build_frames(…, "evaluation", features, carry=[…])` lets columns ride along as the
  strata do; a carried column that is no candidate is refused. Evaluation carries the single
  feature when the bundle lacks it and the columns `decision.baselines` names. `add_baselines`
  turns each into one score column, `baseline_<form>`; the carried source columns are dropped
  once read (unless a stratum), so the scores table stores only the baselines' scores, and every
  cell, a re-render and `compare_runs` read the stored scores alone.
- **A96** The frames' meta key `eligible_rows` (`{period label: rows}`, both client splits)
  counts the rows with a null target on purpose: a `top_n` list is cut before any target is
  known, so a `top_n` slice is a share of that population.
- **A153, A131 (the rows)** The test part keeps its rows with a null target. They are scored,
  stored in the scores table and counted in the drift reference's score side, so Monitoring
  will compare like with like: production scores clients whose target is not yet known. Every
  metric, slice, baseline, interval and sample reads only the rows with a known target, and the
  cells fail loud on a null target. The validation part drops them, as Training does
  (`NULL_TARGETS`). The drift reference's format is §3.9.
- **A101** The scores are written first, by Spark, as `evaluation.scores-<token>` beside
  `evaluation/` (a random token, so two sessions never meet), and read back for every edge and
  cell; the metrics never rescore. `write_stage(…, folders=)` moves the table in as
  `evaluation/scores/` before the swap. A failure before then removes it; a `.scores-*` folder
  left by a killed process is refused until a person removes it.
- **A114** `score_spark` predicts on the task's CPUs (`spark.task.cpus`, 1 by default), since
  LightGBM and XGBoost otherwise take every core of the host the executor shares (measured at
  their defaults: 7.3 and 5.9 cores). The margins are the same at any thread count.

### 3.3 The score cells and the client bootstrap
Score cells: the scored rows aggregated in Spark to one row per score bin, part, period and
target bin (and replicate), from which every metric is computed. Rows never reach the driver for
a metric.

**Read:** "Score cells", "Intervals: the client bootstrap"; `statistics/score_cells.py` (103),
`evaluation/cells.py` (440), `statistics/bootstrap.py` (102). **Right:** every sum is per row in
Spark, so the losses, errors and deviance are exact; the score edges use no label and no
null-target row; a client's rows share one weight per replicate, and two runs share the weights;
replicate 0's checks fail loud (a part without cells, a null score, a row outside its loss's
domain); an undefined replicate gives no interval. **With suspicion:** `quantile_passes` and the
tail pass in `score_edges`, `_check_other`, `pool_cells`.

**Defaults**
- **A92** One long frame per scorer (the model, and each baseline that ranks). Keys: `part,
  period`, the columns of `by`, `score_bin, target_bin, replicate` (0 the rows as they are, 1 to
  R the bootstrap replicates). Sums, each weighted by the client's replicate weight: `rows,
  target_sum, score_sum, sq_error_sum, abs_error_sum, loss_sum, target_sq_sum, link_sum`;
  beside them the unweighted `score_min` and `score_max`. Only non-empty cells are rows. The
  stored `cells` table keeps replicate 0 only, the `split` cells and each stratum's with `by`
  and `level`: every interval the replicates give is already in `metrics` and `slices`.
- **A93, A103, A152 The score bins are dense at the top,** where average precision, the top
  slices and the calibration intercept are read. Quantile bins of the scorer's column, cut once
  per scorer so each `by` shares them:
  - binary, 380 bins: 100 of 0.9% of the rows up to 0.9, then 90 of 0.1%, 90 of 0.01% and 100
    of 0.001% (`BINARY_SCORE_GRID` in `tasks.py`);
  - regression, 100 bins: 25 each of 3.6%, 0.36%, 0.036% and 0.004% (`REGRESSION_SCORE_GRID`),
    fewer than binary since each meets EDA's target bins;
  - the strata take every fourth binary edge (95 bins) and every regression edge;
  - two `approxQuantile` passes at rank error 1e-4: the body, then the tail above 0.99
    (`tail_start`) over the rows at or above the body's last edge, since the narrowest bins are
    below one pass's rank error.

  The reason: a grid whose top bins hold 0.1% of the rows reads average precision 61% low at a
  0.05% rate; this one is within 0.0015 (§4). The cost: binary about 6,900 cells per replicate
  at a million rows over 12 periods (715 pooled), regression about 1,050 to 1,600.
- **A115** The score edges are cut over the rows with a known target of test and validation
  together. This is a discretisation: when the validation period moves, test's rank metrics
  move in the fourth decimal. *Alternative:* cut on test alone and bin validation on test's
  edges.
- **A94** `client_weights(client, replicates, salt)` returns one `array<int>` column, element
  r − 1 the Poisson(1) weight of replicate r, from `xxhash64(client, r, "client_bootstrap")`
  through the inverse CDF (at most 17 comparisons), in column expressions only; the array is
  exploded and summed in one `groupBy`. A row of weight 0 counts nowhere in that replicate.
- **A95** `bootstrap_intervals(replicate_cells, metric, level, replicates)` takes replicates 1
  to R and a metric returning a dict, and gives every metric's interval in one pass per
  replicate; `replicate_values` sits beside it. A metric undefined in any replicate, or a
  replicate without cells, has no interval.
- **A156 A rerun gives the same tables to the binning's tolerance, not bit for bit.**
  `approxQuantile` merges one sketch per partition, so the score edges move inside its rank
  error with the partition layout. The headline metrics agree to four digits.

### 3.4 Metrics, strata and slices
Every metric per part (`test`, `validation`, `validation_test_clients`), pooled and per period,
and per stratum level, each with its interval; the slices are cut inside each period.

**Read:** "Metrics", "Pooled and per period", "Slices", "Strata"; `statistics/metrics.py`
(428), `evaluation/slices.py` (211), `evaluation/tables.py` (329). **Right:** each metric is a
function of one replicate's cells; a NaN is decided from the cells, never by catching (D-035
(incompatible outputs decided up front)); the AUC counts a shared bin as half; average precision
is the binned precision–recall area; the log loss is on the clipped score; the skill scores are
against the train base; a slice below `MIN_SLICE_BINS` is refused with its share; nothing is
chosen here (D-083 (validation reported, never chosen on)). **With suspicion:** `slice_metrics`,
with the cut bin split in proportion to its rows and a `top_n` as a share of `eligible_rows`.

**Defaults**
- **A151 A slice is read from the cells only when it spans 12 of the finest score bins**
  (`MIN_SLICE_BINS`): 0.012% of the rows on binary's pooled grid, 0.048% on binary's strata grid
  and for regression. A narrower slice reads "not available" with that share, decided from the
  declared slice before any number. Why 12: at one bin the binning's error is as large as the
  slice's sampling error and no interval shows it; from 12 the measured error of regression
  capture is under half the sampling error (the tolerance table in "Score cells"). Binary near
  its guard is not measured. *Alternative:* the guard at one bin, with a mark on slices below 12.
- **A98** `metric_tables(cells, strata, cfg, base, population, *, loss)` returns `metrics`,
  `slices`, `curves`, `reliability`, `score_distribution`, `strata` and `pooling`; `cells` is
  keyed `all` and `split`, the strata passed apart. `feature_table(contributions, shares,
  run_ledger)` takes train's null share from the per-run ledger (the frame the model was fitted
  on), not from `analysis/`.
- **A102** The tables the charts draw. `threshold_table`: one row per score bin from the top,
  cumulative (`score_bin, threshold, rows, target, depth, capture, rate, lift,
  false_positive_rate`); ROC, precision–recall and capture are its columns. `reliability_table`:
  `group, rows, predicted, observed`. `distribution_table`: `score_bin, score, percentile,
  class, rows, share, ratio`; the chart draws `ratio` (1 is chance) against `percentile`, since
  the bins hold unequal rows. Every `metrics` row carries `mean_score` and `mean_target`, which
  the baselines comparison reads and the views hide; each slice's capture, rate and lift has an
  interval.
- **A106** `events`, which `strata.min_events` greys on, are positive rows. A conversion counts
  in every period whose target window holds it, so pooled or in a stratum level it can count up
  to `w` times.
- **A116** Stratum levels are capped on the scored rows, not EDA's snapshot (the
  `strata.max_levels` levels with most rows, the rest `__other__`), and the `__other__` rows are
  checked against the levels not kept. A regression stratum's cells carry only the zero bin's
  target edges, so a level has no concordance.
- **A117** The cells' row loss is `decision.metric` when it is a row loss, else the run's
  objective's (read from `run.json`, not the evaluating config), else none. The Tweedie deviance
  is at the constant variance power 1.5.
- **A118** `log_loss` is itself a metric. Over two or more periods a `mean` row (the plain mean
  of the periods' values) sits beside `pooled`, and the `pooling` note fires when their
  intervals do not overlap.
- **A119** The fixed capture depths 1, 2, 5, 10, 20, 30 and 50% (`CAPTURE_DEPTHS`) are added to
  the configured slices, marked `configured` false.
- **A120** `decision_slice` is `decision.n` for a `top_n` decision, else the first configured
  `top_pct`, else the first `top_n`. It sets the strata's list composition and the waterfall's
  cut row. Every output names it by `slice_wording`: "the decision's top 5,000" only for a
  `top_n` decision, otherwise "the top 1%, the first configured slice" (Q697); the template
  says the order of `evaluation.slices` matters. With no slice, or one not available, the cut
  falls back to `top 10%` with the warning `explanation_cut_not_at_decision_slice`; a
  configured slice without a row fails loud.

### 3.5 The baselines
The model against each declared baseline, on the same parts and metrics, each value with its
interval and nothing marked passed or failed (D-032 (no gates; a person judges)).

**Read:** "Baselines"; `evaluation/baselines.py` (383). **Right:** no test row is read to choose
the feature (`CLAUDE.md` §4.4); what a column baseline can fill is decided up front from one
aggregate (`baseline_loss`); `compare_baselines` writes no "passed". **With suspicion:** the null
handling in `_single_feature_score`, and A104.

**Defaults**
- **A104** The single-feature baseline is chosen on the train rows where the feature is known,
  and its nulls score lowest on every row, so a mostly-null feature can win and then look weak.
  When it has nulls on train, the warning `single_feature_baseline_has_nulls` gives the train
  null share; there is no threshold. *Alternative:* rank the candidates with the null as the
  lowest value.
- **A122** `population_base_rate` and a historic rate given as a number are compared on mean
  prediction, beside an `observed` row. A column baseline with nulls, or outside the task's
  prediction range (binary: [0, 1]), fills the order metrics only, its nulls scoring lowest.
  Baselines are measured pooled only.
- **A123** The single feature is the per-run ledger's highest `train_concordance` among the
  numerics and the ordered categoricals (ordered: named in the run's `features.order`), the
  ledger's first on a tie. An unordered categorical is never chosen; when none qualifies, every
  cell reads "not available" and `single_feature_baseline_not_chosen` says so.

### 3.6 The train-to-test gap
The summary sets train's in-sample concordance beside test's, so a reader sees how much the
model fits its own rows.

**Read:** "What the report states" (the gap); `evaluation/run.py::_in_sample_concordance`,
`run_artifacts.py::read_in_sample`, `statistics/metrics.py::binned_concordance`.

**Defaults**
- **A105, A155 Regression's gap is read on cells for both sides.** Training stores the final
  model's score on its own rows (`score_in_sample` in `oof`), and Evaluation bins it on test's
  score edges and target bins (`in_sample_concordance_cells` in the meta), so both tie the same
  pairs; read on rows, train's would read up to about 0.016 higher. In-sample scores above
  test's top edge tie in the last bin, so the gap reads slightly small. Binary's train
  concordance is Training's on rows, where cells and rows agree to 2e-4. This follows your
  answer on the regression gap in `audit_answers.md` as read here; veto if you meant otherwise.

### 3.7 The explanation tables
One collect of test rows with a known target gives two seeded samples; every explanation
statistic reads them only.

**Read:** "The explanation tables"; `evaluation/explain.py` (354), `evaluation/permutation.py`
(110), `evaluation/effects.py` (232). **Right:** one collect gives both samples in hash order,
the same on a rerun; a row's contributions and base value sum to its margin within 1e-4;
`encoding_shares` codes nulls exactly as scoring does; the statistics read the sampled rows only,
the waterfall rows are drawn, never counted; a cluster is permuted as one; "not available" is
decided before any permutation. **With suspicion:** the label parsing in `effects.py` (A126).

**Defaults**
- **A107, A154 Permutation importance has its own sample:** up to 50,000 test rows in hash order
  (`PERMUTATION_ROWS`), of which the first 5,000 are the explanation sample (`EXPLANATION_ROWS`).
  Per redundancy cluster, five seeded permutations (`PERMUTATIONS`): `loss_change` is their mean
  in `decision.metric` as a loss, `loss_change_sd` their standard deviation, which covers the
  five permutations, not the draw of the rows; `loss` is the base loss. The rank columns and
  the `disagrees` mark are gone from the table (Q699). It reads "not available", decided up front
  (`permutation_unavailable`), with fewer than `strata.min_events` events in the sample (the
  count shown), with a target of one value, or with a deviance metric under an objective
  without a log link. For regression an event is a row with a non-zero target, so for a target
  without zeros the minimum never binds.
- **A167 The importance view, three ways (Q699).** `evaluation/views_importance.py`: the
  contribution bars as before; then one chart with two markers per cluster for the 20 largest
  (`IMPORTANCE_TOP`): the loss rise when shuffled (permutation importance, on test) and when
  dropped and refitted (Training's `drop_refit` table, A166 in guide 2), each a percentage of
  its own base loss ± one standard deviation; then a table. A rise is called measurable when
  its mean less two standard deviations is above zero (`MEASURABLE_SDS`). The paragraph names
  the clusters the others cannot replace and, of the rest, those without a measurable loss when
  shuffled; it calls no cluster replaceable, since the refit shows only large rises (a true
  rise of one fold SD shows 14% of the time, the ML audit). The two percentages are not one
  scale, which the appendix's how to read says. *Alternative:* a paired t test over the folds
  in place of the two-SD rule.
- **A168 An effect against EDA (Q698).** `effects.eda_opposition`: a group of EDA's with at
  least 20 sample rows opposes when the mean contribution's interval and EDA's lift interval
  sit on opposite sides of no effect, and agrees on the same side. A feature with more sample
  rows in opposing than in agreeing groups is `against_eda`: the core view "Effects against
  EDA" shows those only (or one line saying there is none), the warning `effects_against_eda`
  names them, and every effect feature is in the extended view `effects_all`. The first build
  used a rank correlation over the groups; the ML audit measured it negative half of the time
  under no relation, so it was replaced before the EDS saw it. Agreement tests nothing: EDA's
  lift holds the train clients' labels.
- **A124** EDA's key features are the `analysis/` ledger's rows with a `key_feature` value. EDA
  marks a person's `include` there as `listed`; that it reaches a run's `analysis/` copy is
  unverified.
- **A125** The effect features are every key feature the model uses and its ten largest, twenty
  at most, ranked by Training's out-of-fold contribution share, not test's.
- **A126** `effects.py` finds a numeric's EDA group by parsing the group label's opening bound.
  A feature without a lift gets one row with its reason in `unavailable`, and the effects view
  draws its contribution against its value instead. *Alternative:* EDA stores
  `bin_order_first` and the lift's interval (an EDA schema change), which retires the parsing.
- **A161** A feature null on every sampled row is left out of partial dependence, with one
  line naming it under `unavailable.partial_dependence`.

### 3.8 The report's views and charts
Seventeen views in three sections (summary, core, extended), then an appendix; each view is
drawn from stored tables.

**Read:** "What the report states", "The compatibility table"; `reporting.md` → "The model
results report", "The model charts", "The explanation charts"; `evaluation/views.py` (325),
`evaluation/views_summary.py` (242), `evaluation/views_importance.py` (184),
`evaluation/views_explain.py` (216), `evaluation/report.py` (145), `reporting/model_charts.py` (243), `reporting/explain_charts.py` (515). **Right:**
`VIEWS` declares per task what is not available (regression has no `curves`,
`score_distribution` or `thresholds`), and `check_skip_views` runs first.

**Defaults**
- **A113** `evaluation/tables/` stores Training's `signoff`, `trials`, `explanation_sample` and
  `drop_refit` again, as `training_signoff`, `training_trials`, `training_explanation_sample`
  and `training_drop_refit`, so
  `evaluation/` renders alone; it stores the `effects` table instead of copies of EDA's tables.
- **A127** Per view: reliability adds the calibration intercept, on axes from 0 to 1.25 times
  the highest value; regression's calibration view shows RMSE, MAE and predicted to observed;
  thresholds are read from the curves at the capture depths; "Validation on test clients only"
  sets the test-split clients beside all validation clients; the metrics-per-period line plots
  `decision.metric` only.
- **A128** A cell reads "value (low to high)", `undefined`, or "value (no interval)". The
  regression deviance is named by `row_loss`, and left out when there is none.
- **A129** `evaluation.skip_views` takes the names of `report.py`'s `VIEWS`, and an unknown name
  is refused, so the view names are config contract: from 1.0 renaming one needs an alias or a
  migration. The first iteration removed `permutation_importance` (drawn by `importance`) and
  added `effects_all`; `effects` now means the effects against EDA only.
- **A158 What the summary says.** The validation headline pools the clients of both splits
  (about 70% of its rows are train clients at the default test share of 0.3), and only the view
  "Validation on test clients only" shows the test clients alone. The warning
  `newer_runs_passed_over` names the newer runs Evaluation did not take, and why. Training's
  warnings appear under "From Training". The caveats are "Limits of these numbers", one line
  each and only those with this run's numbers or a required disclosure; the definitions are
  the appendix's "How to read", so no view repeats one (Q696).
- **A108** Training's warnings are records like Evaluation's (Q695), so the card's
  considerations carry both stages' codes with their values (`{stage, code, values}`, card
  version 3) and derive only `validation_period_moved` themselves.
- **A169** A rerun of Evaluation on the same run, validation period and resolved config writes
  no second `run` entry and prints which entry records it (Q694). The key holds no framework
  version: an audit-log entry stores none.
- **A159** The views read the run's own objective (`choices.objective` in the meta), not the
  evaluating config's: a named run may have been trained under another config.
- **A160 Charts.** Hovers show four significant digits (123,456 reads 123,500), labels go through
  `plain_number`, every y axis is titled, the importance bar uses the part colours, and a
  waterfall step keeps its size; a view's three waterfalls share one axis range (R99).

### 3.9 The model card, the drift reference and `compare_runs`
The card is the run's versioned facts; the drift reference is Monitoring's yardstick;
`compare_runs` answers "did it help?" for two evaluated runs and writes nothing.

**Read:** "What Evaluation writes", "`compare_runs`"; `reporting.md` → "The model card";
`monitoring.md` → "The drift reference"; `evaluation/card.py` (352), `reporting/card.py` (97),
`evaluation/drift_reference.py` (141), `evaluation/compare.py` (480). **Right:** the card holds
facts only, writes no sentence, refuses pieces of other runs, models or configs, and carries
considerations as codes; the drift reference reads the `analysis/` copy's counts and every scored
test row, and its output is a valid input of `psi`; `compare_runs` computes differences on test
only and refuses them elsewhere, a run against itself differs by zero, and its refusals come
before the cells. **With suspicion:** `reference_score_counts` (`evaluation/cells.py`).

**Defaults**
- **A130, A157 The model card is version 2.** `build_card` lives in `evaluation/card.py`;
  `reporting/card.py` owns `CARD_SCHEMA_VERSION` (2) and `CARD_SECTIONS` and renders the page
  without plotly. Config sections are embedded as dumped, so the card follows the config schema.
  `rows_per_period` holds per-period rows only, with `rows_pooled` and
  `rows_validation_test_clients` beside it; `framework_versions.card` is the version that wrote
  the card. The records copied from Training have explicit key lists (`CARD_FOLD_KEYS`,
  `CARD_SEARCH_KEYS`, `CARD_CALIBRATION_COLUMNS`), so a Training column cannot enter the card
  unannounced. The card names no one who started the run; the model key, the parent run and its
  metrics are None until M2.4; a config other than the one Evaluation ran with is refused. An
  integer prints bare on the page (a seed is no quantity).
- **A131, A153 (the format) The drift reference is three tables in `evaluation/tables/`**
  (`drift_features`, `drift_edges`, `drift_scores`) **with a sidecar,** `_drift_reference.json`,
  holding its version (2), the `model_hash` and `run_id` it is the yardstick of, the framework
  version and the time. It lives inside the run's `evaluation/`, so a re-evaluation replaces it;
  `register` taking a snapshot of it, so a production model's yardstick cannot move, is M2.4
  (D-054 (a drift reference per run, keyed by `model_hash`)). Its score side is 10 quantile
  groups of the pooled test scores (`SCORE_GROUPS`) with each period's shares, over every scored
  test row (§3.2).
- **A132** `compare_runs`: only a metric with a direction gets a difference; two runs that score
  every shared row alike share one set of cells, so they differ by exactly 0; a loss metric
  under two different row losses gets no difference. It refuses another entity, two data
  definitions, an unevaluated run, shared rows with another target or client split, and a part
  where one run scored rows the other did not.

### 3.10 The notebook, the tests, the layout and the per-task entries
**Read:** `notebooks/05_evaluation.ipynb` (§2 item 2), `tests/test_modelling_acceptance.py`
(266), `tasks.py` (758: `TASK_SPECS`).

**Defaults**
- **A133** Notebook 05 has no helper module: the run cell turns `result.views` into one dict in
  a comprehension, and each view cell is `display(*views[...])`. As shipped, step 11 compares
  the run with itself. A view named in `skip_views` must be deleted from the notebook by hand.
- **A164** A notebook may show a line of run facts the package builds as a cell's HTML output,
  since it is the run's output, not guidance; guide text stays in markdown cells. Notebook 05's
  optional `shap` cell, which draws `shap`'s own plots from the stored contributions, stays.
- **A134** The acceptance tests on `dev`: the comparison with the single-feature baseline is a
  plain `>`, with no interval; observed to expected is checked on test only, within 10%; the
  runs use `lgbm` at 15 trials and 100 replicates, the downsampled run 20 replicates.
- **A135, A162 Where things live.** `evaluation/slices.py` (the slices and the guard),
  `evaluation/permutation.py`, `evaluation/meta.py` (`evaluation.json`'s content and the
  warnings); `evaluation/report.py` holds the one `VIEWS` table; `reporting/card.py` owns the
  card's version and sections. Nine modules exceed the ~300-line guideline and are kept whole as
  tied functions (`CLAUDE.md` §1.5): `compare.py` 480, `cells.py` 440, `statistics/metrics.py`
  428, `run.py` 410, `baselines.py` 383, `explain.py` 354, `evaluation/card.py` 352, `tables.py`
  329, `views.py` 327. The code review named a possible cut of `explain.py` and of `compare.py`;
  where to cut is your call.
- **A163** Evaluation's per-task choices are entries of `TASK_SPECS`: the score grid, the strata
  step, the tail's start, each objective's row loss, the views' per-task sentences and columns.
  The two dicts that hold chart and line functions stay apart, since `tasks.py` must not import
  the reporting side: `CALIBRATION_CHARTS` in `evaluation/views.py` and `CALIBRATION_LINES` in
  `reporting/training_views.py`.

## 4. What was run and measured
| Check | Result |
|---|---|
| Full suite with the slow tests (`-m "slow or not slow"`, 2026-11-23) | 1343 passed, none failed, 32 min 36 s. Two small edits after it (a docstring wrap in `training/search.py`, a message's wording in `config/audit_log.py`); their test files rerun: 105 passed |
| Spark batch: every Training, Evaluation, card, compare and acceptance test | 678 passed, 3 failed; the three were one Training test that found guide 2, A140; rerun passed |
| Canonical data, Evaluation of the run trained in guide 2 §4 | 125 s by its laps (scoring 11, tables 69, explanation 45); numbers below |
| Notebook `05_evaluation` as a scratch copy (`dev` preset) | 17 of 17 code cells, no error, on the run notebook 04 had just written |
| The run folder's contract on the run the suite writes (`tests/test_run_contract.py`) | 19 tests: the contract, and 18 damaged copies refused by name |
| Full suite with the slow tests, 2026-11-24, after the first review iteration's batch | not one clean run: 946 passed before a network change stopped it, the other 417 rerun with one stale assertion fixed (guide 2 §4) |
| Notebook `05_evaluation` in place on run `r002` (canonical data, XGBoost, 38 features), 2026-11-24 | 17 of 17 code cells, no error; 113 s by its laps (scoring 18, tables 54, explanation 40); test log loss 0.0964 (0.0925 to 0.1010), AUC 0.790 (0.774 to 0.804); validation 0.0982 and 0.795; no warning. Importance: the others cannot replace 4 of the 20 refitted clusters, 9 have no measurable loss when shuffled. Effects: 6 of the 12 features compared with EDA's lift, none against it. Detail: `review_iteration.md` §1.7 |

**The canonical run's Evaluation** (`conf/base/cc_acquisition.yml`, 15 trials per family,
CatBoost kept, 50 features; Training's numbers in guide 2 §4):
- test: log loss 0.1087 (0.1052 to 0.1138), AUC 0.805 (0.791 to 0.816), observed to expected
  0.97 (0.93 to 1.03);
- validation: log loss 0.1123, AUC 0.800, observed to expected 1.00; on test clients only, AUC
  0.790;
- the top 1% holds 13% of the conversions on test and on validation (lift 13.5 and 13.2);
- no warning; permutation importance ran on 50,000 rows.

**Measured tolerances** (binned minus row values):
- binary, on 1 to 2 million simulated rows at base rates from 0.05% to 5%: average precision
  within 0.0015, the calibration slope within 0.0003, the calibration intercept up to about
  0.0025 (on a miscalibrated score at a 0.05% rate); a stratum's average precision 0.0007 low at
  a 2.9% rate; the AUC within 2e-4;
- regression capture against the rows' own top list: the tolerance table in "Score cells", 0.03
  to 0.045 relative at a 0.05% slice, where the row list's own bootstrap error is 0.1.

**Checked by the independent reviews** (two code reviews, the silent-failure and compatibility
reviews, the ML-correctness review; none had a blocking finding). Sound:
- no path from a null-target row to a metric, a baseline, an interval, a sample or the score
  edges;
- permutation importance: a label-free hash, test rows only, a cluster's members moved together;
- `score_in_sample` is read by the views and the meta only;
- the interval logic and the Poisson weights; the score edges use no label;
- observed to expected, RMSE, R² and the deviances equal scikit-learn's on the rows;
- the prior-shift offset under sampling: observed to expected 0.999 and 1.008 with it, 0.287 and
  0.083 without;
- `v ≥ tk + w` checked at config load; every fit on train only; `compare_runs` test-only.

## 5. Not verified, and known limits
- **Inside the bank:** Spark scoring through `mapInPandas` on the executors, with the model
  libraries importing and scoring there (the chunked driver path is the fallback, not built);
  two quantile passes per scorer for both tasks; the cells collected to the driver for every
  replicate; `frames.rows` computed several times per run; the
  bootstrap's seconds per replicate at the bank's size; the page's size in JupyterLab; one
  beeswarm hover on a large and a tiny value.
- **The scores table's write assumes a local filesystem;** it goes through M2.4's transport.
  Its rows carry no model key and it has no version of its own ("Open questions" in
  `evaluation.md`).
- **Rerun determinism** is to the binning's tolerance by design (A156); not checked on a
  cluster, where partitions differ from run to run.
- **Binary capture near its guard** (0.012%) and **average precision below a 0.05% rate** are
  not measured.
- **The view names are config contract** through `skip_views` (A129).
- **One run can be evaluated on several validation periods:** disclosed by
  `earlier_validations` and the summary, not enforced.
- **The drift reference's scores are test clients only,** null targets included: production
  also scores train clients, so an overfitted model starts Monitoring with a score PSI above
  zero.
- **Whether a person's `include` reaches the key features** of a run's `analysis/` copy (A124).
- **Small leftovers, for one batch after the review:** the docstring of `cut_slices` in `statistics/metrics.py`
  (line 285) still calls the guard "a few of the finest score bins' share" (it is 12,
  `MIN_SLICE_BINS`); `ruff format --check` would reformat the Python blocks of `evaluation.md`
  (line 795) and `reporting.md` (line 588).
