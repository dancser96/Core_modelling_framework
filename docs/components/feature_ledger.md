# Feature ledger
**Status:** built (2026-12-22) · **Legacy:** none (the crunch had only `features_include` / `features_exclude`)
**Related:** [EDA](eda.md) · [feature checks](feature_checks.md) (the hold-out rule) ·
[audit log](audit_log.md) (the decisions) · [training](training.md) · [evaluation](evaluation.md) ·
[model bundle](model_bundle.md) (the run folder) · [lifecycle](lifecycle.md) ·
[environment](environment.md) (the local tier) · [reporting](reporting.md) · D-030, D-031, D-043,
D-125, D-134, D-135, D-136, D-137, D-139, D-140, D-144

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
The feature ledger is **one wide table per data definition, one row per candidate**. It answers,
for each candidate, what we started with, what each stage found and what a person decided. **It
decides nothing**: the statistics come from EDA's tables, the flags from Feature Checks, the
decisions from the [audit log](audit_log.md) (D-125).

- **Where:** `<root>/<use_case>/04_feature/<data-definition hash>/ledger.parquet` plus its sidecar
  `_ledger.json`, beside the `eda/`, `feature_checks/` and `decisions/` folders (D-136). It is an
  artifact of the local tier, on the workspace's disk; what is published from there is
  [environment](environment.md)'s (D-144).
- **Who writes:** EDA creates it (identity and EDA statistics); Feature Checks appends its columns.
  No stage rewrites another's columns.
- **Derived when read, never stored:** `held`, `kept`, `excluded` and `verdict`, from the resolved
  config (the config with the audit log and Feature Checks' findings applied), so they can never
  go stale.
- **Who reads:** both reports, the notebooks (`StageResult.ledger`), Training (its feature set
  comes from `resolve_features`), the sign-off view and the model card.
- **The per-run part** is a separate file per training run,
  `<use_case>/06_models/r007/ledger_run.parquet`: one row per feature that entered selection, with
  each rule's outcome, its use in the model, importance, direction, the encoder's shares and the
  declared constraint. Training writes it once; it is the one record of automated drops.

## Level 2: How it fits together

### Relationships
- **EDA creates** the ledger for a data definition: one row per candidate with its identity
  columns and the ranking statistics ([EDA](eda.md) owns the statistics).
- **Feature Checks appends** the flags and notes it raised and the statistics behind them
  ([feature checks](feature_checks.md) owns the steps, the findings and the hold-out rule).
- **The decisions are joined in when the ledger is read:** a person's `keep`, `exclude` and
  `include` from the audit log, the held features from Feature Checks' stored findings (D-125,
  D-134).
- **Training's per-run part** is its own file in the run folder, joined on `feature`, so two
  training runs on one data definition share the ledger and never rewrite it. Evaluation keeps its
  own per-feature numbers in a table under `evaluation/`.
- **The reports and the model card render it:** the EDA report's appendix shows the identity and
  EDA columns; the Feature Checks report's core shows the columns with the decisions; the card
  states how many features are held. The sign-off view, the model results report and the card
  read the per-run part beside the run's own copy of the ledger rows ([reporting](reporting.md)).

### The file through a run and a rerun
1. EDA resolves the candidates, finds the lineage and unsupported columns, decides the kinds,
   creates the ledger and adds its ranking columns.
2. EDA saves it **before** it writes its `eda/` folder, so `eda.json` is the commit marker: a
   crash in between leaves a new ledger beside the old `eda.json`, which a reader refuses by its
   run token. An EDA run starts from a fresh ledger, so **an EDA rerun removes Feature Checks'
   columns** (and the `feature_checks/` folder).
3. Feature Checks reads `eda/` and the ledger, refusing another data definition or a ledger from
   another EDA run, runs its steps and adds its columns, a skipped step's as null. Its rerun
   replaces its own columns.
4. Feature Checks renders its report, saves the ledger with the EDA run's token and its own, then
   writes its folder last.
5. A report, a notebook or Training reads the ledger with `read_ledger`, then calls
   `render_decisions` (the view) or `resolve_features` (the feature set).

A held feature whose column has since left the source does not stop a new EDA run: the held names
are Feature Checks' findings, not a person's, and the rerun of EDA and Feature Checks renews them.
A name in `features.excluded` or `features.kept` that the panel lacks is refused.

### Functions in brief
- `ledger.py`: builds the table (`create_ledger`, `add_columns`), the artifact (`save_ledger`,
  `read_ledger`) and what is derived from it (`read_candidates`, `cluster_members`,
  `render_decisions`, `resolve_features`).
