# Stage 3 major step 2 (Training): review guide
_For the EDS · the state of 0.5.0 after the review's second iteration, 2026-12-09 · read
before guide 3
([`review_guide_3.md`](review_guide_3.md)) · the records behind it:
[`audit_steps_2_3.md`](audit_steps_2_3.md), [`audit_answers.md`](audit_answers.md),
[`pruning_noise_share.md`](pruning_noise_share.md),
[`hashes_and_compatibility.md`](hashes_and_compatibility.md) · this file holds the current
review only_

**In short.** Training fits one model on the train split from the vetted feature set and writes
it as a numbered run folder (`<use_case>/06_models/r007/`), for a binary and a regression
target. It runs from `run_training`, `run --stages training` or notebook `04_training`. A run,
in order:
1. **Before the run number:** the gate (EDA and Feature Checks artifacts of the same data
   definition, their counts and kinds checked against the panel), every refusal that needs no
   model, and the model-free screen: the floor (a feature passes when its train concordance,
   or its null indicator's, clears 0.5 + z · SE), then the cluster rule (one feature per
   redundancy cluster, picked among the members that passed the floor). A refused run takes
   no number.
2. **The run number:** `create_run` reserves it and writes `run.json`.
3. **Pruning:** ten draws, each a small LightGBM fitted beside five new random noise columns;
   a feature is kept when it beats the best noise column in at least 5 of the 10. A person's
   `keep` or `training.selection.protect` protects a feature.
4. **The search:** one FLAML search per family on its own trial budget, every trial
   cross-validated on the client folds (the train clients dealt into K folds); the best family
   and configuration by the mean fold loss.
5. **The fold models** at that configuration give the out-of-fold margins and contributions;
   the judged-model check confirms the configuration kept is the model the search judged.
   After the calibration, drop and refit: the fold models refitted without each of the 20
   largest redundancy clusters, for the loss each costs (evidence only; nothing is chosen on it).
6. **Calibration** on the out-of-fold margins, inside train.
7. **The final fit** on every train row, and the bundle written, reloaded and checked.
8. **The records:** the per-run ledger (every feature's path through the rules and into the
   model), the `analysis/` copy (what the run read from EDA and Feature Checks) and the sign-off table a person
   signs.
9. **The run folder** is then read by every later stage through one contract check.

The package is 0.5.0. An independent audit of both steps ran on 2026-11-22 and its approved
items are built; the review's first iteration (2026-11-24) is committed and the second
(2026-12-09) is built on top and not committed yet ([`review_iteration.md`](review_iteration.md)
§2). No review found a leak or a split or time violation. There is no stored (golden) run folder until 1.0 (A144).

