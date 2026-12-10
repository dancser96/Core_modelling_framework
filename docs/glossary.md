# Glossary

**Verdict:** each term has one meaning, used the same way in docs, configs, code and artifacts. When
a term is added or changes meaning, update it here first, then use it consistently (`CLAUDE.md` §8).
Whether this glossary is also published to the wider unit is part of the open documentation question
(OD-20 in `docs/roadmap.md`).

## Organisation

- **Entity:** a legal entity (subsidiary). Data is never merged across entities, and models are
  built per entity.
- **Domain:** a business line (retail, SME, corporate). It is configuration, never a name in code.
- **Segment:** a client group *within* a population (e.g. a value tier), used for stratified metrics
  and segment comparisons. Not a domain.
- **Source:** an input dataset (table and schema) that a use case reads, named in the config by a
  logical name that the environment file maps to a physical table or path per entity (D-130). A
  domain has several, and different use cases often read different sources.
- **Governing spine:** the first of a use case's ordered feature sources per entity. Its rows are
  the population; the other feature sources and the target source are left-joined to it on the
  keys (D-129).
- **Feature mart:** a source with one row per unit per month, holding the unit's description,
  current-month values and backward rollups. What retail use cases read inside the bank, and what
  the synthetic data mimics (D-041).
- **Feature store:** a shared store of engineered features with its own framework and team. The
  first release reads from it in M2.1 Foundation, where a use case's data comes in,
  alone or with other sources; no later stage knows about it (D-021).
- **Data observability framework:** the existing framework for watching data, with its own team:
  a Great Expectations-style suite of data checks on production (maybe sandpit) tables. Every
  deploy points the model's source tables at it; the framework does nothing else with it (D-021).
- **Unit:** what one row describes in one period (client, account, card, merchant…). Shapes say
  `unit_id`, held as a string whatever the source's type; the client is the usual unit.
- **Use case:** one modelling problem (e.g. one product's acquisition propensity), defined by one
  config and its decision audit log; a repo may hold several similar use cases (D-006). Its name
  (`use_case`) is letters, digits, underscores and hyphens, any case, compared ignoring case;
  its lower-case form names folders and columns (D-128).
- **Product / activity:** what a use case scores (e.g. Forex) and the behaviour it predicts (e.g.
  activation), carried by the master layer; explicit optional config fields, added when the
  master layer first needs them, never parsed from the use case's name (D-128).
- **Instance:** a use case applied to one entity. A use case lists the entities it applies to (often
  just one), and each gets its own models.
- **Model key:** `(entity, domain, use case, split)`, which identifies one line of model versions.
  `split` is `all` in Phase 2. It is reserved so per-segment models can be added later without
  changing schemas.

## Time

- **Period:** the unit of analysis, `time.period`: a calendar month, an ISO week (Monday to
  Sunday) or a day. A panel has one row per unit per period, the key column is `period`, and a
  period is held as its last day (a month's last day, a week's Sunday, the day itself); a config
  writes a month as its first or its last day, a week as any of its days, a day as itself.
  Steps between periods go through the period index (`periods.PERIODS`), never date arithmetic
  (D-129, T19). "Month" means a calendar month only.
- **Observation period:** features are as-of this period; the target looks forward from it.
- **Observation window:** the training periods `t1 … tk` (`time.observation_window`). Every
  eligible unit-period in it is a row.
- **Target window (`w`):** the forward periods `(t+1 … t+w)` that a target looks at
  (`time.target_window`, in periods). It excludes the current period.
- **Backward window:** the periods a rolled-up feature looks back over, including the current
  one. Upstream's business; the framework doesn't check it (D-129).
- **Validation period (`v`):** the out-of-time (OOT) period the model is judged on
  (`time.validation_period`). `v ≥ tk + w` by period index, so its target window never overlaps
  a training target window. Set in the config; changing it after the config freezes is an
  audit-log entry, refused when Feature Checks compared that period (D-088). "Validation month"
  is the retired name.
- **Inference period:** the period being scored; a run argument.
- **Panel edge:** periods near either end of the data where a full window is missing. Targets
  there are null.
- **Gap periods:** the periods between the observation window and the validation period. Their
  labels are never used; their features may be used for label-free checks (D-030).

## Data and splits

- **Train / test / validation:** train and test share the observation window and are split by
  client; validation is out of time (OOT). Some texts swap "test" and "validation". Here
  **validation always means OOT**. EDA uses every client of the window after the analysis
  filters and Feature Checks every eligible client, labels included; the client split happens
  after Feature Checks, and from Training on, fitting, selection, calibration and every choice
  use train-split clients only (D-030).
- **Eligibility:** the population a use case models and scores. It is defined by two ordered
  lists of config steps, `analysis` and `modelling`, run as one order and applied identically
  to train, test, validation and inference. An **analysis filter** drops its rows before EDA
  (who the analysis sees); a **modelling filter** keeps its rows for EDA, tagged 0/1 by the
  step's name (a **modelling tag**: a reference group and a stratum, e.g. current holders vs
  non-holders), and drops them before Feature Checks (who the model sees). `eligible` marks the
  rows every modelling filter passes (D-129; `dataset/eligibility.py`).
