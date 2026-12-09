# Handover: m2-3-review
_Written: 2026-11-24, iteration 1's batch built, reviewed and fixed; the full suite running,
the notebook reruns and the iteration log still to do · branch: main · last commit: c8c9d8b
(everything below is uncommitted). The sections are in the order things happened: the latest
state is "State at the last checkpoint", just above "Next steps"._

## Goal
The EDS's joint review of M2.3 major steps 2 (Training) and 3 (Evaluation), in this chat. The
EDS vetoes defaults by A-number, answers questions and sends remarks; answers go in chat first
and the edits follow the EDS's go in one batch (`CLAUDE.md` §8). Every iteration is logged in
`worknotes/m2_3_modelling/review_iteration.md`.

## The EDS's answers to iteration 1 (2026-11-24, verbatim)
- Q690. "Agree with 10"
- Q692. "Option 2" (the undo check is dropped)
- Q694. "If what you mean is that using the same config it doesn't write a second entry, then
  I agree"
- Q695 to Q698. "Yes, agree with proposal"
- Q699. "I would like a view where all the first three kinds from R87 are present. I'm
  actually satisfied with how the mean contribution has been presented, just figure out a way
  on how to do with the other two in a digestible format"
- Q700. "Fix it all now; I'd rather rerun all notebooks than temporary fixes"
- "Approving the update batch, please make changes, then update the relevant parts of the
  review guides. Don't restructure it, just small changes if needed."
**Not yet written into `review_iteration.md`**: rewrite iteration 1 there once the reviews are
in (answers table with these verbatim answers, every remark's state "built" with what was
built, the defaults taken below as new A-numbers from A165, the new questions from Q701, the
checks run, what to review first).