## 1. Open questions
Both iterations' questions are answered ([`review_iteration.md`](review_iteration.md) §1.4,
§2.1, §2.5) and built, except Q706 (a column-indexed parameter under drop and refit: its
default waits for the leftovers batch) and Q716 (role subfolders: at the review's close).
Q717, from the second iteration's ML audit, is answered too: the pruning rule's constants
stay as built, the measured rates are stated in `training.md` → Selection, and the constants
as config fields are on the Phase 3 wishlist (`review_iteration.md` §2.8).

The second iteration's defaults to veto are A173 to A179 (`review_iteration.md` §2.7). A172
is vetoed and changed (2026-12-10, §2.10): the strongest member represents its cluster and a
protected member stays beside it. Q718 and Q719 are answered and built on run `r004`
(§2.10): the loss chart per feature and per family, pruning's bar at 7 hits and the `unused`
rule; A180 and A181 are confirmed. Q720 is open (a column-indexed search-space constant),
and A182 is a default to veto (the word "family").

## 2. The review route, for both steps
One route through both guides:
1. **The build of 2026-12-10** (`review_iteration.md` §2.10, "as built"): notebook 04's
   selection section on `r004` (four rules, 29 features) and notebook 05's importance section
   (the two loss charts and the family table); then Q720, A182 and the defaults A173 to A179
   of the second iteration.
2. **The defaults worth deciding first,** since they change what a run does or what you
   decided before: A136 (the version and six formats), A137 (pruning's model size), A139 (the
   floor on nulls) and A166 (drop and refit), all in §3; guide 3 §2 names Evaluation's.
3. **Notebooks `04_training` then `05_evaluation`, back to back on one run:** 05 on the run 04
   has just written; record the sign-off in 05's step 12.
   - Notebook 04 has 20 cells, 9 of them code; read its guide cells as code. **Right:** a person
     who has run `03_feature_checks` can train, read each view and iterate without opening a
     doc. Its guide cells were rewritten in the first iteration (short and generic; a warning
     explains itself where it is printed).
4. **Levels 1 and 2** of [`training.md`](../../docs/components/training.md), then of
   [`evaluation.md`](../../docs/components/evaluation.md); then
   [`model_bundle.md`](../../docs/components/model_bundle.md) → "The run folder's contract".
5. **The code:** §3 here, then guide 3 §3.
6. **The contracts, judged once for both steps:** the run folder and its contract check
   (§3 part 8); `training.json`'s keys and Training's tables (part 6); the sign-off table and
   view (part 6); the scores table, which holds the null-target test rows (guide 3).
7. **Two tests to read:**
   - `tests/test_selection.py::test_a_shared_null_pattern_clears_one_feature_not_all`;
   - `tests/test_selection.py::test_pruning_drops_what_the_best_noise_column_beats`.

## 3. Training in run order: what to read and the defaults to veto
Each part gives what it does, what to read (lines in brackets; paths under
`src/core_modelling/`) and the defaults taken there, to veto by number.

### Part 1. Before the run number: the gate, the `analysis/` copy and the refusals
Training opens the run and refuses everything it can before `create_run`, so a refused run takes
no number and nothing a later step needs can fail after the Spark work.

**Read:** `training.md` → "How one run flows", "The gate", "The frame and the folds" and "What
Training writes" item 4.
- `training/run.py` (386): orchestrates only. `_open_run` holds every refusal before
  `create_run`.
- `training/gate.py` (259): the gate, `check_analysis_columns`, the name and target refusals,
  `save_analysis` writing the frozen columns.
- `training/train_data.py` (179): `fit_train_encoder`, and `encode_and_screen` before the
  number. A warning never changes the run.
- Beside them: `split_budget` in `config/schema.py`, `check_spaces` in `training/search.py`,
  `check_folds` in `dataset/folds.py` (140).

**Defaults**
- **A87, A141, A147 The order of a run, and the thread count.**
  - Before the number, in order: the config resolved; every family's space and the trial
    budget (`check_spaces`); the gate and the feature set in force, refusing a feature named
    like a noise column (when pruning is on) or like a derived column (`base_value`, a
    `__contribution` suffix); the train frame with its folds, refusing a fold whose target
    takes one value; the panel's counts and kinds against EDA's (`check_panel`, both ways, so a
    window period EDA counted that the panel no longer holds is refused too); the encoder fitted
    on train, refusing a constraint on an unordered categorical or a train level
    `features.order` does not list; a negative target under `tweedie` or `poisson`; the screen,
    refusing when it leaves no feature.
  - After the number: pruning, the search, the fold models, calibration, the bundle, then the
    per-run ledger and the `analysis/` copy, written from `run_training` so every write of the
    run shows there, and `training/` last.
  - The thread count is the environment file's `threads` (null: every core), a strict positive
    integer. The environment schema refuses unknown keys, so a use case pinned to a version
    without the field refuses a file that sets it. No hash holds the thread count;
    `training.json` records it and the versions of FLAML, LightGBM, XGBoost, CatBoost, numpy
    and scikit-learn.
- **A140 Every family gets at least two trials.** On one trial FLAML 2.7 runs no search: it
  fits the start configuration and logs no trial, so there is none to keep. `split_budget`
  raises a family's share of one trial to two and Training warns (`trials_raised_to_two`),
  naming the families and the budget asked for and run (Q711; a refusal before).
- **A82, A143, A165 What Training reads from EDA and Feature Checks and keeps.**
  - EDA writes an `edges` table (`feature, position, edge`: each numeric's bin edges at full
    precision), since the cells' `bin` labels are rounded to six significant digits and the
    run's copy, the drift reference and the effect charts need the edges; EDA's stage json is
    version 5.
  - A run's `analysis/` holds every candidate's feature ledger row (the sign-off table lists the
    held and excluded ones too) and EDA's `cells`, `edges`, `bins` and `levels` rows of the final
    features, in exactly the columns `ANALYSIS_COLUMNS` (`run_artifacts.py`) freezes. `bins` and
    `levels` drop regression's extra group columns, which nothing reads. The gate refuses
    before the number when an EDA or Feature Checks table lacks a column the copy keeps.
  - `analysis/_analysis.json` holds `analysis_copy_schema_version` 1, which `read_analysis_copy` checks
    with the columns; a copy of another version is refused with "train the run again". The EDA
    and ledger versions it was copied from and the two stages' run tokens are provenance,
    never checked, so an EDA version bump leaves earlier runs readable.
  - The copy is named `analysis` everywhere (the folder, `_analysis.json`, `run.json`'s key,
    `read_analysis_copy`): the plan's "Stage 2" is in no code, config or doc (A165, Q700).

### Part 2. Selection: the floor and the cluster rule, then pruning
Three rules in a fixed order, on the train split only. The floor drops a feature whose train
concordance, and its null indicator's, both stay below 0.5 + z · SE (`floor_z`, default 2).
The cluster rule keeps one member of each redundancy cluster: the one with the highest train
concordance among those that passed the floor (Q710). Both fit no model and form the screen
before the number. Pruning runs after it. A protected feature (a person's `keep`, or
`training.selection.protect`, Q709) is measured by every rule and dropped by none; in its
cluster the strongest member still represents, and the protected one stays beside it.

**Read:** `training.md` → "Selection" in full: the floor's two tests and the null-pattern rule,
"The pruning, step by step" and "Why this size".
- `training/train_statistics.py` (238): the train statistics, `null_se` and `null_pattern`.
- `training/selection.py` (332): `screen_features`, `apply_cluster_rule`, `apply_floor` with
  `_null_carriers` and `_promised_patterns`; `prune_features`, `prune_by_importance` with
  `_noise_shares` and `_hits`, `_pruning_configuration`.
- **With suspicion:** the group rule in `_null_carriers` (exactly equal null masks only), and
  what pruning's hit count does and does not guarantee.

**Defaults**
- **A88 Whether the floor reads a numeric's best order is decided on train.** It is EDA's rule
  (`is_non_monotone`: the best order beats the value order by at least max(0.03, 4 · SE))
  applied to the train numbers. EDA's `non_monotone` mark is not read: it saw test labels, and
  only people's decisions may (`CLAUDE.md` §4.4, D-030: people's EDA and Feature Checks
  decisions may see test labels, which the model results report states). The train statistics
  carry `non_monotone`. A rule that leaves no feature fails loud, naming itself; a null fold or
  a missing SE fails loud. Its known limit is in §5.
