# Glossary

**Verdict:** each term has one meaning, used the same way in docs, configs, code and artifacts. When
a term is added or changes meaning, update it here first, then use it consistently (`CLAUDE.md` §8).
Whether this glossary is also published to the wider unit is part of the open documentation question
(OD-20 in `docs/roadmap.md`). An entry defines the term and points to the doc that owns the detail;
old names are in [Retired names](#retired-names).

## Organisation

- **Entity:** a legal entity (subsidiary). A config and an environment file each name one
  (`entity`). Data is never merged across entities, and models are built per entity (D-034).
- **Domain:** a business line (retail, SME, corporate). It is configuration, never a name in code.
- **Segment:** a client group *within* a population (e.g. a value tier), used for stratified metrics
  and segment comparisons. Not a domain.
- **Source:** an input dataset (table and schema) that a use case reads, named in the config by a
  logical name that the environment file maps to a physical table or path (D-130). A
  domain has several, and different use cases often read different sources.
- **Governing spine:** the first of a use case's ordered feature sources. Its rows are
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
  config and its decision audit log; a repo may hold several similar use cases (D-006). Its name,
  `use_case`, names its folders and target column (D-128; `docs/components/config.md`).
- **Product / activity:** what a use case scores (e.g. Forex) and the behaviour it predicts (e.g.
  activation), carried by the master layer; explicit optional config fields, added when the
  master layer first needs them, never parsed from the use case's name (D-128).
- **Instance:** a use case applied to one entity: one config file, with its own models. A use
  case on two entities is two config files.
- **Model key:** `(entity, domain, use case, split)`, which identifies a model across entities
  and domains. Versions are numbered per use case, since a shared root holds one entity
  (`docs/components/lifecycle.md`). `split` is `all` in Phase 2. It is reserved so per-segment models can be added later without
  changing schemas.

## Time

- **Period:** the unit of analysis, `time.period`: a calendar month, an ISO week or a day. A panel
  has one row per unit per period, keyed by the column `period`, and steps between periods go
  through the period index, never date arithmetic (D-129, T19; `docs/components/dataset.md`,
  "Time model"). "Month" means a calendar month only.
- **Observation period:** features are as-of this period; the target looks forward from it.
- **Observation window:** the training periods `t1 … tk` (`time.observation_window`). Every
  eligible unit-period in it is a row.
- **Target window (`w`):** the forward periods `(t+1 … t+w)` that a target looks at
  (`time.target_window`, in periods). It excludes the current period.
- **Backward window:** the periods a rolled-up feature looks back over, including the current
  one. Upstream's business; the framework doesn't check it (D-129).
- **Validation period (`v`):** the out-of-time (OOT) period the model is judged on
  (`time.validation_period`). `v ≥ tk + w` by period index, so its target window never overlaps
  a training target window (D-088; `docs/components/config.md`).
- **Inference period:** the period being scored; an argument of each Inference call, never a
  default (`docs/components/inference.md`).
- **Panel edge:** periods near either end of the data where a full window is missing. Targets
  there are null.
- **Gap periods:** the periods between the observation window and the validation period. Their
  labels are never used; their features may be used for label-free checks (D-030).

## Data and splits

- **Train / test / validation:** train and test share the observation window and are split by
  client; validation is out of time (OOT). Some texts swap "test" and "validation"; here
  **validation always means OOT**. Which stage sees which clients and labels: `CLAUDE.md` §4.4
  (D-030).
- **Eligibility:** the population a use case models and scores: two ordered lists of config
  steps, `analysis` and `modelling`, applied identically to train, test, validation and
  inference. An **analysis filter** drops its rows before EDA; a **modelling filter** keeps them
  for EDA as a 0/1 **modelling tag** and drops them before Feature Checks; `eligible` marks the
  rows every modelling filter passes (D-129; `docs/components/config.md`).
- **Define / filter step:** the two kinds of eligibility entry, both Spark SQL: a `define` names a
  boolean condition that later entries reuse; a `filter` keeps the rows where its condition is
  true, with a required reason (D-129; `docs/components/config.md`).
- **Frames:** what the dataset hands a stage: `Frames(snapshot, rows, train, log, meta)`, built
  with only the parts the stage gets. EDA gets the [snapshot](#data-and-splits) and `rows`, a
  Spark frame of the compared periods' eligible rows that is never collected; Training gets
  `train`, the train split; Evaluation gets `rows` of the test split and the validation period
  (D-030, D-135; `docs/components/dataset.md`, "Frames").
- **Part:** the `part` column of Evaluation's rows: `test`, the test split's window rows, or
  `validation`, the validation period's rows, which hold clients of both splits
  (`docs/components/dataset.md`, "Frames"; `docs/components/evaluation.md`).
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
- **Bins:** `eda.bins`, the number of quantile bins a numeric is cut into for the counts table. A
  **mass point**, a value that holds a large share of the rows (such as 0), is a bin of its own
  (D-135, T25; `docs/components/eda.md`, "The counts table").
- **Effective clients:** the size a window statistic is worth when the same clients are labelled
  in several periods: Kish's effective sample size over the clients' labelled rows. Every window
  standard error and interval takes its support in effective clients, never in rows (D-135, T33;
  `docs/components/eda.md`, "The statistics").
- **Deep dive:** EDA's closer look at one key feature: its groups with their lift (or estimate)
  and intervals, overall and per stratum level, and its concordance per window period
  (`docs/components/eda.md`).
- **Settings digest:** a short hash of the settings a stage's output depends on outside the
  data-definition hash, stored in the stage's json; a later stage refuses artifacts whose digest
  differs from the current resolved config's (D-137; `docs/components/config.md`).
- **Run token:** a random id that one EDA or Feature Checks run writes into its stage json and
  into the feature ledger's sidecar, so a reader can tell that the ledger and a stage folder come
  from the same run. It identifies a run, not its inputs: the hashes do that
  (`docs/components/feature_ledger.md`).
- **Model input:** the saved table of one or several use cases that share an entity's feature
  sources, keys and period: the sources joined plus one target column per use case,
  `target_<use_case>`, and nothing else. Eligibility, the candidates, the contract checks and the
  client split are derived on read from the reader's config (D-131; `docs/components/dataset.md`,
  "Model input").
- **Contract checks:** checks on the true population before any sampling, run on every read of
  the model input as on an in-memory build; which apply comes from the per-task spec
  (`docs/components/dataset.md`, `CLAUDE.md` §4.8).
- **Label-free check:** a check or comparison that uses no labels (e.g. PSI). It may use periods
  after the observation window, but never the validation period (D-030).
- **Positive rows vs positive events:** one conversion makes up to `w` consecutive rows positive,
  and reports show both counts. Wherever a count of positives decides something, it counts
  events, the distinct converting clients in that slice, and bootstraps and CV folds resample
  clients (D-082).
- **Support:** the count an estimate's precision rests on, the `support` column of EDA's and
  Feature Checks' tables, named per task: positive events for a binary target (see positive rows
  vs positive events), units with a non-zero target for an amount (`docs/components/eda.md`). In
  Evaluation, `events` are positive rows, not events (`docs/components/evaluation.md`).
