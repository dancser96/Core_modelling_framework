# Training and Evaluation: questions and answers

**What this is:** short answers to the questions a data scientist or a reviewer asks about Training
and Evaluation, with the measurements and sources behind them. Each answer gives the reason and
names the doc that owns the detail; when the two disagree, the owner is right.

**Related:** [training](../components/training.md) · [evaluation](../components/evaluation.md) ·
[model bundle](../components/model_bundle.md) (the run folder, the bundle, the calibration's
formulas, the hashes) · [reporting](../components/reporting.md) (the views, the model card) ·
[lifecycle](../components/lifecycle.md) (`register`) · [audit log](../components/audit_log.md) (the
decisions, the sign-off) · [monitoring](../components/monitoring.md) (the drift reference) ·
[config](../components/config.md#the-modelling-fields) · [feature
ledger](../components/feature_ledger.md) · [EDA and Feature Checks FAQ](eda_fc_faq.md) ·
`notebooks/review/00_modelling_helper.ipynb` (each artifact's grain and columns, beside the function
that wrote it)

## Runs, stages and reruns

**Why are Training and Evaluation two stages?**
Training is where labels choose features, a configuration and a calibration, so it reads the train
split only and never sees a test or validation row (`CLAUDE.md` §4.4). Evaluation fits and chooses
nothing (§4.5), so it can be rerun on any trained run with today's evaluation settings, without
training again. `run --stages training evaluation` does both.

**What is a run, and where do I see what it did?**
One Training call and its Evaluation, in a numbered folder `<use_case>/06_models/r007/`. `list_runs`
gives one row per run and `show_run` prints one run's record. A refused run takes no number; a folder
without `training/` is a crashed run, listed as incomplete
([model bundle](../components/model_bundle.md), D-139).

**Which run does Evaluation take, and can I evaluate an older one?**
By default the latest run with the config's data definition, Training settings and sources, trained by
this framework's major and minor number, so changing an evaluation setting never orphans a run.
`run="r007"` (CLI `--run r007`) evaluates an older one under the current evaluation settings. It is
refused when its data definition, client split, sources or framework number is another: use the
framework version the message names, or train again. A changed `decision` is a warning
(`decision_changed_after_training`), not a refusal ([evaluation](../components/evaluation.md) →
Finding the run).

**I declared a baseline column after training, and Evaluation refuses the run. Why?**
The run was trained with that column as a feature, so the comparison would be with one of the model's
own inputs. Train again with this config: a declared baseline column is left out of the model's
features automatically.

**EDA was rerun with another setting. Can an older run still be evaluated and registered?**
Yes. Training copies what later stages need from EDA and Feature Checks into the run's `analysis/`
folder, so a run is complete in itself (D-139 (b)), and `register` ships that copy. `register` also
needs a current Feature Checks result, to know what is held: rerun Feature Checks after EDA
([training](../components/training.md) → What Training writes).

**Does the same config give the same model?**
Yes, on the same machine and library versions: the same trials, configuration, predictions and
`model_hash`. The search runs on a trial budget only, because a time limit would not repeat. Across
machines it is unverified ([training](../components/training.md) → The search, item 12; D-094 (d)).

**Does evaluating a run again give the same numbers?**
The headline to about four digits, not bit for bit: the score bins' edges come from an approximate
quantile, which moves a little with Spark's partitions
([evaluation](../components/evaluation.md) → Score cells).

**How do I see which validation periods were looked at?**
In the report's limits and in the card (`validation_period_moved`). The validation period is outside
the data-definition hash, so one run can be scored on several; nothing prevents it, and the framework
makes it visible. The periods come from the run folders, and Evaluation writes no audit-log entry
([evaluation](../components/evaluation.md) → What the report states).

**Why is `bundle/model.json` one long line?**
It is XGBoost's own file, written as one line; it parses as JSON. View it with an editor's format
command and do not save it: `model_hash` is over its bytes, and `load_bundle` refuses a changed file.

## Folds, the search and selection

**Why client folds, and why are the converting clients dealt in turn?**
A client is in several periods of the window, so a fold that split its rows would judge a model on a
client it was fitted on (§4.11). For a binary task the converting train clients are dealt to the K
folds in turn, so each holds its share: 20 of 100, where a plain hash gives anything from about 12 to
28. One fold assignment serves the search, pruning, the fold models, drop and refit and the
calibration ([dataset](../components/dataset.md) → Client folds; D-106).