- **A139 The floor on nulls.**
  - A feature passes on its value's concordance or on its null indicator's. The indicator's SE
    is the task's SE times √(3p(1 − p)), p the null share on train: the tie correction of a
    two-valued feature, without which the test could not pass at a rare null share. The SE
    floor of 0.005 stays, which puts the bar at about 1% nulls.
  - The features whose nulls fall on the same train rows (`null_pattern`) form a group, and one
    pattern clears at most one feature: the member with the highest value when none passes on
    its value, none when a member does. The others are dropped with `represented_by` naming
    the member. Why: on the synthetic data "fewer than six months on the book" makes every
    six-month rollup null on the same rows, and without the rule ten features passed on that
    one pattern whatever their values.
  - On `dev`: 37 features pass the floor, 4 of them on nulls; 8 are dropped as represented.
- **A88, A137 Pruning's model has its own size.** LightGBM, whatever families are searched,
  under the run's constraints: 4 leaves, three columns a tree, ⌈10 · P / 3⌉ trees (P the columns
  with the five noise columns), at LightGBM's default rate and leaf size, so each column is
  offered to about ten trees. Why this size: at two to three offers a weak column was crowded
  out, and the best noise share was 0 in most simulated cases; at ten it was 0 in none of 31,
  so the fallback (a draw whose best noise share is 0 counts a hit for every feature, and
  warns) is a safety net. Report: [`pruning_noise_share.md`](pruning_noise_share.md). Kept at
  ten (Q690).
- **Q707, Q708 The hit count.** Ten draws, each with five new noise columns and its own tree
  seed; a feature scores a hit when its out-of-fold contribution share is above the draw's
  best noise share, and is kept with at least 5 hits. The same draws run again with the noise
  drawn once per client (`client_hits`): a measurement that decides nothing and warns when
  the model's features under the per-client bar hold 5% of the contribution share
  (`pruning_differs_per_client`). The selection view shows the hits of the dropped features
  and the features kept on the margin (A173).
  - **What it guarantees** is less than I said in Q707: the draws take the seed out of the
    verdict, and a noise column is still kept about one time in nine. The constants stay as
    built on your word (Q717); `training.md` → "What the rule guarantees, and what it does
    not" and "The constants are a trade-off" hold the measured rates.
  - Nothing compares the loss with and without the dropped features (the undo check is gone,
    Q692).
- **S2 A null pattern the floor cleared stays in the model.** With the floor first, the
  cluster rule could drop a pattern's carrier for a cluster mate with other nulls. It keeps a
  member of each cleared pattern the floor acted on (`cleared_by` `null_pattern`).

### Part 3. The search
One FLAML search per family (`lgbm`, `xgboost`, `xgb_limitdepth`, `catboost` by default) on its
own share of the trial budget, every trial fitted R × K times on the client folds (R dealings of
K folds under `training.fold_repeats`). FLAML only searches: the framework fits every model it
keeps, so the bundle holds one native booster and needs no FLAML.

**Read:** `training.md` → "The search".
- `training/search_space.py` (115): the ranges, starts, constants and FLAML's six fixed
  switches as data, and `fit_parameters`.