- **Data definition / data-definition hash:** the task, entity, sources (by logical name), the
  keys, eligibility, target spec, the period, the observation window, the target window and the
  candidates (D-088). Its hash keys the EDA and Feature Checks artifacts that training requires;
  the validation period and the sources' physical locations sit outside it
  (`docs/components/config.md`, "Identities").
- **Collect budget / collect printout:** `collect_budget_gb` in the environment file, the memory
  a collected frame may take in the Python process. Before any frame leaves Spark, the collect
  printout states its estimated size against the budget; above it the printout becomes a callout
  and the collect still proceeds (D-133; `docs/components/dataset.md`).
- **Learning-curve check:** training on 25 / 50 / 100% of the sampled rows and comparing the
  results, to tell whether sampling costs accuracy (`docs/components/dataset.md`).
- **Downsampling:** train-only sampling (of negative rows or of clients), only when the config
  declares it; the framework never samples on its own (D-117). It is always recorded, and the
  prior-shift offset undoes any change it makes to the class balance.
- **Recency weighting** (planned): sample weights that give the later periods of the observation
  window more weight (D-117).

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
- **Feature sign-off:** a person's recorded approval of the features a model may use, given over
  the model's final feature list after training. It covers every run of the same data definition
  with the same feature signature and is required before any model is registered, at every
  automation level (D-031, D-125; `docs/components/training.md`, "The sign-off view").