**There are few events. Should I use fewer folds?**
No. Fewer folds train every trial on less data, which biases the estimate down, and buy no
precision: every event is judged out of fold once whatever K is [Kohavi95][Krstajic14]
[Varoquaux18]. Below 100 converting clients or 200 events the log warns and advises
`training.fold_repeats: 3`, a small trial budget, and reading differences between runs against
their intervals; automated tuning adds instability at few events [Riley23]. Copying or weighting
the rare class buys no AUC and damages the probabilities [Goorbergh22][Carriero25].

**Why does FLAML only search, and why is its transformer off?**
The framework's own `fit` trains every kept model, so the bundle holds one native booster and a
production retrain needs no FLAML (D-140 (a)). FLAML's transformer would fill numeric nulls with the
median, so the search would judge data the saved booster never scores (T38). Nulls go to the
libraries, which learn where they belong ([training](../components/training.md) → The search, items
1 and 6).

**What do the trial budgets mean?**
`training.max_iter` is the run's total, 60 by default, split equally over the listed families: 15
each for the default four. `training.trials` names every family's count instead. Every family runs at
least two trials. Each family has its own search because FLAML's selector starved one (9 of 60
trials). In the search view, a line still falling at its last trial wants more trials in the next run.
More is not always better: in about one case in ten the tuned configuration generalised worse than the
default [Schneider25]. Whether 60 is enough is open
([training](../components/training.md) → Open questions).

**Why such narrow search ranges?**
At 15 to 50 trials a wide space is noise (one rule of thumb asks 50 to 100 evaluations per
dimension [Bischl23]), so each family searches four or five parameters in ranges taken from the
tools surveyed, every one narrower than FLAML's own [Spaces]; the rest stay at the library's
default (the penalties are worth about 0.003 AUC [Probst19]). The search starts from FLAML's small
model: starting from an ordinary one (300 trees, 31 leaves) was level for equal seconds (measured
2026-11-12). A person overrides one leaf in `training.search_space`
([training](../components/training.md) → The search, items 7 and 8).

**Which metric does the search use, and can I change it later?**
The decision's: `log_loss` for a `probability` or `threshold` decision, since the score is used or
cut as a probability and log loss rewards the level as well as the order [Gneiting07]; `roc_auc` for
`ranking` and `top_n`; `rmse` or the declared metric for regression. It is also the headline metric,
declared before any result, so no audit-log entry changes it (§4.3). `training.objective` is a
training setting and may change. Average precision is an override for a shallow list with plenty of
events, not a default: no study shows selecting on it gives better lists, and a noisy criterion
overfits the selection [Cawley10][Boyd13][McDermott24] ([training](../components/training.md) → The
search, item 9).

**What does the floor do, and when should I lower it?**
It drops a feature that alone predicts no better than chance on train: neither its concordance nor its
null indicator's reaches 0.5 + z · SE. The nulls count because the libraries use them. With few
converting clients the floor is high and drops real but weak features: below about 300, set `floor_z`
to 1 or `null` and rely on protected features and pruning. A univariate floor also drops a feature that
works only in interaction [GE03]; a `keep` or `training.selection.protect` holds it
([training](../components/training.md) → Selection, with the table of drop chances).

**Why does Training compute concordances EDA already has?**
The rules may only read train clients. EDA's and Feature Checks' statistics are over every client,
test labels included, and the split is not even known when EDA runs (§4.4, D-030). The redundancy
clusters are label-free, so they are read from the ledger.

**What does protecting a feature do, and are EDA's key features protected?**
A protected feature is measured by every rule and dropped by none. Two ways protect: a `keep` in the
[audit log](../components/audit_log.md), and `training.selection.protect`, a config list for a feature
the business prefers. EDA's key features are not protected: they serve EDA's analysis. A protected
feature stays beside its cluster's stronger member, so a preference never costs the model its best
one. Neither way holds against an open flag or an exclusion
([training](../components/training.md) → Selection, item 3).