- `training/automl.py` (239): FLAML's side: the splitter, the space and settings, the metric,
  the frame each family gets, the log read back.
- `training/search.py` (226): `check_spaces`, `search_families` with `_search_one`,
  `check_search`, `check_judged_model`.

**Defaults**
- **A85 The search's functions as built.**
  - `build_search_space(space, fixed)` takes the family's space; `search_metric(metric)` the
    metric's name; `fold_splitter(folds)` returns `ClientFolds` with `shuffle = False` (T42:
    FLAML shuffles each fold's rows otherwise). `search_family(X, y, splitter, settings)` runs
    one family and returns FLAML's log text, its settings from `flaml_settings` and its frame
    from `SEARCH_FRAMES` (CatBoost's categoricals as pandas `category`).
  - `read_trials(family, log, searched, constants)` builds the trials table from the log,
    which holds every trial (FLAML's `config_history` held 2 of 12).
  - `check_search(family, trials, starts, budget)` fails loud on a search without a trial, on
    a non-finite fold loss (FLAML logs NaN on a fold without a positive) and on a trial count
    off the budget; it warns when trial 1 is not at the starts and when a family with a ranged
    parameter tried one configuration (Q711; refusals before). `search_families` picks the best, the
    list's order deciding a tie.
  - A range in `training.search_space` without a `start`, whose family has no default to start
    from, is refused (T39: a space without starts searches nothing). `TASK_SPECS` holds
    `flaml_task`. CatBoost's constants hold `early_stopping_rounds: None`, which FLAML skips;
    the fixed `use_best_model: False` is what stops early stopping.
- **A86 One rule for a configuration's parameters.** `fit_parameters(fixed, space, searched)`
  gives the parameters of every fit, FLAML's trials and the framework's own alike: the fixed
  ones, the space's values over them, the searched values last. The space wins over a fixed
  parameter because LightGBM's `monotone_constraints_method` is the one fixed name a config may
  set; with one rule a search cannot judge `basic` while the kept model uses `intermediate`.
  Every later fit's parameters come from the framework's own data and the trials table, never
  from FLAML's echo, and `read_trials` refuses a logged trial whose other values are not the
  framework's constants or that names a parameter the framework does not know. FLAML's refit of
  the best trial on every row stays on: under cross-validation `retrain_full=False` does not
  stop it (T46), Training never reads it, and it costs about a quarter of one trial per family
  at five folds.

### Part 4. The fold models, the judged-model check and the row concordance
K fold models at the best configuration, each fitted on K − 1 folds of the first dealing and
scoring the fold it did not see: the out-of-fold margins and contributions. The models are then
discarded. The further dealings' fold models serve the judged-model check only.

**Read:** `training.md` → "Fold models and calibration" items 1 and 9, "The search" item 12.
- `training/fold_models.py` (160): `fit_fold_models`, `every_dealing_loss`, `fit_final_model`.
  **Right:** no row is scored by a model fitted on it.
- `statistics/losses.py` (111): the decision's metric as a loss, `row_concordance`.

**Defaults**
- **A86, A148 The judged-model check runs on every dealing.** After the first dealing's fold
  models, Training fits the best configuration's fold models on every further dealing too
  ((R − 1) · K more fits when `fold_repeats` is above 1) and compares their mean fold loss on
  `score_raw` over every dealing, as FLAML averages a trial, with the best trial's
  (`check_judged_model`). They agree within 1e-6, relative above a loss of 1 (`LOSS_TOLERANCE`).
  Under a trial budget a difference fails loud. Under `training.time_budget_s`, where FLAML stops
  adding LightGBM's and XGBoost's trees at a deadline while its log keeps the configured count
  (T45), it is a warning with both numbers. `training.json` records `judged_model: {dealings,
  search_loss, fold_models_loss, agrees}`.
- **A166 Drop and refit, after the calibration.** `training/drop_refit.py`
  (`drop_and_refit`): for each of the 20 redundancy clusters with the largest out-of-fold
  contribution share (`DROP_REFIT_TOP`; a feature without a cluster is its own), the kept
  family's first-dealing fold models are refitted without its members, at the kept
  configuration with the fixed parameters (encoder, constraints, categoricals) recomputed for
  the smaller frame, and without a new search. The table `drop_refit` holds the kept model's
  loss, the mean rise over the folds paired by fold and its standard deviation. Nothing is
  chosen on it and it has no config switch; its cost is at most 20 · K fits, printed and in the
  timings. **Right:** no fit sees a fold it scores; the base loss and the refits use the same
  parameter rule (`tests/test_drop_refit.py`). *Alternative:* a switch or a smaller count if
  the seconds hurt at bank size (§4).
- **A89 The concordance on rows, for both tasks.** The concordance beside every headline (the
  AUC for a binary target) is computed exactly on rows by `row_concordance` (Somers' D from
  Kendall's tau-b and the tie counts; about 1 s for 2 million rows): out of fold as the mean
  over the folds, in sample on the final model; a non-finite prediction is refused. The
  decision's metric as a loss follows FLAML's definitions (`1 − AUC`), so the framework's fold
  loss is the number the search reported.

### Part 5. Calibration
Fitted on the out-of-fold margins inside train, never on test or validation. The method follows
the decision: binary Platt on the margin for a `probability` decision, else none, and a person
may set `platt`, `beta` or `none`; regression's level factor (`mean`) for `tweedie` and
`poisson`. The prior-shift offset applies under `negative_downsampling`.

**Read:** `training.md` → "Fold models and calibration" items 2 to 13.
- `statistics/calibration.py` (173): Platt, beta, the offset, the level factor.
- `model/calibration.py` (143): `check_order_kept`, applied to every fitted method; a
  parameter that is not a finite number is refused first.
- `training/calibrate.py` (142): `calibrate`.

**Defaults**
- **A84 Calibration as built.**
  - `calibrate(margins, y, clients, cfg, sampling)` returns the bundle's calibration, the
    `calibration` table and the warnings. It sets the offset by the sampling method (zero
    without sampling and under `client_sample`), never from the sampling record's two rates.
  - Platt and beta are scikit-learn's logistic regression with `C=1e12`, the `newton-cholesky`
    solver and a tolerance of 1e-10: scikit-learn 1.8.0 warns on `penalty=None` and on
    `C=np.inf`, and `C=1e12` matches the unpenalised fit to 1e-15.
  - Out-of-fold margins that separate the labels, or are constant, stop calibration with their
    own message. A fit the bundle's rule refuses (Platt a ≤ 0; beta with a or b negative, or
    both 0) stops Training whatever the chosen method: the model is anti-predictive out of
    fold. A level factor that is not positive and finite stops Training only when `mean` is
    chosen; under `none` it warns.
  - The level factor's bootstrap weights come from pandas' fixed hash of the client, not
    Spark's; a hash the framework owns replaces it with the test hardening (OD-29).

### Part 6. The final fit, the bundle, the tables, the per-run ledger and the sign-off
The final model is fitted on every train row at the best configuration. The bundle is written,
loaded back and self-checked on 1,000 train rows (`SELF_CHECK_ROWS`), and the reloaded bundle is
swept over a grid for each constrained feature. Then the per-run ledger, the `analysis/` copy, the
tables and the sign-off table (one row per feature, in the sections `model`, `held`, `excluded`
and `declared_not_in_model`), which a person signs in notebook 05.

**Read:** `training.md` → "The final fit and the bundle", "What Training writes" and "The
sign-off view".
- `training/run_bundle.py` (95): the bundle written, loaded back and checked against the model
  in memory.
- `training/ledger_run.py` (334), `training/signoff.py` (136), `training/tables.py` (103).

**Defaults**
- **Warnings are records (Q695).** Each is `{code, values, text, why, what_to_do}`
  (`stage_warnings.py`, 26 lines: read it), printed where it fires, stored in `training.json`
  and carried to Evaluation's summary and, as code and values, to the model card. The codes
  and when each fires: `training.md` → "Training's warnings".
- **A83 The tables' columns.**
  - The per-run ledger carries `train_concordance` and `train_sign`, which Evaluation's
    single-feature baseline reads, and `floor_cleared_by`. The `selection` table carries
    `represented_by` (the feature a dropped one went to) and `cleared_by` (the statistic that
    cleared the floor). `training.json`'s `metrics` carries `note`, the optimism of every
    train-side number.
  - The trials table's `configuration` holds the searched values only, as JSON text; the
    constants are in `training.json`'s `search_space`. The `oof` table carries
    `score_in_sample`, the final model's score on its own rows; the folds table `target_min`
    and `target_max`; the calibration table `oof_loss`.
  - The sign-off table is one row per feature: a constrained feature that is held or excluded
    stays in its own section, and `declared_not_in_model` lists every constrained feature
    outside the model.
  - EDA's direction is compared with the model's and with a constraint for numerics only: a
    categorical's comes from a cross-fitted target encoding and reads `+` whenever there is
    signal, so a `decreasing` constraint on an ordered categorical would warn every time.
    CatBoost gives no split counts, so its `in_model` is "gain above zero".

### Part 7. The explanation charts
Four SHAP-style charts drawn in plotly from the libraries' own contributions, one implementation
for notebook 04's sign-off view and Evaluation's report; the package imports no `shap`.

**Read, skim:** [`reporting.md`](../../docs/components/reporting.md) → "The explanation charts";
`reporting/explain_charts.py` (515) and `reporting/training_views.py` (374), the blocks notebook
04 shows.

**Defaults**
- **A90 The charts as built.** `importance_bar` shows each feature's share of the mean absolute
  contribution. The beeswarm draws at most 1,500 seeded rows and its title says "one point per
  sampled row". The waterfall is on the margin's scale for both tasks, and a view's
  three waterfalls share one axis range (R99). `dependence` is a
  scatter without a background histogram (chart rules 4 and 8) and without a lift mode; a
  missing value is `null`, its strip drawn only when a sampled value is missing. The mean
  contribution per EDA group beside EDA's lift is `effect_chart`, which Evaluation draws (guide
  3). A null contribution, or a frame of only zero contributions in `importance_bar`, fails loud.

### Part 8. The run folder as a contract; versions and formats
Every later stage reads a run through `open_run_folder` only, which checks it against the
contract before any Spark work.

**Read:** `model_bundle.md` → "The run folder's contract" and "The contract in detail".
- `run_artifacts.py` (306): the contract as plain data (`TRAINING_PATHS`, `SAMPLED_PATH`,
  `SEARCH_KEYS`, `TRAINING_TABLE_COLUMNS`), `open_run_folder`, `read_analysis_copy`, and the
  names both sides share. **Right:** every key a later stage indexes is in a list here.
- `tests/test_run_contract.py`: the contract on the run the suite writes.
- **Right, too:** a truncated `run.json`, `_analysis.json`, sidecar or stage json fails naming
  the file and what to do (`artifacts.read_json`); after a crash between the two renames of a
  stage swap, an `.old-…` folder without its target is named as the committed one.

**Defaults**
- **A142 The run folder is read through one contract check.** `open_run_folder` reads
  `run.json`, the bundle, `training.json`, the per-run ledger and the `analysis/` copy once and
  checks the keys, nested keys, tables and columns a later stage reads; table columns come from
  the parquet footers. Evaluation, `compare_runs` and `check_card_inputs` go through it.
- **A136 The version is 0.5.0, with six formats at new versions.** `training.json` and
  `evaluation.json` are schema version 2, the per-run ledger 2, the model card 2, the drift
  reference 2, and the `analysis/` copy has its own version 1. A run folder of other versions is
  refused by name: train it again. It is a minor bump because public signatures (A145) and
  stored formats differ from 0.4.0's; under a patch number, artifacts that cannot read each
  other would carry the same minor. *Alternative:* 0.4.1.
- **A144 No stored run folder until 1.0** (the EDS, 2026-11-24). The contract and its 18
  damage cases run on the run the suite writes; a frozen folder per format version, with the
  writers' format test, comes from 1.0's first run in the bank (roadmap backlog).

### Part 9. `run`, the config and the public surface; the layout; what is left as it is
**Read:** `run.py` (174); `runs.py` (477): `_readable_record`, the one reader of `run.json`,
`find_run`, `list_runs`, `show_run`; `_append_run_entry` in `config/audit_log.py`;
`model/__init__.py`.

**Defaults**
- **A91 `run` and the config.** `STAGES` holds `training`, and `run <config>` with no
  `--stages` runs `DEFAULT_STAGES` (Target Factory through Evaluation), so each call trains a
  new numbered run and writes a `run` entry. The config refuses a deviance metric
  (`tweedie_deviance`, `poisson_deviance`) with an objective other than `tweedie` or `poisson`:
  under an identity link a prediction can be zero or negative, where the deviance is undefined,
  and the search would stop on whatever data first produced one. Beside it, decided and not a
  default: `training.objective: absolute_error` with any `training.monotone` entry is refused at
  load, pointing to `huber` (T43: LightGBM refuses the pair, XGBoost breaks the constraint
  without a word).
- **A145 The public surface.** `list_runs(cfg, entity, env)` and `show_run(cfg, entity, env,
  run)` take the stages' argument order, with no deprecation path (0.x). `find_run` returns the
  newer runs it passed over beside the run. `core_modelling.model` exports `Bundle`,
  `load_bundle` and `score_frame` only. `run`'s default stages are the explicit
  `DEFAULT_STAGES`, frozen from 1.0.
- **A149 Training's and Evaluation's `run` entries retry a lost sequence number** up to five
  times (`RUN_ENTRY_ATTEMPTS`); Feature Checks' does not, on purpose (D-088 (identities): its
  periods block a move of the validation period that may land meanwhile).
