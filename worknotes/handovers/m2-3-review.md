# Handover: m2-3-review
_Written: 2026-12-09, iteration 2 built, reviewed and verified, not committed (the
blocks below tell the build in order; the last dated block is the state) · branch: main · last
commit: `0d58ba3` "M2.3 pre-review commit" (holds iteration 1, notebooks without outputs) ·
uncommitted: `worknotes/m2_3_modelling/review_iteration.md` (§2), `docs/roadmap.md` (one
backlog row), `worknotes/log.md`, this file_

## Goal
The EDS's joint review of M2.3 major steps 2 (Training) and 3 (Evaluation), in this chat. The
EDS vetoes defaults by A-number, answers questions and sends remarks; answers go in chat first
and the edits follow the EDS's go in one batch (`CLAUDE.md` §8). Every iteration is logged in
`worknotes/m2_3_modelling/review_iteration.md`. Commit only when the EDS says so.

## State
- **Iteration 1 (2026-11-24):** built, reviewed, verified, committed by the EDS in `0d58ba3`.
  Record: `review_iteration.md` §1. The fresh run is `r002`
  (`data/cc_acquisition/06_models/r002/`, gitignored).
- **Iteration 2 (2026-12-09): proposed, waiting for the EDS's go.** The EDS answered Q701 to
  Q706 and sent 24 remarks (R90 to R113). Their words and every answer are in
  `review_iteration.md` §2 (§2.1 the answers verbatim, §2.2 the explanations, §2.3 the
  remarks, §2.4 the questions Q707 to Q716, §2.5 the batch in build order). The same answers
  went to the EDS in chat. Two research agents (Opus) gathered the facts; both finished,
  nothing is running.
- Edited in this iteration so far: the Phase 2 backlog row for Q704 (`docs/roadmap.md`), the
  log entry, the memory note on trusting the user's settings.

## Iteration 2 is being built (the EDS's go, 2026-12-09, answers verbatim in `review_iteration.md` §2.5)
Deviations from the proposal: Q712 no (curves stay core, one line on ROC against capture);
Q713 no (whiskers stay one SD); Q706 default (leftovers batch, not now); Q716 when the review
closes; R102 cells into the FAQ and notebook 02; R107 into `training.md`; Q708 marked as a
simplification candidate (roadmap backlog row written).

**Wave 1, spawned 14:40, all in the background (no Spark on the main thread meanwhile):**
1. builder (Opus): selection: `PRUNE_DRAWS = 10`, `PRUNE_HITS = 5`, columns `hits` and
   `client_hits`, warning `pruning_differs_per_client` (5% of the contribution share),
   `training.selection.protect`, warning `protected_feature_not_in_force`, the floor first,
   `check_reserved_names`, the Training table version bump. Owns `selection.py`, `gate.py`,
   `train_data.py`, `ledger_run.py`, `signoff.py`, `tables.py`, `training_views.py`,
   `run_artifacts.py`, `TEMPLATE.yml`; shares `config/schema.py` and `training/run.py`.
2. builder (Opus): search refusals: `trials_raised_to_two`, `search_tried_one_configuration`,
   `search_not_at_starts`. Owns `search.py`, `automl.py`; shares the same two files.
3. builder (Sonnet): Evaluation's views (two slice tables, strata caption, ROC line,
   waterfalls' one scale, effect labels, metric names, `rate_band_max`, two comments).
4. builder (Sonnet): cells in `eda_fc_faq.md` and notebook 02.
5. doc-writer (Opus): level 2 of `evaluation.md`.
6. code-reviewer (Opus): the read-only sweep for mergeable checks (Q715).

**Back and read by the main thread (15:00):** piece 4 (the FAQ entry "What is a cell?" and
notebook 02's opening cell; `test_code_rules` 5 passed), piece 5 (`evaluation.md` → "How one
run flows", ten steps; it follows the code where guide 3's "In short" has the explanation
tables before the drift reference: fix the guide's order with its small edits), piece 6 (the
sweep: about 355 functions scanned, 12 adjacent-call groups). Pieces 1, 2, 3 still run.