## What is built and merged (ruff clean; 369 non-Spark tests passed after the merge)
- **Q700:** `stage2` → `analysis` everywhere by script (`Stage2` → `Analysis`, `STAGE2` →
  `ANALYSIS`; the run folder's `analysis/`, `read_analysis_copy`, `dev_analysis`); "Stage N"
  wording gone from `src/`, `tests/`, `conf/`, `docs/`, `CLAUDE.md` (the dated log lines of
  `docs/UPDATES.md` keep it as history).
- **R74:** `feature_checks/report.py` prints findings through `finding_number`; test in
  `tests/test_feature_checks_decisions.py`.
- **Q695:** `src/core_modelling/stage_warnings.py` (`build_warning`, `print_warnings`),
  records `{code, values, text, why, what_to_do}`; `reporting/blocks.warnings_block` takes
  sentences (EDA, Feature Checks) or records. Training's codes: `time_budget_set`,
  `few_events_in_train`, `held_features_in_training`, `ordered_without_train_null`,
  `pruning_without_yardstick`, `constrained_nulls_in_catboost`, `judged_model_differs`,
  `level_factor_uncertain`, `feature_without_split`, `constraint_against_eda` (built once by
  `training_views.wrong_sign_warnings`, model features only). Evaluation's:
  `newer_runs_passed_over`, `single_feature_baseline_not_chosen`,
  `single_feature_baseline_has_nulls`, `nulls_not_in_train`,
  `explanation_cut_not_at_decision_slice`, `effects_against_eda`.
- **Q692:** the undo check is out of `training/selection.py` (`undone` out of `OUTCOMES`).
- **Q699:** `training/drop_refit.py` (`drop_and_refit`, `DROP_REFIT_TOP = 20`, paired by fold,
  sd ddof 1; `Search.configuration`, `fit_fold_models(explain=...)`,
  `statistics/losses.fold_losses`, `ledger.cluster_members`); table `drop_refit`, carried as
  `training_drop_refit` (`run_artifacts.TRAINING_DROP_REFIT`, `DROP_REFIT_COLUMNS`). Evaluation:
  one core view "Importance, three ways" (`views_explain.importance_view`,
  `explain_charts.importance_losses`, `IMPORTANCE_TOP = 20`, `MEASURABLE_SDS = 2`); the
  `permutation_importance` view and the permutation table's rank columns are gone
  (`PERMUTATION_COLUMNS = cluster, members, loss, loss_change, loss_change_sd,
  contribution_share`).
- **Q698:** `effects.eda_agreement`, columns `eda_agreement` and `against_eda`; core view
  `effects` ("Effects against EDA") and extended `effects_all`.
- **Q696:** summary's "Limits of these numbers" (`views_summary._limits`), "How to read" first
  in the appendix (`how_to_read`).
- **Q697:** `slices.slice_wording`; `conf/base/TEMPLATE.yml` says the slices' order matters and
  lists the view names (main thread).
- **Q694:** `evaluation/run.py::_record_run_entry` with
  `config/audit_log.find_evaluation_entry`; key: run, validation period, `resolved_input_hash`
  (the whole resolved config).
- **The card:** each consideration `{stage, code, values}`; `pruning_undone`,
  `reproducible_to_recipe`, `monotone_against_eda` no longer derived (Training's records state
  them); `validation_period_moved` still derived.
- **Main thread:** `artifacts.STAGE_SCHEMA_VERSIONS` training 3 and evaluation 3;
  `reporting/card.CARD_SCHEMA_VERSION` 3; `permutation.py` uses `ledger.cluster_members`;
  `tests/test_evaluation.py` expects `training_drop_refit` among Evaluation's tables.
- **Notebooks:** 04 and 05 guide cells rewritten (`scratchpad/rewrite_guides.py`: 728 and
  1,016 words; 04 cell 7 chart first, 05 cell 23 shows `effects_all` and `pdp_ice`); 01 to 03
  free of example references, `00_modelling_helper` free of "Stage 2". Not executed yet.
- **Docs done:** `config.md`, `glossary.md` (Drop and refit, Warning), `architecture.md`,
  `eda.md`, `notebooks/README.md` (Sonnet doc-writer).

## Running
- Reviews: code-reviewer, compat-guardian, silent-failure-hunter (Opus high),
  ml-correctness-auditor (xhigh). On each report: fix or justify every finding; fixes of more
  than one edit go back to the builder that wrote the code.
- Doc writers (Opus): `training.md` + `model_bundle.md` + `feature_ledger.md` +
  `modelling_faq.md`; `evaluation.md` + `reporting.md`.
- Spark batch 2 in the background (output:
  `scratchpad/spark_batch_2.txt`): `test_evaluation`, `test_evaluation_report`,
  `test_evaluation_tables`, `test_explain`, `test_card`, `test_compare`, `test_traps`,
  `test_config_schema`, `test_modelling_acceptance`. Batch 1 passed `test_training`,
  `test_run_contract`, `test_metric_tables` (59 passed, then stopped at the one failure fixed
  above). `tests/test_evaluation.py` now imports `TRAINING_DROP_REFIT` and is ruff clean.

## Reviews: all four in, fix rounds sent (2026-11-24)
All four reviews reported, none blocking; both doc writers finished and all six doc diffs are
read. Spark batch 2 passed (266 passed, 12 min 26 s); `test_runs`, `test_ledger_run`,
`test_artifacts` pass after the version bumps (52). `test_run_contract` (Spark) not rerun since.

**Done on the main thread:** `RUN_SCHEMA_VERSION` 2, `LEDGER_RUN_SCHEMA_VERSION` 3, the card
comment (`details.analysis_runs`), `config.md` "Gone" lists the view name
`permutation_importance`, `evaluation.md`'s view-name rule for 0.x, the nine anchors, notebook
guide cells (04 step 4: the noise is seeded by `training.seed`, nothing checks a drop; 05 step
8: no "replaceable" claim; `scratchpad/rewrite_guides.py` is the source, rerun with `.`).

**Fix rounds running (SendMessage, one per builder; each reports changed warning texts and
names verbatim; none runs Spark):**
- *Training builder* `af17e82b52e5e9834`: `few_events` thresholds back in text and values, one
  function shared with EDA; three codes `level_factor_undefined` / `_no_interval` / `_wide`
  replace `level_factor_uncertain`; `time_budget_set` and `judged_model_differs` advise
  "leave training.time_budget_s unset"; `*_notes` → `*_warnings`; the drop-refit print into
  `drop_and_refit`; a test that `_parameters` on the full set equals `search.parameters`; one
  sentence under the selection view when pruning dropped something (a drop rests on one seeded
  draw and is not checked; a `keep` holds it).
- *Evaluation views builder* `af96491df22deaca1`: definitions out of the views into
  `how_to_read` (plus three audit lines: refit at the kept configuration is an upper bound and
  its ± is the SD of K fold differences; shuffled about twice dropped, read each against zero;
  agreement with EDA is expected and no test); the "replaceable" list removed (names only the
  clusters with a measurable rise when dropped, at most 5 then "and N more"; three sentences at
  most); `against_eda` by a per-group interval rule (`agreeing_share`, `opposing_share` replace
  `eda_agreement`; opposes when `mean_low` > 0 and `lift_high` < 1 or the mirror; against when
  opposing > agreeing); limits line with validation's pooled and test-clients-only numbers and
  "this one included"; "No significance test across levels"; `views_importance.py` split.
- *Evaluation records builder* `a54dd3698c457d498`: `_cut_warnings` why and what-to-do
  (only the waterfall's cut row uses the cut; `decision.n` for `top_n`); `_against_eda_warnings`
  on `opposing_share`, plural advice; the dedup key gains `framework_version`.

**After the fix rounds (main thread):** read each diff; ruff and the non-Spark tests; one
Spark batch (`test_training`, `test_run_contract`, `test_evaluation*`, `test_explain`,
`test_card`, `test_compare`, `test_modelling_acceptance`); then touch the docs the fixes
moved: `training.md` warnings table (codes, advice, values), `evaluation.md` (warnings table,
effects table columns, the "Against EDA" rule, the dedup key, Limits), `reporting.md` (views 8,
10, 15, how to read), `glossary.md` if it names the agreement.

**Justified, not changed:** the wrong-sign warning shows in the warnings and under the
sign-off view (the sign-off view is read alone). `ANALYSIS_COPY_SCHEMA_VERSION` stays 1
(`run.json` fails first).

**ML audit findings that go to the EDS as questions or limits (its scripts are in the
scratchpad: `rule_rates.py`, `sentence_check.py`, `panel_noise_check.py`,
`panel_noise_client.py`, `prune_check.py`, `draw_check.py`):**
- *Pruning's noise is drawn per row, no yardstick for per-client features on a panel:* 12,000
  clients × 6 periods, 4 seeds: a client-constant pure-noise column beat the best noise column
  in 94 of 96 cases (5 to 20 times its share); with noise drawn per client 17 of 96. So "about
  13% of pure-noise columns survive" (`training.md` ~578, guide 2 line 185) holds for one row
  per client only. Not measured on the synthetic marts. A per-client bar is 5 to 20 times
  higher for row-varying weak features.
- *Nothing catches a real feature pruning drops:* 60,000 rows, 8 seeds: a flag on 0.5% of rows
  with odds ratio 5 dropped in 6 of 8; 1% and OR 3 in 4 of 8; 3% and OR 2 in 1 of 8; a weak
  continuous feature (AUC 0.512) 38 to 47% of the time; 8 to 9 of 20 continuous verdicts
  depend on the seed.
- *Drop and refit against T53:* the kept `colsample_bytree` is searched in 0.4 to 1.0, so the
  two fits draw different columns; at 0.6 on 20,000 rows the draw alone moved the mean by 0.11%
  of the log loss, as much as dropping a pure-noise column; the fold SD (0.3 to 0.5%) kept the
  rule from misfiring (0 of 28); not measured at bank size, where the fold SD shrinks and the
  draw does not. Known limit for guide 2 §5; T53 in `lessons.md` still names the removed
  comparison.
- *"Measurable" tests differ:* under no effect shuffled passes 7.1% (SD of 5 permutations),
  dropped 0.55%; a true rise of 1 fold SD shows 14% of the time, 2 fold SD 57%.
- *`against_eda` by Spearman fired ~50% under no relation* (replaced, above).

**Numbering (re-read 2026-11-24: highest Q700, A164, R89 in the repo):**
- Defaults: A165 the name `analysis`; A166 drop and refit (20 largest clusters, no switch, the
  kept configuration without a new search, paired by fold); A167 "measurable" = mean − 2 SD
  above zero, and the view names only what the others cannot replace; A168 against EDA by the
  per-group interval rule; A169 the `run` entry's key (run, validation period, resolved input,
  framework version); A170 formats (training and evaluation stage 3, card 3, `run.json` 2,
  per-run ledger 3; the permutation table's rank columns gone); A171 the wrong-sign warning in
  two places.
- Questions: Q701 pruning's noise per client on a panel (default: per row stays; measure on
  the synthetic marts first, then decide); Q702 a sturdier pruning rule now that nothing checks
  a drop (default: no, the selection view's sentence and a `keep`; Q691's trigger stands);
  Q703 should Training warn when `direction_agrees` is false (default no); Q704 EDA's and
  Feature Checks' warnings as records (default: before 1.0, not now); Q705 `__version__` to
  0.6.0 (default: no bump inside the review; nothing of 0.5.0 has left the dev machine).

**Guide 2 (`review_guide.md`) is edited** (2026-11-24, while the fix rounds ran): the flow,
§1 (points to Q701–Q705 in `review_iteration.md` §1.6, which is still to be written), the
route, part 1 (A165), part 2 (the undo check dropped), part 4 (A166 drop and refit), part 6
(warnings as records), §4 (the "undone" rows marked as measured before the change), §5 (three
new limits). Left for after the reruns: a §4 row with r002's facts and this iteration's checks,
the module line counts in brackets. Guide 3 is untouched so far.
`review_iteration.md` plan: state line; §1.1 gains Q690/Q692's answers; every **Proposed** →
**Built** with what was built; §1.4 gains the verbatim answers; §1.5 → the batch as built;
new §1.6 (Q701–Q705 explained, the defaults A165–A171), §1.7 (checks run, what to review first).

**Records builder's fix round is back (2026-11-24):** `_cut_warnings(cut, cfg)` with `case`
(`none_configured` | `unavailable_on_test`) and its own why and what-to-do per case (the cut
only picks the waterfall's cut row: confirmed in `explain.py`); `_against_eda_warnings` on
`opposing_share`. 85 non-Spark tests pass, ruff clean. **The dedup key stays** run, validation
period, `resolved_input_hash`: audit-log entries hold no framework version (`Entry` in
`config/replay.py`), and adding one changes the log's format; the ML audit judged the key
sound (the period looked at is the same). A169 is therefore the key without the version.
Docs to follow: `evaluation.md`'s warnings table rows for the cut and for against EDA.

**Training builder's fix round is back (2026-11-24):** all eight items done; 149 non-Spark
tests pass, ruff clean. `tasks.few_events(clients, rows)`; the task specs' `few_events_warning`
entries are gone; codes `level_factor_undefined`, `level_factor_no_interval`,
`level_factor_wide` (`calibrate.LEVEL_WARNINGS`); `PRUNING_CAVEAT` under the selection view's
dropped table; the drop-refit print inside `drop_and_refit`. `training.md` is brought in line
on the main thread (twelve codes, the table rows, `tasks.few_events`).
**Open risk it confirmed (Q706):** a column-indexed parameter set in `training.search_space`
(XGBoost `interaction_constraints`, `feature_weights`; CatBoost `ignored_features`,
`per_float_feature_quantization` and others) is passed as written into drop and refit's
smaller frame, so the library fails there, after the whole search. Default: declare drop and
refit "not available: reason" up front when the kept family's space sets such a name (D-035),
in the leftovers batch; for now a known limit in guide 2 §5.
Still running: the Evaluation views builder `af96491df22deaca1`.

**State at the last checkpoint (2026-11-24, after all three fix rounds):**
- Views builder's round merged: `evaluation/views_importance.py` (view 8), `effects.eda_opposition`
  (`agreeing_share`, `opposing_share`, `against_eda`), six explanation notes in
  `views_summary.how_to_read`, the limits line with validation's two numbers. Main thread: a
  cluster the others cannot replace is not named again as "no measurable loss when shuffled".
- Merged state: ruff clean (184 files), 371 non-Spark tests pass. **The full suite is running
  in the background** (`scratchpad/full_suite.txt`, `-m "slow or not slow"`, deadline 3,500 s).
- Docs brought in line on the main thread: `evaluation.md`, `reporting.md`, `architecture.md`,
  `training.md`, `docs/decisions.md` (D-140 (e): the undo check dropped, drop and refit; D-141
  (f) importance three ways and effects against EDA, (j) warnings as records, (k) the `run`
  entry), `lessons.md` T53, `docs/UPDATES.md` (two status rows and a log line for 2026-11-24).
- Guide 2 and guide 3 are edited (guide 3: §1, the route, A108, A113, A120, A129, A158, new
  A167, A168, A169, the line counts). Both still lack §4's row for this iteration's runs.
- **Left:** the suite's result; notebooks 04 then 05 executed in place on
  `conf/local/cc_acquisition.yml` (r002's facts into both guides' §4); `review_iteration.md`
  rewritten (plan above; Q701–Q706, A165–A171); `worknotes/log.md`; `00_modelling_helper`'s
  description of the old permutation table; doc-sync; the report to the EDS.

**Checkpoint 16:35 (2026-11-24):** `review_iteration.md` is rewritten (§1.4 answers verbatim,
§1.5 the batch as built, §1.6 defaults A165–A171 and questions Q701–Q706, §1.7 checks and
what to review first); `worknotes/log.md` has the entry; guide 2 §1 lists Q701–Q706. The EDS
went offline for a while and asked that the work continues. **Left, in order:**
1. the full suite's result (`scratchpad/full_suite.txt`; started 16:14, about 33 min; if the
   deadline killed it or it failed, fix and rerun what failed);
2. notebook 04, then 05, executed in place on `conf/local/cc_acquisition.yml` (background,
   `caffeinate -i`, one at a time; `jupyter nbconvert --to notebook --execute --inplace`);
3. r002's facts and the suite's result into guide 2 §4, guide 3 §4 and
   `review_iteration.md` §1.7 (drop-and-refit's seconds, what pruning dropped, the clusters
   the others cannot replace, the effects against EDA);
4. doc-sync, then the report to the EDS (per delegated piece: agent, model; what to review
   first; open risks: Q701, Q702, Q706, nothing committed).

**Checkpoint 16:47 (2026-11-24):** the full suite stood still at 946 of 1,363 tests, all
passed, no failure: the laptop changed network at 16:32 and Spark's driver was bound to the old
address (new trap T55 in `docs/context/lessons.md`). It was killed; the 417 tests it never
reached (from `tests/test_modelling_acceptance.py::test_the_validation_auc_is_not_above_the_oracle`
on, list in `scratchpad/collected.txt` from line 947) run in the background as `bi9bm414g`
with `SPARK_LOCAL_IP=127.0.0.1`, output `scratchpad/suite_rest.txt`, deadline 2,700 s from
16:46. **Every Spark command from now on starts with `SPARK_LOCAL_IP=127.0.0.1`**, the
notebook runs too: `SPARK_LOCAL_IP=127.0.0.1 caffeinate -i perl -e 'alarm shift; exec @ARGV'
2400 jupyter execute --inplace --timeout=-1 notebooks/04_training.ipynb` (`jupyter nbconvert`
is not installed; r001 took 403 s of Training and 117 s of Evaluation before drop and refit).
Report the suite as "946 passed before the network change, the other 417 in a rerun", not as
one clean run.

**Checkpoint 17:25 (2026-11-24):** the rerun of the 417: 416 passed, 1 failed in 31 min 52 s
(`tests/test_run.py::test_example_configs_share_one_model_input` asserted that notebook 01
names `conf/base/cc_acquisition.yml`; the guide cell stopped naming the example in this
iteration and the setup cell names the local copy, so the assertion was stale: it now checks
the two file names, and passes with `tests/test_code_rules.py`, 6 passed). So the suite is
946 + 416 passed and that one fixed and rerun alone. Notebook 04 runs in the background as
`ba5wff635` (in place, loopback, deadline 3,000 s from 17:22, output `scratchpad/nb04.txt`);
then notebook 05 the same way; then `python scratchpad/run_facts.py
data/cc_acquisition/06_models/r002` for the facts. In-place outputs make
`test_notebooks_are_committed_without_outputs` fail until cleared: tell the EDS, and clear
them before any commit.

**Checkpoint 18:35 (2026-11-24): iteration 1 is finished and reported to the EDS; nothing is
running; nothing is committed.** Notebooks 04 and 05 ran in place (9 of 9 and 17 of 17 cells,
no error) and wrote `r002`: the same model hash as `r001` (`ed18a40cbae3`, XGBoost, 38
features, pruning dropped 15), Training 384 s (drop and refit 41), Evaluation 113 s. The
facts are in `review_iteration.md` §1.7, guide 2 §4 (two rows), guide 3 §4 (two rows),
`worknotes/log.md` and `docs/UPDATES.md` ("Verified"). Every checkpoint above this one and
the "Next steps" below are done or overtaken. **Waiting on the EDS:**
- answers to Q701 to Q706 and vetoes on A165 to A171 (`review_iteration.md` §1.6);
- "commit": first clear the outputs of notebooks 04 and 05 (they hold home paths, and
  `test_notebooks_are_committed_without_outputs` fails until then), then commit to main with
  a message;
- drop and refit's floor: all 16 clusters outside the four show a rise of 0.1% to 0.2% of the
  loss, about one SD, `product_cnt` included; not investigated (T53 is the likely cause);
- still open from before: delete `plan.md`? The committed notebooks name the gitignored
  `conf/local/cc_acquisition.yml`; `__version__` is still 0.5.0;
- four Java processes started 10:30 to 13:40 are still alive (probably the EDS's notebook
  kernels in the editor): not touched.

## Next steps, in order
1. After the doc writers finish: nine broken links `config.md#the-modelling-fields-stage-3` →
   `#the-modelling-fields` in `training.md` (3), `evaluation.md` (4), `model_bundle.md` (1),
   `modelling_faq.md` (1).
2. Fix the review findings; consider moving the importance helpers out of
   `views_explain.py` (417 lines) into `views_importance.py`; consider capping the second
   "measurable" sentence (it can list many small clusters).
3. Execute notebooks 04 then 05 in place on `conf/local/cc_acquisition.yml` (one Spark job at a
   time, `caffeinate -i`, a deadline): r001 is unreadable after the rename, EDA and Feature
   Checks artifacts stay valid. Record r002's facts (features, pruned, family, drop-and-refit
   seconds, the features against EDA) for the guides.
