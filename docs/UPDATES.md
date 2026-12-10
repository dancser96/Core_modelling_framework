# Updates — state and major changes

**Read this first each session.** Keep it short. The status table is the source of truth for "where
are we"; the log records only major changes (one line each, newest first). Plan, milestones and open
decisions live in `docs/roadmap.md`. Reading order: `docs/README.md`. The day-to-day sync page for
the Lead DS and the verbose log: `worknotes/`.

## Status

Status values: `legacy-only` (exists only in legacy) · `designing` · `stub` (interface only) ·
`built` · `tested` · `blocked`. Target depth per component: `docs/roadmap.md` → Phase 2 plan (D-022).

| Item | Status | Notes |
|---|---|---|
| Repo bootstrap (docs, skills, agents, requirements, package skeleton) | built | |
| Design baseline (docs rebuilt after three review rounds + Lead DS notes) | built | 2026-10-12; milestone M0 |
| Environment adapter (Spark session, compat shim, transport, paths, sources) | built (partial) | M2.1 (2026-10-26): the environment file, `load_environment`, `get_spark_session`, sources per entity, local paths; the `hdfs dfs` transport and the tier roots in M2.4. Traps T1–T5, T18 |
| Config spine (single file, automation levels, decision, entities, data-definition hash, migrations) | built; the M2.3 fields built 2026-11-14 (M2.3 major step 1), reviewed by the EDS 2026-11-16 | `components/config.md`. Settled 2026-10-20: YAML (D-043), two automation levels in the `automation_level` field (D-023), identities with a worked example (D-088), the shared-table rule (D-007), extension code in use-case repos (D-006); the decision audit log (D-125, 2026-10-22). M2.1 (D-129–D-133) built 2026-10-26: the schema and template, levels, migrations machinery, hashes, the audit log with `decide`; reviewed by the EDS on 10-26 (Q388–Q390 applied). A feature decision checks its names against the saved model input's candidates (10-27). From the EDS's review of 10-28: eligibility as two lists (`analysis`, `modelling`), the target spec without `null_as` and `leavers`, the template's comment rule. The use case's name: letters, digits, `_` and `-`, any case (10-29, D-128 replaced). M2.1 addendum (10-28): the unit of analysis as `time.period` (month, week, day) with the key column `period` and the `time` fields renamed (`observation_window`, `target_window`, `validation_period`), one `periods.PERIODS` dict for the arithmetic; `revert` in the audit log M2.3 (2026-11-14): the `training`, `evaluation` and `features.order` fields with their per-task choices (`TASK_CHOICES`), null defaults filled at load, the refusals (class weights, names the framework owns, a family listed twice), `decision.gate_metric` and the `lifecycle` section removed; the audit log's `sign_off` entry and Training's and Evaluation's `run` entries; the client split in Training's and Evaluation's digests; one schema version per stage json (EDA at 5 since 2026-11-16, Feature Checks at 4: rerun EDA, then Feature Checks, once per use case). The table: `components/config.md` → "The modelling fields (M2.3)" |
| Synthetic data (`synthetic/`, ~100k × 24 months) + local-Spark harness | tested | M1: steps 0–7 built (2026-10-17); the EDS's review round 1 applied (2026-10-19): role folders, slimmer `truth.json`, two new traps, exit rates, top-down spec with a code map. Feature mart (157 columns from 0.5.0), traps on two products, oracle and `truth.json`, CLI, source mapping; every independent check row passes at 100k; approved by the EDS (2026-10-19); reviewed and accepted by the LDS (2026-10-21). Its to-dos (noise and very-low-fill columns, named like the traps) became 0.5.0's ten trap columns (2026-10-25, M2.1; `unstable` waits for M4); the `dev` (20k) and canonical datasets and the notebook are at 0.5.0, all 1,309 check rows passing at 100k; the package goes into the bank as code, never as data (D-041). 0.5.3 (2026-10-30): a feature-store extract stand-in (`fs_extract`: own key names, a string id, 85% of the clients, six trait proxies and a `lookahead` trap column) that the example use cases join, with its own check family; the mart, oracle and holdings byte-identical to 0.5.2; mistake tests for every source guardrail (`test_harness.md` → Merges and mistake tests). 0.6.0 (2026-11-10): a trap and a control for every Feature Checks finding: nine trap columns (166 in the mart; the `unstable` kind among them) and six natural controls on real columns, the test's second mapping (`CONTROL_FINDINGS`), every 0.5.3 column byte-identical; both datasets regenerated, all 1,374 check rows of ten families passing at 100k (1,373 before the codebase review of 2026-11-10 added the oracle's target-table row). D-003, D-029, D-041, D-064 |
| Target Factory (targets only, optional) | built (thin; the occurrences per period and `TargetSummary` added 2026-11-06) | M2.1 major step 2 (2026-10-26; reworked after the EDS's reviews of 10-27 and 10-28): `flag_goes_up` and `forward_sum` through the per-task spec (the rule compares t with the forward months; nulls under SQL semantics, filled upstream when they mean a value), the keyed source reader (periods at their last day, the id cast to string, D-129), the target-column check and the one period-coverage check shared with the dataset, `run_target_factory` per config; every period with a complete forward window is labelled, on month, week or day data through the period spec (addendum, 10-28); `null_in_window` null where the window is incomplete, its share stored per use case; tested against the oracle on the `unit` preset. `components/target_factory.md` |
| Dataset: observation window, client-grouped split, OOT validation, sampling | built (thin); the client folds and Evaluation's rows built 2026-11-14 (M2.3 major step 1), reviewed by the EDS 2026-11-16 | M2.1 major step 3 (2026-10-27; the EDS's review of 10-28 applied): the panel (sources joined, eligibility as two ordered lists, `analysis` dropping rows before EDA and `modelling` tagging them until Feature Checks, the candidates), the client split and the two sampling options as one salted hash draw, the contract checks with the null callout, the frames with the collect printout (EDA the window, Feature Checks its eligible rows), labels in every period that has them (D-131, D-133). M2.1 addendum (10-28): the model input is the sources joined plus one target column per use case (`target_<use_case>`), saved for one config or a list (`save_model_input(cfgs)`, `run a.yml b.yml --stages target_factory`); eligibility, candidates, contract and split are derived on read from the reader's config, so a changed eligibility no longer forces a rebuild; sidecar schema 4 (3 since 2026-10-28; 4 since 2026-11-06: the join entries' `columns`), keyed by the shared sources, keys and period plus each use case's target-spec hash. A source column named like one the framework adds is read as `source_<name>`, never refused, and the own upstream target column is dropped on read (10-29). Per-source key names (`{source, keys}`; the spine keeps `data.keys`), the column-clash check ignoring case, a finer-period hint on duplicate keys; a joined feature source needs no coverage (10-30, D-129). Advanced sampling in Phase 3 (D-117); window ablation OD-17. `components/dataset.md` M2.3 (2026-11-14): `dataset/folds.py` deals the train clients to K folds, the converting clients in turn (`cv_fold`, further dealings under `training.fold_repeats`); `build_frames(…, "training")` returns the train frame only, with the folds; `build_frames(…, "evaluation")` returns `rows`, one Spark frame of the test split and the validation period, never collected; a source column named `part` or `cv_fold` is read as `source_<name>`; the sampling draws with `training.seed` |
| EDA (worth running first; low-prevalence aware) | built (2026-11-04, M2.2 major step 2); reviews 2–4 applied 2026-11-05/06 with the decision slices, the value profile and the sources (D-138); with the LDS for review; 2026-11-09 (the EDS's Feature Checks answers Q541–Q542): the window's best-order concordance in the ranking table and the concordance per period stored and shown for every candidate; 2026-11-16: the `edges` table (each numeric's bin edges at full precision, which Training copies), stage json version 5: **rerun EDA, then Feature Checks, once per use case** | M2.2 Understanding design settled 2026-11-02 after four question rounds (Q418–Q493): one snapshot period collected whole, the window and the later periods as one Spark counts table, one statistics engine on counts (concordance, best-order concordance, shares, PSI), the view catalogue, N = 10 key features, `eda.bins` (D-135, D-136, D-137). Spec: `components/eda.md`; questions and answers: `guides/eda_fc_faq.md`; M2.2 closed 2026-11-11 |
| Feature Checks (correctness and quality only) | built (2026-11-06/07, M2.2 major step 3); the EDS's review 1 applied 2026-11-09 ; the codebase review and the remarks on it applied 2026-11-10/11; M2.2 closed 2026-11-11 | M2.2 design settled 2026-11-02: five steps in a fixed order over EDA's artifacts (no Spark pass of its own), the finding table with flags and notes, an open flag holds the feature out of training at both levels until a person keeps or excludes it (D-134), the compared periods as audit-log run entries, the trap acceptance test on the `dev` preset. Spec: `components/feature_checks.md`. Built 2026-11-06/07: the five steps on EDA's artifacts (`feature_checks/`: findings as plain data, measures, steps, decisions, report, run), the `flag` and `run` entries, the held set, the proposed decisions with the call texts, the report, `run --stages feature_checks`, notebook 03 with a reverted walk-through, the trap acceptance test on the `dev` preset; `rare_value_leak` follows the approved Q441 rule (V74), support guards in effective clients (V75). Review 1 (2026-11-09): PSI a note from 0.10 and a flag from 0.25, the held features' `flag_values`, the cluster summary first, the proposed calls split per feature, notebook 03's data checks, no count bound in the trap test. Answers Q539–Q545 applied the same day: the rare-value effect as Cohen's h (d for an amount), no check skipping for support (each detail states its support and significance), `too_strong` on the best-order window value too, the per-period concordance from EDA, the null sets named, the instability range relative to the signal; the helper notebook `00_eda_fc_helper`. Vetoes V74–V100 |
| Feature ledger | built (the identity and EDA columns written by EDA, 2026-11-04; `source` and schema 2 on 2026-11-06; Feature Checks' columns since 2026-11-06, a skipped step's as null; the sidecar's run tokens and schema 3 on 2026-11-10) | One wide row per candidate per data definition, statistics and flags stored, held / kept / excluded derived from the audit log at render time; the per-run part joins in M2.3 (settles OD-11, 2026-11-02). Spec: `components/feature_ledger.md` |
| Model bundle, families, encoder, scoring, runs (`model/`, `runs.py`) | built (M2.3 major step 1, 2026-11-14); reviewed by the EDS 2026-11-16 | The encoder (levels frozen from train, three code rules, nothing imputed); four families behind `FAMILIES` (`lgbm`, `xgboost`, `xgb_limitdepth`, `catboost`) with non-pickle round trips, monotone constraints and a parameter allow-list; the bundle (native model file, `bundle.json`, `manifest.json`, one `model_hash`, loaded from the bytes it verified); one scoring path in pandas and inside Spark; numbered runs with `run.json`, `list_runs`, `show_run`, the sign-off of a feature list; the helper notebook `00_modelling_helper`. Spec: `components/model_bundle.md` (D-139) |
| Training (FLAML path; predefined + Optuna in Phase 3; selection, encoding, calibration) | built (M2.3 major step 2, 2026-11-16); the audit of 2026-11-22 applied 2026-11-23 (0.5.0); the EDS's joint review of steps 2 and 3 open, its first iteration built 2026-11-24, its second 2026-12-09 and the last batch 2026-12-10 (0.6.0) | `run_training` fits one model on the train split and writes a numbered run, for binary and regression: the gate and the selection's screen (the floor on a feature's value or its null pattern, then the cluster rule) before the run number, importance pruning by a hit count over ten noise draws with a model sized to the frame after it and the `unused` rule after the search (what the final model never splits on is dropped), one FLAML search per family on the client folds with one parameter rule and the check on every dealing that the kept model is the judged one, the fold models and the calibration (Platt or beta, the level factor), drop and refit for the largest clusters, the final fit and the bundle, the per-run ledger, the run's `analysis/` copy with its own version and the sign-off table; warnings as records with their advice; the run folder is read through one contract check (D-139, D-140). Spec: `components/training.md`; review guide: `worknotes/m2_3_modelling/review_guide.md` |
| Evaluation (stratified metrics, compatibility table, comparison) | built (M2.3 major step 3, 2026-11-17); the audit of 2026-11-22 applied 2026-11-23 (0.5.0); the EDS's joint review of steps 2 and 3 open, its first iteration built 2026-11-24, its second 2026-12-09 and the last batch 2026-12-10 (0.6.0) | `run_evaluation` scores a trained run's test split and validation period inside Spark and writes `evaluation/` whole: the scores per row, every metric from score cells with client-bootstrap intervals (binary's bins dense at the top, so average precision holds below a 1% base rate), the baselines compared with no gates, strata, slices (a slice narrower than twelve score bins is not shown), the explanation tables with permutation importance on its own sample and the effects set against EDA, the drift reference with its sidecar, the report's views, the model card; `compare_runs` for two evaluated runs (D-141); `run --stages evaluation [--run r007]` and the guided notebook `05_evaluation`. `components/evaluation.md`, `components/reporting.md`, `guides/modelling_faq.md` |
| Reporting (self-contained HTML, plotly, chart rules) + model card | built (partial: the writer, primitives, blocks and the EDA report built 2026-11-04, redesigned in review 2 on 2026-11-05; the Feature Checks report and `formats.py` built 2026-11-06; the model results report, the model charts and the model card built 2026-11-17, M2.3 major step 3) | The writer, chart primitives, blocks and theme are specified with M2.2 (2026-11-02) and built with the EDA and Feature Checks reports (summary → core → extended → appendix, one choices table, every figure pre-aggregated, plotly.js embedded once); the model results report and the model card are built with Evaluation (the card: generated facts only, `model_card.json` and a tables-only page). `components/reporting.md` |
| Lifecycle: register / promote / deploy, registry tables, inventory | designing | Evolves as built (D-073); "registered" settled (D-033); `recipe_hash`, and production retraining on the same data definition as the default deploy path (D-052); MLflow in Phase 2 is the goal (OD-08); OD-06, OD-14; retraining in production OD-27; who builds it OD-23, with the platform / MLOps team (D-079) |
| Inference (batch-scoped, manifest, reinference) | designing | Output ends at the framework's own scores table, the master layer; consumable tables are built outside (D-016); calibration a release requirement (D-049); path layout OD-18 |
| Monitoring (four layers: frame deep, content light) | designing; its drift reference is built with Evaluation (2026-11-17) | Renamed from Tracking; frame vs content (D-040); no data observability feed (D-021, 2026-10-30); tooling and dashboards are the platform / MLOps team's (D-079); downstream design still largely open |
| Feature store integration (upstream) | designing | First release, limited to M2.1 Foundation in Phase 2 (D-021). Leaning (the EDS, 2026-10-30): an example notebook inside the bank loads features and saves them as a dataset joined like any other source, with little build outside (OD-26) |
| Data observability (at deploy) | designing | Nothing to build (the EDS, 2026-10-30): every deploy points the model's source tables at that framework, a step of the change request (D-021) |
| CLI / Python API / guided notebooks / experiment sweeps | built (thin) | M2.1 (2026-10-27): `run` with its one stage, the CLI `run` and `decide`, the guided notebook `01_target_factory`, which since 10-29 builds two example use cases (`cc_acquisition`, `td_acquisition`) into one model input; `run` takes several configs; experiment sweeps later. M2.2 (2026-11-04): `run --stages eda` and the guided notebook `02_eda`; 2026-11-06/07: `run --stages feature_checks` (the asked stages run in `STAGES` order) and the guided notebook `03_feature_checks`. D-024, D-039 M2.3 (2026-11-14): the CLI's `runs`, `show-run` and `decide --sign-off --run`; the dev-only helper notebook `00_modelling_helper`. 2026-11-16 (M2.3 major step 2, the EDS's review pending): `run --stages training`, and `run` with no `--stages` now also trains a model (each call takes a run number); the guided notebook `04_training`. 2026-11-17 (M2.3 major step 3): `run` also evaluates, `run --stages evaluation --run r007` evaluates a named run, and the guided notebook `05_evaluation` walks the report, the card, a comparison and the sign-off. |
| Second task type: regression | built for EDA and Feature Checks (M2.2) | D-020; the per-task spec entries for EDA and Feature Checks (target bins, group summaries, rare effect, standard errors) are designed with M2.2 (2026-11-02, D-050) and built there on the test-only variant config (EDA's 2026-11-04; Feature Checks' rare effect and its run on the regression variant 2026-11-06, Cohen's d since 2026-11-09); Training's and Evaluation's entries with M2.3 |
| LLM-assisted modelling branch | designing | Phase 3 (D-017) |
| Full test coverage + CI/Sonar readiness | designing | By release 1.0 (M5b, D-014) |

## Open questions

All open decisions are tracked as OD-nn rows in [`docs/roadmap.md`](roadmap.md#open-decisions),
together with the topics to raise with the Chief DS.

## Log (major changes only, newest first)

- 2026-12-10 — **The Claude configuration audited and aligned** (D-072 (a), (b), (o), (p), (u), (v)): process
  follows the task's size (`CLAUDE.md` §1 → Task sizes), the specialised review agents run once per
  major step, agents and skills cite `CLAUDE.md` instead of restating it, the vendored skills are
  rewritten for this repo, and `/bank-zip` builds the zip for the bank.
- 2026-12-10 — **Selection's fourth rule, the loss tables at two levels and 0.6.0** (the last
  batch of the joint review, which stays open until the EDS closes it).
  - Selection has four rules: the floor, the cluster rule, importance pruning (a feature now
    needs 7 hits of 10, was 5) and `unused`, which drops what the final model never splits on
    and refits until every feature left has a split or is protected (D-140 (e)).
  - Drop and refit and permutation importance measure redundancy clusters and families of
    associated final features (association from 0.7); the importance view draws both (D-141).
  - A search-space parameter that names columns by position is refused at config load.
  - `training/` and `evaluation/` are split into role subfolders, a move without a logic change.
  - Formats: Training's stage json 5, Evaluation's 4 and the per-run ledger 5, so a run trained
    before is trained again.
- 2026-12-09 — **The review's second iteration of Training and Evaluation built** (the joint
  review stays open; `worknotes/m2_3_modelling/review_iteration.md` §2).
  - Selection: the floor runs before the cluster rule; pruning keeps a feature that beats the
    best noise column in at least 5 of 10 draws and measures the per-client bar beside it;
    `training.selection.protect` lists protected features (D-140 (e)).
  - Pruning removes most columns unrelated to the target, not all: about one in nine is
    kept, measured. Whether its constants change is open with the EDS.
  - Three search refusals became warnings (D-140 (c)); the capture view, the waterfalls and
    the effect charts read more plainly.
  - Formats: Training's stage json 4 and the per-run ledger 4, so a run trained before is
    trained again.
- 2026-11-24 — **The EDS's first review iteration of Training and Evaluation built** (the
  joint review stays open; `worknotes/m2_3_modelling/review_iteration.md`).
  - Pruning's undo check is dropped; drop and refit measures, after the calibration, what the
    other features cannot replace (D-140 (e)).
  - A warning is a record with its code, values, why it matters and what to do, for Training
    and Evaluation; the model card carries both stages' codes (D-141 (j)).
  - The report: importance three ways in one view, the effects against EDA in the core section
    with a warning, the limits of the numbers in the summary and how to read in the appendix;
    a rerun of Evaluation writes no second `run` entry (D-141 (f), (k)).
  - The run's copy of EDA's and Feature Checks' tables is named `analysis`, and the plan's
    stage numbers are out of the code, the configs and the docs. Formats: Training and
    Evaluation stage 3, the card 3, `run.json` 2, the per-run ledger 3; a run trained before
    is trained again.
  - Verified: the full suite with the slow tests in two parts (946 passed before a network
    change stopped the run, T55; the other 417 rerun, one stale assertion fixed and passing);
    notebooks 04 and 05 end to end on the canonical data, the retrained model's hash
    equal to the one before the batch.

- 2026-11-23 — **The audit of Training and Evaluation applied (0.5.0); with the EDS for the
  joint review of steps 2 and 3.** An independent audit of both steps (2026-11-22, 83 numbered
  items) was answered by the EDS item by item, and every approved fix, refactor, test and doc
  item is built.
  - Training: selection in two parts (the cluster rule and the floor before the run number,
    pruning after); the floor also reads a feature's null pattern, one pattern clearing one
    feature; the pruning model sized to the frame, so a noise column always gets its turn, and
    its undo check comparing two fits that differ only by the candidates; the judged-model
    check on every dealing; more refusals before the run number (a family budget below two
    trials among them).
  - Evaluation: regression's score grid dense at the top; a slice narrower than twelve score
    bins is not shown; permutation importance on its own sample of up to 50,000 test rows;
    null-target test rows scored for the drift reference only; regression's train-to-test gap
    on the same cells.
  - Contracts: a run folder is opened through one contract check before any Spark work; the
    `stage2/` copy has its own version; damaged copies of a written run folder are refused by
    name. A stored run folder per format version waits for 1.0 (the EDS, 2026-11-24). Stage formats 2 for
    Training and Evaluation, the per-run ledger 2, the card 2, the drift reference 2.
  - Reviewed on the merged state by two code reviews, the silent-failure audit, the
    compatibility check and the ML audit: no blocking finding, no leak, no split or time
    violation; their findings are fixed or declared.
  - Verified: the full suite with the slow tests (1343 passed, 32 min 36 s); the canonical data
    end to end (50 final features, test AUC 0.805, validation 0.800).
  - D-139 to D-141 extended, D-041's one exception; OD-29 opened (identities across
    releases). Review guides: `worknotes/m2_3_modelling/review_guide.md` and
    `review_guide_3.md`; open questions Q687 to Q693 there.
- 2026-11-17 — **Stage 3 major step 3 built (Evaluation), with the EDS for the joint review of
  steps 2 and 3.** `run_evaluation` judges one trained run on its test clients and the
  validation period, outside the engine and against the declared baselines, for a binary and
  a regression target: scoring inside Spark, the scores table, the metric tables from score
  cells with client-bootstrap intervals, the explanation tables, the drift reference, the
  seventeen-view report and the model card. `compare_runs` sets two evaluated runs side by
  side, with differences on test only; `run --stages evaluation`, `--run` and the guided
  notebook `05_evaluation`. Version 0.4.0. D-141 extended (the score bins, dense at the top).
  - **For configs** (0.x, in place): a baseline form named twice is refused.
  - **Stored artifacts:** no schema version changed and step 2's run folders still load.
    Evaluation and the card read `training.json` and Training's tables, so those are a
    contract now (`components/evaluation.md`).
  - **`run` with no `--stages` now also evaluates** the run it trained.
  - **The reviews** (one combined code review per wave, the ML audit of Training through
    Evaluation, the compatibility check, the silent-failure audit, a code review of the fix
    round) found no leak and no split or time violation. The ML audit's one blocking finding
    is closed: average precision from binned scores read low at rare base rates, so binary's
    grid has 380 bins and reads within 0.0015 of the row value from 0.05% to 5% (T50).
  - Verified: the full suite once with the slow tests (1204 passed, 5 failed on two faults
    outside the framework's code, a template comment and a data root shared by two test
    fixtures; both corrected and the five passing on their rerun; 26 min 9 s), notebooks 05
    and `00_modelling_helper` end to end as scratch copies, one run evaluated twice with all
    20 tables identical. Review guide: `worknotes/m2_3_modelling/review_guide_3.md`; defaults
    to veto A92–A135, A103–A108 first.
- 2026-11-16 — **Stage 3 major step 2 built (Training), with the EDS for review.**
  `run_training` fits one model on the train split and writes it as a numbered run, for a
  binary and a regression target: the gate, three selection rules on train statistics, one
  FLAML search per family on the client folds, the framework's own fold models, calibration,
  final fit and bundle, the per-run ledger, the run's `stage2/` copies and the sign-off table;
  `run --stages training` and the guided notebook `04_training`. D-140 extended (one parameter
  rule, the judged-model check, the non-monotone switch on train, two objective refusals),
  D-139 (the run number after every refusal), D-132 (`run`'s default trains).
  - **For configs** (0.x, in place): `training.objective: absolute_error` with a
    `training.monotone` entry is refused (T43), and so is a deviance metric with an objective
    other than `tweedie` or `poisson`.
  - **Stored artifacts:** EDA's stage json is at version 5, with the new `edges` table:
    **rerun EDA, then Feature Checks, once per use case.**
  - **`run` with no `--stages` now also trains a model:** each call takes a run number and
    writes a `run` entry.
  - **The reviews** (the code review, the ML audit, the compatibility check) found three
    things that mattered, all closed: the search could judge another LightGBM constraint
    method than the kept model used; under a time budget the judged and the kept model can
    differ; the floor's switch read a mark that had seen test labels. Nothing released breaks.
  - Review guide: `worknotes/m2_3_modelling/review_guide.md`; defaults to veto A82–A91 (open);
    questions Q668–Q673 answered at their defaults (2026-11-17); the EDS reviews major steps 2 and
    3 together.
- 2026-11-14 — **Stage 3 major step 1 built (the spec and Foundations), with the EDS for review.**
  The settled design is in the owner docs (D-139 runs, identity and the bundle; D-140 the
  search, selection and the fits; D-141 Evaluation and its report; fourteen rows edited in
  place; the new `components/model_bundle.md`; the config table in `components/config.md`).
  Built: the Stage 3 config fields and audit-log entries, the client folds and Evaluation's
  rows, the encoder, four model families with non-pickle round trips, the bundle with one
  `model_hash` and one scoring path in pandas and inside Spark, numbered runs with the
  sign-off, the helper notebook `00_modelling_helper`. Nothing trains or evaluates a model
  yet.
  - **For configs** (0.x, in place, no migration): `decision.gate_metric`, the `lifecycle`
    section, `selection.univariate_floor` and `importance_floor`,
    `categoricals.min_level_count`, `evaluation.views`, `training.sampling.seed` and the
    calibration method `isotonic` are refused as unknown; the replacements are in
    `config.md` → "The modelling fields (Stage 3)".
  - **Stored artifacts:** EDA's and Feature Checks' stage jsons are at version 4: **rerun EDA,
    then Feature Checks, once per use case.**
  - **The ML audit** found three gaps, all closed: the client split joined the identities a
    run is found by; names the framework owns are refused in `training.search_space`; a
    calibration that would reverse the ranking is refused.
  - Verified: the full suite once (936 passed, 1 failed on a stale test, corrected and
    passing on its rerun; 11 min 36 s), the helper notebook end to end on the card config.
    Version `0.4.0.dev0` during the build. Review guide:
    `worknotes/m2_3_modelling/review_guide.md`; defaults to veto A65–A81, questions Q658–Q661.
- 2026-11-13 — Stage 3 build plan written, waiting for the EDS's approval
  (`worknotes/m2_3_modelling/plan.md`): three major steps (the spec with Foundations,
  Training, Evaluation), cut so that a second chat can build the next step while the current
  one is in review. Nothing is specified in the owner docs or built yet.
- 2026-11-13 — Stage 3 design closed: round 3 answered, 68 questions settled in all
  (`worknotes/m2_3_modelling/answers.md`, with an index of the outcomes). Four families in the
  default list (both XGBoost variants) with 60 trials at `autonomous`; no gates, and the two
  gate fields nothing read leave the config (a Phase 3 question asks once whether to reopen
  them); LightGBM's monotone method stays `basic` after a check found no gain from
  `intermediate`. A new trap, T39: a FLAML search space without starts runs no search. Next,
  on the EDS's go: the spec in the owner docs, then the plan.
- 2026-11-12 — Stage 3 design, round 2 answered and round 3 asked: 59 questions settled in all
  (`worknotes/m2_3_modelling/answers.md`). Added by the EDS: monotone constraints and the
  depth-wise XGBoost in M2.3, BlendSearch on the Phase 3 wishlist. A cross-component review of
  the settled design found no reason to rethink; round 3 (`questions.md`, Q632, Q650–Q657) holds
  the nine choices left before the spec and the plan.
- 2026-11-12 — Stage 3 design, round 1 answered by the EDS: between thin and deep, nothing cut,
  Evaluation and its report extensive, testers after the stage. 39 questions settled
  (`worknotes/m2_3_modelling/answers.md`); 18 re-posed with replies and three new ones (Q647–Q649)
  in `questions.md`, on seven more research pieces. The FLAML imputation finding is corrected in
  the docs (D-094 (a), `environment.md`, `training.md` req. 2, T38).
- 2026-11-11 — Stage 3 (M2.3 Modelling: Training, Evaluation, the model card, the bundle, the
  sign-off) design opened: ten research pieces and round 1 of the design questions, Q590–Q646,
  in `worknotes/m2_3_modelling/questions.md`. One finding contradicted settled text: FLAML
  median-imputes numeric nulls in a DataFrame unless `skip_transform=True` is set, so D-094
  (a)'s identity did not hold as written (corrected 2026-11-12).

- 2026-11-11 — **M2.2 (Understanding) closed by the EDS.** EDA, Feature Checks, the feature
  ledger and the two reports are built, reviewed and at 0.3.0; M2.3 (Training, Evaluation)
  starts on 2026-11-16.
  - The last two points stand as built: the sources' digest covers every source the config
    names, the feature and target sources included (Q587), and Training will warn, never
    refuse, when fewer features are held than Feature Checks' run held (Q576).
  - The stage's working notes are deleted (both stage folders, the review answers, the M2.2
    handover). What lasts moved first: the questions and answers to
    `docs/guides/eda_fc_faq.md`; the process lessons, the corrected AUC standard error and the
    crunch's statistics lessons to `docs/context/lessons.md`; the forward-looking notes to the
    open questions of `training.md`, `evaluation.md`, `eda.md`, `feature_checks.md`,
    `target_factory.md`, `run_modes.md`, `test_harness.md` and the Phase 3 wishlist. Q-, R-, A-
    and V-numbers in the docs and the code now resolve in git history only (`CLAUDE.md` §8).
  - Working rules: the EDS is the decision-maker and nothing waits for the LDS's review
    (D-072 (n)); the builder's role is the Expert DS, EDS, in every doc (was SDS).
- 2026-11-11 — The EDS's review of the codebase review: remarks R59–R73 and Q575–Q586 answered
  (the questions worth keeping: `docs/guides/eda_fc_faq.md`). Built:
  - **Where the data physically is** joins each stage's identity (Q577, D-137): `eda.json` and
    `feature_checks.json` record the environment entries of the sources the config reads, and a
    later stage refuses one read from a source now mapped to another path or table. Stage json
    `schema_version` 3: **rerun EDA, then Feature Checks, once per use case.**
  - The notebooks show which data-definition folder a run uses, beside the use case's others
    (`list_data_definitions`, public).
  - EDA: key features listed by the config come first in every view; a numeric deep dive merges
    into about `strata.max_levels` groups (`DEEP_DIVE_GROUPS` removed; 10 by default, as before);
    no lagged cells for the window's first period (they were null by construction).
  - A finding's value below 0.0001 reads `< 0.0001`; `support` defined in the glossary.
  - Training's gate (Q576, `training.md` requirement 1): no refusal when a revert undid Feature
    Checks' flags; Training opens with the feature set in force beside the count that run held,
    and warns when they differ.
  - The tests read frozen copies of the example configs (`tests/conf/`); the shipped example
    `cc_acquisition.yml` is back to its committed form.
  - A docstring pass over `statistics/`, `feature_checks/`, `reporting/`, `eda/`, `dataset/` and
    the stage plumbing: short for textbook statistics, grain in and out for frame-shaping
    functions (R73).
- 2026-11-10 — Codebase review, executed in full: ten clusters of findings, all chosen by the
  EDS, built in four waves, each reviewed, with two ML audits and a compatibility check at the
  end. Committed as `0a6961c`; the EDS's review remarks and their answers are in the
  entry above.
  - **The seams M2.3 builds on.** `build_frames` takes the stage's feature set, and Training
    gets train and test only: it cannot receive the validation period or a held or excluded
    feature (D-030). `artifacts.py` owns the stage identity, the settings each stage's digest
    covers (EDA's now includes `decision` and `evaluation.slices`) and the upstream read. The
    ledger is paired with a stage folder by a run token (ledger schema 3, stage json schema 2:
    EDA reruns once per use case; D-136). A config that was only loaded is refused where the
    resolved one is needed.
  - **One statistics engine (D-137).** The feature-level concordance rule (SE, direction,
    availability guards, null concordance) lives in `statistics/scope.py`; the cross-fitted
    level encoding once in `fold_encodings`, which the slices' categorical order now follows
    (D-138); the slice cut in `statistics/capture.py`; the effect sizes in
    `statistics/distributions.py`.
  - **The audit-log replay** is one pass (20 chained reverts: 78 s before, under a millisecond
    now), with one walk for the decisions in force.
  - **Reports.** The headline reads like the tables (64.5%, not 0.6453); the summary and
    appendix blocks are shared for the reports to come.
  - **Time.** EDA estimates the cells only with `eda.bins: null`; Feature Checks' per-period
    table takes 1.05 s where it took 6.9 s at 100k; the full suite takes 13 min 10 s where it
    took 17 min 33 s (646 passed).
  - **New refusals.** The environment's `theme`; `decision.n` without `top_n`; a
    `data.target.lineage` entry that names no source column (D-029); an eligibility step or a
    lineage entry that differs from a column by case only; a config built in code with a
    replayed list filled.
  - **Packaging.** `pyproject.toml` declares scipy, plotly and jinja2; notebook 02 is committed
    without outputs, and a test keeps every notebook but `00_synthetic_data` so.
  - **Verified** by a before-and-after manifest of every artifact (identical but for the
    intended changes), old-against-new comparisons on the stored 100k runs, two ML audits (no
    defect) and the compatibility check (old artifacts are refused loudly in both directions).
    Measured and dropped: persisting the joined panel on the in-memory path (slower).
- 2026-11-10 — Synthetic 0.6.0: every Feature Checks finding has a trap that must raise it and a
  control close to its threshold that must not. Nine trap columns: a U-shaped leak strong in best
  order only, a deposit rate blanked for half the converters (a missing leak below EDA's
  null-share range), the card application's status, a spend leak for the regression's Cohen's d,
  an honest score, a score delivered every other month (`unstable`), a one-value column, a large
  and a moderate drift; six natural controls on real columns. The trap test gains the controls
  mapping (each forbidden finding's measure computed, so none passes vacuously), a cross-config
  test, and a guard that keeps the real columns named only for a note. Both datasets
  regenerated, every check passing at 100k; the example configs re-run, now holding 47 (card) and
  29 (term deposit) features. D-064 (the plan file was deleted on 2026-11-11, once built).
- 2026-11-09 — Feature Checks review 1 applied (the EDS read the notebook, the report and the
  questions; the code review follows): PSI is a note from 0.10 and a flag from 0.25, which holds
  the feature; the held table shows each open flag's value; the redundancy step leads with one row
  per cluster; the proposed calls take any subset of a finding's features (the exclude names its
  finding in `evidence`); notebook 03 loads the rows to check a finding on the spot; the trap
  test's count bound on held non-trap features is gone. For configs: `psi_max` now sets the flag
  (the notes moved to `psi_note_min`), so a `psi_max` below 0.10 needs `psi_note_min` set; a
  feature kept for other findings is held again where a PSI flag fires. Then the answers
  Q539–Q545: the rare-value effect is Cohen's h (Cohen's d for an amount) from 0.8, and a
  `rare_effect_max` above 3 (a ratio such as 5) is refused at load; a `concordance_range_min` set
  as an absolute range (0.05) now reads as 5% of the signal, and the new floor
  `concordance_range_floor` (0.05, Q547) keeps it acting as before; no check skips for
  support, each detail stating its support and significance; `too_strong` also on EDA's new
  best-order window concordance; EDA stores and shows the concordance per period; null sets named;
  `concordance_range_min` relative to the signal (0.5); `leakage.dominant_share_min`; the helper
  notebook `00_eda_fc_helper` reads the stored artifacts through three readers made public.
- 2026-11-07 — Stage 2 major step 3 built (Feature Checks): the five steps on EDA's artifacts,
  the `flag` and `run` entries and the held set, the proposed decisions with paste-ready calls, the
  report, `run --stages feature_checks`, notebook 03 (its walk-through reverted), the trap
  acceptance test on the `dev` preset; `rare_value_leak` restored to the approved Q441 rule after
  the spec text drifted (T35), support guards in effective clients; version 0.3.0. Whole-stage ML
  audit (Fable) and compatibility check: safe. Decisions to veto: `plan.md` §9 V74–V91; questions
  Q532–Q538; review guide `worknotes/m2_2_understanding/feature_checks_review_guide.md` (deleted 2026-11-11).

- 2026-11-06 — Reviews 3 and 4 of Stage 2 major step 2 and the EDA gaps spec built (D-138): the decision
  slices (each key feature alone at `evaluation.slices`, in sample, never a baseline), the value
  profile, the sources per period and a `source` ledger column (ledger schema 2, model input
  schema 4), Target Factory's occurrences per period and `TargetSummary`, the summary's labels up
  to the window's last; percent rate axes, a line chart's values capped at twice its highest
  supported point, the notebook's text in markdown cells only, the correlation
  overview on the key features, by-level numerics read by value. Decisions to veto: `plan.md` §9
  V55–V73. EDA goes to the LDS's review; Feature Checks starts in parallel.

- 2026-11-05 — Review 2 of Stage 2 major step 2 applied (its spec in the worknotes has since
  been deleted): the EDA report reorganised (how to read up front, three-column choices, a
  lean ranking view, deep dives as paired charts with the key features against the strata and
  their pivots, the correlation overview on the key features), centred titles and axis titles on
  every chart, range labels on merged bins, `lift_by_group`, `compare_sides` and `rate_by_period`
  beside `pivot_target` (`eda/explore.py`), the cells' `sum_y2` (a regression mean's interval),
  the collect sorted in Spark; notebooks 01 and 02 rewritten and run on the 100k dataset.
  Decisions to veto: `plan.md` §9 V29 onwards; review guide rewritten for review 3.

- 2026-11-04 — Stage 2 major step 2 built (EDA): the reporting primitives (writer, five chart
  primitives, blocks, theme; jinja2 pinned), the EDA modules (ranking, population tables, deep
  dives, `pivot_target`), `run_eda` with its report and `run --stages eda`, notebook 02; the
  settings digest gains `time.validation_period`, collected frames are sorted by the keys (T34).
  Full suite: 491 passed. Review guide: `worknotes/m2_2_understanding/review_guide.md` (deleted
  2026-11-11); decisions
  to veto: `plan.md` §9 V18–V28; questions Q494–Q500.
- 2026-11-03 — Stage 2 major step 1 built (foundations): the Stage 2 config fields and the audit
  log's `keep` with `findings`, `flag`, `run`, the held set in the resolved config, the per-feature
  keep rule and the revert check (D-088); the snapshot and `rows` frames with the kinds, the two
  Spark counts passes, the client-constant shares and the population counts; the statistics engine
  on cells (the edges rule T25, the concordance from the two-way table, the cross-fitted level
  encoding, the SE-scaled non-monotone margin, the exact pairwise-complete Spearman, the clusters);
  the artifacts (`StageResult`, the stage folder with the commit-marker order) and the feature
  ledger; a null `time.validation_period` accepted end to end (EDA-only configs); version
  `0.3.0.dev0`. Six builders, fifteen reviews, seven fix rounds; the facts spike settled the
  Spark passes and seven traps (T26–T33). Full suite: 443 passed. Review guide:
  `worknotes/m2_2_understanding/review_guide.md` (deleted 2026-11-11); decisions to veto:
  `plan.md` §9 V16–V17.
- 2026-11-03 — Stage 2 plan approved after the EDS's remarks (routing budget: Fable a third to
  half of the tokens and the hardest code pieces, D-072 (l); `lagged_signal_drop`; `psi_latest`
  pinned to the window's last period; the edges rule with mass points, T25; no client-level
  chart; the notebooks' guide cells as the deliverable). Major step 1 (the config fields and the
  audit log, the frames and the counts passes, the statistics engine, the artifacts and the
  ledger) started the same day as one parallel build with a reviewer round per minor step.