- **Sign-off table:** one row per feature in four sections (the model's final list, held,
  excluded, and declared but not in the model): Training's train-only evidence for the feature
  sign-off, shown in notebook 04 and in the model results report (`docs/components/training.md`,
  "The sign-off view").
- **Promotion sign-off:** the approved PR that lets `promote` pick a registered version for
  production (D-033). Separate from the feature sign-off, an audit-log entry that `register`
  checks (D-031, D-125), and from the CR process that runs `deploy`
  (`docs/components/lifecycle.md`).
- **Automated selection:** Training's four rules, on the train split only: the floor, the cluster
  rule, importance pruning and the `unused` rule, which drops the features the final model never
  splits on. A protected feature is measured by every rule and dropped by none
  (`docs/components/training.md`, "Selection").
- **Importance pruning:** Training's third selection rule: in each of ten draws of random noise
  columns, a feature scores a **hit** when its out-of-fold contribution share is above the best
  noise column's, and it is dropped below 7 hits of 10 unless it is protected (D-106;
  `docs/components/training.md`, "Selection").
- **Null pattern:** the train rows a feature is null on (`null_pattern`, a digest of its null
  mask). Features with the same pattern share one null indicator, so the pattern clears
  Training's floor for at most one of them (`docs/components/training.md`, "Selection").
- **Protected:** a selection outcome: a feature a rule would have dropped but that a person's
  `keep` or the config list `training.selection.protect` holds. It is measured by every rule and
  dropped by none, and the per-run ledger shows the outcome `protected`
  (`docs/components/training.md`, "Selection").
- **Redundancy cluster:** a group of candidates that measure nearly the same thing, by their
  association on EDA's snapshot; Feature Checks forms it and the feature ledger's `cluster`
  column holds it. The cluster rule keeps one representative per cluster, and drop and refit and
  Evaluation's permutation importance treat a cluster as one unit
  (`docs/components/feature_checks.md`, "`redundancy`").
- **Family of features:** final features whose association on the train rows reaches 0.7. Drop
  and refit and Evaluation's permutation importance treat a family as one unit, beside the
  redundancy clusters (`docs/components/training.md`, "Drop and refit"). Not a model family
  (`lgbm`, `xgboost`, …).
- **Feature ledger:** one wide row per candidate per data definition, recording its path through
  EDA, checks, decisions, selection and use in the model. It stores the statistics and the flags;
  `held / kept / excluded / verdict` are derived from the audit log at render time
  (`docs/components/feature_ledger.md`, D-134).
- **Per-run ledger:** Training's own ledger of one run, `ledger_run.parquet` in the run folder:
  one row per feature that entered selection, with each rule's outcome. It is the one record of
  automated drops (`docs/components/feature_ledger.md`, "The per-run part").
- **Key features:** the top features by EDA's ranking at both levels, skipping one strongly
  correlated with a feature already chosen, plus the person's `include` list. EDA deep-dives
  them (D-135; `docs/components/eda.md`).
- **Kinds:** `numeric`, `categorical` or `unsupported`, decided from the Spark schema and
  overridable by `features.kinds` (`docs/components/config.md`).
- **Unsupported column:** a date, timestamp, array, map, struct or binary column: automatically
  excluded like lineage, never a finding.
- **Feature signature:** a hash of the final features in the model's order, each with its kind,
  declared level order and monotone direction; a sign-off covers every run of the same data
  definition with the same signature, earlier ones included (`docs/components/model_bundle.md`).
- **Ordered / unordered categorical:** an ordered categorical is one named in `features.order`
  with its levels listed, encoded as its position in that list; every other categorical is
  unordered (`docs/components/model_bundle.md`, "The encoder").

## Config and guidance

