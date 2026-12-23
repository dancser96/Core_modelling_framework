# Feature Checks
**Status:** built (2026-12-22) · **Legacy:** `src/leakage.py`, `src/feature_stats.py` (`signal_persistence`), `notebooks/Feature_Checks.ipynb`
**Related:** [EDA](eda.md) (the artifacts it reads) · [feature ledger](feature_ledger.md) ·
[audit log](audit_log.md) (`keep`, `exclude`, `include`) · [training](training.md) ·
[target factory](target_factory.md) (lineage) · [dataset](dataset.md) · [config](config.md) (the
thresholds) · [reporting](reporting.md) · [lifecycle](lifecycle.md) (register) ·
[test harness](test_harness.md) (the traps) · [questions and answers](../guides/eda_fc_faq.md) ·
D-023, D-028, D-029, D-030, D-031, D-032, D-035, D-050, D-082, D-088, D-125, D-132, D-134, D-135,
D-136, D-137

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail. This doc owns the **hold-out rule** and the **finding table**; every other doc links
here for them.

## Level 1: Summary
**What it is.** The correctness and data-quality gate between the candidates and the model inputs
(D-028). It reads EDA's artifacts only (no Spark pass, no collect) and judges them in five steps,
in a fixed order: `quality`, `leakage`, `time_alignment`, `stability`, `redundancy`. Each step
returns **findings**: a **flag** ("should not enter a model as it is") or a **note** ("look at
this"). An open flag **holds the feature out of training at both automation levels** until a
person records `keep` or `exclude`; a note never affects training; nothing is dropped (D-134).

**In:** EDA's `eda.json`, its tables and the ledger, for one data-definition hash. **Out:** the
stored findings, which are the one source of what is held; the ledger's columns; the proposed
decisions; a report; a `StageResult`. It writes no audit-log entry: the log holds people's
decisions only.

**Key numbers**, the same at both levels. Flags: all null; constant; one value ≥ 99%; ≥ 95%
null; over 50 levels; concordance ≥ 0.80 (in bin or best order); null concordance ≥ 0.70;
beside a value on ≥ 90% of the filled rows, the other values' rate (mean) above its by Cohen's h
(d) ≥ 0.8; < half the signal kept when lagged; constant in ≥ 99% of clients with concordance
≥ 0.6; Cochran's p ≤ 0.01 with a range ≥ half the signal; PSI ≥ 0.25. Notes: ≥ 20% null and no
zeros; null concordance ≥ 0.55; PSI from 0.10 to below 0.25; new levels ≥ 1%; |association|
≥ 0.90. No check skips a feature for low support: a finding's detail says when its value is not
significant at its support.

**Run it:** `run_feature_checks(cfg, env, spark)`, `python -m core_modelling run <config>
--stages eda feature_checks` or notebook `03_feature_checks.ipynb`; settle flags with
`record_decision(..., keep=[...], findings=[...])` or `decide --keep … --findings …`.

## Level 2: How it fits together

### What drives what
- **EDA computes, Feature Checks judges.** Every number a step reads is an EDA ledger column, an
  EDA table or a function of EDA's cells computed with `statistics/`. Feature Checks bins, ranks
  and collects nothing itself, so its numbers and EDA's differ by data, never by method (D-135).
- **The config sets the thresholds:** one typed mapping per step under `feature_checks:`,
  identical at both levels (D-132). A step left out runs with its defaults; a step set to null is
  off.
- **The stored findings hold, the audit log settles.** `feature_checks.json` lists the features
  each finding was raised on; a person's `keep` or `exclude` in the [audit log](audit_log.md)
  settles them. Replaying the two gives `features.held` in the resolved config.
- **The ledger shows both:** the flags and notes the latest run raised, and the derived `held`,
  `kept`, `excluded` and `verdict` ([feature ledger](feature_ledger.md)).
- **Training leaves the held features out.** Its feature set is `resolve_features`'
  ([feature ledger](feature_ledger.md#decisions-and-the-feature-set)). Lineage and unsupported
  types are automatic exclusions, never findings; a column `decision.baselines` declares is left
  out too, and no decision is asked on it.
- **The two levels differ only in when the review happens** (D-132). `assisted` ends Feature
  Checks with the review of the proposed decisions; `autonomous` trains at once without the held
  features. Both reach the one feature sign-off after training (D-031).

### How one run flows
1. Resolve the config, check the column names it holds against the known candidates, and refuse a
   leftover folder of an interrupted write.
2. Read `eda/` and the ledger for the data-definition hash; refuse, naming EDA, on a missing
   artifact, changed EDA settings, a source moved in the environment file or a ledger from another
   EDA run.
3. Gather the steps' inputs: the read candidates, EDA's tables and the compared periods.
4. Run the five steps in their fixed order, a step set to null skipped, and stack their findings
   into one table.
5. Resolve the config again on this run's findings, which gives the held features; build the
   proposed decisions.
6. Add Feature Checks' columns to the ledger (a skipped step's as null), build the views and render
   the report. A failure up to here leaves everything as it was.
7. Write, in this order: the compared periods' list, the ledger, then `feature_checks/` through a
   temporary folder with `report.html` in it (`feature_checks.json` is the commit marker). Return
   the `StageResult`.

### Function structure
`src/core_modelling/feature_checks/`, one job per module: `findings.py` (the finding table as plain
data), `inputs.py` (what every step reads), `measures.py` (numbers from EDA's cells that EDA does
not store), `steps.py` (the five checks), `decisions.py` (the review's tables), `report.py` (the
views and their order) and `run.py` (`run_feature_checks`, which orchestrates only). The hold-out
itself is in `config/replay.py` (`open_flags`, `held_features`) and `ledger.py`
(`resolve_features`).

### How it is checked
- Each step on small hand-built cells, and the stage end to end on the `unit` preset, binary and
  regression (`tests/test_feature_checks_steps.py`, `tests/test_feature_checks.py`).
- The hold-out: which findings hold, what a `keep` settles, what a rerun releases
  (`tests/test_feature_checks_decisions.py`, `tests/test_audit_log.py`).
- The trap acceptance test (`tests/test_traps.py`): every synthetic trap raises its finding, and
  the controls and null controls raise none ([below](#trap-acceptance-test)).

## Level 3: Details

### Requirements and design constraints
1. **A gate, not a selector.** Correctness and data quality only (D-028); nothing here prunes by
   relevance.
2. **EDA's artifacts only.** No Spark pass, no collect, no binning (D-031, D-135).
3. **Five steps in a fixed order;** each is a function of the ledger and EDA's tables that returns
   findings and changes nothing else. All five set to null is refused: the checks wrap the engine
   (`CLAUDE.md` §4.5).
4. **Flags hold out, never remove** (`CLAUDE.md` §4.6, D-134): a held feature is still a ledger row
   and a candidate.
5. **Thresholds are the same at both levels** (D-132). Every threshold of a step that is on can be
   changed through the audit log. A step is turned on or off in the config file only: a `set` under
   a step set to null is refused, one already in the log included. An unknown parameter fails at
   load.
6. **Population** (`CLAUDE.md` §4.4, D-030): every eligible client of the window, labels included,
   before the client split; the person's decisions here have therefore seen test labels, which
   the model results report states. **Nothing reads the validation period.**
7. **Automatic exclusions are not findings:** target lineage and unsupported types never reach a
   step.
8. **Task-agnostic** (D-050): every task-specific choice (support, standard error, rare-value
   effect) comes from the per-task spec; the findings table has one shape for every task.
9. **Idempotent:** a rerun on unchanged data and config holds the same features.
10. **The report opens with what was chosen** (D-032): the thresholds per step, the steps that are
    off, the compared periods.

### The two automation levels and the review
- **`assisted`:** the stage ends in the flag review. Notebook 03 shows the proposed decisions
  grouped by finding with the calls that record them; the person keeps or excludes, then trains.
  This review is not the sign-off.
- **`autonomous`:** `run --stages training` first runs whichever of EDA and Feature Checks has no
  artifacts for the data definition, then trains at once without the held features. Stale artifacts
  are refused at both levels: rerun the stage the error names. That model is the conservative one,
  with fewer features; a person brings features back, never the other way round (D-031).
- **The feature sign-off** follows at both levels: one gate after training and before `register`,
  over the model's final list; an LLM never passes it. Rejecting a feature there is an `exclude`
  and a retrain.
- **At `register`,** three things here refuse the run: a final feature excluded after the sign-off
  in force; a final feature held by an `include` or a Feature Checks result written after it (a
  rerun counts, even when it raises the same flag); and a data definition without a Feature Checks
  result, which is what an EDA rerun leaves. An older exclusion or flag is named, not refused
  ([lifecycle](lifecycle.md)). Held features may stay held and undecided: forcing an entry for each
  would be rubber-stamping.

### Inputs: what EDA provides
All under `<use_case>/04_feature/<ddh>/` (D-136). The keys, columns and definitions are
[EDA](eda.md#interface)'s and the [feature ledger](feature_ledger.md#columns)'s.
- **`eda.json`:** the compared periods, `over_ceiling` (categoricals with more than 10,000 window
  levels), `clients` (which scale a support to effective clients) and the headline.
- **The ledger:** `kind`, `levels`, `concordance` (the clusters' order) and the `*_window` columns.
- **Tables:** `cells` (the window's, the latest period's and the lagged ones), `client_constant`,
  `correlation`, `concordance_per_period` and `ranking`, from which it takes `raw_sign_window` (the
  direction every lagged concordance is read in), `concordance_best_order_window` and
  `unavailable` (EDA's reason where a concordance does not exist).
- **Refused:** another `schema_version` or a missing table; a ledger without a read candidate; a
  read candidate without rows in `cells`, `client_constant`, `ranking` or
  `concordance_per_period`; a ledger whose EDA run token is not `eda.json`'s; changed EDA settings
  (the digest covers `features.kinds`, `strata`, `eda`, `time.validation_period`,
  `decision.type`, `decision.n` and `evaluation.slices`), naming the changed path; a source the
  environment file now maps elsewhere, naming it.
- An EDA run removes `feature_checks/` and its ledger columns, so a stale judgement cannot survive
  it.

### The finding table
Every finding is one row of `tables/findings`: `feature, step, finding, kind, value, threshold,
text, detail`. `finding` is the full name `<step>.<finding>`; `value` the statistic its condition
below names; `text` the finding's one sentence, which names no threshold; `detail` what the row
adds. The kinds and texts are plain data in `findings.py` (`FINDINGS`).
- **A finding's name is part of the audit-log format** (`CLAUDE.md` §2), since `keep` entries name
  it: a renamed finding opens again on the features kept under the old name.
- **What cannot be computed** is decided before computing (D-035) and goes to `tables/unavailable`
  with its reason; it is not a finding.
- "Window" means the window periods pooled. A concordance per period or lagged is read in the
  window's direction, so a flip reads below 0.5. How each statistic is computed:
  [EDA](eda.md#the-statistics).
- The defaults are below; the parameters' full paths are in the [table](#interface).

**Support never skips a check.** Every check computes on the support there is; a noisy flag holds
the feature and a person keeps it. A finding with a standard error ends its detail with `support n
effective <support name>, SE s`, then `; not significant at this support` unless its value is more
than 2 SE past its threshold. The support counts effective clients (a client labelled in several
periods counts about once), and the SE is taken **at the threshold**, not at the estimate, since an
SE at an estimate near 0 or 1 is tiny on any support:
- `too_strong`: the concordance's SE; read in best order it needs 4 SE, EDA's margin for the
  in-sample gain of ordering the bins by the data;
- `missingness_leak`, `nulls_informative`: the null indicator's own SE
  ([EDA](eda.md#the-statistics));
- `lagged_signal_drop`: the lagged SE at the value the threshold implies, 0.5 + `signal_kept_min` ·
  (`concordance_window` − 0.5), over `concordance_window` − 0.5;
- `rare_value_leak`: the effect's SE at its estimate, √(1/n₁ + 1/n₂) for h,
  √((n₁ + n₂)/(n₁n₂) + d²/(2(n₁ + n₂))) for d.
- **Known limits:** `signal_kept`'s SE leaves out the window concordance's own noise, so
  "significant" is slightly too easy there; Cohen's h's SE is about 20% small at tiny expected
  counts; the other `quality` findings, `client_constant`, the PSI findings, `new_levels` and the
  pairs state no SE; `concordance_unstable`'s p-value is its own test.

#### `quality`
The first four are exclusive, in this order: a feature gets the first that applies.
- **`all_null`** · flag. `missing_share_window` = 1.
- **`constant`** · flag. `dominant_share_window` = 1: one value only, null counted as a value (a
  1/null column is not constant: its null indicator carries its signal).
- **`high_missing`** · flag · `missing_share_max: 0.95`. `missing_share_window` at or above it.
- **`near_constant`** · flag · `dominant_share_max: 0.99`. `dominant_share_window` at or above it,
  null counted as a value. The detail is the minority's effect, as for `rare_value_leak`, since a
  99%-zero flag can carry real lift at low prevalence.
- **`high_cardinality`** · flag · `max_levels: 50`. A categorical with more distinct non-null levels
  on the snapshot. "Codes or free text? Held until a person confirms the levels are meaningful."
- **`nulls_may_be_zeros`** · note · `nulls_may_be_zeros: {missing_min: 0.2, zero_share_max:
  0.005}`. A numeric with `missing_share_window` ≥ 0.2 and a zero share among its values ≤ 0.005. "If
  a null means 0 here, fill it upstream; the framework never imputes" (D-029).
- **`nulls_informative`** · note · `nulls_informative_min: 0.55`. `null_concordance_window` from
  there up to `missingness_leak`'s bound (its default when `leakage` is off); the config refuses a
  minimum at or above that bound. "Keep the nulls as their own group; a family that imputes must
  impute outside the value range, never the median."
  - **Null sets:** noted features whose null counts agree in every current cell (every period and
    target bin, unlabelled and later periods included; in practice the same null rows) share a
    null set, numbered by size and named first in the detail. A shared null set often marks a
    population, such as the clients too new for a six-month roll-up: worth an eligibility filter
    or a model of its own.

#### `leakage`
- **`too_strong`** · flag · `concordance_max: 0.80`. The higher of `concordance_window` and
  `concordance_best_order_window` at or above it: a U-shaped leak is strong only in best order, and
  the detail then opens "best order; in bin order 0.xxx". "A single feature this strong is usually
  the target under another name or a consequence of it."
- **`missingness_leak`** · flag · `null_concordance_max: 0.70`. `null_concordance_window` at or above
  it. "Whether the value is filled predicts the target this strongly: ask how and when the field
  gets filled."
  - **Outside EDA's null-share range:** EDA reads the null concordance only for a missing share in
    [0.005, 0.995]. A field blanked when a client converts has a null share near the prevalence,
    and one filled only then a missing share near 1, so for a share above 0 and below 0.005, or
    above 0.995 and below 1, the step computes it from the cells and says so in the detail.
    `nulls_informative` stays on EDA's value.
  - Both null findings are "not available" without a labelled null and a labelled non-null row.
- **`rare_value_leak`** · flag · `rare_effect_max: 0.8`, `dominant_share_min: 0.90`. Over the filled
  window rows: one value (bin) holds at least 0.90 of them, and every other value pooled is the
  **minority**. The effect of the minority against the dominant value, signed so that a minority
  below never fires, is at or above 0.8, Cohen's "large" (0.2 small, 0.5 medium):
  - binary, **Cohen's h**, 2·asin√p₁ − 2·asin√p₂ on the two rates; it means the same at a 0.2%
    and a 5% base rate, where a ratio does not (0.002 → 0.01 reads 0.11, 0.05 → 0.25 reads 0.60);
  - regression, **Cohen's d**, the difference of the means over their pooled standard deviation.

  "Not available" for a side without labelled rows (for d, fewer than two, or no spread in the
  target). The detail names the minority's share, the dominant value, both rates (means) and the
  effect. "A code set after the outcome?"
- **Known limit:** the eligibility `define` columns and the modelling tags are not screened (T11):
  on the eligible rows every tag is 1.

#### `time_alignment`
Both flags look only at features with `concordance_window` ≥ `concordance_min: 0.6` (and above 0.5):
without signal there is nothing to lose or to stamp.
- **`lagged_signal_drop`** · flag · `signal_kept_min: 0.5`. `signal_kept` = (lagged concordance −
  0.5) / (`concordance_window` − 0.5) below it. The lagged concordance sets each row's value one
  period earlier against its current target, over the window's periods after the first, in the
  window's direction, so `signal_kept` may go negative. The detail gives the share of rows without a
  lagged value and says when the lagged value is more than 2 SE below 0.5 (a flip). "Its value may be
  stamped after the period." "Not available" for a one-period window, or where the lagged rows
  hold no events or one target value.
- **`client_constant`** · flag · `constant_clients_min: 0.99`. The share of clients (with at least two
  non-null values) whose value never changes at or above it. "A static attribute, or one date's
  value stamped onto every period." The counts cannot tell the two apart, only lineage can: one
  `keep` settles the static ones, an `exclude` the stamped one.
- **Known limits:**
  - the lagged value is read on the later periods, `concordance_window` on all of them, so a
    population that changes over the window shifts `signal_kept` slightly;
  - the 0.6 gate reads the concordance in bin order, where a U-shaped feature is about 0.5: a
    look-ahead of that shape is neither flagged nor listed as not available. Only `too_strong` reads
    the best order.

#### `stability`
- **`concordance_unstable`** · flag · `heterogeneity_p_max: 0.01`, `concordance_range_min: 0.5`,
  `concordance_range_floor: 0.05`. Over every window period with a concordance (EDA's
  `concordance_per_period`), it fires when both hold:
  - Cochran's Q across the periods has p ≤ 0.01 (weights 1/SE²; [EDA](eda.md#the-statistics)). A
    binary period's SE is taken at the window's concordance on the period's own rows, so a thin
    period whose value sits near 0 or 1 cannot dominate; a regression's is EDA's as stored;
  - the range of the per-period values is at least max(0.05, 0.5 × |`concordance_window` − 0.5|):
    the periods differ by half the signal, and never by less than the floor, so a feature with
    no signal needs a real swing.

  The detail gives the range, the periods tested and the thinnest period's support. "Not available"
  below two periods with a concordance. **Known limit:** the periods share clients, so Q, which
  assumes them independent, is conservative.
- **PSI in two tiers** · `psi_note_min: 0.10`, `psi_max: 0.25` (Monitoring's drift threshold). Each
  PSI raises a note from the first and a flag from the second, never both:
  - **`psi_window`** (note), **`psi_window_large`** (flag): the window's first against its last
    period. "The distribution moved while the model's data was collected."
  - **`psi_latest`** (note), **`psi_latest_large`** (flag): the window's last period against the
    latest period, whatever `eda.snapshot` says. "Production will score a different distribution."

  Moderate drift is Monitoring's concern, so it is a note: a flag at 0.10 would hold every trending
  legitimate feature out of an `autonomous` model.
- **`new_levels`** · note · `new_level_share_max: 0.01`. The latest period's share of rows in levels
  no window period had (null among them only when no window period had one) at or above it. "Not
  available: more than 10,000 window levels" for a categorical past that ceiling.
- **How PSI is computed:** a numeric on about ten groups merged from the expected period's bins,
  plus the null bin; a categorical on its levels, `__other__`, `__new__` and null. Each share is
  floored at 1e-4. The 0.10 / 0.25 bands are labels, not tests.

#### `redundancy`
- **`correlated_pair`** · note · `correlation_max: 0.90`. A numeric pair with |Spearman| at or above it
  on the snapshot, one row per member: its strongest association the value, its partners the detail.
- **`associated_pair`** · note · `association_max: 0.90`. A pair with a categorical member, by Cramér's
  V or η, the same way.
- **Clusters** (`tables/clusters`, one row per member): average linkage on 1 − |association|, cut at
  1 − `correlation_max`, members by snapshot concordance, each with its association with the first and
  `explained_by_others`, the R² on ranks from the cluster's other numeric members (a VIF without
  imputation). A pair that was not compared sits at distance 1. `explained_by_others` is "not
  available" for a categorical member, for a numeric member with no other numeric member in its
  cluster, when a pair among the cluster's numeric members was not compared, and when the pairwise
  correlations are inconsistent (T32).
- A note holds nothing. Where members measure the same thing, consider keeping the one easiest to
  explain and to keep filled; otherwise Training's selection picks among them, and a cluster's
  importances are read together at the sign-off.

### Nulls
The framework never fills a null (D-029). The null rules the findings rely on (N-numbers) are
[EDA](eda.md#nulls)'s.

### Flags act: the hold-out
- **Held.** A feature with an open flag is held: out of training at both levels, still a candidate,
  in the ledger, every report, Training's log, the sign-off view and the model card. For Training
  it acts as an excluded feature without a final decision: the model is built without it until a
  person keeps or excludes it.
- **The source is the stored findings.** The `findings` block of `feature_checks.json` lists, per
  finding of the steps that ran, its kind and features. A flag is **open** on a feature when the
  latest run raised it there, no `keep` in force names both the feature and that finding, and the
  feature is not excluded. A result of another `schema_version` is not read: it holds nothing and
  one printed line says to rerun Feature Checks. Training and `register` refuse without a result
  this version reads. So:
  - a finding no longer raised (a column fixed upstream, a threshold moved) releases its features
    at the next Feature Checks run, with no entry to close it;
  - a step set to null raises nothing and holds nothing, whatever an earlier run flagged; the
    report warns of it. Training warns, naming the steps;
  - the steps judge excluded features too, so an `include` finds a flag that is still raised and
    the feature is held again.
- **Settling a flag** ([audit log](audit_log.md)), one entry per group of features with one reason:
  - `keep`: the finding is accepted; the feature returns to the next training run and is protected
    from Training's automated drops. The entry names the findings it settles (by default every
    flag open on those features, which must then be the same on each), and each must be open when it
    is written, so a keep never settles in advance. A different finding raised later holds the
    feature again; the same finding with new values does not. A `keep` of an excluded feature is
    refused: include it first. With no flag open, a `keep` only protects the feature from those
    drops.
  - `exclude`: the feature is out of every later run.
  - `include`: reverses an `exclude`.
- **A new data definition** starts with an empty log. After EDA and Feature Checks have run on it,
  `decide <config> --copy-from <definition>` copies the excludes and keeps in force under the other
  one; a keep settles only the findings open here, and what is left out is printed with why
  ([audit log](audit_log.md)).
- **Proposed decisions** (`tables/proposed_decisions`): one row per open flag finding with its
  features, this run's values, the threshold, the text and two calls to copy, the verb left to
  the person. A call takes any subset of the features. A feature in two rows is marked "(in another
  row too)": keeping it in one settles only that finding, while an `exclude` settles all, after
  which it is dropped from the other calls, which are refused while they name it. The calls'
  placeholder reason `<why>` is refused too.
- **Held features** (a view, not a table) come in two groups, both held alike: "Look at these", with a
  flag to look into in the data, and "Nothing to decide unless you disagree", where every open flag
  states a plain fact about the column (`all_null`, `constant`, `high_missing`, `near_constant`).

### The compared periods
- **Which:** every window period, the gap periods between the window and the validation period, and
  the latest period the data holds after the validation period, or after the window when
  `time.validation_period` is null; never the validation period
  ([EDA](eda.md#the-snapshot-and-the-compared-periods)). With a null validation period that latest
  period is recorded as compared, so it can no longer become this data definition's validation
  period. Outside the window there are no labels. Without a latest period, `psi_latest`, `psi_latest_large` and `new_levels` are "not
  available: no period after the validation period or, without one, the window".
- **The record:** each run adds its compared periods to `compared_periods.json`, beside the data
  definition's `definition.json`; it is written by Feature Checks and by `copy_decisions`; it only
  grows, and no `revert` shortens it: a period whose drift was looked at can never become the
  validation period (D-088; the refusal is [audit log](audit_log.md)'s).

### The report
Standalone, beside its artifacts (`feature_checks/report.html`); the writer and the chart rules are
[reporting](reporting.md)'s. A step that is off reads "Not run: the step is set to null in
feature_checks."; what cannot be shown reads "Not available: <reason>" (D-035).
1. **Summary:** the choices (the level, the task, the periods, each step's thresholds, the steps
   that are off, the hashes); how to read; EDA's headline; the warnings (the steps that are off, and
   always the all-client one, D-030); "Flags and notes", a flag's features named and a note's only
   counted; the held features in their two groups.
2. **Core:** the findings per step in run order: their texts, one table with each row's value and
   threshold beside the ledger's statistics, then what the step could not test. Redundancy opens
   with one row per cluster ("No cluster: no pair reached correlation_max." without one). Then the
   proposed decisions with their calls, and the ledger with the derived decisions.
3. **Extended:** the per-period concordance of the features `concordance_unstable` raised, as a line
   chart; every other candidate's is in EDA's report.
4. **Appendix:** the resolved config, the decisions, the timings.

### Trap acceptance test
`tests/test_traps.py`: which trap must raise which finding, the controls and how to run it are
[test harness](test_harness.md)'s.

### Code map
- `feature_checks/findings.py`: `FINDINGS`, `STEP_ORDER`, `COLUMN_FACTS` (the plain-fact flags) and
  the builders of a finding's rows.
- `feature_checks/inputs.py`: `check_inputs`, which gathers EDA's artifacts into `CheckInputs`.
- `feature_checks/measures.py`: `effective_se`, `lagged_concordance`, `period_psi`.
- `feature_checks/steps.py`: `check_quality`, `check_leakage`, `check_time_alignment`,
  `check_stability`, `check_redundancy`, each returning a `StepResult` (findings, ledger columns,
  what was not available, own tables); `STEPS` is the run order.
- `feature_checks/decisions.py`: `proposed_decisions`, `held_summary`.
- `feature_checks/report.py`: `build_views`, `report_sections`; `feature_checks/run.py`:
  `run_feature_checks`.
- **Reading order for review:** `config/replay.py` (`open_flags`) and `ledger.resolve_features`, the
  stage's correctness core; `findings.py` and `steps.py` against the finding table, with
  `measures.py`; `decisions.py`; `run.py`; `report.py`.

### Interface
- **Public:** `run_feature_checks(cfg, env, spark) -> StageResult`
  ([architecture](../architecture.md#public-api)). It resolves the config itself and never uses
  `spark`, which is there because `run` calls every stage alike; the result's `frame` is `None`.
- **CLI:** `python -m core_modelling run <configs> --stages eda feature_checks`;
  `python -m core_modelling decide <config> --keep f1 f2 --findings leakage.too_strong --reason "…"`.
- **Config** (`feature_checks:`; [config](config.md) owns the schema):

| Parameter | Default | Meaning |
|---|---|---|
| `quality.dominant_share_max` | 0.99 | one value covering this share flags `near_constant` |
| `quality.missing_share_max` | 0.95 | this null share flags `high_missing` |
| `quality.max_levels` | 50 | more levels flags `high_cardinality` |
| `quality.nulls_may_be_zeros.missing_min` | 0.2 | null share from which the note looks |
| `quality.nulls_may_be_zeros.zero_share_max` | 0.005 | "never a zero" among the values |
| `quality.nulls_informative_min` | 0.55 | null concordance for the `nulls_informative` note |
| `leakage.concordance_max` | 0.80 | concordance that flags `too_strong` |
| `leakage.null_concordance_max` | 0.70 | null concordance that flags `missingness_leak` |
| `leakage.rare_effect_max` | 0.8 | Cohen's h or d for `rare_value_leak`; at most 3, so a ratio such as 5 fails at load |
| `leakage.dominant_share_min` | 0.90 | the filled rows' share one value needs before the rest is a minority |
| `time_alignment.signal_kept_min` | 0.5 | share of signal a lag must keep |
| `time_alignment.constant_clients_min` | 0.99 | share of clients constant for `client_constant` |
| `time_alignment.concordance_min` | 0.6 | signal needed before either check looks |
| `stability.heterogeneity_p_max` | 0.01 | Cochran's p for `concordance_unstable` |
| `stability.concordance_range_min` | 0.5 | the range it needs, as a share of the window's signal |
| `stability.concordance_range_floor` | 0.05 | the range it never goes below |
| `stability.psi_note_min` | 0.10 | PSI from which the notes fire; at most `psi_max` |
| `stability.psi_max` | 0.25 | PSI from which the flags fire |
| `stability.new_level_share_max` | 0.01 | share of unseen levels for `new_levels` |
| `redundancy.correlation_max` | 0.90 | \|Spearman\| for `correlated_pair`; the cluster cut |
| `redundancy.association_max` | 0.90 | Cramér's V or η for `associated_pair` |

- **Artifacts** (`<use_case>/04_feature/<ddh>/feature_checks/`, D-136):
  - `feature_checks.json` (`schema_version` 5; another version is refused): the stamp and the
    identity keys as in [`eda.json`](eda.md#interface), its settings digest covering EDA's paths plus
    `feature_checks`; `run_token`; `snapshot_period`, `compared_periods`; `steps_run`,
    `steps_skipped`; `findings` (`{finding: {kind, count, features}}`); `held`; `eda_headline`;
    `timings` (`seconds` per phase).
  - `tables/`: `findings`; `unavailable` (`feature, finding, reason`); `clusters` (`cluster, feature,
    kind, concordance, association_with_best, explained_by_others, unavailable`);
    `proposed_decisions` (`finding, step, features, values, threshold, text, keep_call,
    exclude_call`).
  - `log.json`; `resolved_config.yml` (the config on this run's findings, `features.held` filled);
    `report.html`.
  - A rerun rewrites the folder whole; the latest run per data definition is the one Training reads.

### Lessons from the crunch
- **T10:** PSI on categoricals crashed on `np.quantile`; categoricals get their own bins.
- **T11:** a feature built from the eligibility-defining activity is dead on the eligible rows;
  `constant` and `all_null` catch it.
- **T12:** the raw forward column the target was built from sat beside it; lineage is excluded
  automatically, never remembered.

## Open questions
- **The thresholds on real data:** the defaults start sensitive, with too many flags rather than
  too few, and a fixed threshold behaves differently on a strong and on a weak target. Review the
  flag counts per finding inside the bank and adjust the defaults.
- **Bank-side timing:** unverified; a regression counts table is about twenty times a binary one.
- **Static attributes:** the feature store's static/time-varying metadata, once available, would let
  `client_constant` skip them. On the synthetic `cc_acquisition` the three it holds (`income`,
  `onboarding_channel`, `subsegment`) carry 41.8% of the contribution share once kept, so an
  `autonomous` run that nobody reviews trains without them. It stays a flag until the first real
  data; then whether it becomes a note reopens.