- **A146 Where things live.** `run_artifacts.py`: the readers, the shared names, the contract.
  `reporting/training_views.py`: Training's views. `training/signoff.py`, `training/automl.py`
  (FLAML's plumbing), `training/run_bundle.py` (the bundle step). `missing_analysis` is in
  `ledger.py`, `split_budget` in `config/schema.py`. Evaluation, reporting, `runs.py` and
  `run_artifacts.py` import nothing from `training/`, and `run.py` only `run_training`; two
  tests in `tests/test_code_rules.py` enforce the boundary and that importing Evaluation loads
  no FLAML.
- **A150 Left as they are, with the reason.** `score_spark` reads the bundle again, since it
  must verify the very bytes it ships. `tail_start` stays a per-task entry though both tasks
  hold 0.99. A truncated stage json still stops `list_runs`: it fails naming the file, and a
  stage folder is swapped in whole, so it means outside damage.

## 4. What was run and measured
The runs are of 2026-11-23, except the table's last four rows: two of 2026-11-24, after the
first review iteration's batch (`review_iteration.md` §1.7), and two of 2026-12-09, after the
second (§2.9). Between the two
dates the stored run folder and its test were deleted and `tests/test_run_contract.py` took
over their cases (A144; its 19 tests pass, guide 3 §4).

| Check | Result |
|---|---|
| Spark batch over Training, Evaluation, the card, compare, runs and the acceptance tests | 678 passed, 3 failed: one test of a budget of one trial per family, in three cases; after A140's refusal, its rerun: 4 passed |
| Full suite with the slow tests | 1343 passed, none failed, 32 min 36 s (`-m "slow or not slow"`). After it, two small edits (a docstring wrap in `training/search.py`, the per-stage wording of the missing-`run`-entry message in `config/audit_log.py`); their test files rerun: 105 passed |
| Canonical data, Training and Evaluation | exit 0: 50 final features, CatBoost kept, out-of-fold log loss 0.110528; test AUC 0.805, validation 0.800; Training 586 s and Evaluation 125 s by their own laps (below) |
| Notebooks `04_training`, `05_evaluation`, `00_modelling_helper` as scratch copies | each executed end to end on the `dev` preset (its own data root, two trials per family): 9 of 9, 17 of 17 and 16 of 16 code cells, no error; the repo's notebooks keep no outputs |
| `ruff check .` and the format check of the Python files | pass (the Python blocks of five docs would be reformatted: §5) |
| Full suite with the slow tests, 2026-11-24 (1,363 tests) | not one clean run: 946 passed, then the run stood still on a network change (`docs/context/lessons.md`, T55); the other 417 rerun: 416 passed, 1 failed on a stale assertion about notebook 01's config path, fixed and passing |
| Notebook `04_training` in place on the local copy of the example (canonical data, 50 trials), 2026-11-24 | 9 of 9 code cells, no error; run `r002`: 124 features in force, the cluster rule dropped 57, the floor 14, pruning 15 (threshold 0.0043, no undo check), 38 final; XGBoost kept, out-of-fold log loss 0.098288, the same model hash as the run before the batch; 384 s by its laps, of which the search 303 and drop and refit 41 (20 clusters, 5 folds); one warning, `feature_without_split` |
| Full suite with the slow tests, 2026-12-09, after the second iteration's fix round | 1,382 passed, none failed, 46 min 43 s |
| Notebooks `04_training` and `05_evaluation` in place, 2026-12-09 | 9 of 9 and 17 of 17 code cells, no error; run `r003`: 124 features in force, the floor dropped 17, the cluster rule 53, pruning 14 (each at 0 to 4 hits of 10), 40 final (`r002`'s 38 and two more), 13 of them kept on the margin; XGBoost kept, out-of-fold log loss 0.098350; Training 575 s by its laps, of which selection 140 (7 before the ten draws and the per-client measurement), the search 346 and drop and refit 52; one warning, `feature_without_split`; test AUC 0.7902, validation 0.7955 |

**The acceptance runs on `dev`** (three runs, 123 features in force):

| | Plain | Downsampled | With a leak kept |
|---|---|---|---|
| Pass the floor (value / best order / nulls) | 37 (32 / 1 / 4) | 37 (32 / 1 / 4) | 38 (33 / 1 / 4) |
| Dropped as represented by a shared null pattern | 8 | 8 | 8 |
| Pruning: nominated, outcome (measured with the undo check, since dropped: these are drops now) | 5, undone | 5, undone | 14, undone |
| Selection, seconds | 4.0 | 2.2 | 4.1 |
| Judged-model check | agrees | agrees | agrees |

The four that pass on nulls: `loan_personal_maturity_months`, `days_since_last_login_digital`
and two ratio features. On the notebook's `dev` run the comparison's log loss was 0.109218 with
the 5 candidates and 0.109399 without.

**The canonical data** (`conf/base/cc_acquisition.yml` with 15 trials per family, a scratch
data root, 2026-11-23): 257,338 train rows; 123 features in force, 47 held by Feature Checks.
- **Selection left 50:** the cluster rule removed 57, the floor 16, two of those as represented
  by a shared null pattern. Of the 50 that pass the floor, 46 pass on the value, 2 on the best
  order and 2 on their nulls. Pruning nominated 8 at a threshold of 0.0045 and the undo check,
  since dropped (Q692), kept them: the comparison's log loss was 0.110852 with them and
  0.110901 without, a rise in the fifth decimal. Today those 8 are dropped. The final model gave 2 of the 50 no split.
- **Kept model:** CatBoost, out-of-fold log loss 0.110528, out-of-fold concordance 0.806, in
  sample 0.820; the judged-model check agrees to the last digit.
- **Seconds per step:** frames 20, selection 16, search 482, fold models 51, final fit 15; 586
  in all.

| Family | Search s | Best fold log loss | Best at trial |
|---|---|---|---|
| `lgbm` | 34 | 0.110946 | 15 |
| `xgboost` | 52 | 0.110755 | 15 |
| `xgb_limitdepth` | 53 | 0.110624 | 15 |
| `catboost` | 329 | 0.110528 | 14 |

Fifteen trials per family is a measuring budget, not a converged search: three families found
their best at their last trial. The bounded ranges were compared with FLAML's own on 2026-11-16
(`dev` and the canonical data, on the feature set selection left on that date): they lose
nothing for `lgbm` and `xgboost`, and CatBoost takes most of the search time.

**Evaluation of that run** (125 s by its laps): test AUC 0.805 (0.791 to 0.816), validation
0.800, observed to expected 0.97 and 1.00, no warning; the detail is guide 3 §4. The wall-clock
of the whole command is no measurement: the machine slept during Evaluation, and the laps do not
count sleep.

**Pruning on simulated frames:** [`pruning_noise_share.md`](pruning_noise_share.md) §3 to §6.

**Threads:** each family's saved model was byte-identical at 1, 2, 4 and 8 threads on the
development machine (the ML audit's run, numeric columns).

## 5. Not verified, and known limits
**Known limits**
- **Pruning keeps about one noise column in nine** (Q717), more of those constant per client
  (28% measured) and nearly every one that cleared the floor by chance on the same rows: the
  ten draws take the seed out of the verdict, no more. `client_hits` shows the per-client
  bar beside the deciding one (Q708).
- **Pruning under-rates a rare flag** (Q702): the mean absolute contribution weighs a flag by
  how often it is set. In the ML audit's simulation of the single-draw rule (60,000 rows,
  about 3,100 events, 8 seeds) a flag on 0.5% of rows with an odds ratio of 5 was dropped in
  6 of 8 seeds. A `keep` or `training.selection.protect` holds a feature.
- **Drop and refit shows only large rises.** Its spread is the standard deviation of K fold
  differences: a true rise of one fold SD shows as "measurable" 14% of the time, so no rise is
  no proof that the others replace a cluster. The two fits also draw different columns per
  tree when the kept `colsample_bytree` is below 1 (T53): at 0.6 on 20,000 rows the draw moved
  the loss as much as dropping a pure-noise column, inside the fold SD there; not measured at
  bank size.
- **A column-indexed parameter set in `training.search_space`** (XGBoost's
  `interaction_constraints`, CatBoost's `ignored_features` and the like) is passed as written
  into drop and refit's smaller frame, so the library fails there, after the search (Q706).
- **The floor for a numeric judged non-monotone on train** reads its best-order concordance,
  which sits 2.5 to 2.8 SE above 0.5 on noise; `is_non_monotone`'s margin is the only guard
  (A88).
- **A feature that works only jointly with another** can be dropped by pruning; a `keep`
  protects it.

**Not verified**
- The pruning measurements use one seed per case and independent features.
- The floor's false-pass rate on noise has not been simulated with the tie-corrected null SE
  and the null-pattern rule (A139).
- Whether the budgets of 60 and 200 trials converge; 200 has not been run.
- Across machines: the same `model_hash` from the same config; with categoricals and on the
  bank's hardware, the same model at two thread counts (the bank-trip list in
  `docs/roadmap.md`).
- Inside the bank: the model libraries and `core_modelling` on a Spark executor, plotly in
  JupyterLab, a read-only home at first import.

**Small leftovers, one batch after the review**
- `training.md` → Selection gives the floor's false-pass rate on noise at z = 2 as about 4 to 6%
  (the audit) and, two sentences on, 1.7% without nulls (the ML audit's simulation); which is
  current is not settled.
- The environment file's `schema_version` stays 1 although `threads` is a field of it (A147).
- `ruff format --check .` would reformat the Python blocks of five docs, `training.md`'s
  Interface among them.