- **Config / resolved config:** the config is the YAML file that holds a use case's intent
  (D-043). Its data part is frozen once the model input is saved, or at the first EDA run, and
  the rest of the data definition changes only by a new config (D-125). The **resolved config**
  is the config with the audit-log entries replayed: saved with every artifact and report, it
  reproduces a run and is what the resolved-input hash covers (D-125; `docs/components/config.md`).
- **Housekeeping block:** the part of the resolved config that records the framework version,
  when it was resolved, the environment values used and the identities. The config hash
  excludes it (`docs/components/config.md` req. 2, D-088).
- **Environment file:** `conf/local/environment.yml` (gitignored), the one file of environment
  facts, such as Spark settings, roots, the entity, its physical sources and the collect budget.
  It is loaded beside the config, never merged into it, and sits outside every hash (D-130;
  `docs/components/environment.md`). `conf/base/` holds the committed use-case configs, the
  template and the environment file's example.
- **Profile:** in the synthetic data spec, a client tier (Private, Priority, Affluent, Mass)
  (`docs/components/test_harness.md`).
- **Automation level:** the config field `automation_level`, which sets every stage's defaults
  and how much of a run is decided by rules and how much by a person: `autonomous` and
  `assisted` in Phase 2, with `manual` (planned) to follow. Every level runs the same checks;
  what each decides at each decision point is D-132 (`docs/components/config.md`). Not a
  lifecycle tier.
- **Decision audit log:** the record of every decision taken after Target Factory, by a person
  or a rule; the config itself never changes. Entries are never changed or renumbered: a
  person's reason is rewritten in place (`update_reason`), and a tidy (`tidy_log`) removes the
  stage-written entries no longer needed after saving the whole log. Replaying the config plus its entries
  gives the **resolved config**, and the feature ledger is the log's per-feature part (D-125;
  `docs/components/config.md`).
- **Revert:** the audit-log operation that goes back to the state after an earlier entry; the
  undone entries stay in the log as the trail (D-125; `docs/components/config.md`).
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

- **Target Factory:** the optional stage that builds targets (`docs/components/target_factory.md`).
- **Notebook mode / config mode:** Target Factory's two ways of running one spec: build, inspect
  and save the model input that later stages read, or hand the result to the next stage in memory
  with the spec's hash recorded (`docs/components/target_factory.md`, D-131).
- **EDA:** computes: the snapshot in pandas, the window as Spark counts (D-135).
- **Feature Checks:** judges: it reads EDA's artifacts only and collects nothing (D-135).
- **Training**, **Evaluation**, **Inference**, **Monitoring**: the other stages, in run order
  with the lifecycle steps between Evaluation and Inference.
- **Due-diligence gate:** Training refuses to run unless EDA and Feature Checks artifacts exist for
  the same data-definition hash; the `autonomous` level runs them first (`CLAUDE.md` §4.13, D-031).
- **Modelling path:** `automl` (FLAML, the only path in Phase 2) or `predefined` (a named model
  family tuned with Optuna; later, D-020).
- **Trial:** one model configuration the search fits and scores on the client folds; the search
  spends a trial budget per family (D-140).
- **Model interface:** the small `fit` / `predict` / `describe` contract every model family
  follows: plain functions per family in Phase 2, written so a `Protocol` can wrap them unchanged
  once the predefined path exists (D-100), which is why the shape is fixed now.
- **Trade-off chart** (planned): tuning trials plotted as in-time metric against train–test gap,
  weighing train and test metrics, never validation (D-083).
- **Margin:** the model's raw output before any calibration (the log-odds for a binary
  objective); every family's `predict` returns it (D-037).
- **Out-of-fold:** a train row's prediction from a fold model that was fitted without that row's
  client; the calibration, importance pruning and the search metric read them, never the final
  model's own predictions on train (D-094).
- **Fold models:** the K models of one configuration, each fitted on K − 1 client folds of the
  first dealing and scoring the fold it did not see; they give every out-of-fold number and are
  discarded (`docs/components/training.md`).
- **Drop and refit:** the rise of the kept model's out-of-fold loss when its fold models are
  refitted without one unit of features, a redundancy cluster or a family of features: what the
  other features cannot replace. Evidence for a person, drawn in Evaluation's importance view
  (`docs/components/training.md`, "Drop and refit").