- **Define / filter step:** the two kinds of eligibility entry, both Spark SQL (D-129). A
  `define` names a boolean condition that the entries after it, in either list, reuse by name
  and is dropped before the candidates are resolved; a `filter` keeps the rows where its
  condition is true (a null counts as false), with a required reason, and logs rows in → out.
- **Frames:** what the dataset hands a stage: `Frames(snapshot, rows, train, test, validation, log,
  meta)`. `snapshot` is the one period EDA collects (every unit of it after the analysis filters,
  the modelling tags as columns, labels included); `rows` is the Spark frame of the compared
  periods' eligible rows, never collected; train / test serve Training, plus validation for
  Evaluation (D-030, D-135; `docs/components/dataset.md`).
- **Snapshot:** `eda.snapshot`, the one period EDA collects and analyses, default the window's
  last. Every snapshot statistic is that period's (D-135).
- **Last labelled period:** the validation period, or the window's last period when
  `time.validation_period` is null (an EDA-only config); the sources must reach it, plus `w` for
  the target source (`target_factory.last_labelled_period`).
- **Compared periods:** the window periods, the gap periods and the latest period the data holds,
  never the validation period. Recorded in the Feature Checks run entry; outside the window the
  comparison is label-free (D-088, D-135).
- **Counts table / cells:** the one table of counts per feature, period, bin and target bin that
  EDA builds in Spark and that every window statistic is read from; a cell is one row of it
  (D-135; `docs/components/eda.md`).
- **Bins:** `eda.bins`, the quantile bins a numeric is cut into for the counts table, default 100;
  a **mass point** (a value holding at least `1 / bins` of the rows, such as 0) is its own
  singleton bin and the quantile edges are taken over the remaining values (T25); `null` turns
  binning off (D-135).
- **Effective clients:** the size a window's statistic is worth when the same clients are
  labelled in several periods, mostly alike: Kish's `(Σ m)² / Σ m²` over the clients' labelled
  row counts `m` (`counts.window_clients`). Every window standard error and interval takes its
  support in effective clients, never in rows (D-135, T33).