**Also back and read (15:40):** piece 2 (search refusals: diff read, matches Q711; it added
`asked_budget` in `config/schema.py` beside `split_budget`, which now raises shares below two
to two, so `compare_runs`' `budget_trials` shows the raised numbers; docs still describe the
refusals: `training.md` "The search" items 2 and 8 and "Training's warnings") and piece 3
(Evaluation's views: diff read). Main-thread edits on piece 3: `_bar_reading` now dispatches
on `LINK_BY_OBJECTIVE` through `BAR_READINGS` in `views_explain.py` (was string matching on
the scale wording; the test sets the run's objective per case); the contract log key `max`
is `rate_band_max` (`tasks.py`, one line in `tests/test_contract.py`). Non-Spark tests and
ruff pass; the Spark tests of `test_evaluation_report.py`, `test_contract.py` and the
Training ones wait for the Spark batch. Open for the review guide: the header "area under the
ROC curve" is wide (kept spelled out, as the EDS asked). Only piece 1 (selection) still runs.

**Wave 2 (16:30): all of wave 1 is in and read.** Piece 1 (selection) matches the brief;
main-thread edits after it: `STAGE_SCHEMA_VERSIONS["training"]` 3 → 4 (`artifacts.py`), a
format slip in `run.py`. The sweep's merges are applied (Sonnet builder, diff read):
`check_panel` (one error, no cap on the differences listed, two private helpers) and
`_check_training_files`; three helpers inlined. Evaluation's and reporting's docs are updated
(Sonnet doc-writer; not yet read in full by the main thread). Main thread: `docs/decisions.md`
D-140 (c) and (e) rewritten in place (source added: Kursa and Rudnicki 2010, checked on the
web); guide cells of notebooks 04 (`selection-md`), 05 (`curves-md`, `waterfalls-md`) and 00
(`training-tables-md`, `training-ledger-md`) edited as JSON. Non-Spark tests: 267 passed.
- **Running:** the Training docs (doc-writer Opus, `training.md`, `config.md`,
  `modelling_faq.md`); the Spark batch in the background (nine test files, log in the
  scratchpad `spark_batch_1.log`, 50-minute deadline); four reviews told to run no pytest (ML
  audit on Fable xhigh; code review, silent failures, compatibility on Opus high).
- **Then:** fix or justify every finding (a fix goes back to the builder that wrote it unless
  it is one edit); read the three docs' diffs in full; `training.md:1112` still has the old
  `waterfall` signature; notebooks 04 and 05 in place on a fresh run (`r003`); the full suite
  once; guides 2 and 3 (small edits: "In short" steps 1 and 3 of guide 2, the step order of
  guide 3, A140, Part 2's order, stale function names, the state lines); `review_iteration.md`
  §2 to "built" with §2.6 as built and §2.7 what the reviews raised; log; `docs/UPDATES.md`;
  the report with `/efficiency`.

**The four reviews are in (17:20); no blocker. Decided, to send to the selection builder
(`adedb7bb472a4cd79`, via SendMessage) in ONE fix message once the Spark batch reports:**
- **ML audit S1 (must reach the EDS first in the report): the "about 1.5%" is wrong.** The ten
  draws share the feature and the target, so hits are not independent: measured by the auditor
  on 20 simulated panels (script: scratchpad `prune_sim.py`) a pure-noise numeric column
  passes 5 of 10 in 11% (66 of 600), a noise column constant per client 28% (56 of 200), a 5%
  flag 0 of 120, and a noise column that cleared a 2 SE floor on the same rows 7 of 8. Ten
  draws make the verdict independent of the seed; they do not lower the false-keep rate (the
  single draw: 17%). The "beats the noise in x% of draws → kept" table stays right. Default
  taken: the rule as the EDS approved it (10 draws, 5 hits) stays; every statement of 1.5% is
  corrected to the measurement (`run_artifacts.py:52`, `PRUNING_RULE` in
  `reporting/training_views.py`, D-140 (e), `training.md` "What the rule guarantees",
  `modelling_faq.md`, `review_iteration.md` §2.2 gets a correction note, not a rewrite). New
  question for the EDS (number it after re-reading the highest Q; expected Q717): the lever
  for a lower rate is the noise columns per draw (a noise column beats the best of m with
  1/(m+1) per draw, by construction), e.g. 3 draws × 45 columns at similar cost; a researcher
  (Opus) measures the variants with the auditor's script after the Spark batch, so the
  question comes with numbers.
- **ML audit S2: floor first can lose a cleared null pattern** (its carrier loses its cluster
  to a member with other nulls; the old order kept a carrier). Fix designed: a helper
  `_cleared_patterns(table, features, floor_z)` shared with `_null_carriers`;
  `apply_cluster_rule(..., patterns)` keeps, for each cleared pattern none of whose members
  would survive the cluster rule, the member with the highest value: outcome `passed`,
  `cleared_by` `null_pattern`. Nothing when the floor is off.
- ML audit notes taken: the per-client pass seeded `[seed, draw, 1]`; the selection view lists
  the kept features on the margin (hits below 7 or `client_hits` below 5), since only dropped
  rows show hits today. Not taken: hits columns in the per-run ledger (the doc says the
  selection table holds them). To confirm with the EDS in the guide: a `keep` now evicts a
  stronger cluster mate (Q709's default).
- Silent failures: report the per-client pass's empty draws too; refuse a non-finite share in
  `_noise_shares`; no `search_tried_one_configuration` when the family has no ranged leaf
  (`starts` empty: verify); `check_panel` lists six differences "and n more". Not taken: a
  finite check on the waterfall's base value.
- Code review: `run.py:9` and `:204` docstrings (order); `void` → `empty_draws`; the verdict
  in one expression; `_hits(*…)` in two lines; `capture_view`'s `heads` as a tuple and the
  caption "The fixed depths 1% to 50% that are not declared slices"; `labelled_metrics` one
  rename; `curves_view` docstring names its line; the four comment nits; `< PRUNE_HITS` in
  the test. Not taken, each with its reason for §2.7: `check_search` split (same point, same
  inputs: R104), the bar numbers said twice (the EDS asked for both), `uniformtext`.
- Compatibility: `LEDGER_RUN_SCHEMA_VERSION` 3 → 4 (docs already say 4: `feature_ledger.md`,
  `model_bundle.md`, `architecture.md`, `training.md`); `training.selection.protect` into
  `LOGGABLE_SETTINGS` (then `config.md`'s row reads "yes (Training)"). Not taken: `_mismatch`
  naming the format before the digest (0.x, the outcome is right; OD-29 covers defaulted
  fields in the hash).
- Docs read in full by the main thread: `training.md` (run flow, Selection), `config.md`,
  `modelling_faq.md`; main-thread doc fixes: glossary (two entries), T54, the ledger and
  bundle docs, the inventory's three versions, `waterfall`'s signature in `training.md`.

**Fix round done (18:10), read by the main thread.** The builder applied every item above.
The S2 fix was narrowed after my first spec proved too broad: `_promised_patterns(floor,
patterns)` keeps only the cleared patterns the floor acted on (a floor row names a member in
`represented_by`, or a member passed on `null_concordance`); `training.md` and D-140 (e) say
so. `prune_features` returns `(final, rows, {"row": n, "client": n})`. The Spark batch before
the fixes: 146 passed in 15 min 44 s (the acceptance setup 331 s). The EDS has been told of
S1 in chat (the wrong 1.5%), with Q717 announced; the docs carry the audit's numbers.
- **Running:** the researcher (Opus, `a963e23a61cbf957f`) measuring the pruning variants
  (m noise columns × R draws × h hits) with scripts in the scratchpad.
- **Next, in order, nothing else running first:** (1) notebooks 04 and 05 executed on a fresh
  run (`r003`) with `jupyter nbconvert --execute` into the scratchpad, since the committed
  notebooks hold no outputs (say so in the report); (2) the full suite once, in the
  background under `caffeinate` with a deadline; (3) meanwhile `review_iteration.md` §2: the
  state line to "built", a correction note under §2.2's item 4 (the 1.5%), §2.6 as built,
  §2.7 what the reviews raised with each default and reason, §2.8 Q717 with the researcher's
  table, §2.9 what was run; guides 2 and 3 small edits; `worknotes/log.md`;
  `docs/UPDATES.md`; (4) the report: S1 and Q717 first, one line per delegated piece, the
  open points (N1: a `keep` now evicts a stronger cluster mate; the wide ROC header; the
  pruning time), and an offer of `/efficiency`.

**Records written while the researcher measures (15:45).** Done and read: `training.md`
synced to the fix round (doc-writer, Opus); `review_iteration.md` §2.2 correction note, §2.6
as built, §2.7 the reviews with defaults A172 to A179; guide 2 (In short, §1 now Q717 and
A172, A140, Part 2, the hit count, `check_search`, the known limits) and guide 3 (state, the
step order, §1); `TEMPLATE.yml`'s prune comment; one line in `evaluation/explain.py` (the
contribution sum check refuses a NaN, A176). Non-Spark tests of the touched modules: 351
passed; ruff clean.
- **Still owed, in order:** when the researcher reports: §2.8 Q717 with its table and my
  recommendation, and the figures in `training.md`, D-140 (e), the FAQ, `PRUNING_RULE`, guide
  2 only if they differ from the auditor's (11%, 28%, 0 of 120, 7 of 8). Then the full suite
  once (`SPARK_LOCAL_IP=127.0.0.1 caffeinate -i perl -e 'alarm shift; exec @ARGV' 4500
  .venv/bin/python -m pytest -m "slow or not slow" -q`, background, log in the scratchpad),
  then notebooks 04 and 05 in place on a fresh run `r003` (`jupyter execute --inplace
  --timeout=-1 --kernel_name=python3`; they keep their outputs for the EDS, so
  `test_notebooks_are_committed_without_outputs` fails until they are cleared before a
  commit: suite first). Then §2.9 (what was run, `r003`'s numbers,
  `timings.seconds.selection`), the state line of §2 to "built", the run rows in guide 2 §4,
  the log entry (top entry of `worknotes/log.md`, a 2026-12-09 line "iteration 2 built"),
  `docs/UPDATES.md` rows 26 and 27, the final report.

**The researcher is in and Q717 is written (16:00).** `review_iteration.md` §2.8 holds its
table and my recommendation (45 noise columns × 3 draws, kept at 2 hits; until answered the
rule stays as built). Its figures repeat the auditor's, so no doc figure changed. Also done:
trap T56 (`docs/context/lessons.md`), the 2026-12-09 lines in `docs/UPDATES.md` (status rows
and log) and `worknotes/log.md` (the checks line still to add).
- **Running:** the full suite in the background (task `byid9i7og`, log in the scratchpad
  `full_suite.log`, deadline 80 min, started about 15:50). Nothing else.
- **Then:** notebooks 04 and 05 in place (`r003`); §2.9; the state line of §2; guide 2 §4's
  run rows; the checks line in the log; the final report (S1 and Q717 first, A172, one line
  per delegated piece, the notebooks holding outputs, an offer of `/efficiency`).

**Q717 answered by the EDS (2026-12-09): "Keep it as built, but be transparent about metrics
and add to phase 3 wishlist for this to be parametrized".** Applied: `review_iteration.md`
§2.8 (answer verbatim and outcome), `training.md` → Selection (both error rates measured and
the table "The constants are a trade-off"), D-140 (e), the Phase 3 wishlist item in
`docs/roadmap.md`, the FAQ, guide 2 §1. **Owed after the suite ends (no `src/` edit while it
runs):** one clause in `PRUNING_RULE` (`reporting/training_views.py`) stating the other
error too (a real feature with an AUC near 0.52 passes about half the time), then the
non-Spark tests of `test_training_tables.py` and `test_reporting.py`; then the notebooks.

**The full suite passed (18:40): 1,382 passed, none failed, 46 min 43 s by pytest's clock**
(the Mac slept with the lid closed for over an hour meanwhile; started before the Q717 doc
edits and the `PRUNING_RULE` sentence, which is the only `src/` edit after it: 34 non-Spark
tests of `test_training_tables`, `test_reporting`, `test_code_rules` pass, ruff clean).
- **Running:** notebooks 04 then 05 in place (task `bi3ln40zj`, log in the scratchpad
  `notebooks_r003.log`, deadline 45 min).
- **Then:** read `data/cc_acquisition/06_models/r003/` (`training/training.json`: laps,
  selection counts, warnings; `evaluation/evaluation.json`), write `review_iteration.md` §2.9
  and the state line of §2 to "built", guide 2 §4's run rows, the checks line in the log,
  the final report.

**Iteration 2 is finished and reported to the EDS (2026-12-09, evening): built, reviewed,
verified, not committed.** Notebooks 04 and 05 ran in place on `r003` (no error; they hold
their outputs, so `test_notebooks_are_committed_without_outputs` fails until they are
cleared before a commit). The record is complete: `review_iteration.md` §2.6 to §2.9; guides
2 and 3, the log, `docs/UPDATES.md`, T56, D-140 (e), the Phase 3 wishlist item are written.
Nothing is running.
- **Waiting on the EDS:** vetoes of A172 to A179 (A172 first), the next remarks, the word to
  commit (clear the outputs of notebooks 04 and 05 first), the word to close the review
  (then Q716's subfolders, the bump to 0.6.0, Q706 and the leftovers batch).
- Everything above this block in this section is history of the build; the repo files it
  names are the source of truth.

**2026-12-10: the EDS's four remarks on iteration 2, answered and applied (record:
`review_iteration.md` §2.10; nothing committed).**
- Q706, Q716 and the bump to 0.6.0: the EDS confirmed them at their defaults; they wait only
  for the review's close.
- A172 vetoed and changed: `apply_cluster_rule` takes the strongest member as representative
  again, a protected member stays beside it (`tests/test_selection.py` 34 passed; `training.md`,
  `config.md`, D-140 (e), guide 2 follow). `r003` has no protected feature: no rerun needed.
- The effect chart's x titles: two lines at `EFFECT_AXIS_TITLE_SIZE` 10 (Sonnet builder; seen
  in a headless Chrome render: `fig.to_html` plus `Google Chrome --headless=new --screenshot`).
- The final 40 against the truth, measured on the main thread without Spark (scratchpad
  `truth/`: `build_sample.py`, `analyse.py`, `drops.py`; the canonical dataset's oracle, since
  the model input is built from `data/01_raw/synthetic_canonical`). Numbers in §2.10.
- **Q718 is open** (the loss chart by correlated family; default yes, with the leftovers
  batch). Next free numbers: Q719, A180.
- Notebook 05 was run again in place on `r003` (2026-12-10, 17 of 17 code cells, no error,
  Evaluation without a warning; its six effect charts show the two-line labels). Nothing is
  running. Notebooks 04 and 05 still hold outputs (clear before a commit).
- **Waiting on the EDS:** Q718; vetoes of A173 to A179; the word to commit; the word to close
  the review (then the leftovers batch with Q706 and Q718, Q716's subfolders, 0.6.0).

**2026-12-10, later: Q718 and Q719 answered and being built (record: `review_iteration.md`
§2.10; nothing committed).**
- The EDS: Q718 = both charts (the current one retitled by feature, a family chart with a
  members table under it), built now; Q719 = (a) the `unused` rule and (b) 7 hits; A180 (no
  switch: the rule runs with `selection.prune`) and A181 (margin list below 9 hits) confirmed.
  "only run narrow tests ... no need for a full suite. Do rerun the notebooks though."
- Built by two Opus builders, read and integrated on the main thread: `run_artifacts.py`
  (`PRUNE_HITS` 7, `RULES` + `unused`, `LEDGER_RUN_SCHEMA_VERSION` 5, `LOSS_LEVELS`,
  `FAMILY_ASSOCIATION` 0.7, `DROP_REFIT_COLUMNS` with `level`), `training/run.py` (11 steps:
  `_judged_fold_models`, `_final_model`, `_fit_out_of_fold`), `train_data.drop_unused_features`,
  `selection.apply_unused_rule`, `fold_models.features_in_model`, `search.rebuild_parameters`
  (drop and refit uses it too), `ledger_run` (`unused_*` columns), `training_views`
  (`MARGIN_HITS` 9, the rule texts), `drop_refit.py` (`feature_families`, two levels),
  `evaluation/permutation.py` (`families` argument, `level`), `views_importance.py` (two
  charts), `explain_charts.importance_losses(table, title, unit)`; `tests/test_calibration.py`
  fixed for the split step. 167 non-Spark tests passed after integration.
- The simulation at 7 hits (scratchpad `variants/aggregate.py 5,10,7`): 48/839 per row, 60/300
  per client, 58/68 floor nulls, 49/60 at AUC 0.54, 24/60 at 0.52, all from 0.57.
- D-140 (e) and D-141 updated on the main thread.
- **Reviews are in and applied** (code-reviewer and compat-guardian on Opus, the ML audit on
  Fable: no blocking issue): `STAGE_SCHEMA_VERSIONS` Training 5, Evaluation 4; the margin
  list leaves out what `unused` dropped; `FAMILIES_ALONE` reworded; `narrow_features` public
  and shared with drop and refit (`_parameters` gone); `judged_model` gains
  `searched_features`, `final_features`, `final_list_loss` (a print when the lists differ);
  `training.json` gains `pruning: {draws, hits}`; `RULE_VALUES` in run order; the "costs
  nothing" sentence qualified in D-140 (e) and training.md (column sampling below 1 makes the
  refit a new draw). `tests/test_training.py::test_the_kept_model_is_the_one_the_search_judged`
  now reads `judged_model` (the `oof` table is the final list's).
- **Docs:** the doc-writer (Opus) updated training.md, evaluation.md, reporting.md,
  feature_ledger.md, config.md, model_bundle.md, glossary, modelling_faq, architecture,
  notebooks/README, TEMPLATE.yml; the main thread updated notebook 04's `selection-md` and
  notebook 00's two guide cells. Not read in full yet: skim evaluation.md item 6, reporting.md
  view 8, feature_ledger.md. Stale and not touched: `docs/UPDATES.md` lines ~49 and ~127,
  `docs/roadmap.md` ~236 ("three selection rules", "5 of 10"): sync at the review's close.
- **Open points for the report to the EDS:** (1) "family" now names a model family and a
  feature family (glossary has no entry for the second): naming to confirm; (2) Q720: a
  column-indexed constant in `training.search_space` (XGBoost `interaction_constraints`,
  CatBoost `ignored_features`) reaches the kept model with shifted indices once a rule narrows
  the frame; default: refuse it at config load while any selection rule is on; not built;
  (3) the fold loss on the final list can differ from the searched list's (regression fixture:
  15,680 against 15,670); report both for the fresh run.
- **Tests on the final code:** the Spark pass before the review fixes: 117 passed; after
  them the non-Spark set: 193 passed (one expected message in `tests/test_search.py` updated
  for the reworded judged-model error).
- **Done (2026-12-10):** the chained job passed (58 Spark tests on the final code; notebooks
  04 and 05 in place on `r004`, 9 of 9 and 17 of 17 code cells, no error, no warning).
  `r004`: 124 → floor −17, cluster −53, prune −18 (36), `unused` −7 in four fits → 29 final;
  all 13 carriers in; test AUC 0.7904 (r003 0.7902), log loss 0.09637 (0.09642); truth R²
  0.8837 from the 29 (0.8841 from r003's 40); fold loss 0.098337 searched, 0.098286 final.
  Families of two or more: 3 (the salary pair +0.25% ± 0.11% together, +0.05% each alone).
  Recorded in `review_iteration.md` §2.10 ("as built"), the review guide §1 and route item
  1, `worknotes/log.md`. The report to the EDS was sent in chat.
- **Not done:** the full suite (the EDS: narrow tests only); the rendered family chart was
  not looked at in a browser (titles and tables checked in the notebook's outputs);
  `docs/UPDATES.md` ~49/~127 and `docs/roadmap.md` ~236 still say three rules / 5 of 10 (sync
  at the review's close); the doc-writer's diff was read in training.md's selection part
  only.
- **2026-12-10, the EDS asked what the "leftovers batch" is:** answered in chat (my own
  working name for the small agreed fixes deferred to the review's close; today it holds
  only Q706, which Q720 widens and would replace).
- **2026-12-10, later:** the EDS settled Q720 at its default and confirmed A182 and A173 to
  A179; asked what else to build and test before the close. Proposed in chat (waiting for
  the go): build Q720, read the doc diff in full, sync UPDATES/roadmap, Q716's subfolders,
  0.6.0, the FAQ and the worknotes clean-up; test the full suite once, a rerun of Training
  for the same hashes, a run with a protected feature, the regression use case end to end,
  the family chart seen in a browser. The "Open with the EDS" line below is older.
- **Open with the EDS:** Q720 (column-indexed search-space constant; default: refuse at
  config load while a selection rule is on, leftovers batch); A182 (the word "family" for
  features); vetoes of A173 to A179; the word to commit (clear the outputs of notebooks 04
  and 05 first; `tests/test_code_rules.py::test_notebooks_are_committed_without_outputs`
  fails until then); the word to close the review (then the leftovers batch with Q706 and
  Q720, Q716's subfolders, 0.6.0). Next free numbers: Q721, A183.

**The sweep's merges, decided, to apply after wave 1 (a Sonnet builder; files are owned by
pieces 1 to 3 until then):**
- `run_artifacts.py`: `_check_resolved_config` + `_check_training_tables` into
  `_check_training_files(folder, features)` (one caller, no test changes).
- `training/gate.py`: `check_counts` + `check_kinds` into one `check_panel(population,
  eda_population, ledger, kinds)` raising one error that names every difference (one caller
  in `_open_run`, six test calls in `tests/test_training_tables.py`). The reviewer called it
  borderline; merged because the EDS's remark came from this file and both refuse "the panel
  is not the one EDA described" with the same advice.
- Inline the one-line single-caller helpers `evaluation/views.py::_plain_metrics`,
  `evaluation/compare.py::_training_config` (keep its "read before Spark" as a comment) and
  `training/run.py::_versions`.
- Left as they are, with the reviewer's reasons for the review record: `card.py`'s
  `_require` + `_check_evaluation`, `run_artifacts.py`'s `_check_training` +
  `_check_run_pieces`, the two warning builders in `_open_run`, `fit_train_encoder` +
  `encode_and_screen`. Noted, not merges: the null-fold check exists twice
  (`fold_models._fit_folds`, `automl.fold_splitter`); `meta._summary` and
  `views_summary._headline_numbers` run the same loop.

**After wave 1:** read every diff; non-Spark tests and ruff; decide the sweep's merges and
give them to a Sonnet builder; doc-writer (Opus) for `training.md` (level 2 from guide 2's
"In short", Selection with the new rules and R107's case, the warnings table, the search,
the Phase 3 line on a linear family's coefficients), `config.md` (`protect`), the view texts
in `evaluation.md`, `feature_ledger.md` and `model_bundle.md` if a format moved; the decision
log (D-140 (e), sources checked first); notebook 04's guide text; the four reviews (ML audit
on Fable); a Spark batch; notebooks 04 and 05 in place on a fresh run; the full suite once;
both guides (small edits); `review_iteration.md` §2 to "built"; the report with `/efficiency`.

## Waiting on the EDS
- The go for the batch, and answers to Q707 to Q716 and Q706 (each has a default; a skipped
  one takes it, unless the whole round goes unanswered).
- Still open from before: delete `worknotes/m2_3_modelling/plan.md`? The committed notebooks
  name the gitignored `conf/local/cc_acquisition.yml`. Drop and refit's own floor of 0.1% to
  0.2% of the loss (all 16 clusters outside the four positive in `r002`; not investigated,
  T53 the likely cause). The leftovers batch (guide 2 §5, guide 3 §5).

## On the go: what to build, with the places found
Order and content: `review_iteration.md` §2.5. Start with the `delegation` skill and a routing
plan (Fable keeps the pruning rule's design, the integration and the ML-correctness audit).
- **Selection** (`src/core_modelling/training/selection.py`): `prune_features` (65 to 83) and
  `prune_by_importance` for the ten draws and the hit count (Q707) and the second pass with
  noise drawn per client (Q708); `apply_cluster_rule` (91 to 124: a kept member competes and
  is `protected` when it loses) and `apply_floor` (127 to 168), `_null_carriers` (171 to 193)
  for the protected list (Q709) and the floor first (Q710, `screen_features` holds the
  order). `kept` is `cfg.features.kept`, filled by the audit log's replay. The config's
  `Selection` model is `config/schema.py:551` (`floor_z`, `prune`); the new field is
  `protect: list[str] = []`. Binomial facts for the docs: a hit has 1/6 under noise; kept at
  5 of 10 a noise column survives 1.5% (3 of 5: 3.5%); a feature at 80% per draw is kept
  99%, 60% 83%, 50% 62%, 40% 37%, 30% 15%.
- **Search refusals** (Q711): `split_budget` (`config/schema.py:986` to 993, A140);
  `check_search` (`training/search.py:83` to 119). FLAML 2.7 at one trial logs no trial
  record (checked by the research agent).
- **Views:** `capture_view` (`evaluation/views.py:186` to 200, the `declared` column from
  `slices.py`'s `configured`); `VIEWS` (`evaluation/report.py:50`, `curves` is core); the
  importance chart (`reporting/explain_charts.py:216` to 240, `error_x` one SD; captions
  there and `views_importance.py:133`; the rule `MEASURABLE_SDS = 2`); the waterfalls
  (`explain_charts.py:296` to 356, each its own range; text `views_explain.py:194`); the
  effect charts' bar text (`explain_charts.py:47`, `charts.py:159`, `textposition="auto"`);
  the strata caption; the baselines table's header (`views_summary.py:211`); the row
  contract's printed `max` (`tasks.py:257` to 287, `data.rate_band.max`).
- **Small fixes seen:** `reporting/model_charts.py:7` says the curve tables hold "up to 200"
  rows (`r002` holds 362); `run_artifacts.py:55` says "seeded train rows" for a constant
  Evaluation uses on its test sample.
- **Gate:** `check_noise_names` and `check_derived_names` into `check_reserved_names`
  (`training/gate.py`), then the sweep of Q715.
- **Docs:** "How one run flows" in level 2 of `docs/components/training.md` (line 71) and
  `evaluation.md` (line 63) takes in each guide's "In short"; one line under "The predefined
  path (Phase 3)" on a linear family's coefficients; the owner docs, the decision log (D-140
  (e) holds the selection order), both guides with small edits only.
- **Sources to check before the decision row:** Kursa and Rudnicki 2010 (Boruta), Stoppiglia
  et al. 2003 (a random probe feature), Altmann et al. 2010 (permuted response). Cited from
  memory so far.
- **After the build:** the four reviews, notebooks 04 and 05 in place on a fresh run (clear
  the outputs before any commit), the full suite once (it last ran on 2026-11-24).

## Gotchas
- Subagents run no Spark; one Spark job at a time and none while agents run pytest.
- Start long local Spark runs with `SPARK_LOCAL_IP=127.0.0.1` (T55) and under `caffeinate -i`;
  report a stage's own laps, not wall-clock.
- macOS has no `timeout`: `perl -e 'alarm shift; exec @ARGV' <seconds> <command>`.
- `jupyter nbconvert` is not installed: `jupyter execute --inplace --timeout=-1
  --kernel_name=python3 <notebook>`.
- The shell's working directory can drift: use absolute paths.
- Re-read the highest numbers right before numbering: Q716, A171, R113, and the last D-row.

## Checkpoint 2026-12-10, closing batch (the EDS: "do everything except Build 4", three hours)
- HEAD is `c64e018` (the EDS committed the review changes); everything below is uncommitted.
- Done: Q720 built as an unconditional refusal of a column-position parameter in
  `training.search_space` (`COLUMN_INDEXED_PARAMETERS`, `_check_no_column_positions` in
  `config/schema.py`; stricter than the default "while a rule is on", because drop and refit
  narrows the frame with every rule off too: tell the EDS first); `__version__` 0.6.0 and
  `CLAUDE.md`'s state line; `docs/UPDATES.md` (log entry 2026-12-10, status rows) and
  `docs/roadmap.md`; `conf/local/cc_acquisition.yml` protects `casa_bal` (a cluster loser) and
  `product_cnt` (no split in `r004`). The doc-writer's Evaluation, reporting and ledger text
  was read: nothing to fix.
- Running: a Sonnet builder moves `training/` and `evaluation/` into role subfolders
  (`features/`, `fitting/`, `records/`; `metrics/`, `explanation/`, `views/` with `core.py`,
  `summary.py`, `explain.py`, `importance.py`, `records/`) and fixes imports and paths, docs
  included (not UPDATES, roadmap, decisions, worknotes). `check_card_inputs`' public path moves
  to `core_modelling.evaluation.records.card`.
- Next, on the main thread, one Spark job at a time: verify the move; CLI Training on the
  local config (r005), notebook 04 (r006), compare model hashes and feature signatures; check
  the protected rows; notebook 05; the regression run (config and environment in the
  scratchpad `regression/`, use case `cc_spend`, stages eda to evaluation); the family chart in
  headless Chrome; the full suite once in the background; the docs still owed: config.md and
  TEMPLATE.yml (the refusal), architecture.md (0.6.0, the layout), decisions (D-140 note), log.

## Checkpoint 2026-12-10, closing batch built and tested (the full suite still running)
- Everything of the previous checkpoint's "Next" is done and written to
  `worknotes/m2_3_modelling/review_iteration.md` (the last block: built, tested, A183) and
  `worknotes/log.md`. Nothing is committed; notebooks 04 and 05 hold outputs (`r006`).
- Running: the full suite once, in the background, log in the scratchpad `suite.log`
  (`test_notebooks_are_committed_without_outputs` deselected: it fails until the outputs are
  cleared before a commit).
- Then: report to the EDS. First in the report: A183 (the refusal is unconditional), the moved
  public path of `check_card_inputs`, `product_cnt` not exercising the `unused` rule's
  protected path, the cosmetic wrap in the family table. Left for the EDS: Build 4 (FAQ, the
  research note, the worknotes), clearing notebook outputs and the commit.
- 2026-12-10, later: the full suite passed (1,376 passed, 16 deselected, 29 minutes). The
  batch is reported to the EDS; next is the EDS's word on A183, Build 4 and the commit.
