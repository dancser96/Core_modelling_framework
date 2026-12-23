# Evaluation
**Status:** built, tested; 2026-12-22 · **Legacy:** `src/evaluate.py`, `src/importance.py`, `src/analysis.py`
**Related:** [model bundle](model_bundle.md) (the run folder, the bundle, `score_rows`, the
hashes) · [environment](environment.md) (where scoring runs) · [training](training.md) (writes
the run) · [dataset](dataset.md) (Evaluation's frames) · [reporting](reporting.md) (the views, the
charts, the model card's content) · [monitoring](monitoring.md) (the drift reference's format) ·
[config](config.md#the-modelling-fields) (every field) · [feature ledger](feature_ledger.md) ·
[lifecycle](lifecycle.md) · [modelling questions and answers](../guides/modelling_faq.md) ·
D-030, D-032, D-035, D-036, D-038, D-050, D-054, D-083, D-098, D-100, D-139, D-141, D-142

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail. This doc owns the scores table, the score cells, the metrics and their intervals;
the views are [reporting](reporting.md)'s.

## Level 1: Summary
**What it does.** Judges one trained run on clients and a period it never saw, outside the
engine (`CLAUDE.md` §4.5), against baselines declared in the config, and writes the model results
report, the model card and the drift reference. It is a stage of its own, so any trained run can
be evaluated again under today's evaluation settings without training again (D-036, D-139).
- **In:** a run folder and the eligible test and validation rows in Spark.
- **Out:** `evaluation/` inside the run folder and a `StageResult`. It writes no audit-log entry.
- **Key numbers:** fifteen views, all on by default; intervals from 200 client-bootstrap
  replicates at 95%; 380 score bins (binary) or 100 (regression), finest at the top.
- **Metrics, binary:** AUC, average precision, log loss and its skill, Brier skill, observed to
  expected, calibration slope and intercept.
- **Metrics, regression:** RMSE, MAE, R², the deviance, the concordance, predicted to observed.
- **No gates:** nothing "passes" or "fails"; the person who approves a promotion judges the
  numbers (D-032).
- **Run it:** `run_evaluation(cfg, env, spark, run=None)`, `python -m core_modelling run <config>
  --stages evaluation [--run r007]`, or notebook `05_evaluation.ipynb`. Two evaluated runs side by
  side: `compare_runs(cfg, env, spark, "r001", "r002")`.

## Level 2: How it fits together

### What drives what
- **The run drives everything.** Evaluation reads the run folder and the data only (D-139 (b)), so
  an EDA rerun never changes what an older run's evaluation shows. The bundle scores; the
  `analysis/` copy gives the feature kinds, the clusters, EDA's key features, groups, edges and
  counts; `training/` gives the train level, Training's metrics and warnings, the sign-off, the
  trials, the drop and refit, and the train side of the explanations.
- **One scoring pass.** Scores come from `score_rows`, which Training's self-check and Inference
  share ([model bundle](model_bundle.md)). They are written once and read back for every later
  step.
- **Every metric is a function of the score cells,** one Spark aggregate per scorer, as EDA's
  numbers are of its counts table (D-141 (b)). Rows reach the driver only in the two seeded test
  samples of the explanations and, under `spark.python_on: driver`, in the scoring chunks.
- **The decision sets the emphasis:** the headline is `decision.metric`, `decision.baselines` names
  what the model is compared with, `evaluation.slices` the lists. All are declared before any
  result (§4.3).
- **The per-task spec** (`tasks.TASK_SPECS`, D-050) supplies the metrics, the score grid, the row
  losses and the report's wording per task.

### How one run flows
`run_evaluation` runs steps 1 to 9 and writes nothing into `evaluation/` before step 9.
1. **Open the run, before any Spark work.** Resolve the config, check the column names it holds,
   find the run ([finding the run](#finding-the-run)), refuse a leftover temporary folder, read the
   run folder through its contract (`open_run_folder`), refuse a model that reads a declared
   baseline's column. Read Training's tables the report draws, choose the single feature, read the
   train level and the validation periods and decisions of earlier runs.
2. **Score test and validation** and stage the scores table beside `evaluation/`
   ([scoring and the scores table](#scoring-and-the-scores-table)). Each baseline read from a
   column adds one score column.
3. **Aggregate the scores into score cells** on the rows with a known target, every sum weighted per
   bootstrap replicate, so one pass carries every interval ([score cells](#score-cells),
   [intervals](#intervals-the-client-bootstrap)).
4. **Every metric from the cells:** per part, pooled and per period ([metrics](#metrics)), per
   stratum level ([strata](#strata)) and per slice ([slices](#slices)).
5. **Compare with the baselines:** the model, each baseline and the observed level side by side
   ([baselines](#baselines)).
6. **The drift reference,** from every scored test row and the `analysis/` copy
   ([monitoring](monitoring.md)).
7. **The explanation tables,** on two seeded test samples collected once: contributions, the
   feature table, permutation importance, partial dependence and the effects beside EDA's lift
   ([the explanation tables](#the-explanation-tables)).
8. **The views and the card,** with the warnings printed as they fire.
9. **Write** `evaluation/` whole, the staged scores moved in ([what Evaluation
   writes](#what-evaluation-writes)). A failure before this step removes the staged scores and
   leaves the earlier `evaluation/` as it was.

Afterwards, [`compare_runs`](#compare_runs) sets two evaluated runs side by side and writes
nothing.

### The function structure in brief
- `evaluation/run.py` orchestrates only. Its helpers sit in role subfolders:
  - `metrics/`: scoring, the cells, the metric tables, the slices, the baselines;
  - `explanation/`: the explanation tables;
  - `views/`: the report's views and page;
  - `records/`: `evaluation.json`'s content, the card's facts, the drift reference.
- `statistics/` holds the pure pandas functions on cells: the grid, the metrics, the bootstrap.
- `run_artifacts.py` reads the run folder and `runs.py` finds the run, for every later stage too.

### How it is checked
- The metrics are checked against scikit-learn on rows, within the binning's tolerance (T32), and
  the Spark cells against a pandas oracle.
- Acceptance checks on the `dev` synthetic data:
  1. the model's validation AUC is above the single feature's;
  2. it is not above the oracle's on the same rows by more than two standard errors (D-100 (e));
  3. with a leak trap kept by a person the oracle is beaten, so check 2 can fail;
  4. observed to expected on test is within 10%, with and without `negative_downsampling`.

## Level 3: Details

### Requirements and design constraints
1. **Outside the engine** (§4.5): Evaluation fits nothing a later step uses and chooses nothing.
   The calibration slope is a measurement; the single feature and its direction come from train.
2. **The true population** (§4.8): every metric reads every eligible row of its part with a known
   target, never a sample.
3. **Validation is reported, never chosen on** (D-083): every metric is shown on it, and
   `compare_runs` computes no difference on it.
4. **Calibration changes no rank metric,** since every calibration map is strictly increasing.
5. **Average precision is not comparable across use cases:** its floor is the base rate, which the
   report states and the precision–recall chart marks.
6. **Task-agnostic shapes** (D-050): the scores, the cells and the metrics table have one shape for
   every task.
7. **Fail loud** (D-035): a view declared compatible must work, and a failure is an error.
8. **Reproducible** (§4.10): `evaluation.json` carries the run, the `model_hash` and the config's
   identity. Evaluating a run again on the same rows gives the same tables to the binning's
   tolerance, not bit for bit ([score cells](#score-cells)).

### Finding the run
- **The latest run** (`find_run`): the latest trained run whose data-definition hash, Training
  settings digest and sources digest equal the config's, trained by the same major and minor number
  of the framework. An evaluation setting never orphans a trained run; neither does a new baseline
  that is a rate or a column the model does not read.
- **The newer runs passed over** are printed with why, and only their count is stored
  (`newer_runs_passed_over`), since the warning reaches the card. When no run fits, the error lists
  the latest runs and why each was passed over.
- **A named run** (`run="r007"`, CLI `--run r007`) is evaluated under the current evaluation
  settings. It is refused when it is not trained, was trained by another major or minor number of
  the framework (`check_trained_by`), or differs from the config in its data definition, client
  split or sources. A changed `decision` is a warning, not a refusal. The CLI takes `--run` with
  the evaluation stage alone and one config.
- **A baseline the model reads is refused,** for a named and for the latest run: a run trained
  before the baseline was declared can hold its column as a feature, and the comparison would then
  be with one of the model's own inputs. The error names the columns; train again with this config.
- **The run folder's contract** is [model bundle](model_bundle.md)'s.

### Scoring and the scores table
1. **The rows:** `build_frames(…, "evaluation")` with the bundle's features and the baselines' source
   columns. The test part holds the test-split clients in the window's periods, a null target
   included; the validation part holds every eligible client of the validation period with a known
   target, of both splits.
2. **One call** (D-141 (a)): `score_parts` scores through `score_rows`, on the driver in chunks or on
   Spark's workers (`spark.python_on`), with the same result ([environment](environment.md)). It also
   returns the encoder's counts of null and unseen values per part. It refuses rows whose features
   differ from the bundle's, a baseline named like a feature or a kept column, and a bundle of
   another task.
3. **Staged first** (`write_scores`): Spark writes the table beside the stage's folder as
   `evaluation.scores-<token>`, and `write_stage` moves it into `evaluation/scores/`. A folder left
   by a killed process is refused on the next run until a person removes it.
4. **The scores table,** parquet, one row per client, period and part:
   - `unit_id, period, part` (`test` or `validation`), `split` (the client's: `train` or `test`);
   - `target, margin, score_raw, score`;
   - the strata variables;
   - one `baseline_<form>` column per baseline scored from a column. A null value is stored as the
     lowest score; how a null is judged is [Baselines](#baselines)' to say.
5. **Who reads it:** every metric, slice, baseline and sample reads the rows with a known target; the
   drift reference counts every test row. The stored scores are enough for `compare_runs`.
6. **No version of its own:** `evaluation.json`'s `schema_version` covers it, and its rows carry no
   model key.

### Score cells
Every metric reads one aggregate of a scorer's scores (D-135, D-141 (b)), built by `score_cells`.
- **Grain:** one row per non-empty cell: `part, period`, the columns asked for (`split` for the
  model, a stratum variable, or none for a baseline), `score_bin, target_bin, replicate`. The
  model's pooled cells are those of `split` added up (`pool_cells`).
- **Sums,** each weighted by the client's replicate weight (1 at replicate 0):
  - `rows, target_sum, score_sum, target_sq_sum`;
  - `sq_error_sum` (binary: the Brier sum), `abs_error_sum`;
  - `loss_sum`, the row loss below; `link_sum`, the logit of the clipped score, for the log loss
    only;
  - `score_min` and `score_max` are the cell's unweighted extremes.
- **The row loss** (`scorer_loss`): `decision.metric` when it is a row loss, else the loss of the
  run's own objective (binary: the log loss; regression: the Tweedie or Poisson deviance), else none.
  The Tweedie deviance is at the constant variance power 1.5, never the trained one, so runs
  compare. A deviance under an objective without a log link is not computed, since its predictions
  can leave the deviance's domain (`loss_unavailable`); only a run trained under another config
  meets this.
- **Score bins** are quantile bins of the scorer's column, cut once per scorer over the known-target
  rows of test and validation together. They narrow towards the top, where average precision and
  the top slices are read:

  | Task | Up to 0.9 | Up to 0.99 | Up to 0.999 | Above |
  |---|---|---|---|---|
  | binary | 100 of 0.9% | 90 of 0.1% | 90 of 0.01% | 100 of 0.001% |
  | regression | 25 of 3.6% | 25 of 0.36% | 25 of 0.036% | 25 of 0.004% |

- **Two quantile passes** (`score_edges`): one cuts the body, a second the tail above 0.99
  (`TAIL_START`), since the narrowest bins are below one pass's rank error of 1e-4. A value that
  fills a bin becomes a bin of its own.
- **Target bins:** binary, the target itself; regression, 20 quantile bins with 0 its own, sketched
  once per evaluation (`target_edges`) and shared by every scorer.
- **Strata cells** use every fourth score edge for binary (`BINARY_STRATA_STEP`) and every edge for
  regression, whose target bins are then only zero and the rest. Levels are capped as EDA caps
  them: the `strata.max_levels` largest, the rest `__other__`, null `null`.
- **Fails loud** on a part without a known-target row, a null target, a null or NaN score, and a row
  outside its loss's domain.
- **What is exact:** the losses, the Brier sum, the errors and the deviance. The rank metrics, the
  slices, the curves and the calibration line carry the binning's tolerance: against the rows,
  average precision is within 0.0015 for base rates from 0.05% to 5%, the calibration slope within
  0.0003 and the intercept within about 0.0025. The binning's error stays inside the sampling error
  ([why cells](../guides/modelling_faq.md)).
- **The edges move a little:** they follow the validation period and Spark's partitions inside the
  rank error, so evaluating again repeats the headline to about four digits.

### Metrics
Every metric is computed per part, pooled and per period, and, for `test` and `validation`, per
stratum level, with its interval. The parts are `test`, `validation` and `validation_test_clients`:
the validation period on its test-split clients only, since a train client's earlier periods were
fitted on. A metric the cells leave undefined is NaN.

**Binary** (`binary_metrics`)

| Metric (key) | Definition |
|---|---|
| `rows`, `events`, `base_rate` | the support (`events`: the positive rows) and the part's positive share |
| `roc_auc` | the share of positive–negative pairs ordered right, a shared bin half |
| `ap` | the area under the precision–recall curve, a bin's events spread evenly over its rows; its floor is the base rate |
| `log_loss` | the mean log loss of the clipped score |
| `log_loss_skill` | 1 − log loss / log loss of the constant train rate: 0 no better, 1 perfect |
| `brier_skill` | 1 − Brier score / Brier score of the same constant |
| `observed_to_expected` | the sum of the target over the sum of `score`; 1 is the right level |
| `calibration_slope`, `calibration_intercept` | the logistic regression of the target on the cells' mean logit: 1 and 0 when calibrated, NaN when no maximum exists |

On tied scores `ap` is the expected value under random tie-breaking, while Training's, on rows, is
scikit-learn's, which gives every tied event the group's last precision; the two differ on heavily
tied scores.

**Regression** (`regression_metrics`)

| Metric (key) | Definition |
|---|---|
| `rows`, `events`, `mean` | the support (`events`: the rows with a non-zero target) and the part's mean |
| `rmse` | the square root of the mean squared error |
| `mae` | the mean absolute error; it rewards predicting the median, which for a skewed amount is far below the mean |
| `r2` | 1 − the squared error over the squared deviation from the part's mean |
| `deviance` | the mean row loss ([score cells](#score-cells)), shown under the loss's name; NaN when there is none |
| `concordance` | the share of pairs with unequal targets ordered right, on EDA's scale |
| `predicted_to_observed` | the mean of `score` over the mean target; 1 is the right level |

- **The headline** (`headline_names`; the report, `list_runs` and the card) is `decision.metric`
  with the task's first order metric beside it (`roc_auc`, `concordance`).
- **Validation's headline pools both client splits:** at the default `data.split.test_share` of 0.3,
  about 70% of its rows are train clients. The metrics view and the report's limits set the
  test-split clients alone beside it.

**Pooled and per period** (D-098: a reader looks for one curve and one headline per part first)
1. Each part's curves and headline are computed on all of its rows.
2. The `metrics` table also holds every period and `mean`, the plain mean of the periods' values.
3. Below `strata.min_events` events a period, the mean or a level is `insufficient`: greyed in the
   views, never hidden. `events` are rows, so a conversion counts once in every period whose
   target window holds it.
4. When the intervals of a pooled order metric and of the periods' mean do not overlap (`pooling`),
   the report says the base rate moved inside the window and the per-period values are the ones to
   read. Nothing is corrected.

### Slices
1. **Which:** the `evaluation.slices.top_pct` shares, then the list sizes (a `top_n` decision's
   `decision.n` first among them, unless `evaluation.slices.top_n` lists it, where it keeps its
   place), then the fixed depths 1, 2, 5, 10, 20, 30 and 50% not configured already
   (`CAPTURE_DEPTHS`).
2. **Cut inside each period,** then the periods' counts are added up, as a campaign takes its list.
   The bin at the cut is split in proportion to its rows.
3. **A `top_n`** is read as a share of the period's eligible rows over both splits, null targets
   included, and cut at that share inside the part.
4. **Not available, decided before any number** (D-035): a `top_n` above the period's population, and
   a slice narrower than 12 of the finest score bins (`MIN_SLICE_BINS`), where the binning's error
   nears the sampling error. That is 0.012% of the rows for binary and 0.048% for regression;
   0.048% on the strata's grid for both. A slice not available in one period is not available in
   the sum.
5. **Per slice:** the rows, the target captured (events or amount), `capture` (its share of the
   total), `rate` (precision or mean) and `lift` over the part's, the last three with intervals;
   `unavailable` and `no_interval` hold the reasons.
6. **The list the strata and the explanations read** (`decision_slice`): `decision.n` for a `top_n`
   decision, else the first configured `top_pct`, else the first `top_n`, else none. The order in
   `evaluation.slices` therefore matters. Every output names it by `slice_wording`: "the
   decision's top 5,000" or "the top 1%, the first configured slice".

### Intervals: the client bootstrap
A client has a row in several periods and can be positive in several, so a formula that counts rows
is too narrow, and none exists for lift, average precision or the skill scores (D-141 (c)).
1. **Weights:** one Poisson(1) weight per client and replicate, from a hash of the client's id
   (`client_weights`). A client's rows move together, and two runs scored on the same rows share
   the weights, so the interval of their difference is right.
2. **The interval** is the middle `level` share of the metric over the replicates; the value is the
   metric on the unweighted cells.
3. **An undefined replicate never narrows an interval:** a metric undefined in any replicate has a
   value and no interval.
4. **Settings:** `evaluation.intervals.replicates` (200, at least 20) and `.level` (0.95).

### Baselines
`decision.baselines`, by default `[population_base_rate, single_feature]` (D-141 (e); the
forms: [config](config.md#the-modelling-fields)).

| Baseline | What it is | Compared on |
|---|---|---|
| `population_base_rate` | the unsampled train split's rate (regression: mean) | its mean prediction, beside the observed level |
| `single_feature` | one feature's values as the score | the order metrics |
| `{previous_model: <column>}` | a score column of a source | every metric, like the model |
| `{historic_predicted_rate: <number>}` | one rate in use | its mean prediction, beside the observed level |
| `{historic_predicted_rate: <column>}` | a historic prediction per client | every metric, like the model |

- **The train level** of the skill scores and of `population_base_rate` is the unsampled train
  split's rate or mean (`train_level`): all a model without skill can know, and the rate the
  prior-shift offset uses (D-098).
- **The single feature** (`choose_single_feature`) is the feature with the highest
  `train_concordance` in the per-run ledger, among the numerics and the categoricals with a
  declared order. No test row is read to choose it.
  - Its score is the value in train's direction, or the level's position in its declared order. A
    null, a NaN or an undeclared level takes the lowest score.
  - The choice reads the rows where a feature is known, while its nulls score lowest, so a mostly
    null feature can win and then look weak; any null on train is a warning.
  - When none qualifies, its cells read "not available" and a warning says so.
- **A column baseline** is judged on the rows where it is known.
  - With nulls, the row `model on <form> rows` follows it: the model on those same rows, so the two
    compare. `share_left_out` holds the share of the part's rows left out, and a warning names the
    share.
  - Null on every row of a part, its cells there read "not available: null on every <part> row".
  - Outside the task's prediction range (binary: [0, 1]) it fills the order metrics only; a deviance
    needs positive predictions. A column that is not numeric fails loud.
- **The comparison table** (`compare_baselines`): one row per scorer, part (`test`, `validation`) and
  metric, pooled, each value with its interval, the reason in `unavailable` where there is none.
  - The scorers are `model`, the baselines in config order and `observed`, the part's own rate or
    mean.
  - The metrics are `decision.metric`, the task's order metrics and `mean_prediction`, the one
    metric `observed` has.

### Strata
Pooled metrics hide how the model does inside a segment (D-038).
1. The strata variables ride on the rows into the scores table and never reach the model.
2. Per variable, part and level, pooled over the periods, `metrics` holds every metric with its
   interval, except a regression's concordance, whose cells have only the zero split.
3. The list's composition (`strata`), at `decision_slice`'s list ([slices](#slices)): the level's
   share of the population, its share of the list and the capture inside it. Without a slice, or
   one too narrow for the strata's grid, it is "not available".
4. No test runs across levels. A binary level's ordering metrics come from coarser score bins than
   the pooled ones, so they read slightly low; the view says so.

### The explanation tables
1. **The samples** (`collect_explanation_sample`), one collect of test rows with a known target, the
   same rows on a rerun:
   - the **permutation sample**: up to 50,000 rows (`PERMUTATION_ROWS`), the larger one because a rare
     target leaves too few events in a small sample;
   - the **explanation sample**: its first 5,000 rows (`EXPLANATION_ROWS`);
   - three **waterfall rows**: the highest score of test, the row at the cut and a typical one (the
     sample's median score). They are drawn, never counted in a statistic.
2. **The cut** (`explanation_cut`) is the lowest score of `decision_slice`'s list on test. Without a
   slice, or when it is not available on test, it is the `top 10%`, with a warning.
3. **Contributions** (`contributions`) are the model library's own, on the margin's scale, before
   calibration. A row's contributions and base value must sum to its stored margin within 1e-4,
   relative to the margin where that is above 1 in size.
4. **The feature table** (`features`): per final feature the test contribution share and rank, train's
   null share, the null and unseen shares on test and validation as scoring itself counted them,
   and `null_not_in_train`, true when only scoring met nulls: the model never learnt where they go.
5. **Permutation importance** (`permutation_importance`), one row per redundancy cluster, whose
   members are permuted together so near-duplicates do not split the credit: the mean rise of the
   loss over five permutations and its standard deviation, which covers the permutations, not the
   draw of the rows. Its twin on train is Training's [drop and refit](training.md#drop-and-refit).
   Not available, decided up front, with:
   - fewer events in the sample than `strata.min_events`;
   - a target of one value;
   - a deviance under an objective without a log link.
6. **The effect features** (`effect_features`): EDA's key features the model uses, then the model's
   ten largest by out-of-fold contribution share, twenty at most.
7. **Partial dependence and ICE** (`partial_dependence`) of the effect features: the mean score and 50
   single rows over about 20 quantiles between the feature's 1st and 99th percentile, or its 20
   most frequent levels. A numeric with one value between them (a rare flag) is swept to its
   minimum and maximum. A feature null on every sampled row is left out, with the reason.
8. **The effects table** (`effects`): per effect feature and EDA group the sample's mean contribution
   with its 95% interval beside EDA's rows, estimate and lift, both from the `analysis/` copy. A
   feature EDA has no lift for (not a key feature, or EDA's base is not positive) has one row with
   the reason.
9. **Against EDA** (`eda_opposition`): a group counts when it has at least 20 sample rows
   (`MIN_GROUP_ROWS`) and enough support in EDA.
   - It **opposes** when the contribution's interval and EDA's lift interval sit on opposite sides of
     no effect, **agrees** on the same side, and is neither otherwise.
   - A feature runs against EDA when more of the counted rows are in opposing than in agreeing
     groups.
   - Agreement is expected, since EDA's lift holds the train clients' labels the model was fitted on:
     only the opposition says something.
   - A rank correlation over the groups is not used: with no relation it is negative half of the time.

### What the report states
The views and their charts are [reporting](reporting.md#the-model-results-report)'s. This doc owns
the **limits of these numbers** in the summary, one line each, shown only with this run's own
numbers or as a required disclosure:
1. **Train's numbers are optimistic.** The out-of-fold ones: the features, the configuration and any
   calibration were chosen or fitted on the same folds. Train's in-sample order metric: the model
   has seen those rows; test's stands beside it. A regression's in-sample concordance is read on
   test's cells, so both tie the same pairs.
2. **People's feature decisions saw test labels,** in EDA and Feature Checks; the validation period is
   the one part they never saw (D-030). Its headline pools train and test clients, so the line
   gives the order metric on all and on test clients only.
3. **The validation periods scored before,** when there are any. The validation period is outside the
   data-definition hash, so one run can be evaluated on several; nothing prevents it, and the
   report makes it visible. The periods come from the run folders (`scored_validations`), so a
   deleted run's period stays only when a later evaluation recorded it.
4. **The base rate moved inside the window,** when the pooled and the per-period values differ
   ([metrics](#metrics)).
5. **Binary:** average precision moves with the base rate.

### Evaluation's warnings
A warning is a record (`stage_warnings.py`): `code`, `values`, `text` (what happened, with this run's
numbers), `why` and `what_to_do`. It is printed where it fires, stored in `evaluation.json` and
shown in the summary; the card copies its code, text and values. It never changes what a run does.
Training's: [training](training.md#trainings-warnings).

| Code | When it fires | What to do |
|---|---|---|
| `decision_changed_after_training` | the config's `decision` differs from the one the run was trained under (`fields`), so how the run is judged changed after results existed (§4.3) | give the reason at the sign-off, or train again |
| `decision_changed_between_runs` | the run's `decision` differs from that of runs of the same data definition trained before it (`fields`, `earlier_runs`, a count) | give the reason at the sign-off |
| `newer_runs_passed_over` | newer runs of the data definition did not fit the config (`newer_runs`, a count) | name the run meant in `run`; `list_runs` shows every run |
| `single_feature_baseline_not_chosen` | no feature qualifies as the single feature | declare a categorical's order in `features.order`, or drop `single_feature` |
| `single_feature_baseline_has_nulls` | the chosen feature is null on part of train (`feature`, `train_null_share`) | read the model's lead over it as an upper bound |
| `column_baseline_has_nulls` | a column baseline is null on part of a part (`baseline`, `column`, `null_share`) | compare it with the row `model on <form> rows`; point the nulls upstream |
| `nulls_not_in_train` | final features are null at scoring and never in train (`features`) | read their contributions with care; point the nulls upstream if they should not occur |
| `explanation_cut_not_at_decision_slice` | the waterfall's cut row is at the fallback `top 10%` (`slice`, `reason`, `case`) | no slice configured: set one in `evaluation.slices`; not available on test: set a list inside the test part's eligible rows and no narrower than its finest score bin |
| `effects_against_eda` | effect features run against EDA's lift (`features`, `opposing_share`) | read their effects; give a reason for each at the sign-off, or exclude it |
| `upstream_labels_unchecked` | the use case's upstream target has an `upstream_tail` note (`source`): its labels may be immature or of another window | ask the source's owner when a label is final and which window it covers; correct `time.target_window` or validate on an earlier period (a saved model input keeps this note until it is saved again) |

### `compare_runs`
Answers "did it help?" after a person keeps a feature or changes a budget (D-141 (h)), from the two
runs' stored scores and run folders alone.
1. **Refused** before any Spark work: a run trained by another major or minor number of the
   framework, of another entity or data definition than the config's or the other run's, or not
   evaluated. Refused on the rows: another target or client split, a part without a shared row, and
   a row only one run scored. Two runs of one data definition score the same rows, so a difference
   means a source period changed; evaluate both again.
2. **Test** (`metrics`, `differences`): both runs' metrics, and per metric with a direction the
   difference b − a, its interval and the verdict `better`, `worse`, `no clear difference` or `not
   available` with the reason, for instance a loss under two different row losses.
3. **Validation** (`validation`): side by side, "reported, never chosen on", with no difference
   (D-083).
4. **Beside them:** the rows of each run (`rows`), the features that entered or left (`features`), the
   ten largest moves in importance rank (`importance`), and per run and family the trials, the
   seconds and the headline on test (`budgets`).
5. Runs that score every row alike differ by exactly zero. A verdict on a rank metric can lie inside
   the binning's tolerance.

### What Evaluation writes
Under `<use_case>/06_models/r007/evaluation/`, written whole by one `write_stage` call; a rerun
replaces it and never touches the rest of the run folder.
- **`evaluation.json`,** the commit marker (`build_result`): the stage's identity, `schema_version`
  5 and the keys below. `read_stage` refuses an evaluation stored under another version, so it is
  run again.
  - **The run:** `run_id`, `model_hash`, `training_config_hash` (it differs from the identity's
    `config_hash` when the run is evaluated under a changed config), `trained_at`,
    `training_seconds`.
  - **From Training:** `training` (its metrics), `training_keep_fraction`, `training_warnings`.
  - **The population:** `validation_period`, `train_level`, `eligible_rows` per period (the `top_n`
    population), `earlier_validations` (`run_id`, `validation_period`).
  - **The numbers:** `summary` (the headline metrics, which `list_runs` shows), `row_loss`,
    `in_sample_concordance_cells` (regression, else null).
  - **`choices`:** `headline`, `objective` (the run's own), `single_feature`, `explanation_cut`,
    `key_features`, `effect_features`, `permutation_rows`.
  - **`unavailable`:** the reason per item that cannot be computed: the decision's metric,
    `permutation_importance`, `partial_dependence`.
  - **The run of the stage:** `warnings`, `python_on`, `timings`, `drift_reference_schema_version`.
- **`tables/`** (parquet), Evaluation's own only; Training's stay in `training/tables/`:
  - `metrics`, `slices`, `curves`, `reliability`, `score_distribution`, `strata`, `pooling`,
    `baselines`;
  - `contributions`, `features`, `permutation_importance` (empty when not available),
    `partial_dependence`, `effects`;
  - the drift reference: `drift_features`, `drift_edges`, `drift_scores`.
- **`_drift_reference.json`,** the drift reference's sidecar ([monitoring](monitoring.md)).
  `register` checks its format and copies the reference into the version; nothing computes drift
  from it until Monitoring is built.
- **`scores/`,** the scores table.
- **`report.html`, `model_card.json`, `model_card_page.html`** ([reporting](reporting.md)).
- **`log.json`** (the frames' steps and the collects) and **`resolved_config.yml`.**

### The compatibility table
`VIEWS` in `evaluation/views/report.py` (D-035, D-100 (b)) holds one row per view, in the report's
order: its title, its section, and its function or, per task, the reason the task cannot produce it.
- The decision is made up front, never by catching an error (T17). Regression has no `curves`,
  `score_distribution` or `thresholds`: "the target is an amount, without classes".
- A view named in `evaluation.skip_views` leaves the page and stays in `StageResult.views` as one line
  saying so. The summary cannot be skipped.
- An unknown name is refused at config load (`REPORT_VIEWS` in `config/schema.py`), so the view names
  are part of the config contract: from release 1.0 renaming one needs a migration.

### Not built
- Gates and "passed / failed": whether a metric gate returns is a Phase 3 wishlist question (D-032).
- "Too good to be true" warnings: Feature Checks is the screen.
- Gini and KS, which restate AUC on other scales; accuracy, F1 and a confusion matrix at 0.5, which
  mean nothing at a rare rate.
- A correction for a base rate that moves over time: it is reported per period.
- `shap` as an import: the libraries' own contributions equal it, and declared categoricals break
  several of its modes.
- The comparison report over many runs, and sweeps ([roadmap](../roadmap.md)).

### Code map
Read in this order: `run.py`, then `cells.py`, then `statistics/metrics.py`, then `compare.py`.
- `evaluation/run.py`: `run_evaluation`, the flow of Level 2.
- `evaluation/compare.py`: `compare_runs`.
- `evaluation/metrics/`
  - `scores.py`: scores the rows and stages the scores table.
  - `cells.py`: the client weights, the bin edges, the Spark aggregate, the row losses (`ROW_LOSSES`).
  - `tables.py`: the metric tables from the cells; the headline's names.
  - `slices.py`: the slices, the narrow-slice guard, the list's composition.
  - `baselines.py`: `resolve_baselines` (one `ResolvedBaseline` each), the single feature's choice,
    the comparison table.
- `evaluation/explanation/`
  - `explain.py`: the samples, the contributions, the feature table, partial dependence.
  - `permutation.py`: permutation importance and when it is not available.
  - `effects.py`: the effect features and the effects beside EDA's lift.
- `evaluation/views/`
  - `report.py`: `VIEWS`, `report_views`, `render_views`.
  - `summary.py`: view 1 and the reading notes; `core.py`: views 2–7 and 12–14; `importance.py`:
    view 8; `explain.py`: views 9–11 and 15.
- `evaluation/records/`
  - `meta.py`: `evaluation.json`'s content and the warnings; `card.py`: `build_card`;
    `drift_reference.py`: the reference and its sidecar.
- `statistics/`
  - `score_cells.py`: the cells' column names and the score grid; `metrics.py`: every metric, slice
    and curve on cells; `bootstrap.py`: the intervals.
- Shared with other stages: `run_artifacts.py` (`open_run_folder`, Training's tables), `runs.py`
  (`find_run`, `scored_validations`, `earlier_decisions`), `stage_warnings.py`, `tasks.py`.

### Interface
- `run_evaluation(cfg, env, spark, run=None)`: evaluates one run, returns a `StageResult`.
- `compare_runs(cfg, env, spark, run_a, run_b)`: a dict of tables, `rows`, `metrics`, `differences`,
  `validation`, `features`, `importance`, `budgets`.
- CLI: `python -m core_modelling run <config> --stages evaluation [--run r007]`.
- Config: `evaluation.slices`, `evaluation.skip_views`, `evaluation.intervals`; `decision.metric`,
  `decision.baselines`; `strata` ([config](config.md#the-modelling-fields)).

### Lessons from the crunch
- A pooled AUC over periods inflated the number: per-period values stand beside it.
- Collinearity split the importance (permutation per cluster), and native importance was misaligned
  with raw-string categoricals (contributions on the encoder's codes).
- SHAP failed across the estimator set and was disabled (T17): compatibility is declared up front.
- There was no test split, and features went back on out-of-time importance (D-083).

## Open questions
- **EDA's group order and lift interval.** EDA does not store a group's first bin or the lift's
  interval, so `effects.py` reads the one from the group's label and the other from the estimate's
  interval. EDA storing both (an EDA schema change) would retire the parsing.
- **The single feature's nulls:** whether the choice should rank a candidate's nulls as its lowest
  value, as the baseline then scores them.
- **The card's out-of-fold number and sampling:** `train_out_of_fold` reads any `keep_fraction` below
  1 as sampling that moved the class balance. A method that keeps the balance would have to compare
  the rates.
- **To time on a full population inside the bank:**
  - `frames.rows`, computed several times per run: whether to persist it;
  - the two quantile passes per scorer, the tail's reading nearly every row when one value holds 99%
    of them;
  - the bootstrap's cells on the driver, about 2 million rows for the model by an estimate.
- **Not measured:** whether the three model libraries import and score on a bank executor
  (`check_environment` probes it); a rerun on a cluster against the binning's tolerance; average
  precision from cells below a 0.05% base rate.