**Trees ignore noise. Why select features at all, and what does pruning add?**
Accuracy hardly suffers (0.004 to 0.008 AUC to 390 noise columns, measured; [Grinsztajn22]), but search
time grows in a straight line with the features, and noise fills the importance chart and the sign-off
list. Pruning asks whether the model still needs a feature once the others are there: a feature must
beat the best of five noise columns in at least seven of ten draws. The AutoML tools prune against
noise too, in place of a univariate floor [AG-FS][mljar][probatus]. The measure under-rates a flag set
on few rows and a pair that works only together, so `keep` or protect those. The pruning model is sized
to the frame because a small one drops real features: 50 trees lost 626 of 1,645, the built size none
of 1,655 (T54) ([training](../components/training.md) → Selection, item 4).

**How much noise does pruning keep, and which real features does it lose?**
Measured in simulation (30 panels of 1,600 to 4,000 clients × 6 periods, 460 to 1,130 events, 2026-12):

| Feature | Kept at 7 of 10 draws |
|---|---|
| Unrelated, changes by row | 5.7% (48 of 839); a single draw keeps 15% |
| Unrelated, constant within a client | 20% (60 of 300) |
| Unrelated, a flag on 5% of the rows | 0 of 180 |
| Unrelated, but passed the floor on the same rows | 58 of 68 |
| Real, AUC 0.57 or more | 150 of 150 |
| Real, AUC about 0.54 | 49 of 60 |
| Real, AUC about 0.52 | 24 of 60 |

- **The ten draws are not independent** (T56): they share the column and the target, so a column that
  fooled the floor usually passes pruning too. Only unseen rows tell, which is Evaluation's importance
  on test.
- **The bar is a trade-off.** Five hits kept 11.3% of the noise and 33 of 60 real features at AUC
  0.52. Twenty-five noise columns over four draws, at three hits, kept 1.0% and 14 of 60.
- **Limits:** the features were independent and every column was pruned, without the floor before it.

**What are the noise columns, and why are they drawn per row?**
Five columns of uniform random numbers, drawn anew in each draw from `training.seed`; they exist only
inside the pruning fit. They carry nothing about the target, so the best of them shows what a useless
column earns by chance. On a panel a client's label persists, so a column constant per client collects
more than row noise can: pure noise of that kind beat the best per-row column in 94 of 96 cases, and the
best per-client one in 17 of 96, about the expected one in six. The per-client bar is fair to such a
feature and too strict for one that changes by period, so per-row noise decides and the per-client draws
only warn ([training](../components/training.md) → Selection).

**What does the `unused` rule cost?**
Nothing measurable: a feature the final model never splits on changes no score, and each one dropped is
a column fewer to source, sign off and monitor. On the synthetic data the fold loss moved by under 0.3%
either way, inside one fold standard deviation.

**Does selection keep the right features?**
On the synthetic data, against the generator's truth, it keeps the signal and some noise (one run on
one dataset): every driver the truth names was in the model, no planted trap reached it, and four of
the 29 final features were unrelated to the truth. The model's test AUC was 0.783 against 0.799 for the
truth's own probability, and most of that gap is a hidden trait the data barely show, not selection.

**Why are class weights refused?**
A weight counts a positive several times, so the model believes positives more common than they are and
its probabilities come out too high [LGBM-P][XGB-T]. The calibration undoes exactly one change of the
class balance, the declared sampling (§4.12). For a rare target declare
`sampling: negative_downsampling`.

**Why is a parameter that names columns by position refused?**
Selection and drop and refit fit the model on fewer columns, so a list made for 38 columns meets 37:
the library stops after the whole search, or a position silently names another column. The monotone
constraints and the categoricals are safe, since the framework rebuilds them for every frame
([training](../components/training.md) → The search, item 16).

**Why are unordered categoricals declared to the libraries, and ordered ones not?**
A tree split uses an ordered feature's order, which its position in the list already gives; declaring one
as a category cost CatBoost 0.002 to 0.003 AUC. For an unordered one the choice matters little: declared
against numeric codes stayed within ±0.006 AUC, a little better at 8 levels and worse for LightGBM at 300
unpooled ones, which is one reason rare levels are pooled (one constructed test, 2026-11-12)
([model bundle](../components/model_bundle.md) → The encoder).

**What does a monotone constraint cost?**
Little when it is right. On constructed data correct ones moved the log loss by −0.0015 to +0.0006 and
helped models with many leaves, while a wrong one on a U-shaped feature cost 0.033 AUC. On large credit
datasets the published price is under 0.2% AUC, on small ones with many constraints 2–3% [Koklev25]. One case to know: CatBoost puts a null at
the low end, so on a feature with 10% nulls a correct constraint cost it 0.011 AUC, while LightGBM and
XGBoost leave the null free (measured 2026-11-12)
([training](../components/training.md) → Monotone constraints).

