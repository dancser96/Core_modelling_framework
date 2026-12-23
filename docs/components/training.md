# Training
**Status:** built, review closed 2026-12-10; audited 2026-12-22 ·
**Legacy:** `src/run.py`, `src/dataset.py`, `src/calibration.py`, `src/contract.py`
**Related:** [model bundle](model_bundle.md) (the run folder, the bundle, the encoder, the
calibration's shape, the hashes) · [config](config.md) (every field and default) · [audit
log](audit_log.md) (the decisions a run is resolved from) · [dataset](dataset.md) (the train frame
and its folds) · [feature ledger](feature_ledger.md) (the per-run part) · [feature
checks](feature_checks.md) (the hold-out rule) · [EDA](eda.md) · [evaluation](evaluation.md) (reads
the run) · [lifecycle](lifecycle.md) · [reporting](reporting.md) · [modelling
FAQ](../guides/modelling_faq.md) (the measurements and sources) · D-020, D-030, D-031, D-037,
D-049, D-051, D-052, D-083, D-094, D-100, D-106, D-117, D-125, D-134, D-139, D-140, D-142

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Training fits one model on the **train split** of the observation window from the vetted feature
set and writes it as a numbered **run**, `<use_case>/06_models/r007/`: the bundle, the per-run
ledger, its own copy of what it read from EDA and Feature Checks, and the `training/` folder
([model bundle](model_bundle.md#the-run-folder)). It stands alone because it is where labels
choose: features, configuration and calibration are chosen on train clients only (`CLAUDE.md`
§4.4), so Training never sees a test or validation row and Evaluation can be rerun without it. It
writes artifacts only; the model results report is Evaluation's (D-036).

- **In:** the resolved config, EDA's and Feature Checks' artifacts of the same data definition,
  the train frame with its client folds. **Out:** the run folder.
- **The search:** four families (`lgbm`, `xgboost`, `xgb_limitdepth`, `catboost`), 60 trials split
  equally over them, every trial cross-validated on 5 client folds.
- **Selection,** four rules in this order:
  - the floor: a train concordance of at least 0.5 + 2 SE, of the value or of its nulls;
  - the cluster rule: one feature per redundancy cluster among what the floor left;
  - importance pruning: a feature must beat the best of five noise columns in 7 of 10 draws;
  - `unused`, after the search: a feature the final model never splits on is dropped.
- **Calibration:** Platt on the margin or beta for binary, a level factor for Tweedie and Poisson,
  and the prior-shift offset whenever sampling happened.
- **Drop and refit:** the loss the model shows without each of its largest redundancy clusters, at
  most 10 of them; evidence for a person, nothing is chosen on it.
- **Warnings:** sixteen codes; a warning advises and never acts ([warnings](#trainings-warnings)).
- **Run it:** `run_training(cfg, env, spark)`, `python -m core_modelling run <config> --stages
  training` or notebook `04_training.ipynb`. Each call trains a new numbered run. Sign off with
  `decide --sign-off --run r007 --reason …`.

## Level 2: How it fits together

### What drives what
- **The decision sets the yardstick.** `decision.type` (or `decision.metric`) gives the search
  metric, which is also the headline metric, and the binary calibration method. It is declared
  before any result and no audit-log entry changes it (`CLAUDE.md` §4.3); the training settings,
  except `training.seed` and `training.path`, can be changed through the log and rerun from
  Training (D-140 (d)).
- **EDA, Feature Checks and people's decisions set the feature set.** An open flag holds a feature
  out (D-134), a `keep` protects it from selection's rules, and a person signs off the final list
  after training (D-031). A column the model is judged against is no input of it ([the
  gate](#the-gate), item 3).
- **One fold assignment serves every out-of-fold number:** the search's trials, importance
  pruning, the fold models, drop and refit and the calibration all use the dataset's client
  folds (D-106). The search averages every dealing; the other out-of-fold numbers read the
  first.
- **FLAML only searches.** The framework's own `fit` trains every model it keeps, through
  `FAMILIES`, from the best configuration (D-140 (a)), so the bundle holds one native booster and
  a production retrain needs no FLAML.
- **The encoder comes first.** Every code is fixed before any library sees the frame, and
  FLAML's own transformer is switched off (T38; the encoder is [model
  bundle](model_bundle.md#the-encoder)'s).
- **Training writes, Evaluation reads.** Evaluation, the card and the sign-off view read only the
  run folder and the data (D-139 (b)), through `run_artifacts.py`, so reading a run needs neither
  FLAML nor Training's code.
- **The automation level acts in `run` only.** `run` at `autonomous` runs the missing upstream
  stages first; `run_training` itself trains or refuses, at both levels.

### How one run flows
`run_training` runs steps 1 to 11 in order. Every refusal that needs no model comes before step
3, so a refused run takes no number; a failure after it leaves a folder without `training/`,
listed as incomplete.
1. **Open the run and refuse what needs no model.** Resolve the config (the audit log replayed),
   check the column names it holds and the names in every listed family's search space, and pass
   [the gate](#the-gate). Take the feature set in force, collect the train frame with its client
   folds, check the panel against EDA's counts and kinds, and fit the encoder on train.
2. **Screen without a model.** Encode the frame once, compute the train statistics, run the
   floor and then the cluster rule on what the floor left ([selection](#selection)). A screen that
   leaves no feature is refused.
3. **Take the run number.** `create_run` reserves it and writes `run.json`; the feature set in
   force is printed with the warnings so far.
4. **Prune by importance,** the one selection rule that fits models of its own.
5. **Search each family on its own trial budget.** The best family and configuration have the
   lowest mean fold loss ([the search](#the-search)).
6. **The judged-model check.** The framework's fold models at that configuration, on the searched
   list, must give the loss the search reported for it.
7. **The final fit** on every train row. With pruning on, the `unused` rule drops the features
   the model never splits on and fits it again, until every feature left has a split or is
   protected.
8. **Out of fold, calibration, drop and refit.** The out-of-fold margins and contributions of the
   final list, the calibration on them, then the refits without each of the largest clusters.
9. **The bundle** written, reloaded, self-checked and swept by the monotone grid check.
10. **The records.** The per-run ledger, the `analysis/` copy, the tables, the sign-off table with
    its wrong-sign warning, `training.json`'s content and the views.
11. **Write `training/` last,** the commit marker.

The `run` entry point adds one step before step 1: at `autonomous` it runs a missing EDA or
Feature Checks first ([the gate](#the-gate), item 5).

### Function structure
`src/core_modelling/training/`, in three role subfolders and the stage:
- `run.py`: `run_training`, which orchestrates only;
- `features/`, what a fit may see: the gate, the encoder and the train data, the train statistics,
  the selection rules;
- `fitting/`: the search space, the search and FLAML's side of it, the fold and final models, the
  calibration, drop and refit;
- `records/`, what Training writes: the bundle step, the per-run ledger, the sign-off table, the
  row tables.

Outside the package: `run_artifacts.py` reads a run folder and holds the names both sides share,
`reporting/training_views.py` the report blocks, `model/` the encoder, the families and the
bundle, and `statistics/` the calibration fits and the losses. Module by module: [code
map](#code-map).

### How it is checked
Light tests (`CLAUDE.md` §7), on constructed frames without Spark wherever pandas suffices:
- **the invariants:** train rows only, no row scored by a model fitted on it, no held feature in
  the model, one `model_hash` for a repeated run (`test_training.py`, `test_folds.py`,
  `test_fold_models.py`);
- **the search** as declared, its budget, folds and starts, and its refusals (`test_search.py`);
- **each selection rule** on features with a known answer (`test_selection.py`);
- **the calibration** and its offset against simulated truths, **drop and refit** against planted
  signal (`test_calibration.py`, `test_drop_refit.py`);
- **the artifacts:** the ledger, the tables and the run folder as its readers open it
  (`test_ledger_run.py`, `test_training_tables.py`, `test_run_contract.py`);
- **the whole chain** on the `dev` preset, the score level within 10% with and without
  downsampling included (`test_modelling_acceptance.py`), and each family alone through the stage
  (marked `slow`).

## Level 3: Details

### Requirements and design constraints
1. **Train only** (`CLAUDE.md` §4.4): every choice is made on train clients; test and validation
   never reach Training.
2. **The engine sees only the vetted feature set** (§4.5); validation runs outside it.
3. **Task-agnostic shapes** (D-050): one flow for binary and regression; what differs comes from
   the per-task spec in `tasks.py`.
4. **Fail loud, no fallbacks,** and **reproducible** (D-094 (d); [the search](#the-search), item 12).
5. **Single node:** the train frame is collected and trained in pandas ([dataset](dataset.md)).
6. **One model interface:** plain functions per family behind `FAMILIES` (D-037, D-100 (a)).
7. **No refit in the sandpit** (D-052): the evaluated model is the one registered. A production
   retrain repeats the bundle's recipe; its check against the evaluated parent is
   [lifecycle](lifecycle.md)'s.

### The gate
1. **Data knowledge first** (§4.13, D-031): Training refuses to run unless EDA and Feature Checks
   artifacts exist for the same data-definition hash, written under the current settings and
   sources, with the ledger of those two runs and everything the run's `analysis/` copy keeps. The
   error names what is missing and the stage to rerun. It also refuses an EDA-only config
   (`time.validation_period: null`), although it reads no row of that period; `run` does so before
   any stage starts ([run modes](run_modes.md#what-run-refuses-and-returns)).
2. **The panel** (`check_panel`): the window's per-period counts, on every client before the split,
   and the features' kinds must be the ones EDA stored (D-088; [dataset](dataset.md)).
3. **The feature set in force** (`resolve_features`) = candidates − lineage − unsupported −
   declared baseline columns − excluded − held:
   - a **declared baseline column** is one `decision.baselines` names (a `previous_model` score, a
     `historic_predicted_rate` column): what the model is judged against is no input of it;
   - a **held** feature has a flag in Feature Checks' findings that no decision settles. Only a
     `keep` releases it; a `revert` does not.

   Refused: a feature named like a column Training adds (`check_reserved_names`), and a name in
   `training.monotone`, `features.order` or `training.selection.protect` that is no candidate. A
   candidate outside the set in force is a warning there, and the setting is not applied to it.
4. **Training opens** by stating the feature set in force: what is held, excluded, kept and
   protected, and by which audit-log entry.
5. **The automation level** (D-132): at `autonomous`, `run` first runs a missing EDA or Feature
   Checks ([run modes](run_modes.md)); stale artifacts are refused at both levels. A person can stop
   between stages at either level and record `keep` or `exclude` entries; those change the resolved
   input, not the data definition, so EDA and Feature Checks stay valid.
6. **The target's range:** a target below 0 under `tweedie` or `poisson` is refused.

### The frame and the folds
1. The train frame and its client folds (`cv_fold`; `cv_fold_2`, … under `training.fold_repeats`)
   are [dataset](dataset.md#client-folds-d-106-d-140)'s. The folds are dealt on the train rows as
   trained, after `training.sampling`, so their balance holds on what the model sees.
2. Rows with a null target are dropped; the share is reported per period, and the scores read as
   conditional on staying.
3. Contract checks run before any sampling (§4.8), and sampling after the client split (§4.12).
4. A fold no metric can judge a trial on is refused before the collect (`check_folds`), which an
   amount with very few non-zero train clients can meet.
5. Below 100 clients or 200 rows with a non-zero target the run warns (`few_events_in_train`, for
   either task): the fold metric is noisy at this size (about ±0.06 AUC per fold at 20 events). It
   never advises fewer folds, which bias the estimate down and buy no precision [Kohavi95].

### The encoder and the families
The encoder's codes, the four families' functions, their formats and the loader's pins are
[model bundle](model_bundle.md#the-encoder)'s. What Training decides:
1. **The kinds:** each feature's kind is the ledger's `kind` (EDA's, after `features.kinds`); a
   categorical named in `features.order` is `ordered`, every other categorical `unordered`.
2. **Fitted on train only,** once, before selection; every later fit and every scoring uses the
   same codes. A level's clients are counted after `training.sampling`. `native` (the default)
   makes CatBoost's search several times slower than `codes` for the same fold loss.
3. **The families searched** are `training.estimator_list` (one entry fixes the family).
   `fixed_params` gives the constants the search and the fit must share, CatBoost's
   `allow_writing_files=False` (T5) among them.
4. **CatBoost counts a null as the smallest value,** inside a constraint, so a correct constraint on
   a feature with nulls can cost it accuracy, which its fold loss carries;
   `constrained_nulls_in_catboost` warns when it is searched.
5. **The frame's column order is checked** (`check_order`) on the encoded frame, whose order every
   selection list keeps, and again when the `unused` rule or drop and refit narrows it: constraints
   and feature types go in by position, so another order would misplace them.
6. **Every parameter name is checked** at config load, before the run number is taken and in every
   `fit`: LightGBM and XGBoost ignore a misspelt one silently.
7. **What reaches FLAML how** (`automl.py`): the objective, the seed and the constraints as constants
   of the search space, LightGBM's `categorical_feature` and CatBoost's `use_best_model` as fit
   arguments, the thread count through `AutoML.fit(n_jobs=)`. FLAML's CatBoost wrapper declares
   categoricals only from pandas `category` columns, so the search gets one frame per family
   (`SEARCH_FRAMES`); the model is bit-identical to one on the integer codes.

### The search
1. **FLAML only searches** (D-140 (a)); the framework refits the best configuration. One rule gives
   a configuration's parameters to FLAML's trials and to every framework fit alike
   (`fit_parameters`), recomputed for a narrower frame (`rebuild_parameters`). A trial fitted with
   other parameters is refused: the search would have judged another model than the one kept.
2. **One search per family on its own trial budget** (D-140 (b)), since FLAML's own selector starves
   families: `training.max_iter` in equal shares, or `training.trials` per family. **Every family
   runs at least two trials** (`split_budget`): on one, FLAML runs no search and judges nothing
   (`trials_raised_to_two` warns). A time limit is no option, because it would not repeat.
3. **The optimiser is FLAML's local search (CFO):** from a start it steps in a random direction,
   keeps an improving step, tries the opposite one, and shrinks the step when neither helps.
4. **Always cross-validated on our folds** (`fold_splitter`): every trial is fitted R × K times (R
   dealings of K folds) and its loss is the mean over them. Nothing else is held out, and no fit has
   an inner early-stopping split.
5. **FLAML's `fit` runs with seven fixed switches** (`FLAML_SWITCHES`, D-140 (b)); a use case that
   needs one of them needs a code change with a reason:

   | Switch | Left free it would |
   |---|---|
   | `auto_augment=False` | copy rows of a rare class, a change of the class balance the calibration does not know |
   | `ensemble=False` | stack learners, where the bundle holds one booster in one native file (D-051) |
   | `early_stop=False` | end the search early, so a trial budget would no longer mean that many trials |
   | `sample=False` | train early trials on a subsample under another evaluation method |
   | `mlflow_logging=False` | log to whatever MLflow run is active |
   | `log_type="all"` | log improving trials only, where the trials table needs every one |
   | `skip_transform=True` | impute, drop and recode columns before the folds are cut (item 6) |

   FLAML's refit of the best trial on every row cannot be switched off (T46): one fit per family,
   which Training never reads.
6. **`skip_transform=True` is no config field** (T38): FLAML would fill numeric nulls with the
   median, so the search would judge data the saved booster never scores.
7. **Bounded ranges, few dimensions on purpose** (D-140 (c)): four or five per family, since at 15
   trials a wide space is noise. The default ranges and starts, family by family, are in the
   [config reference](../../conf/base/TEMPLATE_reference.yml) under `search_space` (in code
   `RANGES`); every other parameter FLAML would search is a constant at the library's default
   (`CONSTANTS`). `min_child_weight` bounds the sum of p(1 − p) in a leaf, not a row count: at a 2%
   rate a weight of 1 is about 50 rows.
8. **Every ranged leaf reaches FLAML with its start** (T39), the default's or the config's, clipped
   into the range: without any start FLAML searches nothing. `check_search` warns when trial 1 is
   not at the starts or a family with a ranged parameter tried one configuration only. Either is a
   search weaker than declared, not a wrong one, so the run goes on.
9. **The search metric comes from the decision** (D-140 (d)), never from the objective: the defaults
   are [config](config.md#the-modelling-fields)'s, under FLAML's names (T9), the reasons the
   [FAQ](../guides/modelling_faq.md)'s. The two deviances are custom metrics, Tweedie's at a fixed
   power of 1.5.
10. **The objective** (`training.objective`, [config](config.md#the-modelling-fields)) is how the
    booster learns; a trial is still judged by the declared metric. Two pairs are refused at config
    load:
    - `absolute_error` with a monotone constraint, whatever the families (T43); `huber` holds one;
    - a deviance metric with an objective other than `tweedie` or `poisson`: a prediction could be
      zero or negative, where the deviance is not defined.
11. **CatBoost's tree count is searched** with `use_best_model` off, so every family's tree count is
    tuned on the client folds and trained exactly.
12. **What repeats:** the same config on the same machine and library versions gives the same trials,
    best configuration, model and `model_hash`, at 1 to 8 threads when measured on the development
    machine; across machines and on the bank's hardware it is unverified. `training.seed` drives the
    search's seed, the fold salt and the libraries' seeds.
    - **What the promise rests on is recorded** in `training.json`: `threads` and
      `library_versions`, beside the code version. No hash holds the thread count.
    - **The judged-model check** (`check_judged_model`): the framework's fold models at the best
      configuration, on the searched list and over every dealing, must give the mean fold loss the
      search reported, within 1e-6, relative above a loss of 1 (`LOSS_TOLERANCE`). A difference
      stops the run. It costs (R − 1) · K fits beyond the first dealing's.
13. **A non-finite fold loss fails loud** (T47), and so does a family that logged no trial or a count
    other than its budget (`check_search`).
14. **The trials table** (`read_trials`): `fold_loss` is the decision's metric as a loss, lower is
    better (`1 − AUC` for `roc_auc`), `improving` marks a new best and `configuration` holds the
    searched values as JSON text. There is no train loss per trial, and seconds enter no hash. The
    search view shows how to spend a main run's budget through `training.trials`.
15. **The best family and configuration** have the lowest mean fold loss over every trial, the
    list's order deciding a tie.
16. **Two kinds of name are refused** in `training.search_space` and by every `fit`
    (`model/family_inputs.py`): class weights (`REWEIGHTING_PARAMS`), since the calibration undoes
    only the declared sampling (§4.12), and names that address columns by position
    (`COLUMN_POSITION_PARAMS`), since later fits take fewer columns.

### Selection
Automated selection runs at every automation level, on the train split only (D-140 (e)); why it pays
with boosted trees: the [FAQ](../guides/modelling_faq.md).
1. **Four rules, in this order** (`RULES`), each on what the one before left. The floor comes
   before the cluster rule, so a cluster is represented by a member that passed the floor.
   1. **The floor** (`training.selection.floor_z`, default 2; `null` switches it off). A feature
      passes when its train concordance is at least 0.5 + z · SE, or when its null indicator's is,
      each with its own SE on effective train clients.
      - **The value** is the plain concordance, or the best-order one for a numeric that is
        non-monotone on train by EDA's rule (`is_non_monotone`: better by max(0.03, 4 · SE) or more).
      - **The nulls count,** because the families take them natively: a feature whose being filled
        predicts the target ("months since the last X", null for clients who never had X) is used
        by the model. The null indicator's SE is [EDA](eda.md)'s, taken at 0.5.
      - **One null pattern clears at most one feature.** Features null on exactly the same train
        rows carry one piece of information. When it predicts and no member passes on its value,
        the one with the highest train concordance passes for it; `represented_by` names it on the
        members dropped.
      - **When to lower it.** With few converting train clients the floor is high and drops real but
        weak features (the advice: the [FAQ](../guides/modelling_faq.md)); at z = 1 about a third of
        pure noise passes. A person sets it; it is never derived from the event count. The chance
        that a feature is dropped at z = 2, by its true concordance (computed: normal approximation,
        SE ≈ 0.29 / √converting clients, both tails, the value's test alone):

        | Converting train clients | Floor | Noise (0.50) | True 0.53 | True 0.55 | True 0.60 | True 0.65 |
        |---|---|---|---|---|---|---|
        | 50 | 0.582 | 95% | 90% | 78% | 33% | 5% |
        | 100 | 0.558 | 95% | 83% | 61% | 7% | under 1% |
        | 300 | 0.533 | 95% | 58% | 16% | under 1% | under 1% |
        | 1,000 | 0.518 | 95% | 10% | under 1% | under 1% | under 1% |

   2. **The cluster rule** (`training.selection.cluster`): one representative per redundancy cluster
      of the feature ledger, the member with the highest train value (the clusters are label-free
      but computed with test clients, so the ranking inside one is on train only, D-030). A weaker
      protected member stays beside it, since a person's preference should not cost the model its
      best member. A null pattern the floor acted on keeps one member too (`cleared_by`
      `null_pattern`), because the clusters are built on the values, not on the nulls.
   3. **Importance pruning** (`training.selection.prune`, item 4), then after the search
   4. **the `unused` rule** (item 5), which has no switch of its own and runs when `prune` is on.
2. **Train-split statistics only** (`train_statistics`): the statistics engine EDA uses reads each
   feature's encoded column on the train frame. EDA's all-client ranking and its `non_monotone` mark
   have seen test labels, so no rule reads them (D-030); the per-run ledger shows them for display
   and the wrong-sign warning only.
3. **Protected features are measured, never dropped:** `features.kept` (the audit log's `keep`)
   plus `training.selection.protect`, for a feature the user or the business prefers without an
   audit-log entry. Neither protects against an open flag, an exclude or an automatic exclusion
   (`protected_feature_not_in_force` warns).
4. **The pruning, step by step** (`prune_by_importance`):
   1. Each of ten draws (`PRUNE_DRAWS`) appends five new columns of uniform random numbers to the
      encoded train frame and fits the K fold models of the first dealing with LightGBM, whatever
      families are searched, under the run's constraints.
   2. The model is sized to the frame: with P columns, the noise included, 4 leaves, ⌈10 · P / 3⌉
      trees and `colsample_bytree` = 3 / P, so every column is offered to about ten trees. A smaller
      model drops real features (T54).
   3. A feature scores a hit when its share of the mean absolute out-of-fold contribution is above
      the draw's best noise share. A draw whose best noise share is 0 compared nothing with noise
      and counts as a hit for every feature; `pruning_without_yardstick` warns.
   4. A feature passes with at least seven hits (`PRUNE_HITS`), else it is dropped.
   5. The ten draws run a second time with the noise drawn once per client, a stricter bar that is
      the fair one for a feature that is the same on every row of a client. These `client_hits`
      decide nothing; `pruning_differs_per_client` warns on them.

   **What the rule guarantees, and what it does not.** It removes most columns unrelated to the
   target, not all: the draws share the column and the target, so their hits are not independent
   (T56). The measured rates, and the real features it under-rates, which are for a `keep` or
   `protect`: the [FAQ](../guides/modelling_faq.md). The cost is twenty rounds of K fits, whose tree
   count grows with the columns (`timings.seconds.selection`).
5. **The `unused` rule** (`drop_unused_features`), after the search and the judged-model check, which
   stay on the searched list: a feature the final model never splits on is dropped and the model
   fitted again on the narrower frame, until every feature left has a split or is protected. The
   first dealing's fold models are then fitted again on the final list, so every out-of-fold number,
   the calibration, drop and refit and the bundle are the final list's. With `colsample_bytree`
   below 1 the refit draws other columns, so the fold loss moves a little either way (T53).
6. **Every drop is a row of the `selection` table,** carried into the per-run ledger, and of nothing
   else: a drop shapes no later input, since the next run recomputes its own (D-125). The config
   holds only the rules (D-043). Notebook 04 also lists the features pruning passed on the margin:
   fewer than nine hits (`MARGIN_HITS`) or fewer than seven `client_hits`.
7. **Final features** = the feature set in force minus the drops. Columns another use case's target
   was built from are ordinary candidates; Feature Checks' leakage step and the floor guard them.

### Fold models and calibration
1. **K fold models** at the chosen family and configuration, each scoring the fold of the first
   dealing it did not see, give the out-of-fold margins and contributions and are discarded (D-094
   (b)). Further dealings serve the judged-model check only. Calibration is fitted on the final
   list's out-of-fold margins inside train, never on test or validation (§4.7).
2. **The method follows the decision** (D-049; the defaults:
   [config](config.md#the-modelling-fields)) or a person's setting, never the evidence: the steps are
   fixed before any result, and a production retrain runs the steps of its parent.
3. **Platt** is an unpenalised logistic regression of the label on the margin, not on the
   probability, so it can leave a calibrated model as it is (a = 1, b = 0).
4. **Beta** (three parameters on p = sigmoid(m)) is refitted without a term whose coefficient comes
   out negative, so the map stays increasing.
5. **The offset** = logit(true rate) − logit(sampled rate), for a binary target under every sampling
   method (§4.7), is exact for every period under one keep fraction.
6. **Every binary run stores the out-of-fold log loss of `none`, `platt` and `beta`,** whatever the
   decision; a person who sees `beta` clearly better sets it and trains again. Each loss is in sample
   for its calibrator, so a gap in the fourth decimal is no reason to switch. It is not cross-fitted
   by fold, since a fold's subset can separate the labels where the whole does not.
7. **The regression level factor** (`mean`, `level_factor`) is the total observed over the total
   predicted out of fold, never winsorised, since capping the target moves the level further off. It
   is stored with a 95% interval (a client bootstrap of 200 replicates that repeats on any machine)
   and the number of rows that hold half of the target's total. An interval wider than ±5% warns
   (`level_factor_wide`); the method never switches itself.
8. **The formulas** are [model bundle](model_bundle.md#the-calibration-and-the-output-columns)'s;
   `apply_calibration` is the one code that applies them.
9. **The out-of-fold metric** is the decision's metric on the out-of-fold scores, the mean over the
   folds of the first dealing, with the concordance (the AUC for a binary target) beside it, both
   exact on rows. Where scores tie, its average precision differs from Evaluation's, which is taken
   on cells ([evaluation](evaluation.md#metrics)).
10. **Level metrics are taken before the offset,** because the out-of-fold rows are at the sampled
    rate while `score` is at the true one. Under `negative_downsampling` a fold's average precision
    and log loss are at the sampled prevalence, never to be compared with test's.
11. **What stops calibration, and Training with it** (`calibrate`): constant out-of-fold margins; for
    binary, whatever the method, margins that separate the labels (out of fold a leaking feature)
    and a Platt or beta fit that does not converge or would reverse or flatten the model's order; for
    regression under `mean`, a level factor that is not positive and finite.
12. **A null the model never saw** is an extreme value at scoring, differently per library, and an
    unseen level of an ordered feature becomes one. Training warns on an ordered feature without
    train nulls, Evaluation on nulls at scoring in a feature that had none in train.

### Drop and refit
1. **What it measures:** what the other features cannot replace. A feature whose signal a redundant
   partner carries loses little when it is dropped, which neither the contribution share nor
   permutation importance shows.
2. **What is refitted** (`drop_and_refit`): the redundancy clusters of the feature ledger among the
   final features, a feature without a cluster being one of its own. Only clusters with at least 1%
   of the out-of-fold contribution share (`SIGNIFICANT_SHARE`; what a smaller one could lose is
   small), the largest first, at most `training.drop_refit_clusters` (default 10; 0 or `null`: off).
   On one synthetic run 17 of 20 clusters carried at least 1% of the share and the ten largest
   80%, only the four largest showed a measurable rise, and ten refits cost about 50 s of 517 s.
3. **How:** the kept family's fold models of the first dealing are refitted without the cluster's
   members, at the kept configuration, K fits per cluster.
4. **The numbers,** one row per refitted cluster: `loss`, the kept model's out-of-fold loss on the
   uncalibrated score, the one the search judged a trial on; `loss_change`, the loss without the
   cluster minus the loss with it, paired by fold; `loss_change_sd`, the standard deviation over the
   `folds`. A positive change means the model is worse without the cluster.
5. **Evidence for a person only:** nothing is chosen on it. When a rise is measurable:
   [reporting](reporting.md#the-model-results-report); why no measurable rise is no proof that the
   others replace the cluster: the [FAQ](../guides/modelling_faq.md).
6. **An empty table** means the step was switched off or the model has one cluster
   (`training.json`'s `unavailable.drop_refit`). Evaluation's importance view shows the others.

### Monotone constraints
1. **A person declares them** (`training.monotone`); nothing is derived from the data. A constraint
   may be changed through the audit log after reading the sign-off view.
2. **Allowed on numeric features and ordered categoricals.** On an unordered categorical Training
   refuses when it starts: LightGBM aborts the process there, XGBoost ignores it, CatBoost raises.
3. **The framework builds each library's form itself** for the features being fitted and checks it
   first, since a wrong form fails silently.
4. **It applies to every fit of the run,** in every family, and is part of the recipe, so a
   production retrain keeps it.
5. **The wrong-sign warning** (`constraint_against_eda`, [warnings](#trainings-warnings)) never
   refuses: the person may know more than the window shows.
6. **A constraint protects nothing from selection;** a `keep` or `training.selection.protect` does. A
   constrained feature that is held or dropped is listed as "declared, not in the model".
7. **The grid check** (`check_monotone`): the bundle reloaded from disk is swept over a grid on 200
   rows for each constrained feature, and any step in the wrong direction fails loud. It tests what
   was written, so it catches a loader or library failure.
8. **LightGBM runs its `basic` method.** A person may try `{value: intermediate}` in
   `training.search_space`, which showed no gain when measured; together with `colsample_bynode` it
   is refused at config load, since LightGBM would fall back to `basic` with only a warning.
   `advanced` broke the constraint and is refused.

### The final fit and the bundle
1. **The final model** is `FAMILIES[family].fit` on every train row as trained, at the best
   configuration, on the final list. The booster's feature names must equal that list (D-094 (a)).
2. **The in-sample AUC** (the concordance for regression) is stored for the train–test gap Evaluation
   shows (D-106), and so is each train row's in-sample score, from which Evaluation takes a
   regression's train concordance on test's cells ([evaluation](evaluation.md)).
3. **The bundle** is written, loaded once and self-checked on 1,000 train rows (`SELF_CHECK_ROWS`;
   [model bundle](model_bundle.md#how-one-bundle-is-written-loaded-and-scored)).

### What Training writes
The run folder's layout is [model bundle](model_bundle.md#the-run-folder)'s. Training writes:
1. `run.json` first, through `create_run` (step 3 of the flow), never again.
2. `bundle/` (step 9).
3. `ledger_run.parquet` with its sidecar ([feature ledger](feature_ledger.md#the-per-run-part)).
4. `analysis/`, the run's own copy of what it read from EDA and Feature Checks, so a rerun of either
   never changes this run (D-139 (b)). Its format, `analysis_copy_schema_version` 2, freezes the
   columns per table (`ANALYSIS_COLUMNS`), so a later EDA or ledger column changes no copy. A copy
   of another version, or one without a table or a report, is refused: "train the run again".
   - `ledger.parquet` (every candidate's row, the held and excluded ones too), `findings.parquet`
     (every finding of Feature Checks the run trained under) and EDA's `cells`, `edges`, `bins` and
     `levels` tables (the final features' rows only);
   - `eda_report.html` and `feature_checks_report.html`: the two stages' `report.html` byte for byte,
     under names that name no run, so a registered version ships them;
   - `_analysis.json`: the copy's version and, as provenance never checked, the EDA and ledger
     versions and the two run tokens it was copied from.
5. `training/`, last, through a temporary folder like every stage folder (D-136):
   - `training.json`, at Training's stage format 6 (`STAGE_SCHEMA_VERSIONS["training"]`); a run of
     another format is refused, naming the version and the rerun:

     | Key | Holds |
     |---|---|
     | the stamp | `schema_version`, `stage`, `framework_version`, `written_at`, `tables` |
     | the identity | the resolved config's hashes, `entity`, `replayed_to`, the settings Training reads with their digest, the sources with their digest (`stage_identity`) |
     | `run_id` | the run |
     | `summary` | the flat block `list_runs` and `show_run` display: `family`, `features`, `feature_signature`, `trials`, `oof_<metric>` (named by the decision's metric), `recipe_hash`, `model_hash` (12 characters; it ties `training.json` to the bundle), `seconds` (the laps' sum) |
     | `best` | the best `family` and its `parameters` (no thread count) |
     | `search` | per family: the trials run, the seconds in total, per trial (median) and of the longest trial, the best fold metric, the trial that first reached it, and the family's share of the search's seconds |
     | `search_space` | the leaves each family searched, ranges and constants |
     | `metrics` | `metric`, `out_of_fold`, `out_of_fold_concordance`, `in_sample_concordance` and `note`, the optimism note ([below](#the-honesty-notes)) |
     | `final_features` | the final list, in the model's order |
     | `sampling`, `folds` | the frames' sampling record and fold counts |
     | `reproducible_to` | always `model` |
     | `judged_model` | `dealings`, `search_loss`, `fold_models_loss`, `agrees` (always true: a difference stops the run), then `searched_features`, `final_features` and `final_list_loss`, the final list's first-dealing fold loss |
     | `pruning` | the code's constants the selection ran with: `draws`, `hits` |
     | `unavailable` | `{}`, or `drop_refit` with the reason its table is empty |
     | `threads`, `library_versions` | the thread count of every fit and predict; the versions of `flaml`, `lightgbm`, `xgboost`, `catboost`, `numpy` and `scikit-learn` |
     | `warnings` | every warning record of the run, in the order they fired |
     | `timings` | `seconds`, per step: `frames` (the opening and the screen), `selection` (pruning, both passes), `search`, `fold_models` (every dealing's, on the searched list), `final_fit` (with the `unused` rule's refits), `out_of_fold` (with the calibration), `drop_refit`, `bundle` (with its checks), `ledger_and_analysis`, `tables` (with the views) |

   - `tables/`; under sampling the `oof` rows and their `target` are at the sampled rate while
     `score` is at the true rate, so the two do not compare level for level:

     | Table | Grain | Columns |
     |---|---|---|
     | `trials` | one row per trial and family | `family, trial, fold_loss, seconds, improving, configuration` ([the search](#the-search), item 14) |
     | `selection` | one row per feature and rule, the rules in run order | `feature, rule, value, threshold, outcome` (`passed`, `dropped`, `protected`), `represented_by` (on a dropped row, the feature it went to), `cleared_by` (what cleared a feature that passed the floor, or `null_pattern` on a cluster row), `hits, client_hits` (on a `prune` row); null where a column does not apply |
     | `oof` | one row per train row as trained | `unit_id, period, cv_fold, target, margin, score_raw, score`, `score_in_sample` (the final model's score on the row it was fitted on) |
     | `explanation_sample` | one row per sampled train row: 5,000 seeded rows, or every row when train has fewer | `unit_id, period`, the final features' raw values, `<feature>__contribution` per feature (out of fold), `base_value` |
     | `calibration` | one row per method the task fits | `method, chosen, parameters` (JSON text), `oof_loss` (binary's log loss, null for regression), `true_rate, sampled_rate, offset`, and for regression `factor, factor_low, factor_high, half_total_rows` |
     | `signoff` | one row per feature | [below](#the-sign-off-view) |
     | `drop_refit` | one row per refitted cluster, the largest contribution share first | `cluster` (the ledger's number, null for a feature alone), `members` (list), `contribution_share, loss, loss_change, loss_change_sd, folds` ([drop and refit](#drop-and-refit)) |
   - `flaml_<family>.log`, FLAML's log of each family; `resolved_config.yml`; `log.json`, as in every
     stage folder (D-136). Training writes no report: its views (`training_views`) are notebook 04's,
     and the search table and the sign-off view are the model results report's too.

Training writes no audit-log entry: a run's record is its folder. What a later stage checks when it
opens one is [model bundle](model_bundle.md#the-run-folders-contract)'s. The drift reference is
Evaluation's, built from `analysis/` (D-054).

### Training's warnings
A warning is a record of `stage_warnings.py`: `code`, `values` (in brackets below), `text`, `why` and
`what_to_do`. It is printed where it fires, stored in `training.json` and shown in the warnings view,
in the report's summary under "From Training" and on the model card. It never changes what a run
does; the code is stable, the sentences may be reworded. In the order a run reaches them:

| Code | When it fires (values) | What to do |
|---|---|---|
| `protected_feature_not_in_force` | a protected feature is outside the feature set in force (`verdicts`: per feature, its verdict) | per verdict: held, decide its flag with a `keep` or an `exclude`; excluded, an `include` brings it back, or leave it out; excluded automatically (a lineage, unsupported or declared baseline column), remove the name from `training.selection.protect` |
| `setting_feature_not_in_force` | `training.monotone` or `features.order` names a feature outside the set in force, so the setting is not applied to it (`setting`, `verdicts`) | the same, per verdict; the name is removed from the setting |
| `feature_checks_steps_off` | the Feature Checks result Training runs under was made with steps switched off (`steps`), which hold no feature: a step that is off flags nothing, so any feature it would have flagged is in training without a person's decision | give the reason at the sign-off, or remove the null of `feature_checks.<step>` from the config, rerun Feature Checks and train again |
| `ordered_without_train_null` | an ordered feature has no null in train, so a null or an unseen level at scoring is a value the model never saw (`features`) | list every level the source can deliver in `features.order`; check upstream that they cannot arrive null |
| `trials_raised_to_two` | the budget leaves a family one trial or none, so it runs two (`families`, `asked`, `total`, `trials` per family) | raise `training.max_iter`, list fewer families in `training.estimator_list`, or set `training.trials` |
| `few_events_in_train` | the train split holds fewer than 100 clients or 200 rows with a non-zero target (`clients`, `rows`, the two thresholds) | set `training.fold_repeats: 3`, keep the trial budget small, read differences between runs against their intervals |
| `pruning_without_yardstick` | in some pruning draws no noise column got a split, so those draws counted a hit for every feature; from seven such draws per row on, pruning drops nothing (`empty_draws` `{"row": n, "client": n}`, `draws`, `features`) | read the contribution shares in the sign-off table; `exclude` each feature the model does not need |
| `constrained_nulls_in_catboost` | a constrained final feature has nulls in train and `catboost` is searched (`features`) | compare CatBoost's best fold metric with the other families', or take it out of `training.estimator_list` |
| `search_not_at_starts` | a family's trial 1 is not at the declared starts, so its best trial may be weaker (`family`, `moved`, `starts`) | read the family's FLAML log saved with the run; check every start in `training.search_space` lies inside its range |
| `search_tried_one_configuration` | a family with a ranged parameter ran one configuration in all its trials (`family`, `trials`) | read the family's FLAML log |
| `level_factor_undefined` | the target's total, or the predictions', is not positive, so a regression has no level factor | check the target and the out-of-fold predictions in the train split |
| `level_factor_no_interval` | some bootstrap replicates drew clients whose predictions total 0 (`factor`, `zero_replicates`) | read the factor in the calibration table; consider a target with more non-zero clients |
| `level_factor_wide` | the factor's 95% interval is wider than ±5% of it (`factor`, `factor_low`, `factor_high`) | read the factor and its interval; consider a capped target built in the Target Factory |
| `feature_without_split` | a final feature got no split in the final model: a protected one, or any when pruning is off; it changes no score (`features`) | `exclude` each before the sign-off, unless a person wants it in the list |
| `pruning_differs_per_client` | the final features that beat per-client noise in fewer than 7 of 10 draws hold together at least 5% of the contribution share; they stay in the model (`features`, `share`, `hits`, `client_hits`) | look at the named features that barely change within a client; `exclude` those without a reason to be in the model |
| `constraint_against_eda` | a model feature's constraint goes against EDA's direction or its `non_monotone` mark (`against`: per feature, the reason) | remove a wrong constraint from `training.monotone`, or keep it and say why at the sign-off |

### The sign-off view
1. **Train-only evidence** (D-031), so it needs no evaluated run.
2. **The table** (`SIGNOFF_COLUMNS`), one row per feature, in four sections (`section`):
   - `model`, the final list by out-of-fold contribution: the share with its running total, the
     model's direction beside EDA's (numerics only), the constraint and its wrong-sign mark, the
     cluster members it represents, its source, Feature Checks' notes and any flag a person kept;
   - `held`, with their open flags;
   - `excluded`, with the `exclude` entry in force and its reason;
   - `declared_not_in_model`, a constrained feature that is none of these, with `dropped_by`. The
     view's "declared, not in the model" block lists every constrained feature outside the model.
3. **Where it shows:** notebook 04 and a section of the model results report; notebook 05 guides the
   sign-off itself. The status line names the `sign_off` entry, never the run.
4. **What a sign-off covers:** the final list and its [feature
   signature](model_bundle.md#the-feature-signature-and-the-sign-off), not the hyperparameters.
   Rejecting a feature is an `exclude` entry and a retrain (D-125). `register` needs the sign-off
   ([lifecycle](lifecycle.md#the-gate)).

### The honesty notes
1. **The out-of-fold metric is optimistic:** selection, the search and the calibration were chosen or
   fitted on the same folds. The test split is the first honest number; the `note` in
   `training.json` and the metrics view say so.
2. **The train–test gap** comes from the in-sample AUC, a rank metric that downsampling leaves
   unbiased, and is used only by a sweep that picks, together with the test metric (D-083).
3. **People's feature decisions have seen test labels** (D-030); the model results report says so.

### Deliberately not built
- **Class weights or any balancing, and isotonic calibration:** the reasons are in the
  [FAQ](../guides/modelling_faq.md).
- **Imputation:** the libraries' native null handling was the best single method in the largest
  benchmark [PerezLebel22]; a family that needs filling brings it (Phase 3).
- **An own cross-validation loop around the tuner** (D-106; Phase 3 wishlist), and **BlendSearch and
  the trade-off chart,** which come with the predefined path (Phase 3).
- **Ranges and an objective suggested from the data:** an EDA or Feature Checks item (M3/M4).
- **Fitting the calibrator at the true rate** instead of adding the offset: decided by the oracle
  check under downsampling (M3).
- **Pruning against each feature's own shuffled copy,** clients shuffled as blocks (the Boruta idea
  [Kursa10]): fair to flags and to per-client-constant features at once, at twice the columns per
  fit, and it needs its own simulation study.
- **Pruning on the shares averaged over the draws:** the same cost as the hit count, and no error
  rate to state.

### The predefined path (Phase 3)
A named model family tuned with Optuna (D-020), behind the same `FAMILIES` interface:
- bounded, regularisation-friendly search spaces per family; early stopping; pruning;
- an optional two-objective search (in-time metric against the overfitting gap), shown as a
  **trade-off chart**; a person or a level's rule picks a point, and the pick is recorded. The chart
  weighs train and test metrics; the validation period never chooses (D-083). The default pick rule
  at `autonomous` and the Optuna 5.0 API (multi-objective, pruning) are settled when it is built;
- nulls: a family that imputes fills outside the value range with a missing indicator, never the
  median, since the `nulls_informative` advice ([feature checks](feature_checks.md)) relies on nulls
  staying a group;
- a linear family, if one comes, shows its coefficients beside the contributions. Today there are
  none: regression is a continuous target fitted by the same four tree families.

### Code map
Under `src/core_modelling/`:
- `training/run.py`: orchestrates only, in the order of [How one run flows](#how-one-run-flows). The
  top-level `run.py` holds the `autonomous` rule.
- `training/features/`: `gate.py` (the artifacts read and checked, the feature set in force, the
  `analysis/` copy), `train_data.py` (the encoded frame, screened and narrowed, and the `unused`
  rule's refits), `train_statistics.py` (what the rules read), `selection.py` (the four rules).
- `training/fitting/`: `search_space.py` (the ranges and switches as data, `fit_parameters`),
  `search.py` (one search per family, its checks, the judged-model check), `automl.py` (everything
  that touches FLAML's API), `fold_models.py` (the fold models, the final model), `calibrate.py` (the
  calibration fits with the offset), `drop_refit.py` (the refits without each cluster).
- `training/records/`: `run_bundle.py`, `ledger_run.py`, `signoff.py` and `tables.py`, each named
  after the record it writes; `tables.py` also gives the train-side metrics.
- What Training shares with other stages:
  - `run_artifacts.py`: the run folder as every later stage reads it, and the names both sides use;
  - `config/schema.py`: the trial budget (`asked_budget`, `split_budget`), beside its fields;
  - `model/family_inputs.py`: the refused parameter names, the constraints' checks, `check_order`;
  - `statistics/`: `calibration.py` (Platt, beta, the offset, the level factor), `losses.py` (the
    decision's metric as a loss), `scope.py` (the concordances, the null indicator's SE);
  - `tasks.py`: what differs per task (`TASK_SPECS`), `few_events`; `ledger.py`: `resolve_features`,
    `cluster_members`, `missing_analysis`; `stage_warnings.py`: the warning record;
  - `reporting/`: `training_views.py` (the view blocks), `explain_charts.py` (the charts).
- **Reading order for review:** `run_training` and `_open_run`; `feature_set`; `train_statistics` and
  the rules in `selection.py`; `fit_parameters`, `build_search_space` and `check_search` (T39);
  `check_judged_model`; `drop_unused_features`; `calibrate`; `drop_and_refit`; `signoff_table`.

### Interface
- `run_training(cfg, env, spark) -> StageResult`: trains a new numbered run or refuses.
- `sign_off(cfg, env, run, reason)`, with `list_runs` and `show_run`: [model
  bundle](model_bundle.md#interface).
- CLI: `run <config>… --stages training`; `decide <config> --sign-off --run r007 --reason …`.
- Config: the `training` section and `decision.metric`, [config](config.md#the-modelling-fields).

### Lessons from the crunch
[Lessons](../context/lessons.md): T5 (CatBoost writes files), T9 (FLAML's metric names), T14
(FLAML's trials), T38 (hidden imputation), T39 (a space without starts), T42 (shuffled fold rows),
T43 (the absolute error breaks constraints), T44 (all-null columns in parquet), T46 (the refit on
every row), T47 (NaN fold metrics), T53 (column draws), T54 and T56 (the noise yardstick); the
crunch's downsampling and calibration lessons too.

### Sources
The measurements and the sources are in the [modelling FAQ](../guides/modelling_faq.md#sources),
[Kohavi95] and [PerezLebel22] among them. [Kursa10]: Kursa and Rudnicki 2010, Feature selection with
the Boruta package, https://doi.org/10.18637/jss.v036.i11.

## Open questions
- The floor for a feature judged non-monotone on train reads its best-order concordance, which sits
  2.5 to 2.8 SE above 0.5 on noise; the rule's margin is the only guard today.
- The floor's false-pass rate on noise at z = 2: two simulations disagree (about 4 to 6%, and 1.7%),
  and neither ran the current floor, with its null indicator's SE and the null-pattern rule. One
  simulation of the current floor settles it.

Still to measure:
- Whether the budget of 60 is enough: on the canonical card frame three of the four families found
  their best configuration at their last trial.
- Across machines, the same trials and model (the pre-release run).
- Whether an integer range's upper bound is ever drawn (FLAML's is exclusive: the space passes
  `high + 1`), and whether a larger trial budget repeats a smaller one's trials first.
- Selection's seconds on a wide frame at bank size (`timings.seconds.selection`).
- Pruning's error rates on correlated features: the simulations used independent ones.
- The driver's memory at bank size, read from the code and not measured: the feature matrix is
  float64 throughout, about four matrix-size copies are alive at the fold-fit peak, `encode_frame`
  peaks at twice its output, and the out-of-fold contributions are kept to the end of the run.
- The absolute error and Huber through FLAML's search (only the families' own fit is tested), and
  the bounded ranges against FLAML's own, judged by the synthetic data's oracle.
- Only if someone wants `intermediate` as LightGBM's default: one run each way on `dev`.