- `training/records/ledger_run.py`: builds, checks and saves the per-run part; `run_artifacts.py`
  reads it back.

### How it is checked
- The derived columns and the feature set on hand-built resolved configs; the refusals of the
  reader and the writers; the parquet round trip of the list, nullable and boolean columns
  (`tests/test_ledger.py`).
- The per-run part's columns, outcomes and warnings (`tests/test_ledger_run.py`).
- Which flags are open, given the findings and the log (`tests/test_audit_log.py`).

## Level 3: Details

### Requirements and design constraints
1. **One row per candidate per data definition**, keyed by `feature`. The candidates are the
   config's candidate list resolved against the input's columns; lineage and unsupported columns
   keep a row (identity columns only, statistics null).
2. **It decides nothing.** No ledger function writes an audit-log entry or changes the candidates.
3. **Versioned per `CLAUDE.md` §2.** `_ledger.json` carries `ledger_schema_version`, read before
   the parquet; another version is refused and EDA reruns (from 1.0 an older one is migrated).
   Columns are only added within a major version (D-007); in 0.x a column a reader needs bumps the
   version, everything else changes in place (D-136). From 1.0, readers keep or drop a column they
   do not know instead of refusing it, so a ledger written by a later patch still reads.
4. **Stages append, never rewrite.** A stage's rerun replaces only its own columns; an EDA rerun
   starts a new ledger.
5. **Derived columns are never stored:** they exist only in `render_decisions`' output.
6. **The per-run part is separate:** Training never writes to the ledger file, and nothing
   rewrites the per-run file.
7. **Task-agnostic column names:** `concordance`, never AUC (for a binary task it equals the AUC
   of the binned feature); no column assumes a 0/1 target.
8. **The ledger computes no statistic:** every number is copied from EDA's or Feature Checks'
   tables (D-135).
9. **Labels.** The EDA and Feature Checks columns are computed on every eligible client, labels
   included (D-030). Training recomputes every label-using statistic it decides on, on the train
   split ([training](training.md)). Its rules read only the identity columns and the label-free
   `cluster` from here; EDA's `direction` and `non_monotone` reach the per-run part for display and
   the wrong-sign warning only.

### Columns
Types are pandas / parquet types; "list" is a parquet list column. Every statistic's definition,
period set and support rule is [EDA](eda.md)'s or [feature checks](feature_checks.md)'s. A column
with a `_window` twin holds the snapshot's value; the twin holds the window's.