- 2026-11-02 — Stage 2 (M2.2 Understanding) design settled: four question rounds answered
  (Q418–Q493), the spec written into `eda.md`, `feature_checks.md`, `feature_ledger.md`,
  `reporting.md`, `config.md` and `dataset.md`, decisions D-134–D-137 (flags hold features out of
  training at both levels; the window stays in Spark as one counts table and the snapshot is
  collected whole; the folder order root → use case → layer; the Stage 2 engineering shape), the
  build plan with its routing table in `worknotes/m2_2_understanding/plan.md` (deleted 2026-11-11;
  what the routing taught: `docs/context/lessons.md` → Build-process lessons).
- 2026-10-30 — Stage 2 (M2.2 Understanding: EDA, Feature Checks, feature ledger, Reporting)
  design opened, aimed between thin and deep with every key component in (the EDS): four
  research surveys (the crunch's EDA and checks, best practice with sources, the synthetic
  traps measured on the dev data, the package's interfaces) and the design questions Q418–Q462
  with an explicit catalogue of every view, step and finding (recorded in
  `worknotes/m2_2_understanding/answers.md`, deleted at the stage's close on 2026-11-11). Findings that change settled text once
  answered: the AUC standard-error rule in `lessons.md` is 1.7× too conservative (the null SE is
  1/√(12·events)); the shifted and process-leak traps fall below the oracle's AUC under a
  three-month target, so the time-alignment step is proposed as a lag check (D-029 (d)'s
  wording would change).
- 2026-10-30 — The integrations narrowed (the EDS): the data observability framework checks
  production tables and consumes no model outputs, so every deploy points the model's source
  tables at it and nothing is built (D-021 (b) replaced; monitoring's tables no longer wait on
  it, D-040; OD-13 narrowed to tooling). The feature store leans towards an example notebook
  that saves a dataset joined like any other source (D-021 (a) under review, OD-26). Built the
  same day (the EDS's Q415–Q417): per-source key names in `entities.<e>.sources` (D-129; a
  plain-name config's hashes unchanged), the case-insensitive column-clash check and the
  finer-period hint; synthetic 0.5.3 with a feature-store extract stand-in that both example use
  cases join (0.x, loud: a 0.5.2 dataset is refused by `load_truth` and regenerated, a
  `conf/local` without `retail_fs_extract` fails at read, and the example's saved model input
  and audit-log folders are refused by their changed sources and digest, so they are re-saved
  and re-recorded); mistake tests for every source guardrail.
- 2026-10-28 — The EDS's review of Stage 1's steps 2 and 3 applied: labels kept in every month
  Target Factory can build (an upstream target would look the same; the framework doesn't
  police a DS); `data.target.null_as` and `leavers` removed (nulls are filled upstream);
  eligibility as two ordered lists, `analysis` (rows dropped before EDA) and `modelling` (rows
  tagged, dropped before Feature Checks, which now runs on the eligible rows); the split and the
  sampling as one plain hash draw in [0, 1); one month-coverage check for the spine and the
  target source; the template's comment rule. The model input's sidecar is at `schema_version`
  2 (the log entries' keys, the labelled months and the split's draw changed), so a model input
  saved before 10-28 is refused by name; the config shape and the hash inputs changed without a
  migration (0.x, D-007 (c)): configs, resolved configs, model inputs and audit-log folders from
  before 10-28 are stale and are rebuilt or re-recorded, none exists inside the bank. The
  version was 0.2.0 until Stage 2's build started; it reads 0.3.0.dev0 during the build and 0.3.0 at the end of Stage 2 (D-137).
- 2026-10-28 — Stage 1 addendum built from the EDS's second-round answers (Q400–Q406): the
  unit of analysis as `time.period` (month, week or day; the key column `period`, the `time`
  fields `observation_window`, `target_window`, `validation_period`; one `periods.PERIODS`
  dict for the arithmetic in Python and Spark; `unit_id` cast to string at load so the split's
  hash draw survives an upstream type change, T22); the model input reshaped to the sources
  joined plus one target column per use case, nothing else, with eligibility, candidates,
  contract and split derived on read from the reader's config (one table serves several use
  cases; a changed eligibility no longer forces a rebuild; sidecar schema 3; D-125's freeze
  point narrowed to the data part); `revert` in the audit log. 0.x: the renamed config
  fields get no migration (D-007 (c)): a config with `train_months`, `target_window_months`,
  `validation_month` or `keys.month` fails naming the key, and every model input saved
  before this change is refused by name; the data-definition hash moved again (`period`,
  the renamed fields, `task`), so audit-log folders and resolved configs written earlier on
  10-28 are orphaned too. Four reviews on the merged state (code, silent failures,
  compatibility, ML audit): no invariant violated; taken: `task` in both hashes, a feature
  source matching no spine row refused (was printed), a source column named like a key or a
  helper column refused at read, a reader whose validation period outruns the saved target
  source refused, another use case's upstream target column dropped on read, the audit
  log's `include` judged over the effective entries so a `revert` cannot launder a rule's
  exclude, eligibility in its own module. D-088, D-125, D-129, D-131 extended.
- 2026-10-27 — Stage 1 built end to end (version 0.2.0), for the EDS's review of major steps 2
  and 3 together: the dataset (the panel from the joined sources with eligibility in two kinds,
  the client split and declared sampling, the contract checks with the null callout, the frames
  with the collect printout, the model input saved and read back, D-131, D-133), `run` with the
  CLI `run`, and the guided notebook `01_target_factory`. Two traps found and ruled (T20, T21).
- 2026-10-26 — Stage 1, major step 2 built and reviewed: Target Factory (the flag and forward-sum
  rules, the target summary), one keyed reader for every source that holds months at their last
  day (D-129, from the EDS's review of step 1), and the synthetic holdings on last-day months
  (0.5.2, both datasets regenerated). Four reviewers found label risks (a holder at t, nulls in
  the window, label rates after the window, bad column types, time-zone shifts), all fixed.
  Also from the EDS's review: more settings loggable (D-125), D-088's pre-release carve-out.
- 2026-10-26 — Stage 1, major step 1 built: the config spine (schema, template, levels,
  migrations, hashes, the decision audit log, `decide`) and the environment adapter (the
  environment file, `get_spark_session`, sources per entity, local paths), reviewed by three
  reviewers and fixed; the synthetic package writes a slim `holdings` table (0.5.1). Under the
  EDS's review; the plan was `worknotes/m2_1_foundation/plan.md` (deleted 2026-10-29).
- 2026-10-26 — Stage 1 (M2.1 Foundation) design settled and the build started: the config layout,
  the environment file, the model input, the automation-level mapping (OD-25 closed) and the collect
  printout (D-129–D-133); the plan in three major steps was `worknotes/m2_1_foundation/plan.md` (deleted 2026-10-29).
- 2026-10-25 — Synthetic data 0.5.0: the LDS's to-dos built as ten trap columns, on in every
  preset (a random flag, a 300-level code, two constants, a redundant tenure column, two low-fill
  columns, a leak through missingness, card twins of the shifted and process-leak kinds), with
  every existing column byte-identical at the same seed; a code rule keeps `_trap_` names out of
  the framework; the `unstable` kind waits for M4 (D-064). A 20k `dev` preset; the datasets and
  the notebook regenerated, every check row passing at 100k. The package goes into the bank as
  code, never as data: tests generate their data from a seed (D-041, closes OD-29).
- 2026-10-23 — Second round of answers closes the inconsistency questions: EDA and Feature Checks
  use all clients and the client split comes after them (D-030, `CLAUDE.md` §4.4 changed); a Phase 2
  production retrain keeps the window and clients, only the inference month moves, and passes a
  check against its parent (D-052); no sign-off log in Phase 2 (D-033); validation shown everywhere,
  people trusted (D-083); register always writes the plain-data model (D-051); MLflow's shape
  settled, in M4 once confirmed (D-111). Two Phase 3 wishlist questions added. The review's one
  question (Q374) was answered on 10-25: Phase 2 relies on the per-family check of the plain-data
  model, a per-model check is a Phase 3 question (D-051); the questions file is deleted.
- 2026-10-23 — The EDS answered the inconsistency questions; the rest took their defaults. Main
  changes: production retraining on the same data definition is the default deploy path, not
  retraining is allowed (D-033, D-052); the sandpit may hold any format, pickle only matters for the
  move to production (D-051); all three FLAML families in M2 (D-037); one sign-off gate after
  training (D-031); sampling only when the config declares it (D-117); no sample weights in Phase 2;
  MLflow in Phase 2 is the goal (D-111, OD-08); the validation month moves into the config (D-088);
  `automation_level` from M2.1 (D-023); "resolved config" replaces "frozen config" (D-125); docs
  stay live (D-072); `CLAUDE.md` §4.12 tightened after the ML-correctness review. Twelve questions
  remained (five restated, seven new: Q342–Q348).
- 2026-10-22 — Decision log compacted from 128 to 58 rows, in a high-impact and a low-impact table;
  a superseding decision now replaces the original row in place (D-072 (g)); about 1,000 references
  remapped across the current-state docs. **D-numbers in the entries below this line predate the
  compaction**; the old → new mapping is in `worknotes/log.md` (entry of 2026-10-22). The
  inconsistency sweep that followed was answered on 10-23 and 10-25 (its file deleted); the LDS's reading
  list of the twenty most impactful decisions was `worknotes/decisions_LDS_review.md` (deleted 2026-10-29).
- 2026-10-22 — The planning thread is closed: the Phase 2 plan is the working assumption (D-124;
  OD-01 open until the LDS's review and stakeholder buy-in); the decision audit log is designed into `config.md`
  (D-125; OD-10 closed); Phase 2 retraining keeps clients and window (D-126); the Public API
  list (D-127); product and activity from the use case's name (D-128).
  `worknotes/holistic_review.md` deleted; the questions file closed.
- 2026-10-22 — Fourth round of answers: D-111–D-123 (Phase 2 registry records; monitoring's frame
  deep, content light; the first change request is release 1.0, framework only; simple sampling,
  with advanced sampling and recency weighting moved to Phase 3; FLAML gets the client groups; a
  Phase 3 wishlist in the roadmap). OD-07 closed, OD-17 narrowed to the window ablation. Timeline
  adjusted for the lost week of 11-30 and the year-end slowdown.
- 2026-10-21 — Third round of answers (the EDS and the LDS): D-103–D-109 (scores end at the
  master layer; calibration a release requirement; reports self-contained; the train/test client
  split as Phase 2's validation inside training; compatibility is about outputs, `CLAUDE.md` §2;
  upstream data facts aren't ours; the plan is milestones per stage, December a pre-release).
  Timeline reshaped into two build rounds with a run-through after each (pre-release by 12-18,
  release 1.0 by 02-19), awaiting the LDS. Synthetic data accepted by the LDS (M1). OD-28 opened.
- 2026-10-21 — The EDS's second answers: D-098–D-102 (test metrics per month first and named
  denominators; reproducible runs on a trial budget; the M2 engineering shape; pickle only for
  saved and moved artifacts; doc upkeep). One doc-hygiene pass across `docs/`, `CLAUDE.md`,
  `conf/base/` and `notebooks/README.md` fixed the review's inconsistencies and glossary gaps.
  Questions round 3 were in `worknotes/holistic_review_questions.md` (since deleted).
- 2026-10-20 — The EDS answered the holistic review: D-082–D-097 (positive events; choices weigh
  train and test only and `CLAUDE.md` §4.4 is reworded; working rules round 3; the speed claim;
  YAML; two automation levels; identities; the shared-table rule; extension code in use-case
  repos; M2 defaults; the sign-off view; M2 never lesser than the crunch; training under FLAML;
  "registered"; `recipe_hash`; the plan shape with release 1.0 as the definition of done). OD-05,
  OD-09, OD-22, OD-24 closed. Questions round 2 were in `worknotes/holistic_review_questions.md` (since deleted).
- 2026-10-20 — Holistic review of the whole design before the planning session with the LDS:
  verdict, ranked risks, Q217–Q265 with defaults, and a timeline proposal with the OD-01 depth
  table (`worknotes/holistic_review.md`, deleted 2026-10-22; `holistic_review_questions.md`,
  `timeline_proposal.md`).
  Dates and depth go to `docs/roadmap.md` once agreed.
- 2026-10-20 — Phase 2 modelling scope settled: binary and regression, FLAML only; the predefined
  path + Optuna moves to Phase 3 (D-080). Task order after the first release (D-081).
- 2026-10-20 — Chief DS design meeting (2026-10-15) outcomes integrated, D-073–D-079: the CDS
  leaves the design to the EDS and LDS; the package ships in the base image; the first release
  adds feature store and data observability integration (no LLM until Phase 3); a person signs off every feature; profiles become
  automation levels (soft); no pickle; downstream operations go to the platform / MLOps team.
  Research questions opened: OD-24–OD-27, OD-10 widened. Meeting folder removed.
- 2026-10-19 — Synthetic data generator approved by the EDS and passed to the LDS for review
  (`synthetic/REVIEW.md`); M1 still needs OD-15.
- 2026-10-19 — Synthetic data, the EDS's review round 1 applied (D-070): code in role folders
  (`spec/`, `mechanisms/`, `truth/`, `checks/`; 46 modules → 32), relevance rankings and the
  `separation` knob cut, `truth.json` 234 → 55 KB, a moderate leak and a shifted column added,
  exits 0.7–1.1% a month, the starting book's tenure from the turnover's steady state;
  `test_harness.md` rewritten top-down with a code map, and the component-doc template with it.
  Work runs in parallel with subagents by default (D-071).
- 2026-10-17 — Synthetic data generator built (steps 3–7 in one go, stages A–F with independent
  checks and reviews); canonical dataset in `data/01_raw/`; review guide `synthetic/REVIEW.md`.
- 2026-10-16 — Code size rules relaxed: functions ≤ ~50 lines, steps ≤ ~300–400 changed lines,
  larger agreed builds ship with a review guide (D-067). Synthetic data spec completed (D-068,
  D-069); steps 3–7 built in one go.
- 2026-10-13 — Holistic review of the baseline, decisions D-047–D-055:
  - each use case pins its framework version (OD-03 settled);
  - `CLAUDE.md` §4.4 (label checks on train-split clients) and §4.7 (prior shift from the weighted
    rate, plus a general calibration step) reworded;
  - per-task spec; versioned model bundle; optional refit; sweeps that pick are labelled optimistic;
    drift reference and monitoring labels; definition-of-done wording;
  - OD-22 opened (trade-off chart on test vs CV).
- 2026-10-12 — Worknotes committed and shared with the Lead DS (sync page + log + handovers, D-044);
  `docs/README.md` reading guide with the stage → component map (D-045).
- 2026-10-12 — Design baseline:
  - CLAUDE.md, project.md and architecture rebuilt from three review rounds and the Lead DS notes;
    new roadmap, glossary, dataset and feature-ledger docs;
  - Data Creation → Target Factory, Tracking → Monitoring; decisions D-020–D-043;
  - doc rules (owner docs, triggers, creation rules) in CLAUDE.md §8;
  - `worknotes/` with `/brief`, `/handover` and `/resume`; `holistic-review` skill.
- 2026-10-05 — Vendored and adapted `silent-failure-hunter`, `brainstorming`, `systematic-debugging`,
  `verification-before-completion`, `claude-md-improver` + `/revise-claude-md`; enabled the
  `pyright-lsp` plugin (D-019).
- 2026-09-30 — Repo bootstrapped for Phase 2: `CLAUDE.md`, docs tree, component docs, skills,
  subagents, requirements pinned to bank parity, empty `core_modelling` package, crunch code moved to
  `legacy/propensity_crunch/`.