- **Deep dive:** EDA's closer look at one key feature: a group table (by level, or for an amount
  target), its lift (or estimate) by group with intervals beside the same groups per stratum
  level, its distribution by target class beside its concordance per window period (an amount
  target's distribution per group), and one pivot table per stratum variable
  (`docs/components/eda.md`).
- **Settings digest:** a short hash of the settings a stage's output depends on outside the
  data-definition hash (EDA's: `features.kinds`, `strata`, `eda`, `time.validation_period`,
  `decision`, `evaluation.slices`; Feature Checks' adds `feature_checks`),
  stored in the stage's json; a later stage refuses to read artifacts whose digest differs from
  the current resolved config's (`artifacts.check_upstream`, D-137).
- **Run token:** a random 12-hex-character id one EDA or Feature Checks run writes into its stage
  json (`run_token`) and into the feature ledger's sidecar (`runs`), so a reader can tell that the
  ledger and a stage folder come from the same run (`read_ledger(..., expect=…)`;
  `docs/components/feature_ledger.md`). It identifies a run, not its inputs: the hashes do that.
- **Model input:** one saved table per name (`data.model_input`), written by `save_model_input`
  from the Target Factory notebook or `run a.yml b.yml --stages target_factory` for one or
  several use cases that share the entity's feature sources, keys and period: the sources
  joined plus one target column per use case, `target_<use_case>` (every period Target Factory
  could build it; null at the panel edge, for leavers and across gaps), nothing else.
  Eligibility, the candidates, the contract checks and the client split are derived on read
  from the reader's config; the reader keeps its own target as `target` and drops the others,
  which are never candidates. Its `_model_input.json` holds the shared sources, keys and
  period, the periods covered, the join log and, per use case, the target-spec hash, lineage,
  window and null share; a reader is refused on another version, other sources, keys or
  period, a missing use case, another target spec or uncovered periods, never on a changed
  eligibility, window, split or candidate list. Saving it freezes each config's data part;
  inference reads the sources instead (D-131).
- **Contract checks:** checks on the true population before any sampling, on every read of the
  model input as in memory: unique unit per period, a non-degenerate target, a plausible rate
  band, the null callout from the share Target Factory recorded. Which apply comes from the
  per-task spec (`docs/components/dataset.md`, `CLAUDE.md` §4.8).
- **Label-free check:** a check or comparison that uses no labels (e.g. PSI). It may use periods
  after the observation window, but never the validation period (D-030).
- **Positive rows vs positive events:** one conversion makes up to `w` consecutive rows positive.
  Reports show both counts. Wherever a count of positives decides something (minimum support,
  a standard error, the AUC floor, a per-period statistic) it counts events, i.e. distinct
  converting clients in that slice, and bootstraps and CV folds resample clients (D-082).
- **Support:** the count an estimate's precision rests on, the `support` column of EDA's and
  Feature Checks' tables. Named per task (`tasks.py`): positive events for a binary target, units
  with a non-zero target for an amount. On one period it equals the positive rows; pooled over
  the window it counts each client once (a window's SE takes it in effective clients), so it is
  below `positive_rows` there. A group or period below its floor (`strata.min_events`; 20 in a
  deep dive's groups) is greyed as insufficient. In Evaluation `events` are positive rows, not
  distinct clients: a conversion counts once in every period whose target window holds it, so up
  to `w` times in a pooled part or a stratum level (regression: the rows with a non-zero target)
  (`docs/components/evaluation.md`).
- **Data definition / data-definition hash:** the task, entity, sources (by logical name; where
  each physically is, its path or table in the environment file, is each stage's sources digest
  instead, which a later stage checks), eligibility, target
  spec, the period, the observation window, the target window and candidates (D-088). Its hash keys the
  EDA and Feature Checks artifacts that training requires; the validation period sits outside
  it: EDA never reads it, and Feature Checks reads it only to leave it out of its comparisons.
  The model input is keyed without it (D-131).
- **Collect budget / collect printout:** `collect_budget_gb` in the environment file is the
  memory a collected frame may take in the Python process. Before any frame leaves Spark the
  dataset prints its rows, columns, the estimated size (rows × measured bytes per row × 2) and
  the budget; above the budget the printout becomes a callout naming the two ways out (declare
  sampling, or raise the budget and the Spark settings), and the collect proceeds (D-133). "Row
  budget" is the retired name.
- **Learning-curve check:** training on 25 / 50 / 100% of the sampled rows and comparing the
  results, to tell whether sampling costs accuracy (`docs/components/dataset.md`).
- **Downsampling:** train-only sampling (of negative rows or of clients), only when the config
  declares it; the framework never samples on its own (D-117). It is always recorded, and the
  prior-shift offset undoes any change it makes to the class balance.
- **Recency weighting:** sample weights that give the later periods of the observation window
  more weight; not in Phase 2 (D-117).

## Features

- **Candidates:** the feature list before screening (explicit names or patterns).
- **Features (model inputs):** what the model finally uses. See the resolution rule in
  `docs/components/feature_ledger.md`.
- **`__other__`:** the reserved categorical level that rare and unseen levels map to, counted
  wherever it is used (D-037). It is also the counts table's pooled bin for rare levels, and
  `__new__` the bin for a level unseen in the window (D-135).
- **Target lineage:** the columns a target was built from. They are excluded automatically.
- **Flag:** a check's finding of the kind that holds a feature out of training until a person
  keeps or excludes it; a flag never removes a feature from the candidates (D-134).
- **Note:** a check's finding of the other kind: information only; never affects training
  (D-134).
- **Finding:** what a Feature Checks step reports about a feature: `<step>.<finding>`, a flag or a
  note, with its value and threshold (`docs/components/feature_checks.md`).
- **Dominant value:** the filled value on ≥ 90% (`leakage.dominant_share_min`) of a feature's filled
  rows; `leakage.rare_value_leak` and `near_constant`'s detail compare the other values against it.
- **Held:** a candidate with an open flag: out of training at both automation levels until a
  person records `keep` or `exclude`; for Training it acts as an excluded feature without a
  final decision; visible in the ledger, the reports, the sign-off view and the model card
  (D-134).
- **Human decision:** `exclude`, `include` or `keep`, in groups with one note per group, recorded
  as entries in the decision audit log (D-125; `docs/components/config.md`). `keep` settles the
  flags it names (`findings`) and protects the features from automated pruning; `include`
  reverses an exclude (D-134).
- **Human gate:** the feature sign-off's place in the flow: one gate, after training and before
  register, at every automation level (D-031). At the `assisted` level Feature Checks ends in a
  review of its flags, whose keep / exclude decisions go into the audit log; that review is not the
  sign-off (`docs/components/feature_checks.md`).
- **Feature sign-off:** a person's recorded approval of the features a model may use, given over the
  model's final feature list after training, with flags grouped and features sorted by importance;
  the candidate list is reviewed only where flagged. It covers every run of the same data
  definition with the same feature signature. Required before any model is registered, at every
  automation level (D-031, D-125).
- **Sign-off table:** one row per feature in four sections (the model's final list, held,
  excluded, and declared but not in the model): Training's train-only evidence for the feature
  sign-off, shown in notebook 04 and in the model results report (`docs/components/training.md`,
  "The sign-off view").
- **Promotion sign-off:** the approved PR that lets `promote` pick a registered version for
  production (D-033). Separate from the feature sign-off, and from the CR process that runs
  `deploy`. Phase 2 builds no log of who signs off or approves a model: approvals stay in the PR
  and the change request, outside the framework; which source of people logs to build in is a
  later question (D-033). The feature sign-off is an audit-log entry that `register`
  checks (D-031, D-125).
- **Automated selection:** Training's four rules, on the train split only: the screen, which
  fits no model and runs before the run number is taken (a floor on the train concordance of
  the value or of the null indicator, then the cluster rule), then importance pruning (7 hits
  of 10 draws) and, after the search, the `unused` rule. A protected feature (a person's `keep`, or a name in
  `training.selection.protect`) is measured by every rule and dropped by none
  (`docs/components/training.md`, "Selection").
- **Importance pruning:** Training's third selection rule, a hit count over ten draws. Each
  draw adds five new random noise columns and fits the fold models at the pruning's own size
  (sized to the frame, about ten offers per column); a feature scores a **hit** when its
  contribution share is above that draw's best noise column's, and is dropped below 7 hits of
  10 unless it is protected. A draw whose best noise share is 0 compared nothing and counts as
  a hit for every feature. It uses the dataset's client folds (D-106). Its second half, the
  `unused` rule, drops the features the final model never splits on.
- **Null pattern:** the train rows a feature is null on (`null_pattern`, a digest of its null
  mask). Features with the same pattern share one null indicator, so the pattern clears
  Training's floor for at most one of them; a member the floor drops names the member that
  carries the pattern in `represented_by` (`docs/components/training.md`, "Selection").
- **Protected:** a selection outcome: a feature the rule would have dropped but that a person's
  `keep` holds. It is measured by every rule and dropped by none, and the per-run ledger shows
  the outcome `protected` (`docs/components/training.md`, "Selection").
- **Feature ledger:** one wide row per candidate per data definition, recording its path through
  EDA, checks, decisions, selection and use in the model. It stores the statistics and the flags;
  `held / kept / excluded / verdict` are derived from the audit log at render time
  (`docs/components/feature_ledger.md`, D-134).
- **Per-run ledger:** Training's own ledger of one run, `ledger_run.parquet` in the run folder:
  one row per feature that entered selection, with each rule's outcome, its use in the model,
  its importance and the declared constraint. It is the one record of automated drops
  (`docs/components/feature_ledger.md`, "The per-run part").
- **Key features:** the top N = 10 by the ranking value (the concordance, or the best-order
  concordance for a `non_monotone` feature) at both levels, skipping a
  candidate correlated above `max_correlation` with one already chosen, plus the person's
  `include` list. EDA deep-dives them (D-135).
- **Kinds:** `numeric`, `categorical` or `unsupported`, decided from the Spark schema and
  overridable by `features.kinds` (`docs/components/config.md`).
- **Unsupported column:** a date, timestamp, array, map, struct or binary column: automatically
  excluded like lineage, never a finding.
- **Feature signature:** a hash of the final feature list, in order; a sign-off covers every run
  of the same data definition with the same signature, earlier ones included (`docs/components/model_bundle.md`).
- **Ordered / unordered categorical:** an ordered categorical is one named in `features.order`
  with its levels listed, and is encoded as its position in that list; every other categorical is
  unordered and is encoded as integer codes by train frequency. An unseen level is `__other__`
  for an unordered one and null for an ordered one, counted either way
  (`docs/components/model_bundle.md`, "The encoder").

## Config and guidance

- **Config / resolved config:** the config is the YAML file that holds a use case's intent (one
  file unless it bloats, D-043); its data part (sources, keys, period, target spec, target
  window) is frozen once the model input is saved, or at the first EDA run when the frames are
  built in memory, and the rest of the data definition changes only by a new config, which
  reruns EDA onwards and keeps the saved table (D-125). The **resolved config** is the config with the
  audit-log entries replayed: saved with every artifact and report, it reproduces a run and is what
  the resolved-input hash covers (D-125). "Frozen config" is the retired name for the resolved config.
- **Housekeeping block:** the part of the resolved config that records the framework version, when
  it was resolved, the environment values used and the identities (the hashes, the last entry
  replayed); the key-library versions and the run id join with Training's run. The config hash
  excludes it (`docs/components/config.md` req. 2, D-088).
- **Environment file:** `conf/local/environment.yml` (gitignored), the one file of environment
  facts: Spark settings, roots, the physical sources per entity by logical name, the collect
  budget, the theme (null until the theme is built). It has its own schema (an unknown key fails loud), is loaded beside the
  config by a path argument or `CORE_MODELLING_ENVIRONMENT`, is never merged into it and sits
  outside every hash (D-130). `conf/base/` holds the committed use-case configs, the template and
  the environment file's example. "Base / local config" and the merge are retired.
- **Profile:** the retired name of the automation level and its config field (D-023). In the
  synthetic data spec (`docs/components/test_harness.md`), "profile" means a client tier (Private,
  Priority, Affluent, Mass), not this field.
- **Automation level:** the config field `automation_level`, which sets the defaults for every
  stage and says how much of a run is decided by rules and how much by a person: Phase 2 has
  `autonomous` (formerly `quick`) and `assisted` (formerly `standard`); `manual` comes later.
  Every level runs the same checks; the difference is human time, and a higher-value use case
  brings more people and inputs that shape its choices. What each level decides by rule and by a
  person at each decision point is the mapping D-132 (`docs/components/config.md`). A level
  changes through a config edit before the config freezes and a `set` entry in the audit log
  after it, never a CLI override (D-023). Not a lifecycle tier.
- **Decision audit log:** the append-only record of every decision taken after Target Factory, by
  a person or a rule; the config itself never changes (D-125). Replaying the config plus entries
  1–n gives the **resolved config**, a run's one input; it can be saved as one file. The feature
  ledger is its per-feature part (`docs/components/config.md`). Feature Checks writes stage
  entries: a `flag` entry per finding (with its `finding` name) and a `run` entry with the
  `periods` it compared; `keep` is the person's entry that settles flags (D-134).
- **Revert:** the audit-log operation that goes back to the state after an earlier entry
  (`to_seq`; 0 is the config as written): replay restarts from there and the later entries
  continue; the undone entries stay in the log as the trail, and `upto` still reproduces every
  earlier state. Written with `record_decision(…, revert_to=n)` or `decide --revert-to n`
  (D-125).
- **Decision point / pathway:** a decision point is a place in a run where something is chosen, by
  a rule or a person (the table in `docs/components/config.md`, D-132); a run's pathway is the
  chain of decision points it passed and what was chosen at each, read from the decision audit log.
- **Decision (business decision):** how the scores will be used (e.g. top-N list, threshold, ranking,
  probability). It drives the optimisation metric and what reports emphasise; no pass or fail
  gate is built (D-032).
- **Choices block:** the opening section of every report: what was chosen, the alternatives, and
  rule-based warnings. It is one table (choice, value, alternatives) built from the
  resolved config (`docs/components/reporting.md`).
- **Warning (Training, Evaluation):** a record with a `code`, the `text`, `why` it matters and
  `what_to_do` (`src/core_modelling/stage_warnings.py`).

## Stages and modelling

- **Target Factory:** the optional stage that builds targets (crunch name: Data Creation).
- **Notebook mode / config mode:** Target Factory's two ways of running one spec: build, inspect
  and save the model input that later stages read, or hand the result to the next stage in memory
  with the spec's hash recorded (`docs/components/target_factory.md`, D-131).
- **EDA:** computes: the snapshot in pandas, the window as Spark counts (D-135).
- **Feature Checks:** judges: it reads EDA's artifacts only and collects nothing (D-135).
- **Training**, **Evaluation**, **Inference**, **Monitoring** (earlier name: Tracking): the other
  stages, in run order with the lifecycle steps between Evaluation and Inference.
- **Due-diligence gate:** Training refuses to run unless EDA and Feature Checks artifacts exist for
  the same data-definition hash; the `autonomous` level runs them first (`CLAUDE.md` §4.13, D-031).
- **Modelling path:** `automl` (FLAML, the only path in Phase 2) or `predefined` (a named model
  family tuned with Optuna; later, D-020).
- **Trial:** one model configuration the search fits and scores on the client folds; the search
  spends a trial budget per family (D-140).
- **Model interface:** the small `fit` / `predict` / `describe` contract every model family
  follows: plain functions per family in Phase 2, written so a `Protocol` can wrap them unchanged
  once the predefined path exists (D-100), which is why the shape is fixed now.
- **Trade-off chart:** (later, with the predefined path) tuning trials plotted as in-time metric
  vs train–test gap; it
  weighs train and test metrics, never validation (D-083). The user (or a level's rule) picks the
  point.
- **Margin:** the model's raw output before any calibration (the log-odds for a binary
  objective); every family's `predict` returns it (D-037).
- **Out-of-fold:** a train row's prediction from a fold model that was fitted without that row's
  client; the calibration, importance pruning and the search metric read them, never the final
  model's own predictions on train (D-094).
- **Fold models:** the K models of one configuration, each fitted on K − 1 client folds of the
  first dealing and scoring the fold it did not see; they give every out-of-fold number and are
  discarded (`docs/components/training.md`).
- **Drop and refit:** the rise of the kept model's out-of-fold loss when its fold models are
  refitted without one unit of features: what the other features cannot replace. A unit is a
  redundancy cluster, or a family of final features whose association on the train rows
  reaches 0.7. Training computes it for the 20 clusters and the 20 families with the largest
  contribution share (`docs/components/training.md`); Evaluation's importance view draws it
  beside the contribution share and permutation importance, at both levels.
- **Fold dealing:** how the dataset assigns train clients to the K folds: the converting clients
  are dealt in turn in the order of a salted hash, every other client takes the hash cut, so a
  fold holds whole clients and the folds' converting-client counts differ by at most one;
  `training.fold_repeats` adds further dealings (`docs/components/dataset.md`).
- **Calibration (prior shift):** a log-odds offset that undoes the class-balance change caused by
  sampling, computed from the effective (weighted) training rate (in Phase 2, with no sample
  weights, the sampled rate, D-117), so it is zero when the balance is unchanged. Example: at a true
  rate of 0.2%, keeping every positive and 5% of negatives trains on about 4% positives, so the
  model's scores come out about 20 times too high; subtracting `log(20) ≈ 3.0` from every score's
  log-odds puts them back on the true scale and leaves the ranking untouched. **Calibration step:**
  a general calibration, Platt on the margin or beta, fitted on out-of-fold predictions inside
  train (D-049).
- **Beta calibration:** the second binary calibration method: `sigmoid(a · ln(p) − b · ln(1 − p)
  + c)` of the uncalibrated probability `p` (`docs/components/model_bundle.md`, "The calibration").
- **Mean correction (level factor):** the regression calibration for the log-link objectives: the
  total observed over the total predicted, out of fold, stored with its client-bootstrap interval
  (D-049).
- **Score / raw score:** `score_raw` is the uncalibrated prediction (`sigmoid(margin)` for binary);
  `score` is the calibrated one with the prior-shift offset applied. Both tasks use these two
  columns and `margin` (`docs/components/model_bundle.md`).
- **Refit:** one more fit of the same recipe, linked to its evaluated parent by `parent_run_id`
  (D-052). In Phase 2 it is the production retrain, on the same data definition, which keeps the
  window and the clients and moves only the inference period; there is no refit command in the
  sandpit. Refits on moved or extended data (later periods, all clients, a longer window) come
  later (D-052).
- **Per-task spec:** the plain dict, one entry per task, that holds every task-specific hook
  (target builder, ranking statistic, metrics, baselines, calibration, output columns…) (D-050).
- **Window ablation:** the same config trained on windows of different lengths; the choice between
  them weighs train and test metrics, and the validation period is reported, never chosen on
  (D-083).
- **Experiment sweep / variant:** a sweep runs one config several times with a single field changed
  (e.g. the observation window); each run is a variant. A sweep that picks a variant picks on
  train and test metrics, weighted; the validation period is reported, never chosen on (D-083).

## Lifecycle

- **Local / registered / production:** the three model tiers.
- **Sandpit:** the local and registered (HDFS) tiers. Anything saved there may be in any format,
  pickle included; what is promoted to production is never pickle, so `register` always writes the
  lossless plain-data model too, which `promote` takes (D-051).
- **Register:** local → registered, producing an immutable, hashed version of a model key. A
  registered model is any model a person has defended (the feature sign-off, D-031) and wants to
  keep; `promote` picks the production candidate among them (D-033).
- **Promote:** choosing a registered version for production. The approved PR is the promotion
  sign-off, and promotion builds the verified deployment bundle.
- **Deploy:** the change-request process moves the promoted bundle to production paths and records
  it. By default production then retrains the recipe on the same data definition before it scores;
  deploying the fitted model without a retrain is also allowed (D-033, D-052). A data scientist's
  session never deploys.
- **Production retrain check:** the check a production retrain passes against its evaluated parent
  before it scores: label-free agreement on the inference period; its own test-split AUC and
  calibration per window period; per-period rows and positive events against the parent's EDA
  artifact; each within tolerances declared in the config, never on the validation period. Failing
  keeps whatever production model is current and is recorded; at a first deploy the deploy fails
  loud (D-052).
- **CR (change request):** the process for production changes: pre-agreed windows, platform and
  security approval.
- **Model version:** one registered model of a model key. A retrain in the sandpit creates a new
  version; what a production retrain records is open (OD-27).
- **Run / run number / `run_id`:** one Training call and its Evaluation, in one folder,
  `<use_case>/06_models/r007/`. The `run_id` is the run number, `r` and at least three digits: a
  running number per use case; a number an audit-log entry names is never given again. The
  hashes the run was built from, the entity and the start time are fields of its `run.json` (D-088, D-139;
  `docs/components/model_bundle.md`).
- **`run.json`:** the run's identity record, written first and never rewritten
  (`docs/components/model_bundle.md`).
- **`analysis/` copy:** the run's own copy of what Training read from EDA and Feature Checks (the
  ledger rows and EDA's tables for the final features), so an EDA rerun never changes what the
  run shows. It has its own schema version and frozen columns, so a later EDA version leaves it readable
  (`docs/components/training.md`, "What Training writes").
- **Run comparison:** `compare_runs`: two runs' metrics side by side on the rows both scored, with
  each difference and its interval on the test split only; validation is shown, never compared
  (`docs/components/evaluation.md`).
- **Resolved-input hash / `hash_version`:** the resolved-input hash is the hash of a run's config
  plus its audit-log entries, resolved (D-125). Every hash is computed on the migrated canonical
  form and stored with a `hash_version`, so a migration doesn't orphan old artifacts (D-088).
  **Model hash:** one SHA-256 over the model file and `bundle.json` (the encoder, the calibration
  with the prior-shift offset, the recipe), so any part changing changes it; every loader
  recomputes it (D-094, D-139).
- **Recipe / `recipe_hash` (recipe hash):** what a model is a fit of: the task, family,
  parameters, final features, encoder with its frozen levels, monotone constraints, calibration
  and sampling specs and the data-definition hash; not the fitted numbers
  (`docs/components/model_bundle.md`, "The hashes"). A refit (in Phase 2, the production
  retrain) is one more fit of the same recipe, linked by `parent_run_id` (D-052).
- **Code version:** framework version + use-case repo commit, recorded with every model.
- **Scoring batch / `scoring_batch_id`:** one inference run. **Manifest:** two kinds. The inference manifest links a scoring batch to
  the models that produced it; the bundle's `manifest.json` holds `model_hash`, `recipe_hash`,
  the feature signature and the run it belongs to (`docs/components/model_bundle.md`).
- **Scores table (master layer):** the framework's own scores output: long format, fully traceable
  to model, run and config, shared by every pinned version (D-007). **Consumable tables** in a
  consumer platform's format are built from it outside the framework (D-016).
- **Exit point:** an output another team builds on: the scores table and manifest, the model
  bundle, registry records, monitoring tables, the model card. Their shapes come close to final
  before their contents deepen (D-022).
- **Model card:** the generated, versioned record of a model's facts: `model_card.json`, written
  by Evaluation from the run folder and its tables, rendered as `model_card.html` (tables only;
  `docs/components/reporting.md`).
- **Model bundle:** the saved model a run produces (encoder, model, calibration): the library's
  native model file, `bundle.json` and `manifest.json`, in versioned formats (D-051); never a
  pickle (`docs/components/model_bundle.md`).
- **Drift reference:** the feature and score distributions written by Evaluation per run, on the
  true population, that monitoring compares against (D-054): three tables in `evaluation/tables/`
  (`docs/components/monitoring.md`).
- **Framework pin:** the framework version a use case runs with. Its models are scored with it, and
  the use case upgrades it at its own pace (D-047).
- **Base image:** the internal devcontainer image the package ships in, through Nexus. Images are
  supported for a year, and the image a use case starts on sets its default framework version,
  which the use case pins and may raise within the image's year (D-024, D-047).
- **Registry tables:** the registered-models and production-models tables that people query.
- **Registry events / `production.json`:** the Phase 2 lifecycle records, each mapping one-to-one
  onto an MLflow concept (run, parameters, metrics, registered model version): registry events are
  append-only records (UUID, model key, version, hashes, framework version) from which the registry
  tables derive; a small `production.json` per model key is the one record every pinned version
  reads to find the production model, for the whole of major version 1. MLflow, once integrated
  (M4, OD-08), is a store beside these records, never a replacement (D-111).
- **Model inventory:** the overview of every model across use cases and entities (design open,
  OD-14).

## Reports and evaluation

- **Report:** a self-contained HTML artifact. EDA, Feature Checks, the model results (Evaluation)
  and Monitoring write one each, plus the model card; the other stages write artifacts only (D-036).
- **Core / extended views:** views every model family must render / views rendered where compatible.
- **View slot:** a place in a report filled by the first compatible method (e.g. feature effects).
- **Compatibility table:** maps view × task → the view function or "Not available: reason", decided
  before anything runs (`VIEWS` in `evaluation/views/report.py`, `docs/components/evaluation.md`).
- **Stratified metrics:** every metric overall and per level of the configured variables.
- **Slice:** a top share or a list size of a ranking at which metrics are read
  (`evaluation.slices`: `top 1%`, `n = 10,000`; a `top_n` decision's `decision n = …` too). EDA
  reads each key feature alone at the slices, as a view, never a baseline
  (`docs/components/eda.md`).
- **Capture:** the share of the positives, or of the total amount, that falls inside a slice; a
  random list captures the slice's own share.
- **Baselines:** what the model is compared with (`decision.baselines`): the population base rate
  (the train mean for regression), the best single feature by train concordance, a previous
  model's score column and a historic predicted rate (a number or a column;
  `docs/components/config.md`).
- **Explanation sample:** the seeded sample of test rows, with their raw feature values and
  scores, that Evaluation collects for the contribution, importance and effect views; with the
  permutation sample, the only test rows its driver holds (`docs/components/evaluation.md`).
  Training writes its own of train rows, with their out-of-fold contributions, for the sign-off
  view (`docs/components/training.md`).
- **Permutation sample:** the seeded sample of up to 50,000 test rows that permutation importance
  runs on, of which the first 5,000 are the explanation sample; it is larger because the
  explanation sample holds too few events at a rare rate
  (`docs/components/evaluation.md`, "The explanation tables").
- **Headline:** the pooled metric a part (test, validation) is read by first: `decision.metric`
  with the AUC (regression: the concordance) beside it, each with its interval. Validation's
  pools both client splits (`docs/components/evaluation.md`, "Metrics").
- **Score cells:** the one aggregate of a scorer's scores that every Evaluation metric reads: sums
  per part, period, score bin and target bin (and per stratum level), summed in Spark from the
  scores table, with one set per client-bootstrap replicate; only they reach the driver
  (`docs/components/evaluation.md`).
- **Client bootstrap:** Evaluation's intervals: each client carries one Poisson weight per
  replicate (200 by default), so a client's rows move together, and the interval is the middle
  share of the metric over the replicates. A formula that counts rows would be too narrow, since
  a client sits in several periods (D-141 (c); `docs/components/evaluation.md`).
- **Row loss:** the loss of one row, whose mean is a metric: the log loss, or the Tweedie or
  Poisson deviance. A scorer's cells carry the row loss of the decision's metric if it is one,
  else of the run's objective, so the metrics on it are exact sums and not binned
  (`docs/components/evaluation.md`).
- **Effects table:** per feature and EDA group, the model's mean contribution on the explanation
  sample beside EDA's lift for the same group; it draws the model results report's effects view
  (`docs/components/evaluation.md`).
- **Model results report:** `evaluation/report.html`, Evaluation's report, with no pass or fail
  line; its views are `docs/components/reporting.md`'s and counted in
  `docs/components/evaluation.md`.
- **Lift:** a group's rate (or mean) divided by the base, the snapshot's base rate or mean; 1 is
  the base, 2 twice it. Not available when the base is not positive (`docs/components/eda.md`).
- **Concordance:** the one ranking statistic on one scale for both tasks: Somers' D of the feature
  with respect to the target, rescaled to [0.5, 1] after the direction is taken out. For a 0/1
  target it is exactly the univariate AUC (the share of positive–negative pairs the feature orders
  correctly), for an amount the share of concordant pairs. It is computed from the counts table's
  cells, so on 100 quantile bins unless `eda.bins` is null; the binary name is the univariate AUC
  (D-135; `docs/components/eda.md`).
- **Best-order concordance:** `concordance_best_order`: the bins ordered by their shrunk target
  rate instead of by value, then the same statistic: what a ten-leaf tree on that one feature
  would reach. `non_monotone` when it beats the plain value by ≥ max(0.03, 4 · SE); the ranking
  uses it only for features marked `non_monotone`, and Training's floor only for a numeric whose
  train numbers meet the same rule (D-135).
- **Null concordance:** the concordance of the null indicator against the target:
  `nulls_informative` from 0.55, `missingness_leak` from 0.70.
- **Null set:** features whose labelled null counts match in every window period and target bin,
  in practice the same null rows (e.g. every six-month roll-up of clients too new for one);
  `nulls_informative` names it in its detail. A shared null set often marks a population worth
  an eligibility filter or a model of its own (`docs/components/feature_checks.md`).
- **Cohen's h / Cohen's d:** effect sizes with the conventional bands 0.2 small, 0.5 medium,
  0.8 large. h compares two rates on the arcsine-square-root scale (2·asin√p₁ − 2·asin√p₂), so
  a small rate must move far before h grows; d compares two means over their pooled standard
  deviation. `rare_value_leak` reads h (binary) or d (regression) through the per-task spec
  (D-050); EDA's reference groups use d as the standardised mean difference.
- **PSI:** the population stability index, with one definition: a null bin and the Lewis bands
  0.10 / 0.25 as labels, not tests. Feature Checks' PSI findings compare named periods (D-135):
  a note from `psi_note_min` (0.10), a flag from `psi_max` (0.25, Monitoring's drift threshold).
- **Shrunk level encoding:** a categorical's levels scored by their target rate shrunk towards the
  base rate, fitted on the pooled window (D-135). Binary: `k_rows = strata.min_events /
  base_rate`, so the prior weighs `min_events` pseudo-events; regression: `k_rows =
  strata.min_events` rows.

## Process

- **Crunch:** the 2–3 week prototype (`legacy/propensity_crunch/`). **Phase 2:** the current
  build-out (`docs/context/project.md`).
- **Depth levels:** full · deep · thin · stub (definitions in `docs/roadmap.md`).
- **Walking skeleton:** every stage built thin end to end before any is deepened.
- **Deepening round:** a milestone after the walking skeleton that takes chosen components from
  thin towards deep; at most 2–3 per phase (`docs/roadmap.md`).
- **Pre-release / release 1.0:** the December 2026 pre-release moves the code into the bank's
  internal repo, committed and demonstrated, not into production; release 1.0 meets Phase 2's
  definition of done and is the first change request (D-021, D-022).
- **Run-through:** the end-to-end pass that follows each build round: the pre-release, then
  release 1.0 (D-022).
- **Oracle:** the hidden per-row truth beside the synthetic mart: each client's hidden traits and
  the true chance behind every event. A model that beats its AUC by more than about two standard
  errors on positive events is leaking (D-100 (e), `docs/components/test_harness.md`).
- **Trap column / control (column) / natural control:** synthetic-data terms
  (`docs/components/test_harness.md`, "Trap summary"; D-064). A trap column is added to the
  synthetic mart only to test the framework, and its name ends in `_trap_<kind>`; a trap is what
  a check must raise. A control is a column close to a check's threshold on the safe side, which
  that check must leave alone; most trap columns are a trap for one finding and a control for
  others. A natural control is a real column (`trap_column` false, its real name kept) whose
  realistic behaviour already makes it a control, such as a static attribute without signal.
- **Major step:** a new component, config section, public function or dependency, or a redesign the
  user flags. It starts with research and a holistic review (`CLAUDE.md` §1).
- **D-nnn / OD-nn / T-nn:** identifiers for a decision (`docs/decisions.md`), an open decision
  (`docs/roadmap.md`) and a trap (`docs/context/lessons.md`).
- **Bank parity:** matching the internal environment's versions and behaviour. **One-way code
  flow:** code goes into the bank; nothing comes out.
- **Worknotes:** committed notes in `worknotes/`, written for the EDS and the LDS: the sync
  page (what to review, shared open questions), the verbose log, and per-topic chat handovers.