- **Fold dealing:** how the dataset assigns train clients to the client folds: whole clients per
  fold, with the converting clients dealt in turn so that the folds' converting-client counts
  differ by at most one (`docs/components/dataset.md`, "Client folds").
- **Client fold:** one of the K groups the train clients are dealt to, held in the column
  `cv_fold`; every row of a client takes its fold, and every cross-validation inside train runs
  on them (D-106; `docs/components/dataset.md`, "Client folds").
- **Calibration (prior shift):** a log-odds offset that undoes the class-balance change caused by
  sampling, computed from the true rate and the effective (weighted) training rate, so it is zero
  when the balance is unchanged (D-117). **Calibration step:** a general calibration, Platt on
  the margin or beta, fitted on out-of-fold predictions inside train (D-049;
  `docs/components/model_bundle.md`, "The calibration and the output columns").
- **Beta calibration:** the second binary calibration method: `sigmoid(a · ln(p) − b · ln(1 − p)
  + c)` of the uncalibrated probability `p` (`docs/components/model_bundle.md`, "The calibration").
- **Mean correction (level factor):** the regression calibration for the log-link objectives: the
  total observed over the total predicted, out of fold, stored with its client-bootstrap interval
  (D-049).
- **Score / raw score:** `score_raw` is the uncalibrated prediction (`sigmoid(margin)` for binary);
  `score` is the calibrated one with the prior-shift offset applied. Both tasks use these two
  columns and `margin` (`docs/components/model_bundle.md`).