**Why are some settings refused and others only warned on?**
A setting that gives a weak but valid run gets a warning with its advice, and the run goes on. One that
gives a wrong model or a crash is refused, and so is one the libraries would ignore without a word,
such as a misspelt parameter (D-140 (c)).

**Why is the out-of-fold metric called optimistic?**
Selection, the search and the calibration were chosen or fitted on the same folds. The test split is the
first honest number for those choices; weak evidence puts the gap at about 0.018 AUC at 300 train events
with 150 noise candidates ([training](../components/training.md) → The honesty notes).

## Calibration

**Why is the calibrator fitted out of fold inside train?**
Fitted on the final model's own training rows it would learn from scores of rows the model has
seen; fitted on test or validation it would use rows the evaluation must keep untouched (§4.7). So
each fold model scores the fold it did not see, and the calibrator is fitted on those margins
([training](../components/training.md) → Fold models and calibration).

**How does the prior-shift offset relate to sampling?**
Under `negative_downsampling` the model trains at the sampled rate, so its scores come out too high. The
offset, logit(true rate) − logit(sampled rate), added to every margin puts them back on the true scale
and leaves the order untouched. It is exact for every period under one keep fraction [KZ01][He14], which
is why sampling uses one (§4.12). The same formula applies under `client_sample`, where it is small: it
undoes the sample's own noise. It is zero without sampling and for regression (D-049).

**Why does the method follow the decision and not the evidence?**
`platt` for a `probability` decision, `none` otherwise; a person may set `platt`, `beta` or `none`.
Following the decision fixes the steps before any result, and a production retrain runs its parent's
steps. The evidence is still stored: every binary run keeps the out-of-fold log loss of all three. Each
is in sample for its own calibrator, so a gap in the fourth decimal is no reason to switch, and
post-hoc calibration often does not improve a boosted model at all [CalArena26][Manokhin26].

**Why Platt on the margin, beta, and no isotonic?**
Platt on the margin can leave a calibrated model as it is (a = 1, b = 0). On the probability it cannot,
and it degraded strong tabular models [Kull17][CalArena26]. Beta, with three parameters and kept
increasing, is the second method [Kull17]. Isotonic ties scores, so a top-N cut becomes arbitrary, and
outputs exact 0 and 1, which breaks the offset.

**What is the level factor for regression, and why is it not winsorised?**
Tweedie and Poisson predict on a log scale and lose the average when the boosting stops early (Tweedie
predicted 4–5% low, measured) [Wuthrich20]. One factor, the total observed over the total predicted out
of fold, repairs it. Winsorising the target made the level worse than no correction (about 0.90 where
1.00 is right), because it drops the part of the total in the tail [McNeil97]. Squared error keeps the
level by itself. Under a very heavy tail (an index below about 2) the factor is as unstable as the mean,
and the mean itself is a poor target [Manning98]: model a capped amount instead
([training](../components/training.md) → Fold models and calibration, item 7).

## Evaluation's numbers

**What may test and validation decide?**
Nothing inside the stages. A person may choose between runs on test, as `compare_runs` does, never on
validation, which stays the one honest number (D-083). Once test has chosen, the test-to-validation gap
mixes overfitting with selection ([evaluation](../components/evaluation.md) → What the report states).

**Why are the metrics computed from score cells?**
No metric may read a collected or sampled row (§4.8), so each reads one aggregate per scorer: the rows
and sums per period, score bin and target bin. A bootstrap replicate is the same cells under other
weights, so 200 replicates cost seconds. The bins narrow towards the top, where lists are cut: average
precision from cells is within 0.0015 of the row value for base rates from 0.05% to 5%, where plain bins
of 0.1% read up to 61% too low ([evaluation](../components/evaluation.md) → Score cells).

**What are the baselines, and which should I declare?**
The defaults anchor the level (`population_base_rate`) and ask whether the model beats its best column
alone (`single_feature`) [MLTS17][DC-SMC]. Declare `{previous_model: <column>}` when the model replaces
one in use, and `{historic_predicted_rate: <number or column>}` for a rate or prediction in use. A
declared column is never an input of the model: it is left out of the features automatically, so
`features.candidates.exclude` need not name it ([evaluation](../components/evaluation.md) → Baselines).