4. Review guides, small edits only: guide 2 line 20 (pruning), the step list (drop and refit),
   §1 (no open question left of Q690/Q692; point to the new ones), §2 route (A138 gone, the
   notebook bullet, the test name `test_a_pure_noise_candidate_is_dropped_not_undone` no longer
   exists: `test_pruning_drops_what_the_best_noise_column_beats`), part 2 (no
   `_comparison_configuration`, the A88/A138 bullet), §4 (the "undone" rows predate the
   change; add this iteration's checks), §5 known limits; the module line counts in brackets.
   Guide 3: §1, the notebook bullets (lines 36 to 49), A108 (line 364), A120 (257), the
   permutation part (306 to 319), "Seventeen views" (336), the warnings' shape (108), §4.
5. `review_iteration.md` rewritten for iteration 1; `worknotes/log.md` entry; `docs/UPDATES.md`
   status line; `docs/decisions.md` (the undo check's removal, warnings as records, drop and
   refit, the `analysis` name: extend the adjacent D-rows, re-read the highest D-number first);
   `docs/roadmap.md` if an OD changes; doc-sync.
6. The full suite once in the background at the very end; then the report to the EDS with the
   routing table's outcome, what to review first and the open risks.

## Questions to raise with the EDS (number from Q701 after re-reading the highest)
- Should Training warn when `direction_agrees` is false (7 of 38 in r001)? Default: no.
- EDA's and Feature Checks' warnings as records with advice too? Default: not now.
- Still open from before: delete `plan.md`? The committed notebooks name a gitignored config.
  The leftovers batch (guide 2 §5, guide 3 §5, `reporting.md`, `training.md`).

## Gotchas
- Subagents run no Spark; one Spark job at a time and none while agents run pytest.
- The shell's working directory can drift into `worknotes/m2_3_modelling`: use absolute paths.
- macOS has no `timeout`: `perl -e 'alarm shift; exec @ARGV' <seconds> <command>`.
- Re-read the highest numbers right before numbering: A164, Q700, R89.