- **Refit:** one more fit of the same recipe, linked to its evaluated parent
  (the link is M3's) (D-052). In Phase 2 it is the production retrain on the same data definition; refits
  on moved or extended data come later (`docs/components/lifecycle.md`).
- **Per-task spec:** the plain dict, one entry per task, that holds every task-specific hook
  (target builder, ranking statistic, metrics, baselines, calibration, output columns…) (D-050).
- **Window ablation:** the same config trained on windows of different lengths; the choice between
  them weighs train and test metrics, and the validation period is reported, never chosen on
  (D-083).
- **Experiment sweep / variant:** a sweep runs one config several times with a single field changed
  (e.g. the observation window); each run is a variant. A sweep that picks a variant picks on
  train and test metrics, weighted; the validation period is reported, never chosen on (D-083).

## Lifecycle

- **Local / registered / production:** the three model tiers. The local tier lives in the
  workspace, the registered tier in the shared root (`docs/components/environment.md`).
- **Workspace:** the data scientist's notebook machine inside the bank, on which Spark runs with a
  local master; the local tier (the stage artifacts and the runs) lives on its disk, `roots.data`.
  On a laptop, the laptop (`docs/components/environment.md`).
- **Shared root:** the root (`roots.shared`) that holds the registered tier and the scores, so
  sessions and use cases can read each other's versions (`docs/components/environment.md`).
- **Sandpit:** everywhere a data scientist may write: the workspace and the shared root. What is
  promoted to production is never pickle (D-051, D-142).
- **Transport:** the functions that read, write, list, copy, rename and remove files through the
  Hadoop file library the Spark session holds, on the workspace's disk and on HDFS alike; no
  `hdfs dfs` command is called (`docs/components/environment.md`, D-144).
- **Driver mode:** scoring on the session's driver in chunks, the default
  (`spark.python_on: driver`), so no Python runs on Spark's workers; `executors` scores inside
  Spark, with equal scores (`docs/components/environment.md`, D-144).
- **Register:** local → registered, producing an immutable, hashed version of a use case. A
  registered model is any model a person has defended (the feature sign-off, D-031) and wants to
  keep; `promote` picks the production candidate among them (D-033).
- **Promote:** choosing a registered version for production. The approved PR is the promotion
  sign-off, and promotion builds the verified deployment bundle.
- **Deploy:** the change-request process moves the promoted bundle to production paths and records
  it. By default production then retrains the recipe on the same data definition before it scores;
  deploying the fitted model without a retrain is also allowed (D-033, D-052). A data scientist's
  session never deploys.
- **Production retrain check:** the check a production retrain passes against its evaluated
  parent before it scores, within tolerances declared in the config and never on the validation
  period; a failure keeps the current production model (D-052; `docs/components/lifecycle.md`).
- **CR (change request):** the process for production changes: pre-agreed windows, platform and
  security approval.
- **Model version:** one registered model of a use case, `v001`, numbered per use case and never
  given again (`docs/components/lifecycle.md`, D-142); what a production retrain records is open
  (OD-27).
- **Run / run number / `run_id`:** one Training call and its Evaluation, in one run folder,
  `<use_case>/06_models/r007/`. The `run_id` is the run number, `r` and at least three digits,
  running per use case and not given again while its run is on disk, registered or named in
  the audit log (D-088, D-139;
  `docs/components/model_bundle.md`).
- **`run.json`:** the run's identity record, written first and never rewritten
  (`docs/components/model_bundle.md`).
- **`analysis/` copy:** the run's own copy of what Training read from EDA and Feature Checks, so
  an EDA rerun never changes what the run shows (`docs/components/training.md`, "What Training
  writes").
- **Run comparison:** `compare_runs`: two runs' metrics side by side on the rows both scored, with
  each difference and its interval on the test split only; validation is shown, never compared
  (`docs/components/evaluation.md`).
- **Resolved-input hash / `hash_version`:** the resolved-input hash is the hash of a run's config
  plus its audit-log entries, resolved (D-125). Every hash is computed on the migrated canonical
  form and stored with a `hash_version` (D-088; `docs/components/config.md`, "Across releases").
  **Model hash:** one SHA-256 over the model file and `bundle.json`, which every loader
  recomputes (D-094, D-139; `docs/components/model_bundle.md`, "The hashes").
- **Recipe / `recipe_hash` (recipe hash):** what a model is a fit of: the task, family,
  parameters, final features, encoder, the specs the fit follows and the data-definition hash;
  not the fitted numbers (`docs/components/model_bundle.md`, "The hashes"). A [refit](#stages-and-modelling)
  is one more fit of the same recipe.
- **Code version:** the framework's own version, `framework_version`, recorded with every
  model, record and score row; no repository commit is stored, since a commit id from outside
  means nothing inside the bank (D-144 (f)).
- **Scoring batch / `scoring_batch_id`:** one use case's published scores from one Inference
  call, published whole or not at all. Its `scoring_batch_id` is the call's UTC time and the
  version that scored (`20261217T010203Z-v001`), so the batches of one call share its time
  (`docs/components/inference.md`, D-143).
- **Choosing the versions:** Inference's first step in a call: the use cases the call names
  (or a stored call's), each one's version and how it was chosen, and every refusal named
  before anything is scored; printed under `To score:` (`docs/components/inference.md`).
- **Bundle manifest:** the model bundle's `manifest.json`, holding `model_hash`, `recipe_hash`,
  the feature signature and the config's identities; it names no run, since the bundle travels
  into a registered version (`docs/components/model_bundle.md`).
- **The batch's record** (`_batch.json`): what links a scoring batch to the version that
  produced it (`docs/components/inference.md`).
- **Reinference** (`from_batch`): the use cases and versions of a stored call, named by its time
  or any of its batch ids, scored again as new batches, on its own period or another
  (`docs/components/inference.md` → Reinference).
- **Scores table (master layer):** the framework's own scores output: long format, fully traceable
  to version, model and config, shared by every pinned version (D-007). **Consumable tables** in a
  consumer platform's format are built from it outside the framework (D-016).
- **Exit point:** an output another team builds on: the scores table and the batch's record, the model
  bundle, registry records, monitoring tables, the model card. Their shapes come close to final
  before their contents deepen (D-022).
- **Model card:** the generated, versioned record of a model's facts: `model_card.json`, written
  by Evaluation from the run folder and its tables, rendered as `model_card.html` (tables only) and as the one-page card,
  `model_card_page.html`; a registered version holds its own copy, with the sign-off and the
  registration filled (`docs/components/reporting.md`).
- **Model bundle:** the saved model a run produces (encoder, model, calibration): the library's
  native model file, `bundle.json` and `manifest.json`, in versioned formats (D-051); never a
  pickle (`docs/components/model_bundle.md`).
- **Drift reference:** the feature and score distributions written by Evaluation per run, on the
  true population, that monitoring compares against (D-054): three tables in `evaluation/tables/`,
  copied into a registered version's `drift_reference/` (`docs/components/monitoring.md`).
- **Framework pin:** the framework version a use case runs with. Its models are scored with it, and
  the use case upgrades it at its own pace (D-047).
- **Base image:** the internal devcontainer image the package ships in, through Nexus. Images are
  supported for a year, and the image a use case starts on sets its default framework version,
  which the use case pins and may raise within the image's year (D-024, D-047).
- **Registry tables:** the registered-models and production-models tables that people query.
- **Registry events / `production.json`** (planned): the append-only lifecycle records the
  registry tables derive from, and the one small file per model key that every pinned version
  reads to find the production model (D-111; `docs/components/lifecycle.md`).
- **Model inventory** (planned): the overview of every model across use cases and entities
  (design open, OD-14).

## Reports and evaluation

- **Report:** a self-contained HTML artifact. EDA, Feature Checks, the model results (Evaluation)
  and Monitoring write one each, plus the model card; the other stages write artifacts only (D-036).
- **Core / extended views:** views every model family must render / views rendered where compatible.
- **View slot:** a place in a report filled by the first compatible method (e.g. feature effects).
- **Compatibility table:** maps view × task → the view function or "Not available: reason", decided
  before anything runs (`VIEWS` in `evaluation/views/report.py`, `docs/components/evaluation.md`).
- **Stratum / strata:** a stratum is one of the configured stratification variables
  (`strata.variables`), which EDA, Evaluation and Monitoring share; Evaluation reports every
  metric per stratum level (D-038; `docs/components/evaluation.md`, "Strata"). Not a segment: a
  segment is a client group, which a stratum's levels may describe.
- **Stratified metrics:** every metric overall and per level of the configured variables.
- **Slice:** a top share or a list size of a ranking at which metrics are read
  (`evaluation.slices`). EDA reads each key feature alone at the slices, as a view, never a
  baseline (`docs/components/eda.md`).
- **Capture:** the share of the positives, or of the total amount, that falls inside a slice; a
  random list captures the slice's own share.
- **Baselines:** what the model is compared with (`decision.baselines`), such as the population
  base rate or the best single feature (`docs/components/config.md`).
- **Explanation sample:** the seeded sample of test rows, with their raw feature values and
  scores, that Evaluation collects for the contribution, importance and effect views
  (`docs/components/evaluation.md`). Training writes its own of train rows for the sign-off view
  (`docs/components/training.md`).
- **Permutation sample:** the larger seeded sample of test rows that permutation importance runs
  on; the explanation sample is drawn from its first rows (`docs/components/evaluation.md`, "The
  explanation tables").
- **Headline:** the pooled metric a part (test, validation) is read by first: `decision.metric`
  with the AUC (regression: the concordance) beside it, each with its interval
  (`docs/components/evaluation.md`, "Metrics").
- **Score cells:** the one aggregate of a scorer's scores that every Evaluation metric reads:
  sums per part, period, score bin and target bin, summed in Spark from the scores table; only
  they reach the driver (`docs/components/evaluation.md`, "Score cells").
- **Client bootstrap:** Evaluation's intervals: each client carries one Poisson weight per
  replicate, so a client's rows move together, and the interval is the middle share of the metric
  over the replicates (D-141 (c); `docs/components/evaluation.md`).
- **Row loss:** the loss of one row, whose mean is a metric: the log loss, or the Tweedie or
  Poisson deviance (`docs/components/evaluation.md`).
- **Effects table:** per feature and EDA group, the model's mean contribution on the explanation
  sample beside EDA's lift for the same group; it draws the model results report's effects view
  (`docs/components/evaluation.md`).
- **Model results report:** `evaluation/report.html`, Evaluation's report, with no pass or fail
  line; its views are `docs/components/reporting.md`'s and counted in
  `docs/components/evaluation.md`.
- **Lift:** a group's rate (or mean) divided by the base, the snapshot's base rate or mean; 1 is
  the base, 2 twice it. Not available when the base is not positive (`docs/components/eda.md`).
- **Concordance:** the one ranking statistic on one scale for both tasks: Somers' D of the
  feature with respect to the target, rescaled to [0.5, 1] after the direction is taken out. For
  a 0/1 target it is the univariate AUC (D-135; `docs/components/eda.md`, "The statistics").
- **Best-order concordance:** `concordance_best_order`: the concordance with the bins ordered by
  their shrunk target rate instead of by value, so it also sees a non-monotone relationship; a
  feature whose best order beats its value order by a set margin is marked `non_monotone` (D-135;
  `docs/components/eda.md`, "The statistics").
- **Null concordance:** the concordance of the null indicator against the target:
  `nulls_informative` from 0.55, `missingness_leak` from 0.70.
- **Null set:** features whose labelled null counts match in every window period and target bin,
  in practice the same null rows; `nulls_informative` names it in its detail
  (`docs/components/feature_checks.md`).
- **Cohen's h / Cohen's d:** effect sizes: h compares two rates on the arcsine-square-root scale,
  d two means over their pooled standard deviation. `rare_value_leak` reads h (binary) or d
  (regression) through the per-task spec (D-050; `docs/components/feature_checks.md`).
- **PSI:** the population stability index, with one definition: a null bin and the Lewis bands
  0.10 / 0.25 as labels, not tests (D-135; `docs/components/feature_checks.md`, "`stability`").
- **Shrunk level encoding:** a categorical's levels scored by their target rate shrunk towards the
  base rate, fitted on the pooled window (D-135; `docs/components/eda.md`, "The statistics").

## Process

- **Crunch:** the 2–3 week prototype (`legacy/propensity_crunch/`). **Phase 2:** the current
  build-out (`docs/context/project.md`).
- **Depth levels:** full · deep · thin · stub (definitions in `docs/roadmap.md`).
- **Walking skeleton:** every stage built thin end to end before any is deepened.
- **Deepening round:** a milestone after the walking skeleton that takes chosen components from
  thin towards deep: M3 and M4, the 1.0 build-out (`docs/roadmap.md`).
- **Pre-release / release 1.0:** the pre-release is 0.x moved into the bank's internal repo
  after M2.4: a trial, not an official release and not production, on which the crunch's use
  cases are redone and a few data scientists give feedback; it promises nothing (D-007 (c)).
  Release 1.0 meets Phase 2's definition of done and is the first change request (D-021, D-022).
- **Run-through:** the end-to-end pass a user would make, before the pre-release moves into the
  bank and before release 1.0; fixes only (D-022).
- **Oracle:** the hidden per-row truth beside the synthetic mart: each client's hidden traits and
  the true chance behind every event. A model that clearly beats the oracle's AUC is leaking
  (D-100 (e), `docs/components/test_harness.md`).
- **Trap column / control (column) / natural control:** synthetic-data terms (D-064;
  `docs/components/test_harness.md`, "Trap summary"). A **trap column** is added to the synthetic
  mart only to test the framework, and a trap is what a check must raise; a **control** is a
  column close to a check's threshold on the safe side, which that check must leave alone; a
  **natural control** is a real column whose realistic behaviour already makes it a control.
- **Major step:** a new component, config section, public function or dependency, or a redesign the
  user flags. It starts with research and a holistic review (`CLAUDE.md` §1).
- **D-nnn / OD-nn / T-nn:** identifiers for a decision (`docs/decisions.md`), an open decision
  (`docs/roadmap.md`) and a trap (`docs/context/lessons.md`).
- **Bank parity:** matching the internal environment's versions and behaviour. **One-way code
  flow:** code goes into the bank; nothing comes out.
- **Worknotes:** committed notes in `worknotes/`, written for the EDS and the LDS: the sync
  page (what to review, shared open questions), the verbose log, and per-topic chat handovers.

## Retired names

| Retired name | Current term |
|---|---|
| Frozen config | Resolved config |
| Row budget | Collect budget |
| Profile (the config field) | Automation level |
| `quick` / `standard` | `autonomous` / `assisted` |
| Base / local config, and their merge | Config, with the environment file beside it, never merged |
| Validation month | Validation period |
| Data Creation (crunch name) | Target Factory |
| Tracking | Monitoring |