**Where is the line that says the model passed?**
There is none. The summary and the card show the model against each baseline, with intervals, and the
person who approves a promotion judges; a line nobody acts on teaches readers to skip the summary (D-032).

**How do I read the intervals?**
Each is the middle 95% of the metric over 200 draws of the clients. A client's rows move together, since
it sits in several test periods and a formula counting rows would be too narrow [Najmi15][TFMA]. The
model is held fixed, so an interval says how far the number moves with other clients, not with another
training. Two overlapping intervals are no test of a difference: read `compare_runs`' interval of it
([evaluation](../components/evaluation.md) → Intervals).

**Why is the headline pooled, but the slices cut per period?**
A reader looks for one headline per part; a campaign takes its list from one period (D-098). A pooled
AUC also counts pairs across periods that no list uses [JanesPepe09][Matos26], so when it and the
per-period mean differ beyond their intervals, the summary says to read the per-period values
([evaluation](../components/evaluation.md) → Metrics, Slices).

**Which slice does the summary read when the decision names no list size?**
The first configured `top_pct`, else the first `top_n`, so the order in `evaluation.slices` matters. It
is called "the first configured slice", never "the decision's".

**The score's level drifts from period to period. Why is it not corrected?**
A correction would need labels that arrive `w` periods late, so observed to expected is shown per period
instead. The offset uses the train split's rate, pooled over the window (D-098).

**What is "validation on test clients only"?**
A row of the `metrics` view (`validation_test_clients`): the validation period on test-split clients
alone, unseen clients at an unseen period. The headline validation number holds every eligible client,
and train clients' earlier periods were fitted on.

**Can I compare average precision across use cases?**
No. Its floor is the base rate, so 0.10 is strong at a 1% rate and weak at 20%; the report shows
the base rate beside it.

## Explanations, the sign-off and comparing runs

**What can the explanation views say, and what can they not?**
They describe the model, not the world, and nothing is chosen on them (§4.4).
- **Contributions** are on the margin's scale. Correlated features split credit arbitrarily, so
  permutation importance shuffles a redundancy cluster as one.
- **The effects view** sets the mean contribution per EDA group beside EDA's lift. Lift is the feature
  alone, a contribution is given the other features, so the two may differ for a correlated feature.
- **Partial dependence** moves one feature while the others stay, which creates unlikely rows when
  features are correlated; the ICE lines show whether rows respond alike.

([evaluation](../components/evaluation.md) → The explanation tables)

**Why are the SHAP-style charts drawn without `shap`?**
The libraries' own contributions equal SHAP's tree explainer on reloaded boosters, while declared
categoricals break several of `shap`'s modes. The charts are drawn in plotly with `shap`'s colours, one
implementation for the notebook and the report ([reporting](../components/reporting.md) → The
explanation charts, D-141 (f)).

**Why three importance measures, and why not the library's gain?**
Each answers another question. The mean absolute contribution says what moves the scores. Shuffling says
what accuracy depends on. Drop and refit says what the other features cannot replace. A model can lean on
a feature that others could replace, so the shuffled rise is usually the larger. The libraries' gain and
split counts favour many-valued features and do not compare across families: they are stored in the
per-run ledger and shown nowhere as importance.

**How do I read the loss chart, and why does it never say "replaceable"?**
"Loss when a feature is shuffled or dropped" shows two rises per redundancy cluster, each a mean with one
standard deviation. The shuffled rise is measurable when its mean is above two standard deviations. The
dropped one is measurable when its mean is above 0.95 standard deviations at five folds (t(0.95, K − 1) ·
SD / √K). A true rise of one fold standard deviation then shows only 58% of the time, so not measurable
means not shown, never "not needed" ([reporting](../components/reporting.md) → The model results
report).

**Which features are dropped and refitted?**
The redundancy clusters with at least 1% of the contribution share, the largest first, at most
`training.drop_refit_clusters` (default 10; 0 or `null` switches it off). Each costs K fold fits, and what
a smaller cluster could lose is small ([training](../components/training.md) → Drop and refit).

**Why does Training not warn when the model's direction differs from EDA's?**
A feature's association alone and its effect given the others differ often enough that a disagreement says
little, and the sign-off view shows both. Evaluation measures it per EDA group on unseen rows and warns
(`effects_against_eda`). Only an opposition says something: agreement is expected, since EDA's lift holds
the train labels the model was fitted on.