| Group | Column | Type | Meaning |
|---|---|---|---|
| Identity | `feature` | str | the candidate column's name (the key) |
| Identity | `kind` | str | `numeric`, `categorical` or `unsupported`, after `features.kinds` overrides; null for a lineage column EDA did not read |
| Identity | `source` | str | the source the column comes from; null possible for the lineage column of an upstream target only |
| Identity | `lineage` | bool | a target-lineage column, excluded automatically |
| Identity | `unsupported` | bool | an unsupported type, excluded automatically |
| EDA | `levels` | int | distinct non-null values on the snapshot's eligible rows, before the level cap |
| EDA | `concordance`, `concordance_se` | float | the snapshot's concordance with the target and its standard error; a categorical's is cross-fitted and may read below 0.5 |
| EDA | `direction` | str | `+`, `-`, or null below 0.5 + 2 SE; a categorical's is `+` or null |
| EDA | `concordance_best_order` | float | the concordance with the bins ordered by their shrunk target rate; the ranking uses it only for `non_monotone` features |
| EDA | `non_monotone` | bool | the best order beats the value order by more than its noise margin |
| EDA | `concordance_window` | float | the concordance over the window periods pooled |
| EDA | `missing_share`, `missing_share_window` | float | the null share |
| EDA | `null_concordance`, `null_concordance_window` | float | the null indicator's concordance |
| EDA | `zero_share`, `zero_share_window` | float | the share of zeros among the values |
| EDA | `dominant_share`, `dominant_share_window` | float | the most frequent value's share, null counted as a value |
| EDA | `rank` | int | the position by the ranking value |
| EDA | `key_feature` | str | `top_n`, `listed` (the person's `include` list) or empty |
| EDA | `represented_by` | str | the key feature it was skipped for |
| Checks | `flags`, `notes` | list[str] | what the latest run raised on the feature, open or settled, as `step.finding` in the finding table's order; empty when none |
| Checks | `lagged_concordance` | float | the concordance of the value lagged one period |
| Checks | `signal_kept` | float | the share of the signal (concordance − 0.5) kept when lagged |
| Checks | `constant_share` | float | the share of clients whose value never changes in the window |
| Checks | `concordance_range` | float | the range of the per-period concordances |
| Checks | `heterogeneity_p` | float | Cochran's Q p-value across the window periods |
| Checks | `psi_window` | float | PSI between the window's first and last period |
| Checks | `psi_latest` | float | PSI between the window's last period and the latest period |
| Checks | `new_level_share` | float | the latest period's share of levels unseen in the window |
| Checks | `cluster` | Int64 | the redundancy cluster's number (null when alone) |
| Checks | `explained_by_others` | float | the R² on ranks from the cluster's other numeric members; null when not available |
| Derived | `held` | bool | an open flag holds it out of training |
| Derived | `kept` | list[int] | the numbers of the `keep` entries in force for it |
| Derived | `excluded` | Int64 | the number of the `exclude` entry in force, null when none |
| Derived | `verdict` | str | `auto_excluded`, else `excluded`, else `held`, else `kept`, else `pass` |

Feature Checks writes every one of its columns on every run, a skipped step's as null, so readers
always find the column set. The features a feature is correlated with are not a column: they stand
in the `detail` of Feature Checks' pair findings.

### Decisions and the feature set
Which flag is open, what settles it and what that does is the
[hold-out](feature_checks.md#flags-act-the-hold-out), owned by feature checks. The ledger applies
the result:
- **`auto_excluded`** covers the lineage, the unsupported columns and the **declared baseline
  columns**: a column `decision.baselines` names as `previous_model` or `historic_predicted_rate`
  is what the model is judged against, never one of its features. It stays a candidate that EDA
  and Feature Checks show, and is never `held`; `features.held` still lists it while a flag is
  open on it, so declaring a baseline orphans no trained run.
- **Training's feature set** (`resolve_features`) = candidates − lineage − unsupported − declared
  baseline columns − excluded − held. Training's automated drops come off that; a feature with a
  `keep` is never dropped automatically.
- **Automated decisions** are recorded in the per-run part with the rule that made them, never as
  audit-log entries; the config holds only the rule (D-043).
- The model bundle freezes the final list; the feature signature a sign-off covers is
  [model bundle](model_bundle.md)'s.

### The artifact
- `ledger.parquet`: the stored columns above.
- `_ledger.json`: `ledger_schema_version` (3), the framework version, when, the
  `data_definition_hash` and `runs`, `{stage: run_token}` for each stage whose columns the file
  holds: `eda` after EDA, `eda` and `feature_checks` after Feature Checks. Each token is the
  `run_token` in that stage's json.
- Both files are written under temporary names and renamed, the sidecar first: a crash between the
  two renames leaves the new run's tokens beside the old table, which a reader refuses. A reader
  passes the tokens of the stage jsons it read: Feature Checks EDA's, Training both.
- `read_ledger` refuses a missing ledger ("run EDA first"), a damaged sidecar, another schema
  version, a ledger written for another data definition, and one from another run of a stage,
  naming the stage to rerun.

### The per-run part
`<use_case>/06_models/r007/ledger_run.parquet` with its sidecar `_ledger_run.json`, in the
[run folder](model_bundle.md).
1. **One row per feature that entered selection**, keyed by `feature` and joined to the run's own
   copy of the ledger rows (`analysis/`). Held and excluded features have no row here; the sign-off
   view lists them.
2. **Written once by Training,** after the bundle and before `training/` (D-139): the parquet,
   then the sidecar. The sidecar is what the reader looks for, so a crash between the two leaves
   no readable ledger.
3. **The one record of automated drops:** no audit-log entry repeats them (D-125).
4. **Evaluation never rewrites it.** The test contribution shares and the unseen and null shares
   on test and validation are its own table, joined when the report is drawn
   ([evaluation](evaluation.md)).
5. **The sidecar** holds `ledger_run_schema_version` (6), `framework_version`, `written_at`,
   `run_id` and `data_definition_hash`; the EDA and Feature Checks run tokens are `run.json`'s.
   Another version is refused.

| Group | Column | Type | Meaning |
|---|---|---|---|
| Identity | `feature` | str | the key |
| Selection | `selected` | bool | in the final list: no rule dropped it |
| Selection | `dropped_by` | str | `floor`, `cluster`, `prune` or `unused` (the order the rules run in); null when selected |
| Selection | `floor_value`, `floor_threshold`, `floor_outcome` | float, float, str | the train concordance (best order for a numeric the train split shows as non-monotone) against 0.5 + z · SE; a feature that passed on its null indicator shows that one's |
| Selection | `floor_cleared_by` | str | the statistic that cleared the floor: `concordance`, `concordance_best_order` or `null_concordance`; null when no statistic cleared it (the feature was dropped, or stayed as `protected`) or the floor did not run |
| Selection | `cluster_value`, `cluster_threshold`, `cluster_outcome` | float, float, str | the train concordance it was ranked on against the representative's |
| Selection | `prune_value`, `prune_threshold`, `prune_outcome` | float, float, str | the mean out-of-fold contribution share over the noise draws against the best noise column's; the hits that decided are in Training's `selection` table |
| Selection | `unused_value`, `unused_threshold`, `unused_outcome` | float, float, str | the gain share in the final-model fit that decided the feature, against 0 |
| Selection | `represents` | list[str] | the cluster members dropped in its favour; never a floor drop |
| Selection | `protected` | bool | a `keep` in force or a name in `training.selection.protect`: measured by every rule, dropped by none |
| Model | `in_model` | bool | used by the final model: at least one split, or gain above zero when `splits` is null |
| Model | `splits`, `gain_share` | int, float | the split count (null for CatBoost, which keeps none) and the share of the gain |
| Model | `contribution_share`, `contribution_rank` | float, int | the share of the mean absolute out-of-fold contribution on train clients, and its rank |
| Model | `direction_model` | str | the sign of the rank correlation between the feature's values and its out-of-fold contributions; null for an unordered categorical or a constant |
| Model | `direction_agrees` | bool | the model's direction against EDA's |
| Encoder | `levels_kept` | int | the levels the encoder kept (categoricals) |
| Encoder | `null_share`, `infinite_share`, `other_share` | float | on the train frame: nulls, values clipped to ±1e30, values coded `__other__` |
| Constraint | `monotone` | str | the declared constraint, `increasing` or `decreasing` |
| Constraint | `monotone_agrees` | bool | the declared sign against EDA: false when EDA's direction is the opposite or the feature is `non_monotone` (the wrong-sign warning) |
| Train | `train_concordance`, `train_sign` | float, int | the concordance on the train split and the raw sign of its direction (0 when unavailable), which Evaluation's single-feature baseline reads |

- An outcome is `passed`, `dropped` or `protected` (the rule would drop it; a `keep` or the
  `protect` list holds it). A rule switched off, or one after the rule that dropped the feature,
  leaves its columns null. The rules themselves are [training](training.md)'s.
- `direction_agrees` and `monotone_agrees` read EDA's direction for a numeric only: a
  categorical's comes from a target encoding and says nothing about its order. Both are null with
  nothing to compare.
- A final feature with `in_model` false stays in the bundle's list and changes no score; Training
  warns (`feature_without_split`). The `unused` rule leaves one only when it is protected or
  importance pruning is off.
- A final model without a split fails loud, since no feature would have a share; so does a feature
  the encoder, the train statistics or the feature ledger lack.

### Code map
- `ledger.py`: the column lists as plain data (`COLUMNS_BY_STAGE`) and the ledger's functions,
  among them `missing_analysis` (the stages not yet run on a data definition, which Training's
  gate refuses on). Written by EDA's and Feature Checks' stage functions.
- `training/records/ledger_run.py`: the per-run part (`build_run_ledger`, `save_run_ledger`,
  `ledger_warnings`); `run_artifacts.py`: `read_run_ledger` and the constants its readers share;
  `training/records/signoff.py`: the sign-off table that reads it.
- Reading order for review: `resolve_features` and `render_decisions` first (the hold-out lives
  there), then `add_columns`.

### Interface
- **Public:** `read_ledger(folder, data_definition_hash=None, expect=None)`, the saved ledger,
  read-only ([architecture](../architecture.md#public-api)). Otherwise the ledger is read through
  the reports, `StageResult.ledger` and the versioned artifact.
- `render_decisions` and `resolve_features` refuse a config that was only loaded, not resolved, and
  a decision that names no ledger row; `render_decisions` also refuses entries other than the ones
  the config was resolved from.

### Lessons from the crunch
None specific: the crunch had include and exclude lists only, which is why it could not say why a
feature was in or out.

## Open questions
- Whether features get readable labels in the reports (D-046).