**How does the contribution share read for regression, and where are the coefficients?**
The same way: a share is a ratio within one model, so the unit cancels; under a log-link objective it is
a share of effects on the log scale. There are no coefficients, since regression is fitted by the same
four tree families; the effects view is their counterpart.

**What is the sign-off, and why must a person give it?**
A person must be able to defend every feature in a model, so after training and before `register` one
person signs off the final feature list, at every automation level; an LLM never passes this gate (§4.13,
D-031). The sign-off view is train-only, so it can be read right after training.
- **It covers** every run of the data definition with the same features, kinds, level orders and monotone
  directions: a person defends features, not hyperparameters.
- **`register` refuses** a run no sign-off covers, and one whose final feature was excluded or became held
  after the sign-off ([lifecycle](../components/lifecycle.md)).
- **Another model's score used as a feature** is judged here: the leakage screens catch a dishonest one,
  but no check asks whether an honest one belongs in the model.
- **To reject a feature,** record an `exclude` and train again
  ([audit log](../components/audit_log.md)).

**What does `compare_runs` compare, and what does it refuse?**
It answers "did it help?" after a person keeps a feature or changes a budget (D-141 (h)). On test each
metric gets its difference, the interval of it, and `better`, `worse` or `no clear difference`;
validation stands side by side, never chosen on (D-083). It refuses two runs that did not score the same
rows, of two data definitions, or trained by another major or minor number of the framework: rows that
differ mean a source period changed, so evaluate both again
([evaluation](../components/evaluation.md) → `compare_runs`).

**What is the drift reference for?**
It is Monitoring's yardstick: what a production model's inputs and scores should look like. Its scores
are the test split's and not train's, because train scores are in sample and spread more than unseen
clients' will ([monitoring](../components/monitoring.md)).

## Sources

"Not opened" marks a source cited from an abstract, a secondary citation or memory.

- [AG-FS] AutoGluon, `FeatureSelector`,
  https://github.com/autogluon/autogluon/blob/master/core/src/autogluon/core/utils/feature_selection.py
- [Bischl23] Bischl et al. 2023, Hyperparameter optimization: foundations, algorithms, best
  practices and open challenges, https://arxiv.org/abs/2107.05847
- [Boyd13] Boyd, Eng and Page 2013, Area under the precision-recall curve: point estimates and
  confidence intervals, https://doi.org/10.1007/978-3-642-40994-3_29 (not opened)
- [CalArena26] Berta, Holzmüller, Bach and Jordan 2026, CalArena, https://arxiv.org/abs/2605.30188
- [Carriero25] Carriero et al. 2025, The harms of class imbalance corrections for machine learning
  based prediction models, https://arxiv.org/abs/2404.19494
- [Cawley10] Cawley and Talbot 2010, On Over-fitting in Model Selection, JMLR,
  https://www.jmlr.org/papers/v11/cawley10a.html
- [DC-SMC] deepchecks, Simple Model Comparison,
  https://docs.deepchecks.com/stable/tabular/auto_checks/model_evaluation/plot_simple_model_comparison.html
- [GE03] Guyon and Elisseeff 2003, An Introduction to Variable and Feature Selection, JMLR,
  https://jmlr.org/papers/v3/guyon03a.html
- [Gneiting07] Gneiting and Raftery 2007, Strictly proper scoring rules, prediction, and estimation,
  https://doi.org/10.1198/016214506000001437
- [Goorbergh22] van den Goorbergh et al. 2022, The harm of class imbalance corrections for risk
  prediction models, https://pmc.ncbi.nlm.nih.gov/articles/PMC9382395
- [Grinsztajn22] Grinsztajn, Oyallon and Varoquaux 2022, Why do tree-based models still outperform
  deep learning on tabular data?, https://arxiv.org/abs/2207.08815
- [He14] He et al. 2014, Practical Lessons from Predicting Clicks on Ads at Facebook,
  https://quinonero.net/Publications/predicting-clicks-facebook.pdf
- [JanesPepe09] Janes and Pepe 2009, the covariate-adjusted ROC curve, Biometrika,
  https://doi.org/10.1093/biomet/asp002 (not opened)
- [Kohavi95] Kohavi 1995, A study of cross-validation and bootstrap for accuracy estimation and
  model selection, https://ijcai.org/proceedings/1995/147
- [Koklev25] Koklev 2025, on the price of monotonicity in credit models (a single-author preprint),
  https://arxiv.org/abs/2512.17945 (not opened in full)
- [Krstajic14] Krstajic et al. 2014, Cross-validation pitfalls when selecting and assessing
  regression and classification models, https://pmc.ncbi.nlm.nih.gov/articles/PMC3994246/
- [Kull17] Kull, Silva Filho and Flach 2017, Beta calibration, AISTATS,
  https://proceedings.mlr.press/v54/kull17a.html
- [KZ01] King and Zeng 2001, Logistic Regression in Rare Events Data,
  https://gking.harvard.edu/files/0s.pdf
- [LGBM-P] LightGBM, Parameters, https://lightgbm.readthedocs.io/en/latest/Parameters.html
- [Manning98] Manning 1998, The logged dependent variable, heteroscedasticity, and the
  retransformation problem, https://ideas.repec.org/a/eee/jhecon/v17y1998i3p283-295.html (not
  opened)
- [Manokhin26] Manokhin and Grønhaug 2026, When Post-Hoc Calibration Hurts,
  https://proceedings.mlr.press/v329/manokhin26a.html
- [Matos26] Matos, Van Calster, Riley, Dhiman and Collins 2026, Collapsibility of Performance
  Metrics in Clinical Predictive AI (preprint), https://arxiv.org/abs/2608.30568
- [McDermott24] McDermott et al. 2024, A closer look at AUROC and AUPRC under class imbalance,
  https://arxiv.org/abs/2401.06091 (not opened)
- [McNeil97] McNeil 1997, Estimating the tails of loss severity distributions using extreme value
  theory, https://www.casact.org/library/astin/vol27no1/117.pdf (not opened)
- [mljar] mljar-supervised, feature selection,
  https://supervised.mljar.com/features/features_selection/
- [MLTS17] Breck et al. 2017, The ML Test Score, https://research.google/pubs/pub46555/
- [Najmi15] Najmi 2015, An introduction to the Poisson bootstrap,
  https://www.unofficialgoogledatascience.com/2015/08/an-introduction-to-poisson-bootstrap26.html
- [PerezLebel22] Perez-Lebel et al. 2022, Benchmarking missing-values approaches for predictive
  models on health databases,
  https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giac013/6568998
- [probatus] probatus, `ShapRFECV`, https://ing-bank.github.io/probatus/api/feature_elimination.html
- [Probst19] Probst, Boulesteix and Bischl 2019, Tunability, JMLR,
  https://www.jmlr.org/papers/volume20/18-444/18-444.pdf
- [Riley23] Riley and Collins 2023, Stability of clinical prediction models developed using
  statistical or machine learning methods, https://pmc.ncbi.nlm.nih.gov/articles/PMC10952221/
- [Schneider25] Schneider, Bischl and Feurer 2025, Overtuning in hyperparameter optimization,
  https://arxiv.org/abs/2506.19540
- [Spaces] The tools' search spaces, read in their source: AutoGluon
  (https://github.com/autogluon/autogluon/tree/master/tabular/src/autogluon/tabular/models),
  TabArena (https://github.com/autogluon/tabarena), TabZilla (https://github.com/naszilla/tabzilla),
  Optuna's LightGBM tuner (https://github.com/optuna/optuna-integration), mljar-supervised
  (https://github.com/mljar/mljar-supervised), LightAutoML (https://github.com/sb-ai-lab/LightAutoML),
  H2O AutoML (https://docs.h2o.ai/h2o/latest-stable/h2o-docs/automl.html)
- [TFMA] TensorFlow Model Analysis, Poisson bootstrap,
  https://github.com/tensorflow/model-analysis/blob/master/tensorflow_model_analysis/evaluators/poisson_bootstrap.py
- [Varoquaux18] Varoquaux 2018, Cross-validation failure: small sample sizes lead to large error
  bars, https://arxiv.org/abs/1706.07581
- [Wuthrich20] Wüthrich 2020, European Actuarial Journal, on the balance property of models trained
  by early-stopped gradient descent (not opened; the title is not verified)
- [XGB-T] XGBoost, Notes on Parameter Tuning,
  https://xgboost.readthedocs.io/en/stable/tutorials/param_tuning.html
