# Log
Verbose trail behind `worknotes/sync.md`, newest first. Updates on the same topic from the same or
neighbouring days share one entry, each keeping its date. Template and rules: `worknotes/README.md`.

### 2026-12-10 — The Claude configuration audited and aligned
- An audit of everything that loads into a session (`CLAUDE.md`, agents, skills, commands, hooks,
  settings) and the EDS's answers to Q722–Q758, applied in one batch. Nothing committed.
- `CLAUDE.md`: task sizes in §1 (small prompt, minor step, major step); no cap on a minor step's
  lines; `code-reviewer` and `simplicity-review` per minor step, the specialised agents once per
  major step; §0 reads the status table and searches the decision log by topic; §2 states
  D-007 (c) (no bump and no migration until user testing); the deletions that wait are named;
  nothing is published outside the repo; a §8 trigger for rule changes.
- Agents: `ml-correctness-auditor` cites §4 by number and adds only what to look for; the three
  other reviewers pin Opus at `high`.
- Skills: `brainstorming`, `systematic-debugging` and `verification-before-completion` rewritten
  for this repo; `delegation` gets the size test for a subagent piece.
- Hooks and settings: the gauge speaks once per request and is silent after a checkpoint, says
  once when it is off, and a session with no topic checkpoints to the gitignored `_scratch.md`;
  edits under `legacy/` are denied, `git commit` and `git push` ask.
- New: `/bank-zip`. Its names scan already finds the home-folder path in the committed outputs of
  notebooks 04 and 05 (7 lines).
- `code-reviewer` on the two changed scripts found that a hook can read the transcript before
  its response is stored, so the first version of "once per request" (by the call's position)
  lost the 250k line or repeated the 300k one. Now a stamp file per request decides, and the
  call that writes the checkpoint is recognised from the hook's own input (T57). 25 made-up
  transcript cases behave as designed.
- Session memory: three notes brought in line with the answers to Q723, Q727 and Q745.
- Open with the EDS (Q759–Q766): D-007 (c) against the default of Q747, the home-folder path in
  the notebook outputs, Fable 5.2's effort in user settings, `precomputeCompactionEnabled`,
  the `tools:` line in `claude-md-improver`, the memory notes that repeat repo rules.

### 2026-11-24 — The review of steps 2 and 3 opens: both guides in reading order, the local config
- 2026-12-10, the closing batch (the EDS: build everything proposed except closing the
  stage's records, which come after). Built: a search-space parameter that names columns by position is refused at config load,
  always (stricter than the agreed "while a selection rule is on": drop and refit narrows the
  frame with every rule off too, so the conditional form would have needed a second skip);
  `training/` and `evaluation/` in role subfolders (a move; `check_card_inputs` now lives in
  `core_modelling.evaluation.records.card`); 0.6.0; the local config protects `casa_bal` and
  `product_cnt`.
- 2026-12-10, Q718 and Q719 answered and built (`m2_3_modelling/review_iteration.md` §2.10):
  - Selection has a fourth rule, `unused` (the features the final model never splits on are
    dropped and it is fitted again; runs with `selection.prune`), and pruning's bar is 7 hits
    of 10. Run `r004`: 29 final features (40 in `r003`), all 13 features with true signal in,
    test AUC 0.7904 against 0.7902, the truth's R² 0.8837 against 0.8841.
  - The loss tables have two levels: per redundancy cluster (the chart is now titled by
    feature) and per family of features associated from 0.7 on the train rows, with a table of
    each family's members. On `r004` the salary pair is not measurable one at a time and is
    together (+0.25% ± 0.11% of the loss when dropped).
  - Formats: per-run ledger 5, Training 5, Evaluation 4; `training.json` records which list
    the judged-model check ran on and the pruning constants.
  - Open: Q720 (a column-indexed search-space constant under a narrowed frame), A182 (the
    word "family" for features). Narrow tests only, by the EDS's word; nothing committed.
- 2026-12-10, the EDS's four remarks on iteration 2 (verbatim with the outcomes in
  `m2_3_modelling/review_iteration.md` §2.10):
  - A172 vetoed and changed: the strongest member represents its cluster again and a
    protected member stays beside it (`apply_cluster_rule`, one line; `r003` has no protected
    feature, so the run is unchanged).
  - The effect chart's x titles: two lines at 10 pt against the titles' 14; seen in a browser
    render.
  - The final 40 against the generator's truth, on 62,677 test rows joined to the oracle: the
    truth's four named drivers are in, no planted bad column is, the 40 carry the true signal
    as well as all 124 in force (R² 0.886 against 0.888), and the model's AUC is 0.783
    against the truth's 0.799. 13 of the 40 carry the truth; the 13 kept on the margin are
    none of them.
  - Finding: the loss chart is per feature in practice (the cluster rule leaves one member
    per ledger cluster), so it cannot show a correlated family's loss. Q718 (open): families
    for the two loss tables, default yes with the leftovers batch.
- 2026-12-09, iteration 2 built on the EDS's go (answers verbatim in
  `m2_3_modelling/review_iteration.md` §2.5; the record of the build is §2.6 to §2.9):
  - Built: pruning on ten noise draws with a hit count and the per-client measurement beside
    it; `training.selection.protect`; the floor before the cluster rule; three search
    refusals as warnings; `check_reserved_names`, `check_panel` and `_check_training_files`
    after a sweep for mergeable checks; Evaluation's view edits; "What is a cell?" in the FAQ
    and notebook 02. Not built, as answered: the curves view stays in the core (Q712), the
    whiskers stay at one standard deviation (Q713). Formats: Training's stage json 4, the
    per-run ledger 4.
  - **Finding (ML audit): the "1.5% of noise columns survive" I gave the EDS for Q707 was
    wrong.** The draws share the column and the target, so hits are not independent. Measured
    twice (the auditor on 20 panels, a researcher on 30): about 11% of per-row noise columns
    are kept, 28 to 29% of those constant per client, and every one of 68 that had cleared
    the floor on the same rows. The rule stays as approved; every text is corrected.
  - Finding (ML audit): the floor first could lose a null pattern the floor had cleared;
    the cluster rule now keeps a member of each such pattern (`cleared_by` `null_pattern`).
  - Open with the EDS, Q717: 45 noise columns × 3 draws, kept at 2 hits (1.1% and 6%, half
    the time, fewer weak real features kept: 40 of 60 at an AUC of 0.54 against 55). No
    variant stops a column that cleared the floor by chance: only unseen rows can.
  - Defaults A172 to A179 (`review_iteration.md` §2.7); A172 first: a `keep` now represents
    its cluster.
  - The EDS's answer to Q717: the constants stay as built, the measured rates are stated
    (`training.md` → Selection, D-140 (e), the FAQ, the selection view), and the constants as
    config fields are on the Phase 3 wishlist. Trap T56 records the wrong binomial.
  - Checks: the full suite 1,382 passed, none failed (46 min 43 s). Notebooks 04 and 05 in
    place on `r003`, no error: 40 final features (`r002`'s 38 and two more), XGBoost,
    out-of-fold log loss 0.098350, test AUC 0.7902, validation 0.7955; selection 140 s where
    it took 7; 13 of the 40 kept on the margin, holding 3.6% of the contribution share.
- 2026-12-09, iteration 2 opened: the EDS answered Q701 to Q706 and sent 24 remarks on the
  notebooks, the report and both guides. All answered in `m2_3_modelling/review_iteration.md`
  §2; nothing is built, the batch waits for the EDS's go.
  - Settled: per-row noise keeps deciding pruning and the per-client bar is measured beside it
    (Q701); no Training warning on a direction against EDA's (Q703); EDA's and Feature Checks'
    warnings as records go to the Phase 2 backlog (Q704, row added); one version bump when the
    review closes (Q705).
  - Proposed, with questions Q707 to Q716: pruning on ten noise draws with a hit count; a
    config list of protected features; the floor before the cluster rule; three search
    refusals as warnings; view edits; role subfolders for `evaluation/` and `training/` when
    the review closes.
  - Found on the way: a kept feature does not represent its cluster, and a cluster's winner
    can fail the floor (2 of 20 in `r002`); the importance chart draws one standard deviation
    while its rule uses two.
- 2026-11-24, iteration 1 built after the EDS's answers (Q690 ten offers kept, Q692 the undo
  check dropped, Q694 to Q698 as proposed, Q699 all three kinds of importance in one view,
  Q700 the rename now):
  - Built: warnings as records with why and what to do in both stages; pruning without the
    undo check; drop and refit after the calibration (20 largest clusters, paired by fold);
    "Importance, three ways"; "Effects against EDA" in the core section with a warning; the
    summary's limits and the appendix's how to read; no second `run` entry for the same
    evaluation; `stage2` renamed to `analysis` everywhere. Formats: Training and Evaluation
    stage 3, the card 3, `run.json` 2, the per-run ledger 3, so earlier runs are trained again.
  - Four review agents, no broken invariant. Findings of the ML audit that changed the build:
    the rank correlation behind "against EDA" is negative half of the time under no relation
    (replaced by a rule on the groups' intervals, A168); the sentence calling clusters
    replaceable was wrong for five of eight irreplaceable features, since the refit shows only
    large rises (removed, A167). The silent-failure review found the cut warning claiming the
    samples sit above the cut; only the waterfall's cut row uses it (fixed).
  - Findings that go to the EDS as questions: pruning's row-drawn noise is no yardstick for a
    feature constant per client on a panel (94 of 96 simulated cases, Q701); nothing catches a
    real feature pruning drops, rare flags above all (Q702); also Q703 to Q706. Defaults A165
    to A171. Record: `review_iteration.md` §1.4 to §1.7; decisions D-140 (e), D-141 (f), (j),
    (k); T53 reworded for drop and refit.
  - Checks after the fix rounds. The full suite (1,363 tests) was not one clean run: 946
    passed, then it stood still because the laptop changed network while Spark's driver was
    bound to the old address (new trap T55; long local runs now start with
    `SPARK_LOCAL_IP=127.0.0.1`). The other 417 rerun: 416 passed, 1 failed on a stale
    assertion in `tests/test_run.py` (notebook 01's config path), fixed and passing.
  - Notebooks 04 and 05 executed in place on the local config, run `r002`: the same model as
    `r001` to the hash (XGBoost, 38 features; pruning dropped 15), so the batch changed no fit.
    Drop and refit took 41 of Training's 384 s. The others cannot replace four clusters; the
    other 16 refitted clusters all show a small positive rise (0.1% to 0.2% of the loss, about
    one standard deviation), which looks like a floor of the measure itself: not investigated.
    None of the six effect features EDA covers runs against its lift. The notebooks hold
    their outputs, to be cleared before a commit.
- 2026-11-24, iteration 1 of the review (the questions and the notebooks; the record is
  `worknotes/m2_3_modelling/review_iteration.md`):
  - Answered at their defaults: Q687 to Q689 (OD-29 says decided), Q691, Q693. Q690 and Q692
    explained and still open; on Q692 the recommendation is now to drop the undo check, since
    "any rise" undid the pruning in four of five real-shaped runs and let it stand in the
    EDS's `r001`.
  - Remarks R74 to R89, answered in chat, nothing built yet. Findings: the many-digit value is
    two views of `feature_checks/report.py` still on `plain_number`;
    `cc_propensity_score_trap_honest` is the synthetic control and stays by design (the
    model's first feature, 24% of the contribution); every Evaluation appends a `run` entry
    and nothing is deduplicated; notebook 04 lists eleven warnings in advance because a
    warning carries no advice of its own; the "decision's slice" of a `probability` decision
    is the first configured slice (A120); `direction_agrees` is false for 7 of 38 model
    features in `r001` and no view warns.
  - New questions Q694 to Q700, each with a default; the update batch waits for the EDS's go.
- The EDS starts the joint review of Training and Evaluation and has seen neither step before,
  so both guides were rewritten to describe the current state once, in the order a run
  executes: in short, the open questions, the review route, one walkthrough per step (what a
  part does, what to read, the defaults to veto there), what was run and measured, what is
  not verified. No history wording and no settled question number is left in them.
- `plan.md` is no longer used: every default still open to veto is written out in the guides,
  A82 to A91 and A136 to A150 in guide 2, A92 to A135 and A151 to A164 in guide 3; where a
  later default replaced part of an earlier one, the item carries both numbers. A52 to A81 are
  treated as settled (A52 vetoed, A53 to A64 approved with the plan, A65 to A81 not vetoed in
  review 1 of step 1). Open questions: Q687 to Q693, all in guide 2 §1.
- Found while checking the old text against the code, not changed: `reporting.md` says
  `dependence` uses `group_means` (it draws a scatter only; the group means are `effect_chart`);
  `training.md` → "How it is checked" calls the 10% calibration-level check "not built yet"
  though the acceptance tests cover it through Evaluation; the regression gap read on rows is
  up to 0.016 (the audit's table), where the old guide said about 0.01.
- `conf/local/cc_acquisition.yml` (gitignored) is the base example plus the EDS's two additions
  (the `established_client` analysis filter, three listed key features) and loads and resolves
  under 0.5.0. Its data definition's stored EDA and Feature Checks are from 0.3.0 (stage
  versions 2), so notebooks 02 and 03 rerun before 04. The setup cells of the seven notebooks
  point at it (`01` keeps `td_acquisition` from `conf/base/`); the guide cells' CLI examples
  still name the committed example, which `tests/test_run.py` asserts. Open for the EDS: the
  committed notebooks now name a gitignored file, so another clone fails at the setup cell.
- Files: `worknotes/m2_3_modelling/review_guide.md`, `review_guide_3.md`, `worknotes/README.md`,
  `notebooks/*.ipynb` (setup cells).

### 2026-11-24 — No stored run folder until 1.0
- The EDS asked whether the golden run folder (item 25) is needed before release, since 0.x has
  no backward-compatibility promise. It isn't: it was regenerated at every format bump. Deleted
  on the EDS's word: `tests/data/golden_run/`, `tests/data/make_golden_run.py`,
  `tests/test_golden_run.py`. The contract and its 18 damage cases moved to
  `tests/test_run_contract.py`, on the session's `evaluated_card` run (Spark). D-041, D-139 (f),
  `test_harness.md`, `model_bundle.md`, `tests/README.md`, UPDATES and both review guides
  updated; the roadmap backlog holds the frozen folder per format version from 1.0, to be
  decided earlier if pre-release runs in the bank must survive an upgrade.
- Also the context lesson: the compact gate blocks auto-compaction until a checkpoint, and
  none was written after about 195k on 11-23, so the main thread reached 588k. Built on the
  EDS's go: the gate's ceiling is 400k (was 600k), and the same hook now runs on `PostToolUse`
  as a context gauge, one line on crossing 250k and one after every tool call from 300k until
  a checkpoint. Replayed on the 11-23 transcript it would first have fired at 256k; checked
  live once with a lowered threshold (the line reached the main thread's context); 0.02 s a
  call; silent in subagents by the hook input's `agent_id`, as the gate already reads it (not
  yet seen live in a subagent). D-072 (p), `CLAUDE.md` §10 and both guides updated.

### 2026-11-22→11-23 — Independent audit of Stage 3 major steps 2 and 3 (Training, Evaluation)
- 2026-11-22, the EDS asked for an independent audit of both steps' code with lower-model
  subagents. Thirteen read-only agents, one lens each (two ML audits, three code reviews,
  silent failures, formats and API, docs against code, tests, a scripted inventory, bank
  parity, Spark and memory, notebooks): one on Fable, five on Opus, six on Sonnet, one on
  Haiku. None read `worknotes/`. The main thread read or reran every serious finding.
- Found: no leak, no split or time violation, binary's numbers equal to scikit-learn's. Four
  items first, all reproduced:
  - regression list slices narrower than 0.4% of a period's rows read 9 to 44% low (the top
    score bins are 0.4% wide; T50 fixed for binary only);
  - a stratum level named `mean` or `pooled` gets another row's numbers;
  - pruning drops every feature the start-size model did not split when no noise column was
    split either (65 of 123 real features on a simulated wide frame);
  - the floor judges a feature on its non-null rows, so one whose signal is its null pattern is
    dropped.
- Also: ten should-fix items, six report and card defects, a list for the 1.0 freeze (a run's
  `stage2/` copy checked against the live EDA version, the scattered Training-to-Evaluation
  contract), bank and scale notes, and refactors (the run folder's readers out of `training/`,
  which today makes Evaluation import FLAML).
- 2026-11-22, second pass on the EDS's word: §1 to §3 of the file rewritten with what happens,
  why, when it bites, the evidence and the fix per item, and eight checks run on local Spark
  (written by a Sonnet agent that ran none, run once by the main thread, 152 s):
  - items 1 and 2 hold on the real Spark path (slices 30%, 28%, 13% and 9% low at 0.05% to
    0.3%; the level `mean` reports 20,000 rows for 5,000);
  - item 6 holds (a `fold_repeats: 2` run records nothing about the judged-model check) and
    item 13 too (no null target among the scored rows, about 3% of eligible rows dropped);
  - one claim withdrawn: an empty feature set is refused before the run number;
  - new, item 83: the score edges change with the partition layout (`approxQuantile`), the
    headline metrics agree to four digits;
  - measured: 74 to 106 Spark jobs for one Training run and 83 to 114 for one Evaluation run
    on the tests' quick config.
- 2026-11-23, the EDS answered the items by number; recorded verbatim in
  `worknotes/m2_3_modelling/audit_answers.md`. Settled: fix 1, 5, 6, 8 to 10, 13, 15 to 23, 25,
  27 to 29 and 31 as proposed; every refactor (40 to 58), every test gap (59 to 68) and, after
  the refactors, every doc item (69 to 82); item 14 skipped; item 83's promise changed; the
  small things' duplicates and edge cases fixed, artifact shapes free to change in the
  pre-release. Open, each with a default: Q676 to Q686 (items 2, 3, 4, 7, 11, 12, 24, 26, 30,
  32 to 39, 82). Nothing is built: the EDS's word is not to start yet.
- 2026-11-23, the EDS answered Q676 to Q686 at their defaults, asked for two reports (how
  often pruning meets a noise share of zero; every hash and how compatibility is handled) and
  gave the word to build. Built in waves of builders with disjoint files, the main thread
  running every Spark batch:
  - structure moves and foundations, then Training's selection and run, Evaluation's metrics
    and explanations, the views and the card, the run folder's contract, the per-task specs,
    the tests, the docs;
  - five reviews on the merged state (two code reviews, silent failures, compatibility on
    Opus; the ML audit on Fable), none with a blocking finding, and one fix round per side.
- 2026-11-23, what the build found beyond the audit:
  - the undo check of pruning, as first rebuilt, compared two fits that drew different columns
    per tree: a real-data test showed a pure-noise candidate "undone". Corrected (every column
    offered, at most 300 trees) and measured again: no noise kept by an undo (199 before), the
    undo fired in none of 31 simulated cases, and the drops that stood did not hurt a model of
    realistic size. On `dev` and on the canonical data it undoes every pruning, on the
    canonical one for a rise in the fifth decimal of the log loss (Q692);
  - the floor on nulls, built as proposed, let one shared null pattern clear ten rollups, and
    its standard error ignored ties (the ML audit): one pattern now clears one feature, and
    the standard error is tie-corrected. On `dev` 4 features pass on nulls, not 12;
  - both stage formats had changed under an unchanged `schema_version` (the compatibility
    check): both are 2, and a fingerprint test against the golden folder now catches that;
  - a family budget of one trial failed late, since FLAML runs no search on one: refused
    before the run number (a new test found it);
  - the slice guard moved from one to twelve score bins, where the binning's error is under
    half the sampling error.
- 2026-11-23, verified: the full suite with the slow tests, 1343 passed in 32 min 36 s; the
  canonical data end to end (Training 586 s, Evaluation 125 s by their own laps; the machine
  slept during Evaluation, so the wall-clock is no measurement); the golden folder regenerated
  at the new versions, with no login or home path in any file.
- Why: a fresh view before the EDS's joint review of steps 2 and 3 closes, and every approved
  item applied before that review.
- Files: `worknotes/m2_3_modelling/` (`audit_steps_2_3.md`, `audit_answers.md`,
  `pruning_noise_share.md`, `hashes_and_compatibility.md`, both review guides reworked);
  `src/core_modelling/` (new: `run_artifacts.py`, `training/automl.py`, `signoff.py`,
  `run_bundle.py`, `evaluation/slices.py`, `permutation.py`, `meta.py`,
  `reporting/training_views.py`); `tests/` (new: the golden run folder and its test, the cells
  oracle, the permutation tests); the component docs, the glossary, the FAQ, notebooks 04, 05
  and the helper.
- Decisions / open decisions: D-139 (with (f), the run folder's contract), D-140 and D-141
  extended; D-041's one exception (the golden folder); OD-29 opened (identities across
  releases); the version is 0.5.0. Open with the EDS, each with a default: Q687 to Q693, and
  the defaults A136 to A164 of the two guides.
- Still open: the floor's false-pass rate after its two corrections; pruning on more than one
  seed; thread identity with categoricals and on the bank's hardware; binary capture near the
  slice guard. Nothing is committed.

### 2026-11-20 — The Chief DS joins the repo; his status page; entry points; the memory audit
- 2026-11-20, the CDS asked to be a collaborator: he reads everything and may raise pull
  requests. The EDS: the repo docs keep saying that development happens outside the bank.
- 2026-11-20, `worknotes/cds_pulse_check.md` written for him on the EDS's notes: what is built
  beside what it replaced in the crunch, the code split by kind (1,166 functions, about 14,200
  lines of function code, 1,900 of declarative data, 5,400 of docstrings and comments), one
  measured run, the key features. No future dates and no release plan on that page.
- 2026-11-20, entry points brought up to date: the root `README.md` (0.4.0, Training and
  Evaluation built), `worknotes/sync.md` rewritten from its 11-03 state, the stage map in
  `docs/README.md`, the WSL2 guide's verify step, `data/README.md`, `tests/README.md`, one FAQ
  line, the worknotes file table, "the builder" replaced by "the EDS" as a role label. The log
  was not pruned to its seven working days; `/brief` does that.
- 2026-11-20, finding: of Claude's 39 memory notes on the Mac, eight working rules are stated
  nowhere in the repo, so another person's session would not follow them (numbering under
  parallel sessions, one worknotes file per topic, stage notes holding the current round only,
  notebooks rewritten in place, no numeric cut targets, no policing with data quality upstream,
  a stage using only its own config sections, unanswered questions never deleted).
- 2026-11-20, Q674 and Q675 answered by the EDS: the eight rules are in their owner docs
  (`CLAUDE.md` §3, §8, §9, `worknotes/README.md`, `notebooks/README.md`, the
  `simplicity-review` skill), and a review fix goes back to the builder that wrote the code
  unless it is a single edit (the `delegation` skill).
- Files: the entry-point docs above and those owner docs; nothing committed.
- Decisions / open decisions: D-072 (t)

### 2026-11-17 — M2.3 major step 3 (Evaluation) built; final runs
- Built in four waves by Opus builders and doc-writers; the main thread wrote the briefs, ran
  Spark and kept the checkpoint. Every plan item m3.1 to m3.10 is built; version 0.4.0; nothing
  is committed. The build stopped for no question: 44 defaults, A92–A135, lead the review
  guide (`worknotes/m2_3_modelling/review_guide_3.md`), A103–A108 first.
- Reviews at the close: the ML audit (1 blocking, 8 should-fix), the compatibility check (no
  break, a minor bump), the silent-failure audit (0 blocking, 4 should-fix, all fixed), a code
  review of the fix round (0 blocking, 4 should-fix fixed, 2 nits left). No leak, no split or
  time violation.
- The blocking finding: with top bins of 0.1% of the rows, average precision from cells read
  4.7% low at a 1% base rate and up to 61% low at 0.05%. Binary now has 380 bins (0.001% bins
  in the top 0.1%) and reads within 0.0015 of the row value; regression has 50 (A103, T50).
- Final runs, after the last code edit. Full suite with the slow tests: 1204 passed, 5 failed,
  26 min 9 s. The causes were outside the framework's code:
  - a comment in `TEMPLATE.yml` written as a placeholder failed the filled-template test;
  - the four slow family tests shared a data root with `dev_stage2`, whose EDA had read the
    model input, so Training refused the artifacts as read from other data. File order had
    hidden it until the acceptance tests came before `test_training.py`. The family tests have
    a data root of their own now.
- Reruns: the config tests 138 passed; the trap and family tests in one session 156 passed,
  1 failed (`lgbm`, the laptop's socket-buffer fault in a collect, T51); the four family
  tests alone 4 passed, 4 min 43 s. The whole suite was not run twice.
- Notebooks `05_evaluation` (17 code cells) and `00_modelling_helper` (16): executed as scratch
  copies against `dev`, no error. One run evaluated twice: all 20 tables of
  `evaluation/tables/` identical, on `dev` only. `ruff check .` and the format check pass.
- Not measured, for the review: the bootstrap's time at bank size, Spark scoring on executors,
  the report's 5.9 MB page in the bank's browser (review guide 3, "Open risks").

### 2026-11-17 — M2.3 major step 2: Q668–Q673 answered at their defaults; steps 2 and 3 reviewed together
- The EDS answered Q668–Q673 at their defaults; Q667 (option 1) was answered on 11-16. Record:
  `worknotes/m2_3_modelling/answers.md`.
- Kept: the deviance refusal (Q668), `run` with no `--stages` trains (Q669), `xgb_limitdepth`'s
  own start (Q672), `native` as the categoricals default (Q673, cost into notebook 04's advice).
- Q670: fixed once in `write_parquet` with the 1.0 hardening, in M2.4. Q671: the caption, no
  cross-fit.
- Step 2's review stays open (A82–A90, review guide 2); step 3 starts without a review of step 2
  and its orchestrator runs on Opus (plan §7).

### 2026-11-16 — M2.3 major step 2, final runs
- All run after the last code edit. Spark batch: 142 passed, 1 failed (a test patched a function
  the fix round renamed; it now patches `training_run.encode_and_select`, 127 s). Slow
  four-family test on `dev`: 4 passed, 4 min 58 s. Notebooks 03 (17 code cells), 04 (9) and
  `00_modelling_helper` (15): executed as scratch copies against `dev`, no error.
- Canonical data (`cc_acquisition`, 15 trials, native categoricals): 257,338 train rows, 123
  features in force (47 held), 38 after selection. Search seconds, best fold log loss, best
  trial: lgbm 29 s, 0.111004, 15; xgboost 37 s, 0.110806, 15; xgb_limitdepth 47 s, 0.110718, 15;
  catboost 284 s, 0.110617, 12. Kept catboost: out-of-fold log loss 0.11061, concordance 0.806
  (in sample 0.818). Steps in seconds: frames 12, selection 15, search 404, fold models 25,
  final fit 5, tables 2; 664 s with Target Factory, EDA and Feature Checks. No warnings.
- Observations: CatBoost takes 70% of the search time; three families peaked at the last of 15
  trials, so 15 is a measuring budget, not a converged search.
- Local reruns (`--stages target_factory eda feature_checks`, `cc_acquisition` and
  `td_acquisition`): exit 0. Full suite: 1028 passed, 15 deselected, 6 warnings, 13 min 22 s.

### 2026-11-16 — Stage 3 major step 2 (Training): build started
- The EDS's go: "build major step 2 of M2.3". Routing as the plan's §7, on the worker agents:
  Fable holds the main thread, the search (m2.1) and `run_training` (m2.6); `builder` (Opus)
  takes selection, calibration, the charts, the per-run ledger and views; `researcher` (Opus)
  the FLAML facts (m2.0).
- **Shapes fixed before the builders were briefed** (the plan's "to settle" list):
  - `statistics/losses.py`: the decision's metric as a loss on rows, FLAML's definitions
    (`1 − AUC`), so the framework's fold loss is the number the search reported;
  - `training/fold_models.py`: `fit_fold_models` gives every out-of-fold margin and
    contribution; `model/encoder.py::select_encoder` restricts a fitted encoder;
    `model/calibration.py::LINK_BY_OBJECTIVE` and `uncalibrated`;
  - selection reads one train-statistics table (`training/train_statistics.py`) computed with
    the statistics engine on cells built in pandas from the encoded train frame; the
    `selection` table gains `represented_by`; the per-run ledger gains `train_concordance`
    and `train_sign`, which Evaluation's single-feature baseline reads when a rule is off;
  - `calibrate` returns the bundle's calibration, the table and the warnings, and takes the
    sampling record (the offset follows the sampling method, never the two rates);
  - Training's frames carry the window's population counts (`dataset/frames.py`).
- **Found: EDA never stored its numeric bin edges.** The cells' `bin` labels are rounded to
  six significant digits, while the spec has the run's `stage2/` copy, the drift reference
  and the effect charts read "EDA's stored bin edges". EDA now writes an `edges` table
  (`feature, position, edge`); its stage json is at version 5: **rerun EDA, then Feature
  Checks, once per use case.**
- **The explanation charts** (m2.4) are built from the prototype. Changes from it: no
  background histogram on the dependence scatter (chart rules 4 and 8), the waterfall on the
  margin's scale for both tasks, `null` for a missing value; with `lift`, `dependence` draws
  the mean contribution per EDA group beside EDA's lift and takes each row's group label.
- **m2.0, the pinned libraries checked** (flaml 2.7.0, lightgbm 4.6.0, xgboost 3.2.0, catboost
  1.2.8, scikit-learn 1.8.0; 6,832 rows, 1,500 clients, 2 × 5 folds; scripts and outputs in the
  session scratchpad, `m2_0/`):

  | Item | Result | Consequence |
  |---|---|---|
  | Everything at once, per family: our splitter, declared categoricals, a ranged space with starts, a constraint | passed for all four: exactly N trials, R × K fits per trial plus one retrain, trial 1 at the starts, the trials distinct, `check_monotone` passes on FLAML's best model | the search is written as designed |
  | FLAML's loss = our own fold models' | the gap is 0 for LightGBM and CatBoost, 2e-10 for both XGBoost variants (float32 probabilities) | the splitter is ours |
  | Our own fit = FLAML's model | margins bit-identical for all four, binary and Tweedie, CatBoost with `use_best_model` off | no parameter is renamed between the search and the fit |
  | Row order (new trap) | FLAML permutes each fold's training rows unless the splitter has `shuffle = False` (`flaml/automl/task/generic_task.py`: `getattr(kf, "shuffle", …)`); CatBoost's loss then differs (0.179268 against 0.179686) | the splitter sets `shuffle = False` |
  | How parameters reach the trials | the fixed parameters go in as constants of `custom_hp`; LightGBM's `categorical_feature` and CatBoost's `use_best_model` through `fit_kwargs_by_estimator`; threads through `n_jobs`; no fit gets an `eval_set` | those four names are taken out of the fixed parameters before the space is built; `best_config` holds the constants, so `check_searched` reads the ranged leaves only |
  | Poisson, Huber, Tweedie through the search, the deviances as custom metrics | passed for all four; a custom metric takes FLAML's 11 positional arguments and returns `(loss, dict)`; `predict` returns the mean under a log link | |
  | **`absolute_error` with a monotone constraint** | **fails:** LightGBM raises ("Cannot use monotone_constraints in regression_l1"); XGBoost fits and breaks the constraint (34 to 383 of 7,800 steps); CatBoost holds it; without a constraint all run | Q667, with the EDS; `training/search.py` waits for the answer (the plan's rule) |
  | A non-finite fold metric | FLAML raises nothing: a custom metric returning inf or NaN, or `roc_auc` on a fold without a positive (NaN in scikit-learn 1.8, not infinity), is logged as that loss and the search goes on; with every trial NaN, `best_config` is None | `check_search` refuses any non-finite fold loss; `training.md` item 13 said "infinity" |
  | 2N trials repeat N | the first five configurations and losses are identical, all four | |
  | scikit-learn 1.8.0's unpenalised logistic regression | `penalty=None` raises a FutureWarning and `C=np.inf` a UserWarning; `C=1e12` is warning-free and equal to 1e-15 | Platt and beta use `C=1e12` (a plan default) |
  | The trials table's source | FLAML's log file holds every trial (`record_id`, `trial_time`, `validation_loss`, `config`); `config_history` held 2 of 12 | the table is read from the log; T14 corrected |

  Not verified: across machines; whether an integer range's upper bound is ever drawn (flaml's
  upper bound is exclusive, so the space passes `high + 1`).
- **Q667 (open, with the EDS):** `absolute_error` with a monotone constraint. Proposed: refuse
  the combination at config load, whatever the families (pruning always fits LightGBM under the
  run's constraints), pointing to `huber`, whose constraints held in all four families.
- **m2.2 selection, m2.3 calibration, m2.4 the charts and m2.5 the per-run ledger and views
  are built, reviewed (one combined review each, Opus) and fixed.** What the reviews changed:
  - m2.5: the sign-off table is one row per feature (a constrained feature that is held or
    excluded stays in its own section; the view's "declared, not in the model" block lists
    every constrained feature outside the model). EDA's direction is compared for numerics
    only: for a categorical it comes from a cross-fitted target encoding and reads `+`
    whenever there is signal, so a `decreasing` constraint on an ordered categorical raised
    the wrong-sign warning every time. CatBoost gives no split counts: `in_model` is then
    "gain above zero". The per-run ledger is written once and never overwritten.
  - m2.3: a margin that separates the labels, or a constant one, stops calibration with its
    own message (Platt returned a slope of 43.9 on separated labels, without an error); a
    non-positive level factor stops Training only when `mean` is the chosen method; the
    bootstrap builds the clients' text once (5.1 s for 100,000 clients, from 7.8 s).
  - m2.2: an emptied feature list is refused at the rule that emptied it; a null fold or a
    missing SE fails loud.
  - m2.4: only zero contributions fail loud; the `null` strip is drawn only when needed.
  - **For the ML audit and the review guide** (from m2.2's review): the floor compares a
    `non_monotone` feature's best-order concordance, which carries about 2 SE of optimism on
    a null feature, with 0.5 + z · SE; EDA's SE-scaled margin for the mark is the guard today.
- **m2.6 `run_training` is written around the search** (`training/gate.py`, `run.py`,
  `tables.py`, `views.training_views`; 52 no-Spark tests of Training's modules pass; nothing
  of it has run end to end yet). Chosen while writing, each a default to veto:
  - the run number is reserved after the gate has fully passed (the frames collected, the
    counts and kinds checked), so a refused run takes no number;
  - the thread count is the machine's cores (`os.cpu_count()`): no config or environment
    field holds one, and no hash depends on it;
  - the concordance beside every headline (the AUC for a binary target) is computed on rows,
    exactly, for both tasks (`statistics/losses.py::row_concordance`: Somers' D from
    Kendall's tau-b and the tie counts, 1 s for 2 million rows); out of fold it is the mean
    over the folds;
  - `stage2/` holds `ledger` (every candidate's row), and EDA's `cells`, `edges`, `bins` and
    `levels` rows of the final features;
  - `training.json` holds `summary`, `best`, `search`, `search_space`, `metrics`
    (`metric`, `out_of_fold`, `out_of_fold_concordance`, `in_sample_concordance`),
    `final_features`, `sampling`, `folds`, `reproducible_to`, `warnings`, `timings`.
- The Spark tests after the `edges` table and the frames' counts: the first batch stopped at
  EDA's folder test, which listed the tables without `edges` (28 passed before it); the test
  is fixed and `tests/test_eda.py` gained one test of the table. The rerun passed: 122 tests
  (`test_frames.py`, `test_eda.py`, `test_feature_checks.py`, `test_dataset.py`) in 4 min 51 s.
- The m2.3 leftover is fixed: a non-finite level factor (possible only under `none`, where it
  warns) is written as JSON `null` in the calibration table's `parameters`, never as `NaN`.
- The doc-writer's five component docs are read and accepted (`eda.md`, `feature_ledger.md`,
  `dataset.md`, `model_bundle.md`, `reporting.md`). Left for the step's end: `UPDATES.md` still
  names EDA's stage json as version 4.
- **Q667 answered by the EDS: option 1.** `training.objective: absolute_error` with any
  `training.monotone` entry is refused at config load, whatever the families, pointing to
  `huber` (`Training._check_absolute_error_unconstrained`, one test, `config.md`, the template,
  `training.md` item 10, T43).
- **m2.1 the search is built** (`training/search.py`, 335 lines; `tests/test_search.py`, 13
  tests, no Spark): `split_budget`, `fold_splitter` (`ClientFolds`, `shuffle = False`),
  `search_metric` (FLAML's own six by name, the two deviances as a custom metric),
  `build_search_space`, `flaml_settings`, `search_frame`, `search_family`, `read_trials`,
  `check_search`, `search_families`. What the build found or decided:
  - FLAML refits the best trial on every row at the end of each family's search and
    `retrain_full=False` does not stop it under cross-validation (`retrain_final` is true
    whenever `max_iter > 0`): one fit per family that Training never reads, about a quarter
    of one trial's cost at five folds. Left as it is.
  - With a validation fold the metric is not defined on, FLAML logs NaN for every trial and
    raises nothing: `check_search` refuses any non-finite fold loss (`training.md` item 13
    says "infinity": to correct).
  - The parameters of every later fit are the fixed ones, the space's constants and the best
    trial's searched values, all from the framework's own data and the trials table, not
    FLAML's echo of the configuration.
  - The trials table's `configuration` holds the searched values only (JSON); the constants
    are in `training.json`'s `search_space`.
  - A trial budget below the number of families is refused when Training starts, before any
    work. `CONSTANTS["catboost"]` holds `early_stopping_rounds: None`; `TASK_SPECS` holds
    `flaml_task`.
- **m2.6 `run_training` runs end to end** (`tests/test_training.py`, 10 tests on Spark, 2 min
  35 s; `conftest.py`: `trained_env`, `card_quick`, `regression_quick`, `trained_card`,
  `trained_regression`, `with_training`, `QUICK_SEARCH`). First run on the unit data: 122
  features in force (48 held), 18 after selection, four trials, 13.6 s. Shown by the tests:
  both tasks' run folders whole; the fold models' loss on the uncalibrated score equals the
  best trial's (1e-9); no held feature enters; the `run` entry has no periods; a second run
  repeats `model_hash` and `recipe_hash` and the one frame asked for is train only; a crash
  after `create_run` leaves an incomplete run and no entry; `run --stages training` at
  `autonomous` runs EDA, Feature Checks, then Training, and refuses at `assisted`.
- `run`: `STAGES` gains `training` (so the default stage list includes it);
  `training.gate.missing_stage2` is the one place that says which Stage 2 artifacts are
  missing. `tests/test_run.py`'s two-config test names its three stages.
- All 207 no-Spark tests of the step's modules pass (the config schema's included).
- **The slow test passes** (`pytest tests/test_training.py -m slow`, 5 min 19 s): each of the
  four families alone through the whole stage on `dev`, 123 features in force with declared
  categoricals and `age` constrained; each kept model's fold loss equals its search's best
  to 1e-8, and the bundle's round trip and the constraint's sweep pass inside the run.
- **m2.8 on `dev`** (the shipped card config at `assisted`, 51,040 train rows, 33 final
  features of 123 in force, 15 trials per family, fold log loss; one run each, so a gap
  under about 0.0005 is noise):

  | Family | Bounded space: best, seconds | Categoricals as codes: best, seconds | FLAML's own space: best, seconds |
  |---|---|---|---|
  | `lgbm` | 0.10878, 11 | 0.10879, 8 | 0.10881, 9 |
  | `xgboost` | 0.10868, 11 | 0.10867, 10 | 0.10839, 18 |
  | `xgb_limitdepth` | 0.10960, 15 | 0.10925, 14 | 0.10868, 9 |
  | `catboost` | 0.10907, 79 | 0.10908, 27 | 0.11206, 58 |

  - The bounded ranges lose nothing against FLAML's own for `lgbm` and `xgboost`, win
    clearly for `catboost` (FLAML's own holds 8,192 trees behind early stopping), and trail
    for `xgb_limitdepth` by 0.0009: its start (learning rate 0.3, depth 6, FLAML's own) is
    the weak one, still improving at trial 15.
  - Declared categoricals against codes: the same loss in every family; CatBoost's search
    takes three times as long with them declared (79 s against 27 s).
  - The best family's out-of-fold AUC is 0.796 with the three honest static attributes
    held; the oracle's is 0.83 to 0.86 by window on every client (`truth.json`), so nothing
    beats it.
  - Step seconds at 60 trials: frames 7, selection 5, the search 117 (CatBoost 79 of them),
    the fold models 1, the final fit and the bundle under 1. Target Factory, EDA and Feature
    Checks before it: about 105 s together.
  - The canonical seconds per family are still to measure (after the fix round).

### 2026-11-16 — Claude Code usage measured, and the harness changed on it
- **Measured** from every session transcript (30 Sep to 16 Nov: 16.6k requests, 394 threads) and
  the Mac's power log, at list prices as one unit across models. Cache writes are 47% of the
  spend, cache reads 29%, output 24%; subagents 53%; Fable 34%.
- **Findings.** Whole-context cache rewrites were 23% of the spend. The largest group: the Mac
  idle-sleeps under background subagents and each wake re-writes every agent's context (T41:
  248 rewrites, about 11%, about 65 agent-hours stalled). 58% of main-thread requests ran above
  300k tokens of context. A `general-purpose` agent starts at 48k tokens, the repo's own at 20k.
  About nine in ten main-thread requests ran at `xhigh`.
- **Changed, on the EDS's go** (D-072 (o) to (q)): a keep-awake hook; the worker agents
  `builder`, `researcher` and `doc-writer`, with `delegation` routing to them; `/efficiency`
  (`.claude/scripts/session_usage.py`); the default effort `high` (user settings);
  auto-compaction only right after a checkpoint, window 300k (`.claude/hooks/compact_gate.py`);
  the account's synced plugins and connectors hidden in this repo
  (`.claude/settings.local.json`).
- **Not done.** The third-party token-saving plugin the EDS asked about: it cuts the middle out
  of long Bash and agent output, which reviewers here read in full. A one-hour cache for
  subagents: the setting exists, but with the Mac awake the five-minute cache is cheaper.
- **Skills never loaded in 32 active days** (`bank-parity-check`, `systematic-debugging`,
  `verification-before-completion`, `new-component`): on the EDS's word their essence is now in
  the `builder` prompt, and the verification and root-cause rules are in `CLAUDE.md` §9. The
  skill files stay as the long form.
- **Progress visibility, on the EDS's go** (D-072 (r)): a status-line rule for the main thread in
  `CLAUDE.md` §9, and `showThinkingSummaries: true` in the user settings. The advisor tool stays
  off until there is an `/efficiency` baseline (each call re-reads the whole conversation
  uncached at the advisor's price). `drop_block` does not apply: Claude Code owns its requests.
- **Unverified until it happens:** a real auto-compaction through the gate. Its logic is tested
  on real and constructed transcripts; the harness side has not been triggered yet.

### 2026-11-16 — Stage 3 major step 1: review 1 answered and applied; ready for step 2
- The EDS reviewed step 1 (committed as `fa84160`). No default A65–A81 was vetoed. Q658: the
  roadmap's dates are left alone until the EDS's time split with another project is known.
  Q659: `config/schema.py` stays one file, split past 1,000 lines (roadmap backlog). Q660: no
  stricter coercion. Q661: the local card config rebuilt from the base plus the EDS's two
  additions.
- From the remarks: the encoder uses the literal `"unit_id"` and `ENCODER_SCHEMA_VERSION`
  (Q662); one file per model library stays. Added to the plan's lists: Training logs a
  declared level without a train row (step 2, Q663); prediction threads on an executor are
  measured and pinned inside `score_spark` (step 3, Q664; no family's `predict` sets them).
- **The floor at few events (Q666).** At z = 2 a feature with a true concordance of 0.55 is
  dropped 61% of the time at 100 converting train clients and 16% at 300. The default stays
  2; the template, `config.md` and `training.md` (with the table) say to use 1 or `null`
  below about 300, which is the corporate case.
- The record: `worknotes/m2_3_modelling/answers.md` → "Review 1 of major step 1". Step 2
  starts from `worknotes/handovers/m2-3-training.md`.

### 2026-11-13 → 2026-11-14 — Stage 3 major step 1 (the spec and Foundations): built, with the EDS for review 1
- The EDS approved the plan by starting the build (`worknotes/m2_3_modelling/plan.md`, the
  status table). Fable holds the main thread; Opus builds and reviews, Sonnet propagates.
- **The spec is in the owner docs.** Decisions: fourteen rows edited in place (D-032, D-037,
  D-049, D-051, D-054, D-088, D-094, D-098, D-100, D-106, D-125, D-132, D-136, D-137) and
  three new ones: D-139 (runs, identity, the bundle), D-140 (the search, selection, the fits),
  D-141 (Evaluation and its report). `CLAUDE.md` §4.7 reads "Platt on the margin, or beta".
  New owner doc `docs/components/model_bundle.md` (the run folder, `run.json`, `bundle.json`,
  the manifest, the encoder, the calibration shapes, the hashes). The config table is
  `config.md` → "The modelling fields (Stage 3)". `training.md`, `evaluation.md`,
  `reporting.md`, `monitoring.md`, `feature_ledger.md`, the rest of `config.md` and
  `dataset.md` are rewritten to the settled design.
- **Defaults the spec had to set, A65–A78** (`plan.md` §11, to veto by number). The ones that
  change what a user sees: `decision.metric` for binary allows `log_loss`, `roc_auc`, `ap`
  only (A65); the Tweedie deviance as a metric is always computed at a power of 1.5, so the
  loggable objective cannot move the yardstick (A67); `evaluation.skip_views` replaces
  `evaluation.views` (A68); `run.json` holds only what is known at the run's start, the rest
  is in `training.json` and the manifest (A72); an unordered categorical with no level at the
  client count is encoded, not refused (A75); Evaluation's rows carry the strata and not the
  modelling tags, which are 1 on every eligible row (A76); the search starts at FLAML's own
  start clipped into the ranges, CatBoost's tree count at 50 (A78).
- **Built (2026-11-14):** the config fields and the audit log's `sign_off` and `run` entries;
  the client folds and Evaluation's rows (`dataset/folds.py`, `frames.py`); the encoder; the
  four families; the bundle, the calibration's application and one scoring path in pandas and
  inside Spark (`model/`); numbered runs with the sign-off (`runs.py`, the CLI's `runs`,
  `show-run`, `decide --sign-off`); the dev-only helper notebook `00_modelling_helper`.
  Review guide: `worknotes/m2_3_modelling/review_guide.md`; defaults to veto A65–A81,
  questions Q658–Q661.
- **Reviews:** one combined review per minor step, then the ML audit (Fable), the
  compatibility check and a spec self-review. The audit's three blocking findings, all fixed:
  the client split was in no identity a run is found by (an edited split would have scored a
  run on its own train clients), so it joined Training's and Evaluation's digests and the
  recipe; a constant in `training.search_space` could override the objective, the seed or
  the constraints, so the names the framework owns are refused at load and before the first
  trial; the calibration accepted numbers that reverse the ranking. From the reviews: a
  family's `load` takes the bytes the bundle verified, so an executor writes no file;
  `model_hash` covers each file's name and length; every family refuses a parameter name
  outside its allowed set; the sampling draws with `training.seed` (A81).
- **Verified:** the full suite once (936 passed, 1 failed, 11 deselected, 11 min 36 s; the
  failure was a stale test constructor, corrected and passing on its own rerun); `ruff check .`
  clean; EDA and Feature Checks rerun for the card config (2 min 46 s; `td_acquisition`'s
  artifacts are stale until step 2's end); the helper notebook run twice end to end, the four
  model files with the same hashes both times. Version `0.4.0.dev0` during the build.
- **For the next chats:** the plan's steps 2 and 3 open with what to settle first (the
  population counts for Training's count check, train statistics for selection's rules, the
  baseline columns on Evaluation's rows, the score cells' shape) and the audit's requirements.
  New trap T40: PySpark's local workers run `python3` from the PATH; the adapter now sets the
  driver's interpreter. The first EDA rerun failed under memory pressure (three agents'
  test runs beside Spark): agents' test runs count as load on the 8 GB machine.
- **Found by the builders, for Training's step:**
  - FLAML's CatBoost wrapper declares categoricals only from pandas `category` columns, while
    LightGBM and XGBoost need the integer codes; a `category` column gives CatBoost a model
    bit-identical to integer codes. So the search needs one frame per family.
  - Through FLAML, LightGBM's `categorical_feature` and CatBoost's `use_best_model` pass only
    as fit arguments, the thread count only through `AutoML.fit(n_jobs=)`; the objective, the
    seed and the monotone constraints pass as search-space constants.
  - LightGBM reads a bracketed constraint string with its first entry as 0 (the research note
    said it shifts the vector); only four of CatBoost's five metadata entries differ between
    identical fits; LightGBM's file differs between thread counts in one line, which `save`
    now normalises so one model has one `model_hash` on every machine.
- Open for the EDS: `conf/local/cc_acquisition.yml` (gitignored, nothing reads it) uses the
  removed fields and will no longer load: update or delete.

### 2026-11-11 → 2026-11-13 — Stage 3 (M2.3 Modelling) design: research and three rounds of questions, closed; the build plan written
- 2026-11-13, the build plan is written and waits for the EDS's approval
  (`worknotes/m2_3_modelling/plan.md`). Three major steps, each ending in the EDS's review:
  the spec with Foundations, Training, Evaluation; 34 minor steps. The first draft had five
  (the spec and a second Evaluation step on their own) and a heavier rule set for two chats;
  the EDS cut it to three the same day and asked for less ceremony (A52 vetoed). What is
  left for two chats: a step owns its files, the shapes the next step reads are listed, and
  pieces that read nothing upstream may start while the step before is in review. The spec
  has no review of its own: the config table goes to the EDS in chat when written and the
  build goes on. Fable orchestrates, writes the search and the two stage chains and audits
  once per major step. Five `dev` tests in all, each with its run time and who runs it. Plan
  defaults A53–A64 to veto; the one to look at first: the config changed in place with no
  schema bump, since Q632's "bump and migration" overlooked D-007 (c) (no bump before user
  testing; A53). Estimate: about 10.5
  working days of build, so around 12-02 with reviews overlapping the next build; the EDS's
  target of about 11-20 falls where step 1 is in review. Found while planning: the bootstrap's
  weights have to be drawn in Spark, so they live with the scores, not in `statistics/`.
- 2026-11-13, the EDS answered round 3 and the design questions are closed: 68 settled, with
  the plan assumptions A1–A51. Q650 as proposed; Q651 (B), four families in the default list
  (both XGBoost variants) and the `autonomous` budget at 60; Q632 (B), no gates and the two
  config fields nothing read removed, with a Phase 3 question on reopening them
  (`docs/roadmap.md`); the other six by default. Two questions of the EDS answered: LightGBM
  stays on its `basic` monotone method; training times are part of the search view,
  `show_run`, `training.json` and `compare_runs` (A45), so a quick run can set the main run's
  budget per family. Not started, on the EDS's word: the spec and the plan.
- 2026-11-13, a check for Q650 on the main thread (every run under a time cap): `intermediate`
  against `basic` showed no difference in 18 direct comparisons (holdout log loss −0.0006 to
  +0.0009, mean 0.0000) or through FLAML, and both held the constraint. `intermediate` falls
  back to `basic` with only a warning under `colsample_bynode` (read in LightGBM's source,
  confirmed). Found on the way, T39 in `lessons.md`: a FLAML search space that overrides
  every hyperparameter without a start runs no search and drops its constants.
- 2026-11-12, the EDS answered round 2: every default accepted, with run numbers (the start
  time recorded and shown), no imputation (`skip_transform` checked for regression too), one
  search per family, no advice of fewer folds; BlendSearch to the Phase 3 wishlist
  (`docs/roadmap.md`); `xgb_limitdepth` and monotone constraints join M2.3; gates doubted; the
  mean correction's robustness asked. 20 more questions recorded in `answers.md` (59 in all).
- 2026-11-12, round 3 (`questions.md`): nine questions. From the EDS's answers: Q650 monotone
  constraints, Q651 the default family list, Q652 the search's start, Q653 the level correction.
  From the cross-component review: Q654 a run complete in itself, Q655 `compare_runs` decides on
  test, Q656 the regression metric declared with the decision, Q657 where an ordered
  categorical's order lives, Q632 no gates. Plus assumptions A31–A51 and the list of doc
  sentences the design changes, kept for the spec.
- 2026-11-12, round 3 research (four subagents and one check on the main thread). Measured:
  monotone constraints hold in the three libraries except under LightGBM's `advanced` method;
  a constraint on a categorical aborts the process in LightGBM and is silently ignored by
  XGBoost; CatBoost puts a null inside the constraint; `xgb_limitdepth` shares XGBoost's class,
  file and loader. Starting each search from an ordinary model bought 0.0001–0.0004 log loss
  for four to five times the seconds, so that proposal of round 2 is withdrawn (the EDS's
  objection). A winsorised level correction made the level worse than none; the plain factor
  repaired Tweedie's 4–5% under-prediction.
- 2026-11-12, a process failure: one measurement subagent ran long jobs for over two hours while
  the main thread waited; it was stopped and its output files read instead. Its report was
  never written, so one of its checks (a Tweedie model refitting exactly) stays open. Briefs
  for measurements now carry a hard cap.
- 2026-11-12, the EDS answered round 1. Direction: between thin and deep, as M2.2 was built;
  nothing is cut, the dates move; Evaluation and its report extensive; testers follow the
  stage; the research note is never pruned. 39 questions settled, recorded verbatim in
  `worknotes/m2_3_modelling/answers.md` (among them: scoring inside Spark, FLAML only searches,
  the sign-off per feature list, `load_bundle` and `score_frame` public, no "too good to be
  true" warnings, beta calibration built now, notebook 03 ends with the keeps recorded).
- 2026-11-12, round 2: 18 questions re-posed with the EDS's note, a reply and a default, three
  new ones (Q647 run numbers and one hash; Q648 how far "extensive" goes; Q649 folds at few
  events), six assumptions explained, eight new ones.
- 2026-11-12, seven more research pieces (Opus and Sonnet subagents; one Spark check on the main
  thread). Measured: round robin equals one independent search per family; FLAML starts every
  family from a 4-tree model and climbs slowly; `auto_augment` never acts with client folds; a
  splitter object is honoured (repeats possible); ±1e30 is a safe stand-in for ±inf in all three
  libraries; declared categoricals round-trip bit-identically and moved AUC by at most 0.006 in
  a constructed test; fit time is linear in the feature count; `mapInPandas` scoring equals the
  driver's for the three families locally; the four SHAP plots can be drawn in plotly
  (prototype in the session scratchpad). Surveys: native null handling beats imputation for
  boosted trees; nobody recommends fewer folds at few events; the tools' search ranges; no
  evidence for selecting on average precision; Tweedie for amounts with zeros.
- 2026-11-12, positions changed from round 1 on the evidence: ±inf is clipped, not read as null
  (the EDS's objection); `roc_auc`, not `ap`, for `top_n`; curves and the headline AUC pooled,
  per period in a table (the EDS's objection to D-098's reading); client-bootstrap intervals
  and importance pruning now, not in M4.
- 2026-11-12, the imputation finding is corrected in the docs on the EDS's default for Q646:
  D-094 (a), `docs/context/environment.md`, `training.md` req. 2, and T38 in `lessons.md`.
- 2026-11-11, ten research pieces (Opus subagents; Fable on the main thread only): the crunch
  inventory, the package's seams, what the other docs promise, the synthetic data and oracle
  facts, two fact checks on the pinned versions (FLAML; formats, determinism, SHAP) and four
  surveys with sources (calibration, evaluation, explanation and selection, model card and
  bundle standards).
- 2026-11-11, the finding that contradicted settled text: FLAML 2.7.0 median-imputes numeric
  nulls when given a DataFrame (`flaml/automl/data.py`), so its transformer is not the identity
  that D-094 (a) and the spike 2 line in `docs/context/environment.md` stated. Checked on the
  main thread: 6,000 rows with 5% nulls, xgboost, the booster on the raw frame against
  `automl.predict`: up to 0.40 apart; 0 with `skip_transform=True` and with a numpy array.
- 2026-11-11, other measured facts: a search under a trial budget repeats exactly (so the
  client-order sentence in `training.md` holds); the default learner selector starved xgboost
  (9 of 60 trials); CatBoost's `.cbm` bytes differ per run unless five metadata keys are
  deleted; the libraries' own contribution outputs equal SHAP's tree explainer.
- 2026-11-11, round 1 of the questions: Q590–Q646 (57, each with a default), 22 assumptions.
  Q588–Q589 were used by the spikes chat.
- Files: `worknotes/m2_3_modelling/questions.md` (closed form: the research note, the settled
  design in one table, what the spec and the plan need), `answers.md` (three rounds verbatim
  and an index of the 68 outcomes), `plan.md` (the build plan), `prototype_explain_charts.py.txt`
  (the chart prototype the EDS saw, copied from the session scratchpad), `docs/decisions.md`
  (D-094), `docs/context/environment.md`,
  `docs/context/lessons.md` (T38, T39), `docs/components/training.md`, `docs/roadmap.md` (two
  Phase 3 wishlist items), `docs/UPDATES.md`, `worknotes/README.md`.
- Still open: the EDS's approval of the plan, with A53–A64; then the spec in the owner docs,
  the first part of major step 1 (the decision rows are written with it); the checks in
  `questions.md` → To check before or during the build, each now placed in a minor step.
  Inside the bank, unverified: the model libraries on the executors, the same model across
  machines.
- Housekeeping: the untracked `catboost_info/` folder noted on 11-11 is no longer in the repo
  root. Not run: any test (no code changed).

### 2026-11-11 — Spikes 1–3 run
- At the EDS's request Claude ran the three pre-M2.3 spikes locally (throwaway scripts in the
  session scratchpad, nothing in the repo); the results are in `docs/context/environment.md`.
  Spike 5 (plotly in the bank's JupyterLab) stays with the EDS.
- Spike 1 (FLAML group split, 76,000 panel rows of 19,650 clients): classification with `groups`
  and regression with `split_type="group"` split by client in holdout and CV; regression with
  `groups` alone leaks (6,498 clients on both sides). `sample=True` trains its early trials on
  the first rows of the frame in its order, so Training must order the frame by a seeded random
  order of clients.
- Spike 2 (round trips): LightGBM text and XGBoost JSON/UBJSON bit-identical, LightGBM's JSON
  does not load back, CatBoost `.cbm` bit-identical and its JSON differs by up to 1e-13.
  FLAML 2.7 with xgboost 3.2 fits and predicts.
- Spike 3 (Arrow): same values with Arrow on and off for every real source; the non-Arrow path
  fails on timestamps, so Arrow stays on.
- Settled by the EDS at the defaults: CatBoost is saved as `.cbm`, and Training orders the train
  frame by a seeded random order of clients. In D-051, D-106, `training.md` and `lifecycle.md`.

### 2026-11-11 — M2.2 closed; the worknotes cleaned up
- The EDS closed M2.2 after the second round of answers. Q587 (the sources' digest covers every
  source the config names) and the warning beside Training's held list (Q576) stand as built.
- Deleted on the EDS's instruction: `m2_1_foundation/`, `m2_2_understanding/` (the answers
  record, what was left of the plan, both review guides), `codebase_review_answers.md` and the
  handover `m2-2-major-step-3.md`. Kept: the synthetic handover, this log, the sync page, the
  LDS's run guide.
- Before deleting, two Opus agents swept the record against the docs (about 95 items already
  held). What was missing went to the owner docs:
  - `docs/guides/eda_fc_faq.md` (new): the EDS's review questions and the method questions of
    the design rounds, each a short answer naming its owner doc;
  - `docs/context/lessons.md`: a "Build-process lessons (Stage 2)" section, the AUC's null
    standard error (`1 / sqrt(12 · events)`), why stability is a test and not a range, why the
    backward-label check fails on acquisition targets, the crunch's statistics bugs, the
    window's size in T24;
  - open questions: `training.md` (ordered categoricals, another use case's lineage, monotone
    constraints against `non_monotone`), `evaluation.md` (importance per cluster), `eda.md` (the
    two-part ranking, the comparison across data definitions, the occurrences echo, the
    time-dimension views left out, the untested one-period run), `feature_checks.md` (the
    thresholds on real data), `target_factory.md` (rewritten whole against incremental builds),
    `run_modes.md` (the setup cell in a use-case repo), `test_harness.md` (four failing check
    rows on `dev`), `dataset.md` (the split's hash checked on structured ids, its two limits),
    the roadmap's Phase 3 wishlist (the concordance for later task families);
  - `conf/base/TEMPLATE.yml`: the comment on forward-looking columns (a comment only).
- Rules: D-072 (n) and `CLAUDE.md` §9 (the EDS decides; nothing waits for the LDS); §1 rule 9
  (a docstring's length follows how hard the function is to read); §8 (Q-, R-, A- and V-numbers
  resolve in git history). SDS became EDS in every file (a Sonnet agent).
- `lds_run_guide.md`: the latest `main` instead of a commit, and five things to look out for.
- Not run: any test (markdown and comments only). The sync page is still the one of 11-03 apart
  from its pointers and the role; `/brief` refreshes it.
- Decisions / open decisions: D-072 (n)

### 2026-11-11 — Codebase review: the EDS's remarks (R59–R73) and Q575–Q586, built
- The EDS committed the review (`0a6961c`) and sent fifteen remarks and four answers. All are
  recorded verbatim with the answer and the outcome in `worknotes/codebase_review_answers.md`,
  which replaces the review guide (deleted at M2.2's close the same day).
- Built (R70): the key features are shown listed first, then the top-N, each by rank
  (`eda/ranking.py` → `list_key_features`, used by the deep dives, the slices, the heatmap, the
  strata pivots and `eda.json`). The skip rules were already as asked. 58 EDA tests pass on the
  previous example config.
- Q575: `__version__` stays 0.3.0. Q578: `synthetic_trap_coverage_plan.md`, the two question
  stubs and `eda_gaps_spec.md` deleted (Q525–Q530 moved into `answers.md`, D-138 repointed);
  `plan.md` cut to §1, §3, §4, §7a and §9.
- Finding: the committed `conf/base/cc_acquisition.yml` carries two try-outs (an
  `established_client` filter, three listed key features). Six tests pinned to the example fail
  on them, with or without today's change (Q579).
- Finding (R66): a finding's `value` prints a p of 1.8e-126 as 130 digits (`plain_number`)
  (Q581).
- Open for the EDS: Q576 and Q577 (explained again), Q579–Q586 (the example config, the active
  folder shown in the notebooks, the p-value's floor, `strata.max_levels` for the deep dives'
  groups, `support` in the glossary, the first period's lagged cells, a docstring pass, a
  leftover model-input folder). No edit follows before the EDS's go. Nothing committed.
- Files: `eda/ranking.py`, `report.py`, `run.py`, `slices.py`, two test files, `eda.md`,
  `decisions.md` (D-138's pointer), `UPDATES.md` (two pointers), the worknotes named above.
- Second round (Q576–Q586 answered; all defaults except Q576 and Q577): the sources' digest in
  each stage's identity (Q577: another path or table is other data; stage json schema 3; the
  folder and the audit log stay); Training's gate does not refuse a revert of Feature Checks'
  flags but opens with the feature set in force beside that run's held count (Q576);
  `list_data_definitions` in notebooks 02, 03 and the helper; `finding_number`;
  `strata.max_levels` for the deep dives' groups; no first-period lagged cells; `support` in the
  glossary; tests on frozen config copies in `tests/conf/` (the example restored, the EDS's
  try-out copied to `conf/local/`); the leftover `data/05_model_input/cc_acquisition/` deleted;
  a docstring pass by two Opus builders on isolated copies, checked AST-equal apart from
  docstrings.
- Reviews: code review (one doc line, the sources' scope put to the EDS as Q587, small fixes
  applied); compatibility check (safe as 0.x, the doc rows listed and fixed).
- Open: Q587 (the sources' digest covers the feature sources also for a model-input config).
  Nothing committed.

### 2026-11-10 — Codebase review: ten clusters of findings, planned and executed
- Full review of the committed state `0083989` (architecture, refactoring, simplification,
  performance), asked for by the EDS: eleven read-only reviewers on disjoint areas (ten Opus, one
  Sonnet for the docs check), the main thread verifying the main findings in the code. No code
  changed.
- Verdict: sound. No blocking defect, no import cycle, no cross-module private import, no
  function over 60 lines, every §4 invariant Stage 1–2 can break pinned by a test.
- Baseline: full suite 621 passed, 10 deselected, 17 min 33 s (`test_traps` 279 s,
  `test_feature_checks` 144 s, `test_run` 99 s). Profiled on `dev` with the model input: Target
  Factory and the save 24 s and 44 Spark jobs; EDA 100 s and 59 jobs; Feature Checks 25 s, no
  Spark job.
- Main findings: `build_frames` hands Training every candidate column and the validation frame;
  a loaded config passes where a resolved one is needed (`resolve_features`); the concordance SE
  rule, the resolved-config writer and the decisions-in-force walk each exist four times; replay
  cost doubles per revert; `estimate_cells` takes 13–16 s of EDA's 59 s of Spark time on `dev`
  for a caption number when `eda.bins` is set; `per_period_table` is 7 of Feature Checks' 11 s;
  about 3 minutes of repeated stage runs in the tests; `pyproject.toml` lacks scipy, plotly and
  jinja2; notebook 02's committed outputs hold a hostname and a home path; `docs/reference/`
  was deleted in `0083989` and is still cited in six places.
- Files: `worknotes/codebase_review_plan.md` (the plan, since replaced by the review guide: clusters A–J, each with its execution plan,
  models and effort; the waves; what is not recommended), `worknotes/README.md` (one row).
- 2026-11-10, the EDS's selection: all ten clusters with every item. Q563–Q572 take their
  defaults, except Q570: one review by the EDS at the end and no commits by Claude. The golden
  manifest stays, as the before-and-after check of the refactors (nothing of it enters the repo).
- 2026-11-10, routing readjusted to the EDS's allowance (6–9M tokens, Fable up to 25–35% where
  the task requires it): A at Opus `xhigh`; C in two builders, its core at Opus `xhigh` from a
  rule the main thread reconciles first; D with its own builder; E and F on Opus; a second ML
  audit after wave 2. Estimate about 7.5M tokens: Opus 58%, Sonnet 15%, Fable 27% (the main
  thread and the two audits; no Fable builder, C's core as the one reserve).
- 2026-11-10, executed on the EDS's go, all ten clusters. Each builder worked in its own copy of
  the tree (no commit between clusters, Q570) and the main thread merged each as a patch. From
  wave 2 on no builder ran Spark: waiting on the one Spark slot made an agent re-write its whole
  context each time (cluster B cost 2.16M tokens that way, cluster D 0.41M without).
  - Wave 1: A (Training's frames), B (the artifact seam, ledger schema 3), I (synthetic package,
    byte-identical), the golden manifest, J1 and J2.
  - Wave 2: C (one statistics engine, in two builders from a reconciled rule), D (one-pass
    replay), G3 (one join definition); G2 measured and dropped (the persist made the frames
    build 12–35% slower on `dev`); G1 by the main thread.
  - Wave 3: E (reporting blocks), F (Feature Checks: the per-period table 6.9 s → 1.05 s at 100k).
  - Wave 4: H (the test suite), J3 with a docs agent, G4.
  - Checks: one code review per cluster; ML audit 1 on A, C and G and ML audit 2 on B, D and F
    (Fable, xhigh): no defect in the change; the compatibility check: safe as 0.x. The full
    suite: 646 passed in 13 min 10 s (621 in 17 min 33 s before). Against the committed state
    10 of 97 artifacts differ, all intended (two ledger sidecars, four stage jsons, four report
    pages). Both synthetic datasets byte-identical to fresh generations; 1,374 checks pass at
    canonical.
  - Found beyond the plan and fixed: a config built in code with a replayed list filled was
    dropped without a word; `render_decisions` accepted entries from another state; an
    eligibility step or a lineage entry differing from a column by case only; a misspelt
    lineage entry excluded nothing (Q574: refused); a resolved config handed back to
    `resolve_config` gave another input after a revert; the ledger's two renames in the order
    that passed a crash.
  - Not done: fitting a categorical's fold encodings once per feature (a parameter without a
    caller); sharing the dotted-path walk of `levels.py` and `replay.py` (an import cycle); the
    look-ahead buffer's refusal (it could never fire once the depth is derived).
- Files: `worknotes/codebase_review_guide.md` (replaces the plan), the two Stage 2 review
  guides rewritten with the helper notebook's sections, `notebooks/00_eda_fc_helper.ipynb`,
  `docs/UPDATES.md`, D-029, D-030, D-117, D-136, D-137, D-138, the roadmap backlog.
- Still open: the EDS's review of the whole change (nothing is committed); Q575 (the version
  stamp), Q576 and Q577 (Training's gate: the Feature Checks run still in force; the
  environment's sources in no hash), Q578 (worknotes to delete); `sync.md` still lists OD-01
  (closed into D-022) and this log's entries of 10-27 to 10-30 leave at the next `/brief`.

### 2026-11-10 — Synthetic 0.6.0: a trap and a control for every Feature Checks finding
- Built from `worknotes/synthetic_trap_coverage_plan.md` with the EDS's defaults to Q548–Q559
  (the plan's Q546 and Q547 renumbered to Q558 and Q559: the Feature Checks session had used
  them). Nine trap columns, six natural-control rows on real columns, the streams `controls` and
  `control_leaks` appended (every 0.5.3 column byte-identical, checked by the ML audit), 166
  columns; D-064 extended in place, the roadmap's `unstable` lines updated.
- Measured on `dev` (card config unless stated) → canonical: U leak plain 0.501 / best order
  0.857 → 0.507 / 0.861 (`too_strong`); deposit rate 0.42% null, null concordance 0.751 read
  below EDA's range on the deposit config → 0.44%, flagged; 0.30% and nothing on the card config;
  status h 1.74 (`rare_value_leak`, also `lagged_signal_drop` by design); spend leak marks 4.6% of
  holders, d about 5 on the unit regression variant; honest score 0.748 → 0.739, range 0.078,
  p 0.0001, nothing raised (the relative bound 0.124 holds it, above the new 0.05 floor); vendor
  0.566, range 0.160 (`concordance_unstable`); one value 0.981, new level 0.39%; wait PSI 0.394
  → 0.405 (`psi_window_large`, `nulls_may_be_zeros`); channel PSI 0.157 / 0.184, new level 3.2%
  (three notes). Every §3 natural control holds.
- Deviations from the plan: the deposit's 3-month prevalence is 0.82% of its rows, not 0.2%, so
  the rate is blanked for half the converters (`blank_share` 0.5) to sit below EDA's 0.5% range;
  the plan's "null concordance ≥ 0.9" was not reachable together with that. Spend threshold
  60,000 (not 30,000). The honest and vendor scores are standardised (same spread each month: the
  first calibration's alternating noise gave the honest score PSI notes); honest σ 0.3 / 0.9,
  wait factor 1.6. The monthly columns live in a new `mechanisms/controls.py` with a new check
  family `checks/controls.py` (`checks/traps.py` was already 518 lines).
- Reviews: the ML audit (xhigh) found the columns safe and three test-design gaps, all fixed:
  vacuous controls dropped (`nulls_informative` below EDA's range, `rare_value_leak` on one
  value, two implied by their trap's note), each control's measure now asserted computed, the
  legitimate-columns guard narrowed to trap columns, listed rows and rows whose own findings are
  leak or lag flags. The code review's blocking item (the rare-value control could pass
  vacuously) fixed; its six suggestions taken (`_u_leak` split out, `sigma` as even/odd, the
  product read from the row, one redundant check row dropped, the cross-config test renamed
  `test_sub_range_missing_leak_fires_on_its_target_only`).
- Verified: synthetic unit tests 17 passed; the trap test 15 passed (twice after the fixes);
  Feature Checks regression 4 and EDA regression 10 passed; canonical regenerated with `--checks`:
  all 1,373 rows of ten families pass; `run cc_acquisition td_acquisition --stages target_factory
  eda feature_checks` on canonical (47 and 29 held; the deposit config's first CLI run, so its
  audit log is new); notebook 00 re-run in place (`nbconvert` is not installed: run through
  `jupyter_client` in a scratch script). Not run: notebooks 01–03 (Q556's default).
- Open: Q557's backlog candidate (a saved model input does not notice new source columns; the
  data folders were deleted and re-saved).
- The EDS's answers: Q560 "Don't separate" → `checks/traps.py` (639 lines) and
  `mechanisms/traps.py` (546) stay one module each. Q561 "Yes, add to it" → `nbclient>=0.10` in
  `requirements-dev.txt` (installed: 0.11.0), so `jupyter execute --inplace <notebook>` re-runs a
  notebook headless; `environment.md` names it.
- Handover written: `worknotes/handovers/synthetic-0.6.0.md` (resume with `/resume synthetic-0.6.0`).

### 2026-11-10 — The Phase 2 plan agreed and moved into the roadmap
- The EDS accepted the timeline proposal: `docs/roadmap.md` → Phase 2 plan now owns the dates,
  M2's stages and the depth per component; `worknotes/timeline_proposal.md` deleted, OD-01
  closed into D-022. Stage 2 took one week more (to 11-13) and the fortnight 11-23 – 12-06
  counts as one week (the EDS's leave, National Day): M2.3 11-16 – 11-24, M2.4 11-25 – 12-04, M3
  12-07 – 12-11 (five days, its presentable-report goal already built in M2.2), the pre-release
  12-14 – 12-18 with the slowdown's first days as buffer; M4 and release 1.0 unchanged. The
  spikes are now due 11-16.

### 2026-11-07, 2026-11-09, 2026-11-10 — Stage 2 major step 3 (Feature Checks): built, then the EDS's review 1
- 2026-11-10, Q546 (A): `steps.py` stays one module. Q547 (B): `stability.concordance_range_floor`
  (0.05), so `concordance_unstable` needs a range of at least max(floor, 0.5 × signal); the
  canonical term-deposit config's two signal-less digital flags go (26 held, read from the stored
  outputs, not re-run). Code review and compatibility check: approve, safe. The EDS plans a full
  Fable review of the codebase before their own code review of Stage 2.
- 2026-11-09, the answers Q539–Q545 and R57–R58 (recorded verbatim in `answers.md`): the
  rare-value effect as Cohen's h (d for an amount) from 0.8, `rare_effect_max` capped at 3; no
  check skips for support, each detail stating its support and SE and "not significant at this
  support" within 2 SE of the threshold; `too_strong` on the higher of the plain and EDA's new
  best-order window concordance (4 SE for the best order); EDA stores and shows the concordance
  per period, Feature Checks reads it (PSI per period stays); null sets named
  (`nulls_informative`); the instability range relative to the signal; the leaf
  `leakage.dominant_share_min`; the trap test's count-free guard on legitimate columns; the
  helper notebook `00_eda_fc_helper` (three readers made public: `feature_dir`, `read_stage`,
  `read_ledger`); the synthetic coverage to-do `worknotes/synthetic_trap_coverage.md`. The ML
  audit (xhigh) found the per-period SE collapsing on thin periods near 0 or 1 (3–4% false
  `concordance_unstable` in simulation) and significance judged at the estimate: fixed (T37,
  V103). Measured: canonical card 42 held (46 before: `segment` and three travel-spend minorities
  released), canonical term deposit 28 (two signal-less digital flags held as unstable: Q547),
  `dev` card 42 and term deposit 23, no flag "not significant" anywhere. Tests all green, the
  trap test alone. A duplicate session (the chat reopened) ran part of the round in parallel; it
  stood down and its changes are reconciled. Open: Q546 (split `steps.py`), Q547 (a floor on the
  relative range).
- 2026-11-09, review 1 (the EDS read the notebook, the report, the questions and the vetoes; the
  code is round 2): remarks R42–R55 and answers Q532–Q538 recorded verbatim in `answers.md`.
  Applied: PSI a note from 0.10 and a flag from 0.25 (`psi_note_min`, `psi_max`; the flags
  `psi_window_large`, `psi_latest_large` hold); the held table's `flag_values` (a `measure` per
  finding); `client_constant`'s concordance shown once; the redundancy step leads with one row
  per cluster and suggests excluding a near-duplicate that adds nothing; the proposed calls take
  any subset of a finding's features, the exclude naming its finding in `evidence`; captions styled
  inside the tables (both notebooks) and larger report headings; notebook 03 loads the rows
  (`build_frames`) and checks a finding in a new step 8, its walk-through splitting
  `client_constant`; the trap test's count bound removed (it came from the plan's V7, not from
  the EDS). V91 rewritten, V92–V97 added; D-134 extended; T36 (a background run needs a deadline).
- Measured: the canonical card config holds 46 (was 40: the four login roll-ups of the drift
  trap, the shifted loan trap column, one legitimate ratio at window PSI 0.26). Tests: the touched
  pure tests, the stage, `run` and EDA tests, the trap test alone, EDA's module tests and notebook
  03 end to end on a scratch copy, all green. Reviews: code review (one blocker, two stale step
  numbers in the notebook, fixed), compatibility "safe" (0.3.0 absorbs it), ML audit "safe".
- Build time (the EDS asked why the build took 27 h): 5 h 45 min a hung background test (a dead
  Spark JVM, nothing watching: T36), about 9 h for the trap test and the notebook run one after
  the other with an 18-minute trap loop, long Opus agents at xhigh, four fix rounds. Review 1's
  round took under an hour.
- Open: Q539–Q545 (`feature_checks_questions.md`), round 2's guide
  `feature_checks_review_guide.md`. Nothing committed.

**2026-11-07, the build:**
- Built on Opus in four waves on disjoint files, Spark one job at a time: the five steps with
  their measures ∥ the decisions module; the stage, its report and `run --stages
  feature_checks`; the trap acceptance test, then notebook 03; the docs. One combined review per
  piece, the ML audit of the steps and the stage (Opus), the whole-stage audit (Fable, "safe"),
  the compatibility check ("safe"), four fix rounds. Output tokens: Opus 95%, Fable 5%, Sonnet <1%.
- Findings that changed the design: measured on the canonical artifacts, the spec's
  `rare_value_leak` text ("a cell below 1% of the rows") held 51 legitimate top quantile bins and
  missed the process leak (T35): the build restored the rule the EDS approved (Q441: a dominant
  value on ≥ 90% of the filled rows, the others pooled against it) with `strata.min_events`
  effective events in the minority (V74, V75); the lagged pool leaves out the window's first
  period, whose lagged cells are null by construction (V76); below EDA's 0.5% null share Feature
  Checks reads the null concordance itself, so a field blanked on conversion at a low prevalence
  is still flagged (the whole-stage audit); the spec's acceptance bound ("at most two non-trap
  held") cannot hold, so the test lists the by-design holds with their reasons (V91).
- The table formats moved to `reporting/formats.py` (an EDA file touched: `eda/report.py`
  imports them, V86); version 0.3.0.
- Results: canonical card config 40 held (15 trap columns, 25 by-design holds), 10 flag entries,
  none on a rerun, about 17 s; every trap caught by its mapped step on `dev`, null controls clean;
  notebook 03 reruns (its walk-through reverted). Full suite 592 passed, one stale test fixed
  (it named `feature_checks` as an unbuilt stage); after the final fixes every touched file reran
  green (a first rerun lost its Spark JVM to memory pressure: the trap test now runs in its own
  process when others ran before it).
- Open for the EDS: Q532–Q538 (`m2_2_understanding/feature_checks_questions.md`), V74–V91
  (`plan.md` §9); review guide `m2_2_understanding/feature_checks_review_guide.md`. Nothing
  committed.

### 2026-11-06 — Reviews 3 and 4 of major step 2, the EDA gaps spec built; EDA to the LDS
- Review 4 (R38–R41, Q531, verbatim in `answers.md`): a line chart's top is min(every point,
  twice the highest supported point), so many grey points no longer flatten or escape the chart;
  the slices' decision paragraph is its own view (`decision_note`), shown by the report and said in
  notebook 02's markdown; the notebook's per-feature and per-stratum headings are Markdown, not
  raw HTML; no copy of a notebook's old outputs is kept; `eda/report.py` stays one module
  (Q531, maybe revisited after the LDS's feedback). The touched modules' tests 79 passed.
- `review_guide.md` rewritten for the LDS (the notebooks first, six key points, about 1.5 h);
  handover `worknotes/handovers/m2-2-major-step-3.md` written for Feature Checks in a new chat,
  with every formatting rule of EDA's reviews.
- The EDS's review-3 remarks (R29–R37, Q523–Q524, verbatim in `m2_2_understanding/answers.md`)
  merged with `eda_gaps_spec.md`; built on Opus in waves on disjoint files (slices + profile ∥
  sources ∥ chart changes → Target Factory → the EDA wiring → notebook 02), each step reviewed.
- Findings that changed the design: the ML audit showed the decision view's categorical order
  ("other window periods") not out of sample on a panel (a null code read lift 1.3–1.6 on small
  populations): now cross-fitted by client fold, prior included; the occurrences per period
  showed the validation period's outcomes: now cut at the window's last + w; the view reads in
  sample and never as a baseline (the spec's "the number a model has to beat" dropped, §4.3).
- R31 answered: the summary hid the labels outside the window by design (M2.1); now filled up to
  the window's last, earlier periods included; after it they stay blank (a gap period's target
  window reaches the validation period's outcomes).
- Results: the touched modules green after each step; full suite 533 passed (9 slow deselected, 8:49);
  notebooks 01 and 02 on the 100k data with no cell error (`run_eda` 200 s, report 5.8 MB).
- Open for the EDS: V55–V73 (`plan.md` §9). Nothing committed.

### 2026-11-06 — An independent look at EDA: what key element might be missing (brainstorm, nothing built)
- Asked by the EDS as a brainstorm. Inputs: the spec, the code, notebook 02, a legacy comparison
  and an outside survey (EBA GL/2017/16, the ECB internal-models guide, scorecard practice, the
  profilers), both by subagents and checked on the main thread.
- Ranked first: EDA never uses the declared decision (`decision.type`, `n`) beyond listing it in
  the choices block; nothing says what one feature achieves at the operating point (capture,
  lift, precision at the top n or at fixed shares) or what a model must beat. Computable from the
  cells, snapshot period, in the ranking's order; a per-task spec entry for amounts.
- Also absent and cheap: a value profile per candidate (min, p1, median, p99, max, the top mass
  points, ±inf), the legacy `univariate_summary` dropped without a record; the population's time
  dimension (stratum composition per compared period, the gap and latest periods' counts, which
  `eda.json` stores and the report never shows, panel entries and exits, the unlabelled eligible
  rows per period); each candidate's source in the ledger and the sources' matched share per
  period (in the join log, never in the report).
- A stale sentence: `reporting.md` chart rule 4 and `eda.md` "The statistics" describe a
  twenty-group histogram from the cells; nothing draws one.
- Adjacent, not EDA's: where in the forward window the events fall (Target Factory's summary);
  null-indicator clusters (Feature Checks); an exposure stratum (guidance, needs campaign data).
  Not raised: WoE/IV and a quick multivariate model, settled or against `CLAUDE.md` §4.4.
- The EDS answered Q525–Q530 the same day: the decision view, on the evaluation slices (the top
  decile the reading that matters); the value profile in Extended, lean; the time dimension
  skipped; the source column and the sources table; the histogram sentences deleted; the target
  view in Target Factory. On the way the proposed offset distribution turned out flat by
  construction under a forward-window label (every conversion puts one positive row at every
  offset), so the spec replaces it with the conversions per period of occurrence. Build spec
  with the Q&A verbatim, V55–V65 and the steps A–F: `m2_2_understanding/eda_gaps_spec.md`, to
  be merged with review 3 in the other chat; this chat closes.

### 2026-11-05 — Review 2 of major step 2: remarks, Q501–Q522, the build and the stage-3 review
- Built from `review2_spec.md` the same day, on Opus throughout (main thread and every agent):
  A+B (data layer, range labels) ∥ C (primitives) → D (views, `eda/explore.py`) → E (notebooks
  on the 100k data) ∥ F (component docs) → the D fix round and two simplicity passes; one
  code review per step, every finding fixed or ruled on.
- Main-thread rulings on the way: one figure has one legend, so a deep dive pairs the group
  chart with the first strata chart only (V34); label numbers lose the thousands separator (V30);
  a key feature that is a stratum gets no chart against itself (V41, found on the 100k report by
  headless-Chrome screenshots, the way the report was checked here); the deep-dive views read
  the stored tables (V45); a numeric's groups stay cut from the cells (D-135).
- Stage 3: seven reviewers (code ×4, ML audit: safe, silent failures, compatibility), every
  finding checked by a second reader (none refuted; two partly), one fix round on disjoint files,
  a review of the fixes, a last small round. The weightiest: the regression concordance's SE
  ignored the target's ties, 1.3–2.7× too small on a zero-inflated target, so a null feature got
  a direction up to 44% of the time (V47, D-082 amended); the report rendered after the commit
  marker (V49); negative estimates clipped (V50); `pivot_target` sorting labels as text.
- Results: full suite 510 passed (9 slow deselected, 8:49) after the fix round, the touched
  modules green after the last small round; `ruff check .` clean; notebook 02 on the 100k data:
  `run_eda` 132 s, 1.2 GB peak, report 5.6 MB; notebook words 02 4,009 → 2,046, 01 796 → 581.
- Open for the EDS: V29–V54 (`plan.md` §9), Q523 (percent rate axes), Q524 (thin strata levels
  setting the strata chart's axis); the review guide is rewritten for review 3. Nothing committed.
- Earlier the same day: the EDS reviewed through notebook 02 and set a three-stage review
  (remarks and brainstorming questions, an exact build plan, then the build and a comprehensive
  review); remarks R10–R28 and the answers Q494–Q522 are in `m2_2_understanding/answers.md`.

### 2026-11-04 — Major step 2 built: EDA, its report, notebook 02
- Built in three workflows on the main thread's briefs and one contract file (the interfaces
  between the reporting primitives, the EDA modules and the stage, fixed up front): m2.1
  (Sonnet) ∥ m2.2 (Opus), then m2.3 (Opus·xhigh), then its review ∥ the ML audit of m2.2+m2.3 ∥
  m2.4 → its review; one fix round by three fixers on disjoint files; no Fable.
- Fixed before m2.3 (main thread): the reporting reviewer's chart bugs (a greyed bar kept its
  height, the support axis title, a null line or box dropped or mislabelled, lift 0 uncoloured,
  numpy ints); the pooled window's interval, √periods too narrow, now on effective clients
  (`window_clients` gains `event_clients`).
- The ML audit (no §4 invariant broken) found: the settings digest lacked
  `time.validation_period` (V21), a collect's row order made the association cap
  non-deterministic (T34, V22), a strictly positive regression target over few rows crashed the
  Kendall SE, Hanley–McNeil is not symmetric below 0.5 (V24), an empty client fold raised; all
  fixed with tests.
- Decisions to veto: V18–V28 (`plan.md` §9); questions Q494–Q500 (`review_guide.md`). Size: about
  2,750 lines of `src/` and 890 of tests against the plan's 1,000 and 500 (Q494 proposes a
  simplicity pass).
- Measured: `run_eda` 50–54 s on the unit preset, 60 s on the `dev` preset (20,000 clients, 161
  candidates); the report 5.6 MB (plotly.js 4.83 MB of it). Full suite 491 passed (9 slow
  deselected) in 9 min; `ruff check .` clean; notebook 02 ran end to end on `dev` with no error.
- On `dev` the traps rank on top, the null controls read 0.50–0.52 and are never key features.

### 2026-11-04 — Handover for major step 2
- `worknotes/handovers/m2-2-major-step-2.md`: state, routing, the EDA call sequence and the statistics callers' guards (moved out of the session scratchpad), the builders' common brief; resume with `/resume m2-2-major-step-2`.

### 2026-11-04 — Review 1 fixes: the level encoding cross-fitted by client fold, the window SE on clients
- The counts table gains `fold` (a categorical's client fold, `pmod(xxhash64(unit_id), 5)`; null
  for a numeric); `estimate_cells` counts a categorical's cells five times; `window_clients`
  gives the window's labelled rows and distinct clients by class.
- `concordance.cross_fitted_concordance` replaces `cross_fitted_table`: each fold ordered by the
  other folds' encoding, Somers' D over the pairs inside each fold only (pooling the folds into
  one table leaned 0.49, since two folds' orders come from fits that share data);
  `client_support` scales a window's events and non-events to distinct clients.
- Measured (40 seeds, a panel null 50-level code, ~500 event clients): by client fold 0.502 on
  average, SD 0.019, so single values of 0.53–0.55 are noise the client SE covers; by period
  0.57; in sample 0.60. A panel null numeric marked `non_monotone` in 0 of 20 seeds on the
  clients' SE, more than one on the rows'.
- The combined review (ML audit, Opus): the within-fold value is exactly unbiased and no path
  lets a client inform its own order. Fixed from it: a regression target without zeros crashed
  the support (now per task, `TASK_SPECS[task]["client_support"]`, regression by one ratio);
  distinct clients overstated the size with unequal rows per client (now Kish's `(Σ m)² / Σ m²`
  in `window_clients`); a sparse feature's scaled support fell below one row (floored at one);
  the fold only on the window's cells (the table grows on the window only); clear refusals for
  an empty `read` and one fold; the run-wide ratio's error directions documented. Open, for the
  EDS (question 14): the cross-fitted value spreads about 1.4× its SE (the folds' orders share
  fitted noise), so a null code cleared `direction`'s 0.5 + 2 SE in about 12% of runs. The EDS
  chose a fixed factor: `CROSS_FIT_SE_INFLATION = 1.5` (the measured upper end), with a Phase 3
  wishlist item to check it and possibly replace it with a permutation null.
- Tests run: `test_statistics.py` (33), `test_counts.py` (19), `test_code_rules.py`. Docs:
  eda.md, dataset.md, D-135, T33, reporting.md's ranking row, plan V16.

### 2026-11-04 — The EDS's review 1 remarks: answers in chat, routing reset
- Answered the review-1 questions in chat (margin and SE, the encoding's bias, cells, edges, the
  pairwise cap, clustering, the level ceiling, binning, client-constant, overlapping flags); the
  fixes wait for the EDS's go, in one batch.
- PySpark 3.4.3's own deprecation warnings (typing.io, distutils) filtered in `pyproject.toml`.
- Routing for major steps 2–3 reset (`plan.md` §3): Opus main thread, no Fable builders, one
  combined review per minor step, one fix round per major step, Fable only for the final audit;
  D-072 (l) and `CLAUDE.md` §1: Fable at most 25–30%.
- The EDS's answers (Q6 default, Q8–Q11 yes) applied: `PAIRWISE_ROWS` 50,000 and
  `MIN_SHARED_ROWS` 500 (`spearman_matrix` 6.1 s → 3.3 s with 8 null masks, 22.7 s with 76 at
  50,000 rows); `client_constant`'s flagged features shown as one table in notebook 03, the
  feature store's static metadata on the backlog; the log keeps 7 working days (pruned: 2,209 →
  822 lines) and is appended only when a turn settles something; the small-prompt rule in
  `CLAUDE.md` §8 and D-072 (h).
- Q7 measured before building the test: with the same clients in every period and a 3-month
  target window, a null 50-level code at ~200 events a period reads 0.597 in-sample, **0.570
  cross-fitted by period** (max 0.588) and 0.492 cross-fitted by client fold (10 seeds); capped
  300- to 5,000-level codes read 0.50–0.51 by period. The same panel effect hits the numerics'
  margin: the window SE counts a client's persisting label once per period, so a null numeric is
  marked `non_monotone` 12–18% of the time (0% with the SE on distinct clients). Both fixes wait
  for the EDS (questions 12–13).

### 2026-11-03 — Major step 1 done: m1.3 and m1.4b built, reviewed and fixed; full suite 443 passed
- **m1.4b (Opus, 59 tests at build):** `statistics/cells.py`, `concordance.py`, `intervals.py`,
  `association.py` and the per-task entries in `tasks.py`. The ML audit (Fable) measured two
  statistics failing at the bank's event counts and both were changed in the fix round (30 tests):
  the fixed 0.03 non-monotone margin marked 42% of null numerics at 500 events (63% at 250), the
  SE-scaled `max(0.03, 4 · SE)` marks 0–2% at every size while the inverted U stays marked; the
  window-fitted level encoding read 0.53–0.57 on a null 20–50-level code at ~190 events per period
  (above Training's 0.515 floor), the cross-fitted encoding (`cross_fitted_table`, each period's
  levels ordered by the other periods' encoding) reads 0.49–0.52 and a predictive code loses under
  0.01 (V16, D-135 changed in place; T33). Also from the reviews: `explained_by_others` over the
  Spearman members only, "not available" for a not-compared pair, mixed kinds or inconsistent
  correlations (V17); `cramers_v` plain; `shares()["bins"]`; `pool_periods` keeps unlabelled
  `sum_y` null; `rare_effect` refuses a non-positive rest. Exact Spearman timing: 11 s at
  139 × 200,000 with the realistic mask structure, 253 s with 76 distinct masks (recorded for the bank).
- **m1.3 (Fable, 33 tests at build; resumed after the model's 5-hour limit):** `Frames(snapshot,
  rows, …)`, `detect_kinds`, `dataset/counts.py` (compared periods, the edges, the levels, the two
  passes, the client-constant shares in 50-column chunks, the population counts, the cell
  estimate). The reviews (code, silent failures, ML: accept) led to the fix round (37 tests): the
  edges cut on the snapshot's ELIGIBLE rows; a 10,000-level ceiling above which `new_levels` is
  "not available" up front (`window_levels` returns the levels and the `over_ceiling` list, a
  required argument of both passes); a literal `"null"` level quoted so it never shares the null
  bin's label; NaN in a categorical as null; loud refusals (no supported candidate, empty window
  periods, a missing snapshot period); NaN as null in the constant shares; plain counts in the
  population table; binary target bins checked; the cell estimate covers both passes. Measured:
  an unnormalised `-0.0` lands below the `= 0` singleton on PySpark 3.4.3 (T26).
- **Notebook 01** reads `frames.snapshot` and `meta["population"]` (the frame rename).
- **Docs:** `eda.md` (Pass 1 and 2 wording, the edges rule, the categorical ceiling, the statistics
  section rewritten by m1.4b, the checks, the artifacts and write order), `dataset.md` (by m1.3),
  `feature_checks.md` (redundancy wording, `new_levels`), `feature_ledger.md`, the glossary, D-135,
  `plan.md` (§2 signatures as built, V2 margin, V16–V17), `lessons.md` T33 and T26's measurement,
  `training.md` (notes for Training's D-088 and kinds checks), `review_guide.md` (ready).
- **Verification:** `ruff check .` and `ruff format --check .` clean; the full suite 443 passed
  (9 slow deselected) in 6 min 16 s. Nothing committed. Major step 1 goes to the EDS's review.

### 2026-11-03 — Major step 1, build round 2: the fix rounds landed; m1.3 and m1.4b restarted
- **Fix rounds (Opus `xhigh`, every one green and ruff clean):** m1.1 (127 tests: `feature_checks:
  {}` refused; `nulls_informative_min` checked against the leak bound in use; `set
  time.validation_period` to null refused; `_accepted_period_end`; `__version__ = 0.3.0.dev0`);
  m1.4a (14 tests: `merge_bins` sums only `n` and `sum_y` and refuses other numeric columns;
  `new_level_share` reads current cells only and never returns NaN; `psi` refuses shares outside
  [0, 1]); m1.5 (29 tests: `save_ledger(ledger, folder, meta)` with the data-definition hash and the
  stage digest in `_ledger.json`, `read_ledger(folder, ddh)`, the ledger saved first and the stage
  json last as the commit marker, `tables` stamped and checked, `datetime64` and NaN handled in
  JSON, unknown excluded/held/kept names refused, the failed-swap restore); the null validation
  period (102 tests: `target_factory.last_labelled_period(cfg)` owns "v, or the window's last period
  when null" for Target Factory, the panel, the contract and the model input; `held` checked like
  `excluded`; the spine's reach without `+ w`, dataset.md's rule).
- **m1.2's reviews** (compat: accept; code and silent-failure: fix first) found two real holes,
  both confirmed by probe and closed in its fix round (155 tests): a `keep` on several features
  settled findings in advance on features that never had them (every stored (feature, finding)
  pair must now be open at write time: a keep with differing open sets is split), and a `revert`
  restored a validation period a run had compared (the revert is checked like a `set`, and
  `resolve_config` refuses a stale resolved period). Also: run `periods` must be the config's
  period labels; `OPS_BY_OPERAND` refuses operands on the wrong op; a writer starting a new log
  says where; `data_path` lower-cases the use case; a corrupt entry file is named.
- **The two Fable builders (m1.3, m1.4b) hit the model's 5-hour limit before writing a file;**
  resumed at 17:33: m1.3 on Fable (its context kept), m1.4b restarted on Opus `xhigh` so a second
  outage cannot stall both. Their reviewers follow when they land.
- **Docs propagated on the main thread** (the files no agent holds): `feature_checks.md` (the
  empty-mapping refusal, the entry writer and paths, the null-informative bound, the PSI groups
  and `psi`'s contract, the per-feature keep rule, the run entry's labels and the revert check),
  `target_factory.md` (the last labelled period), the glossary (last labelled period), D-134 (the
  keep rule), `training.md` (the run marker's `periods`), `architecture.md` (the inventory's
  sidecar and stage-json fields), `sources.py`'s docstring. `eda.md` and `dataset.md` wait for
  m1.3 and m1.4b, which own parts of them.

### 2026-11-03 — Major step 1, build round 1: the spike and four of six pieces built and reviewed
- **The facts spike (Sonnet, 17 items, every number measured on PySpark 3.4.3):** the explode
  counts pass takes 15–18 s on the canonical six-month window (625,074 rows × 139 numerics →
  115,695 cells, 2.8 MB shuffle, 0.9 GB heap) against 75 s for the per-feature loop at the heap
  cap; the lag pass 19 s; the wide per-client `groupBy` spills 2.2 GB (chunk it, T27). `Bucketizer`
  accepts `nextafter` singleton splits and needs no casts; a null input gives a null bucket, NaN
  the extra one (T26). The edges rule leaves no canonical numeric collapsed (plain quantiles
  collapse 33 of 139 columns to ≤ 5 bins). The table concordance equals the binned AUC to 1e-16
  and the raw AUC within 0.0001; the regression τ-b is exact against binned rows, about 0.01 off
  raw (T32). Rank-once is not the pairwise-complete Spearman when null masks differ (0.23 off;
  T28). scipy's `association` fails on empty marginals (T29); plotly keeps a repeated `div_id`
  and clamps a zero quartile on a log axis; jinja2 is not in the venv (T30); parquet list columns
  come back as arrays (T31). Decisions and traps: D-135–D-137 extended, T26–T32, plan §7a.
- **Built (tests pass, ruff clean):** m1.1 the schema (Opus; 113 tests): `Eda(snapshot, bins,
  key_features)`, `Features.kinds/kept/held`, `Time.validation_period: date | None`, the typed
  `FeatureChecks` with bounds on every threshold, `snapshot_period`, the `keep` rename across
  the codebase, the template and both example configs. m1.4a `statistics/distributions.py`
  (Fable; 12 tests): `quantile_edges`, `bin_labels`, `merge_bins`, `psi`, `new_level_share`,
  `standardised_difference`. m1.2 the audit log (Opus; 134 tests): `Entry.finding/findings/
  periods`, strict validation, `open_flags`, `held_features`, `features.held` in the resolved
  config (the hash moves with it, measured), `record_stage_entry`, the 18 feature-check leaves
  loggable, `check_settable`, the validation-period refusal, CLI `--keep --findings`,
  `data_path(env, use_case, layer, *parts)`, `feature_dir`, `audit_log_dir(env, cfg, entity)`
  (the planned `stage_dir` folded into `feature_dir`). m1.5 artifacts and ledger (Opus; 22
  tests): `StageResult`, `write_stage`/`read_stage`, `settings_digest`/`settings_meta`,
  `check_upstream`, `remove_stage`, `create_ledger`, `add_columns`, `save_ledger`, `read_ledger`,
  `render_decisions`, `resolve_features`.
- **Reviewed:** m1.1 (code-reviewer, compat-guardian: accept; `feature_checks: {}` would run no
  check; the `nulls_informative_min` vs `null_concordance_max` bound; six readers still assume a
  date for `v`), m1.4a (code-reviewer, ML auditor: accept; `merge_bins` sums any numeric column;
  `new_level_share` double counts lagged cells and returns NaN at `n = 0`), m1.5 (code-reviewer,
  silent-failure-hunter: fix first; compat-guardian: accept): `datetime64` written as nanoseconds,
  NaN as a bare JSON token, unknown excluded/held names silently ignored, the ledger sidecar
  without the data-definition hash, no write-order rule, list cells NaN in memory vs None on
  disk. The usage limit stopped m1.3, m1.4b and m1.2's reviewers (7 of 19 agents).
- **Decisions taken on the main thread (open to the EDS's veto, listed in the review guide):**
  `feature_checks: {}` refused; the `nulls_informative_min < null_concordance_max` validator;
  `set time.validation_period` to null refused; a `keep` naming a finding open on none of its
  features refused; `quantile_edges` cuts the rest into `bins − n_mass` bins (exactly `bins` for a
  continuous column); `merge_bins` gives "about `groups`" groups; the ledger is saved first and the
  stage json last; `_ledger.json` carries the data-definition hash and the stage digest;
  `resolve_features` refuses unknown names; `__version__ = 0.3.0.dev0` during the build; the
  exact pairwise-complete Spearman grouped by null mask (T28). jinja2's pin is asked of the EDS.
- **Round 2 launched (background):** m1.3 and m1.4b (Fable `xhigh`), the m1.2 reviewers (Opus),
  and four fix agents (Opus `xhigh`): m1.1's findings, m1.4a's findings, m1.5's findings, and the
  null-`v` readers (`target_factory.py`, `panel.py`, `contract.py`, `model_input.py`, with
  `held` in the named-feature check). Docs updated on the main thread meanwhile: `lessons.md`
  T26–T32, D-135–D-137, `architecture.md` (Public API rows built, `record_stage_entry`, the open
  flags' home), `reporting.md` chart rule 4 (`1 / groups`, the label grammar, log axes),
  `plan.md` (m1.2 paths, m1.4 halves, §7a).

### 2026-11-03 — Briefing for the LDS sync
- `/brief`: `sync.md` refreshed (windows 11-02 to 11-03 and 10-26 to 10-30; last sync 11-03).
  Every commit since the last briefing is covered by this log; uncommitted: the plan and record
  revisions after R1–R9 and the doc edits staged with them.
- Review list: a new first item, the Stage 2 design's summary levels (input before the build is
  cheapest); Stage 1 kept (not reported finished). A new open question: whether OD-01's
  stakeholder buy-in, planned for the week of 10-26, happened (nothing records it).
- Flagged for the EDS: Q464 puts version 0.3.0 at Stage 1's sign-off, `plan.md` §1 at Stage 2's
  end; M2 (to 11-20) is tight with Stage 2 ending about 11-12.
- Then the EDS's remarks on the page: summarise the essence of the updates and the EDS's key
  decisions, not the rounds; give the key decisions as much room as the open ones; no timelines.
  `sync.md` rewritten around the decisions (flags act at both levels, notes inform; no sampling,
  one counts table and one engine; the lag check and the look-ahead flag; the layout and no bumps
  in 0.x), each a "Decision: …" review item; dates removed. Rules extended in
  `worknotes/README.md` and `.claude/commands/brief.md`.
- Then (the EDS): each review item names the doc's Level 1 plus the sections and tables that
  carry the decision, by heading (as the EDS reviewed EDA and Feature Checks); the four decision
  items and the Stage 1 item rewritten so; the rule added to `worknotes/README.md`.
- The LDS's answers: no other example modes needed for now (`run_modes.md`, item 5); the model
  documentation question dropped (`roadmap.md`, Phase 3 wishlist).

### 2026-11-03 — Stage 2 plan revised after the EDS's remarks (R1–R9); the build waits
- The EDS read the plan and the spec and sent nine remarks (recorded verbatim with what was done at
  the end of `worknotes/m2_2_understanding/answers.md`); the build does not start yet. Their 09:24
  commit ("Stage 2 initial plan") took the doc edits below with it; the plan and record revisions
  are uncommitted.
- **Routing budget (R2):** Fable may take a third to half of the stage's tokens and the hardest
  code pieces; `xhigh` effort on every model where a wrong answer is costly; architecture over
  rewrites. `plan.md` §3 rewritten: Fable takes m1.3 (frames and counts), m1.4 (statistics), m2.3
  (EDA stage) and m3.2 (decisions and Feature Checks stage); every §4 Opus piece and its reviews at
  `xhigh`; the notebooks to Opus `xhigh`. D-072 (l) and `CLAUDE.md` §1 extended.
- **Notebook guides (R8):** the guide text is the notebooks' main deliverable; rule extended in
  `notebooks/README.md`; m2.4/m3.4 content and the done criteria name it.
- **Tests (R7):** the EDS reads code, not tests; the review guide marks at most two "read this
  test" per major step (`plan.md` §4 item 6).
- **`lag_drop` → `lagged_signal_drop` (R3)** in `feature_checks.md` and `test_harness.md`.
- **`psi_latest` (R4, V13):** pinned to the window's last period against the latest period,
  whatever `eda.snapshot` says (`feature_checks.md`, `feature_ledger.md`, D-135).
- **The one-bucket symptom (R5, V14, T25):** quantile edges collapse on zero-inflated or discrete
  columns. The edges rule: mass points (share ≥ `1 / bins`) as singleton bins, quantile edges over
  the rest; charts merge cells by cumulative share, a mass point its own bar. Unit tests on three
  constructed columns, the m1.0 bin-count measurement and an acceptance-test assertion
  (`eda.md`, `dataset.md`, `reporting.md`, the glossary, `test_harness.md`, `lessons.md` T25, D-135,
  `plan.md` m1.0, m1.3, m1.4, m3.3, §7).
- **Chart sampling (R6, V15):** no chart draws clients (cells and quartiles only), so nothing is
  sampled; a rule for any future row-level chart in `reporting.md` requirement 5.
- **Null register (R1):** moved to the owner docs in the spec step; N10 added to `dataset.md`, N17
  to `training.md`; the register's intro lists every owner.
- **V1 confirmed (R9)** with the wording "for Training, a held feature acts as an excluded feature
  without a final decision" in `feature_checks.md`, `feature_ledger.md`, `training.md`, the glossary,
  `notebooks/README.md`, D-134 and the plan's notebook 03 step.
- Timeline shifted one day (`plan.md` §8); EDS reviews 11-06, 11-10, 11-12. Nothing coded.
- **The EDS approved the plan ("let's go, start working on major step 1")** and committed the
  revisions (`b694961`). The build of major step 1 started as one background workflow: the facts
  spike (Sonnet), m1.1 the schema (Opus `xhigh`) and m1.4a the distribution statistics (Fable
  `xhigh`; split off m1.4 because the counts passes need `quantile_edges` first) run first; m1.2
  (Opus), m1.5 (Opus), m1.4b (Fable) and m1.3 (Fable, after the spike) follow as their inputs
  land; each step's reviewers (code-reviewer, silent-failure-hunter, compat-guardian on Opus;
  the ML auditor on Fable) run as soon as it returns. Briefs: one file per step in the session
  scratchpad (`briefs/common.md` + `m1_*.md`), the main thread reads every diff and the
  findings next. Status rows moved to "building" in `docs/UPDATES.md` and `docs/README.md`.

### 2026-11-02 — Stage 2 design settled: round 4 answered, the spec written, the plan drafted
- The EDS answered round 4 (Q490 at the default with 100 bins and an `eda.bins` switch that turns
  the binning off for small populations; Q491–Q493 at the defaults; Q477 confirmed by silence) and
  asked for the spec, the holistic review and the plan with a routing table that keeps the main
  thread on Fable. Recorded at the end of `worknotes/m2_2_understanding/answers.md`;
  `questions.md` is a stub (new questions start at Q494).
- **The spec, written into the component docs** by five Opus doc writers and one Sonnet
  propagator from one design brief, every result read and corrected on the main thread:
  `eda.md` (446 lines, three levels), `feature_checks.md` (493), `feature_ledger.md` (244),
  `reporting.md` (215), `config.md` (the Stage 2 fields, the `keep` / `flag` / `run` entries, the
  worked example, the folder order), `dataset.md` (the snapshot and `rows` frames, the counts
  passes), `test_harness.md` (the acceptance test), `data/README.md`, the glossary (concordance,
  best-order concordance, counts table, snapshot, compared periods, flag / note / held, kinds,
  bins), `lessons.md` (the SE lesson corrected; T23 a screen that flags without acting; T24
  sampling the analysis population), `notebooks/README.md`, `run_modes.md`, `training.md`,
  `lifecycle.md`, `architecture.md` (§2, §3, §11, the Public API, the artifact inventory, the
  data folders), `docs/README.md`, `CLAUDE.md` §4.6 (D-134's wording).
- **Decisions:** D-134 (flags hold features out at both levels; `keep` with `findings`; replay
  writes `features.held` into the resolved config so the run hash sees it), D-135 (the window
  stays in Spark as one counts table, the snapshot collected whole, `eda.bins`, one statistics
  engine, `concordance_best_order`, the two PSI notes between named periods), D-136 (root → use
  case → layer, the artifact files, local paths until M2.4, no schema bumps in 0.x), D-137 (the
  Stage 2 engineering shape); D-007, D-029, D-030, D-031, D-050, D-064, D-082, D-088, D-125,
  D-132, D-133 extended in place. OD-11 settled and removed; OD-12 narrowed to Evaluation.
- **Decided while integrating the writers' findings:** the open flags' features enter the
  resolved config as `features.held` (a config agent's catch: trail-only flags would have left
  two runs with different held sets on one hash); `resolve_features(ledger, resolved)` reads it;
  the clusters are Feature Checks' table, cut from EDA's correlation table, with
  `explained_by_others` as the multiple correlation from the correlation submatrix (no rows
  needed); `pivot_target(result, rows, columns, where)` reads the task and strata from the
  stage result; the lag is by period index and the window's first period has no lagged value;
  `SE_FLOOR = 0.005`; the five steps run in a fixed order (a deviation from Q488's "YAML order",
  stated in the record); the replayed list `features.kept_despite_flags` becomes `features.kept`.
- **The plan:** `worknotes/m2_2_understanding/plan.md`: three major steps (foundations; EDA;
  Feature Checks), sixteen minor steps with files, signatures, tests and what is left out, the
  routing table (Opus for every §4 path, Sonnet for reporting, notebooks, the facts spike and the
  doc propagation, Fable only for the plan, the briefs, the diffs, the integration and the ML
  audit), the order and parallelism, the done criteria, the risks, a timeline estimate
  (EDS reviews 11-05, 11-09, 11-11). Waiting for the EDS's approval.
- **The holistic review** (Opus, fresh context, read-only; verdict "proceed with changes") found
  ten contradictions between the freshly written docs, four knock-on effects on docs not updated
  (`environment.md`'s paths, `architecture.md` §4/§9/§10, `evaluation.md`'s support rule,
  `monitoring.md`'s PSI), four shape risks and four gaps. All applied (a Sonnet propagation pass,
  verified on the main thread). The ones that needed a decision are the plan's veto list
  V1–V12: the held set in the resolved config; the ranking value is the plain concordance unless
  the feature is `non_monotone` (the review showed "the larger" would boost every noise
  feature); a cell-count guard for `eda.bins: null`; the clusters as Feature Checks' table; the
  reserved `__other__` / `__new__` bins; the fixed step order; `concordance_unstable` kept a flag
  with a false-positive bound in the acceptance test; the regression lift only for a positive
  mean; the latest period only after the validation period; one environment file per entity
  inside the bank. Routed to the build's reviews: the best-order optimism and the train-only
  ranking inside a cluster (ML auditor), the in-place schema and path changes (compat-guardian).
- Quick check after the doc work: `pytest tests/test_environment.py tests/test_config_schema.py
  tests/test_code_rules.py` → 64 passed (the configs and the code are unchanged until the build).

### 2026-11-02 — Stage 2 round 3 answered; no sampled EDA: the window stays in Spark; round 4 opened
- The EDS answered Q478–Q489 (Q477 not listed: taken as its default (A), confirmation asked),
  mostly at the defaults: the finding table, the folder order, guidance only for forward-looking
  names, mixed pairs now, the `dev`-preset trap test, local paths until M2.4, `feature_checks` as
  a typed mapping. Two departures: **no schema bumps in 0.x** (Q483: the `feature_checks` shape,
  the `keep` rename and the new entry fields change in place; the first bump when user testing is
  under way) and **no sampled EDA** (Q482 rejected: "that defeats the purpose of some reports").
  Recorded verbatim with the outcomes at the end of `worknotes/m2_2_understanding/answers.md`.
- The EDS's rule replaces Q482: the window's statistics are computed in Spark and only aggregated
  tables come to pandas; the snapshot analysis runs on every client in pandas; the Mac's
  100,000-client snapshot stands for the bank's full retail snapshot. Round 4's Q490 is the design:
  one counts table (feature, period, bin, target bin, lagged, n, sum of target) from a
  `Bucketizer` + explode + `groupBy` pass over the window, gap and latest periods, a second
  client-sorted pass for the lag check and `client_constant`, every window statistic read from the
  table; the snapshot collected whole for the pairwise matrix, kinds, edges, pivots and the
  row-level views. `eda.sample_share`, `eda.snapshot: window` and `Frames.drift` go. Q491 asks
  whether the snapshot's statistics come from the same table (one engine, default yes); Q493
  answers "shouldn't drift be measured between specific months": two PSI notes between named
  periods, `psi_gap` dropped, `concordance_unstable` keeps every window period.
- Q489 was not understood; Q492 explains it in plain words (the inverted-U age; the concordance a
  ten-leaf tree would reach) and renames it `concordance_best_order`.
- On A31 the EDS asked to keep track of every null-value assumption: a numbered register (N1–N18)
  now closes `answers.md` and moves into the spec's "Nulls" sections later. The facts to check are
  mine (the plan's first spike); the list in `questions.md` carries their status, with the Q490
  items added.

### 2026-11-02 — Stage 2 round 2 answered; the flags must act; round 3 opened
- The EDS answered Q466–Q476, mostly at the defaults: EDA on one snapshot by default
  (`eda.snapshot: last`), N = 10 key features with the correlation skip, the loggable
  `features.kinds`, the notebooks shipped in the wheel with an `init` command (M2.4), the
  redundancy clusters with `explained_by_others`, the `client_constant` finding for the 0.5.3
  look-ahead trap, `time.validation_period: null` for EDA-only configs. Recorded verbatim with the
  outcomes at the end of `worknotes/m2_2_understanding/answers.md`, which now holds both rounds.
- One design change: "what's the point of flagging if for an autonomous run they are not getting
  excluded?" Round 3's Q477 proposes that an open flag holds the feature out of training at both
  levels until a person keeps or excludes it (visible everywhere, reversible by one entry); Q478
  sorts every finding into flag or note and splits the null-indicator statistic into a leak flag
  (0.70) and a `nulls_informative` note (0.55). Q468 becomes two quality notes (`nulls_may_be_zeros`,
  `nulls_informative`) and no doctrine beyond D-029 (c).
- Two restatements: the folder order (Q479: the root is already the entity's area, so
  `<root>/<use_case>/<layer>/…` with no entity segment) and the other use case's label (Q480: a
  backward-looking event flag is an ordinary candidate; the name nudge is optional).
- Gaps found before the plan, asked in round 3: mixed-kind pairs now (Q481, A14 withdrawn), a
  client sample for EDA and Feature Checks at a real size (Q482), config and log schema bumps
  with migrations (Q483). A fresh-context gap analysis (Opus, read-only, 34 minutes) then
  corrected two draft questions (Q484 withdrawn: `forward_sum` already is the regression
  variant, Q420; Q483 re-aimed at the real break, the `feature_checks` shape) and added five
  (Q485 snapshot and window statistics both computed in EDA; Q486 the trap test on the `dev`
  preset with window assertions and an explicit scope dict; Q487 local artifact paths until
  M2.4; Q488 `feature_checks` as a mapping with typed, loggable thresholds; Q489 a binned
  concordance for non-monotone signal). Its settled plan defaults are listed for veto (A19–A36:
  flag entries per finding with an empty entry closing one, no lineage entry, verdicts derived
  at render, staleness digests, compared periods as run entries, the artifact files, report
  order, `StageResult.views`, regression specifics, pseudo-event shrinkage, nulls per
  statistic) and its library checks join the facts list. Two corrections to the record:
  `roc_auc_score` on a constant score returns 0.5 (sklearn 1.8), and `eda.snapshot` is a window
  period. `docs/context/environment.md` no longer says the collect fails loud (D-133: callout,
  then proceeds).

### 2026-11-02 — Stage 2 round 1 answered; the record file; round 2 opened
- The EDS answered Q418–Q462: mostly the defaults. Settled: the in-between depth and the longer
  stage (Q418, Q419: M2.3 from about 11-12); real regression functions on a variant config;
  `statistics/` and `reporting/` as subfolders of reusable functions that every stage imports,
  the stage modules orchestrating only (Q421); the stage function resolves the config itself; one
  `StageResult`; concordance as the one scale (pending the explanation); shrunk level encoding;
  no imputation; Wilson intervals, 20 events per bin; the lag check for time alignment; PSI 0.10
  and Cochran's Q; Feature Checks requiring EDA's artifact; the SE lesson corrected; the wide
  ledger; two reports; two notebooks; the trap acceptance test.
- Changed by the EDS: N = 10 key features at both levels with a correlation skip (Q436); the
  proposed-decisions table without a suggested operation and a simpler decision model (Q448,
  Q449); every default explained in the template (Q446); the folder order root (entity) → use
  case → layer (Q424); column kinds displayed, validated and overridable (Q426).
- Open from the generic remarks: EDA on one snapshot by default and EDA-only configs; a
  correlation view weighing redundancy against predictiveness with second-order effects; how
  users get the notebooks from a Nexus package; the 0.5.3 look-ahead trap (constant per client,
  below the oracle's AUC) needs a finding of its own; "nulls that mean zero" as a quality
  finding; another use case's label as a candidate (a §4.1 caveat raised).
- The record: `worknotes/m2_2_understanding/answers.md` holds every round-1 question verbatim
  with the EDS's answer verbatim and the outcome for the plan (the EDS asked for it before
  compacting the chat); `questions.md` is rewritten for round 2 (Q466–Q476; Q463–Q465 were the
  other chat's) with the explanations asked for (the ledger, concordance as Somers' D, the
  flag / exclude / keep model, the drift frame, `missingness_leak`).
- Files: `worknotes/m2_2_understanding/answers.md` (new), `questions.md` (round 2),
  `worknotes/log.md`, `docs/UPDATES.md` (status rows).
- Decisions / open decisions: none written yet; D-134 onward with the plan (D-029 (d), D-030's
  EDA scope, D-082's SE, D-132's N, the template defaults, the folder layout).
- Still open: round 2; then the spec into the component docs, the holistic review and the plan
  with the routing table.

### 2026-10-30 — Stage 2 (M2.2 Understanding) design opened: four surveys and Q418–Q462
- The EDS asked to start Stage 2 (EDA, Feature Checks, the feature ledger, Reporting) between
  thin and deep with every key component in, and to name every check and view explicitly. The
  brainstorming path is architectural (four new components); step 0 (research, critique) ran
  before the questions; the holistic review runs with the plan once the questions are answered.
- Delegated (D-072 (l)): the crunch's EDA / checks / charts catalogue (Opus, high); best practice
  with web sources (Opus, xhigh); the synthetic traps measured on the dev data and the oracle's
  shape (Sonnet, high); the package's interface sheet after Stage 1 (Sonnet, high). The main
  thread read every report in full; the design and the questions stayed on it.
- **Legacy survey** (`legacy/propensity_crunch/`): VIF, MI, univariate AUC, PSI and the
  summary all skipped categoricals (T10); every statistic ran after median imputation; the AUC
  existed twice (`feature_stats.py:65`, `leakage.py:21`); no cardinality statistic; lineage was
  a hand-typed list (T12); VIF silently dropped zero-variance columns, hiding T11; signal
  persistence used the OOT month's labels; every threshold a literal (0.95 leak, 0.03 AUC drop,
  0.25 PSI, 0.98 dominance, 0.5 missing, 0.9 correlation); charts with fixed 0–1 ranges and
  raw-count overlays (T16); bare `except` fallbacks in three chart functions; the card held a
  feature count only.
- **Trap survey** (measured on `data/01_raw/synthetic_dev`, 20k clients, cc-eligible rows):
  `leak` AUC 0.968 and 0.872 (oracle ceiling 0.844); `missing_leak` fill indicator 0.894;
  `shifted` 1.00 at `w = 1` but **0.70 at `w = 3`**; `process_leak` 0.90 at `w = 1`, **0.67 at
  `w = 3`** (98.7% zeros); `upstream_target` equals the target; `redundant` Spearman 0.99997
  with `relationship_days`; `high_cardinality` 300 levels; null controls 0.495–0.502;
  `near_constant` 99.9% zeros; `low_fill` 1.05% and 0.3%. Under `cc_flag = 0` eleven card
  columns are exactly constant and `cc_utilisation_ratio` all null (T11); `repayment_cc_vol`
  99.4% zero. The login drift starts 2026-01 (the latest synthetic period is 2026-09). The
  `unit` preset: 5k × 24 months, 125,709 rows, 16.8 s to generate. `truth.json` has no
  relevance ranking: the trap list (`spec.traps`, 33 entries; 20 trap columns) and the oracle's
  AUC per target and window are the acceptance material. An observation: `cc_acquisition`'s
  second analysis filter is a no-op after the first (`income IS NOT NULL` drops the exempt
  null-income clients), to look at with the config.
- **Interface survey**: nothing tells numeric from categorical; `run` passes raw configs, writes
  no resolved config and no stage artifacts; `period` reaches pandas as `datetime.date`; no
  gap / latest-period helper; `features.excluded` validated, not applied (by design: EDA and
  Feature Checks see the candidates); `flag`, `dropped`, `run`, `sign_off` exist in `Op` with
  no writer; the audit log and the model input are local only (`://` refused).
- **Best-practice survey** (web, verified where stated). Ranking: AUC's null SE is
  √((n₊+n₋+1)/(12 n₊ n₋)) ≈ 1/√(12·n₊) (Hanley–McNeil 1982; simulation at 800 events: 0.0105 vs
  the lesson's 0.0177), **so `lessons.md`'s 0.5/√events is 1.7× too conservative**; IV bands
  (Siddiqi) depend on the binning; MI's failure in the crunch was probably the kNN estimator.
  Regression: Kendall τ-b / Harrell's C generalise AUC; scipy's τ is O(n log n). Leakage: no
  numeric thresholds in the primary sources (Kaufman et al. 2012; Kapoor & Narayanan 2023);
  DataRobot flags at 0.85 and removes at 0.975; no published backward check (the nearest
  analogue: negative-control outcomes, Lipsitch 2010). Drift: the PSI bands are Lewis's 1994
  constants, blind to n and bins (n·PSI ~ χ²; Yurdakul 2018, du Pisanie 2023); JS distance is
  the bounded alternative; at 50 events a per-period AUC range of ≈ 0.10 arises from noise
  alone. Redundancy: |ρ| ≥ 0.9 (ydata, caret); VIF 5/10 don't justify dropping (O'Brien 2007).
  Quality: drop above 95% missing (scorecardpy); near-constant rules are scale-free (caret
  95/5); ydata warns above 50 levels. Low prevalence: Wilson via `binomtest(...).proportion_ci`
  (verified, scipy 1.16.2); no standard minimum per bin (half-width ≈ 1.96/√k); SMD 0.1 / 0.25
  (Austin 2009). Report: plotly.js 3.1.1 is 4.83 MB; fragments 7.6 KB (20 bars) to 1.37 MB
  (100k raw points), so charts are pre-aggregated; 8–16 WebGL contexts per page; Styler needs
  jinja2, **absent from the local venv** (to pin, D-012); kaleido needs a browser. Ledger: no
  per-feature audit schema exists; SR 11-7 asks for evidence and traceability.
- **The questions**, `worknotes/m2_2_understanding/questions.md` (959 lines): section 0 is the
  explicit catalogue (what Stage 2 builds per component, what waits, what is deliberately not
  built); A scope and time (7–8 days instead of 4; regression real on a variant config); B the
  shape (`statistics.py`, `eda/`, `feature_checks/`, `ledger.py`, `reporting/`,
  `artifacts.py`; stage functions resolve the config themselves; one `StageResult`; artifacts
  under `04_feature/<uc>/<entity>/<ddh>/{eda,feature_checks}/` with the ledger at the hash
  level; column kinds from the Spark schema); C the statistics (one **concordance** scale for
  both tasks: AUC / Kendall; shrunk level encoding for categoricals; missingness never imputed;
  Wilson intervals; `strata.min_events` for strata and periods, 20 events for bins; PSI with a
  null bin); D EDA's views one by one (choices block and warnings, headline, funnel, target per
  period / stratum, label-free reference groups with SMDs, the ranking table, deep dives, strata
  pivots, chart sampling, `pivot_target`); E Feature Checks' steps and findings one by one with
  low defaults (`quality`: all_null, constant, near_constant 0.99, high_missing 0.95,
  high_cardinality 50, unsupported_type; `leakage`: too_strong 0.80, missingness_leak 0.60,
  rare_value_leak lift 5; `time_alignment`: a **lag check** instead of D-029 (d)'s backward
  label, which is degenerate under a precondition eligibility; `stability`: Cochran's Q on the
  per-period concordances, PSI 0.10 within the window, against the gap periods and the latest
  period, new levels; `redundancy`: Spearman 0.90, Cramér's V 0.90; `eligibility_constant`
  folds into quality); every finding a flag, only lineage a rule exclude, idempotent rule
  entries, `open_flags`, proposed decisions, Feature Checks requiring EDA's artifact; F the
  ledger (wide, per data definition, `ledger_schema_version` 1, decisions joined at render); G
  reporting (the writer, chart primitives, no cap with pre-aggregated figures, neutral theme,
  two reports); H notebooks, the trap acceptance mapping, period labels, strata validation, no
  `exclude_labels` field. Twelve assumptions and the facts still to check close it.
- Files: `worknotes/m2_2_understanding/questions.md` (new), `worknotes/README.md` (two stage
  folders for now), `docs/UPDATES.md` (status rows, a log line).
- Decisions / open decisions: none settled; D-134 onward once answered. Touches OD-11, OD-12.
- Still open: every question; the plan follows the answers, with the routing plan and the
  holistic review. Sequencing: the other chat scheduled the synthetic to-do (extra feature
  tables, mistake tests) and per-source key names before EDA's build; both are dataset and
  synthetic files, disjoint from Stage 2's, so they can run beside it (Q419).

### 2026-10-30 — Integration news: data observability narrowed, feature store leaning, synthetic to-do
- The EDS's news, routed by firmness:
  - **Data observability (firm, "pretty much sure"):** it is a Great Expectations-style suite of
    data checks on production (maybe sandpit) tables. The framework's only contact: every deploy
    points the model's source tables at it. Recorded: D-021 (b) replaced in place; D-040 and
    D-079 lose the monitoring feed; OD-13 narrowed to tooling; the Chief DS topic became an
    information item; the learn session is no longer needed before M3.
  - **Feature store (a leaning, an update may follow):** little build outside the bank; the EDS
    adds an example notebook inside the bank that loads features, applies the format fixes and
    saves a dataset that Target Factory joins like any other source. Recorded in OD-26; D-021 (a)
    marked under review. The config comments and the refused `feature_store` format stay until
    the update.
  - **Synthetic to-do:** small feature tables so the primary example merges two feature sources,
    and mistake tests for the guardrails (`test_harness.md` → To-do).
- Critique (also in the reply):
  - Data observability: a real saving (no work stream, no monitoring-table dependency before
    M3). It doesn't replace monitoring's drift layer: its checks see source tables, not the
    model's inputs against the training reference.
  - Feature store notebook: three risks. (i) Point in time: it must write one row per unit per
    period holding the values as of that period; today's values stamped on history are
    look-ahead that no Stage 1 check can see (§4.1). (ii) Production: inference reads the
    sources each scored period, so the extract needs a refresh job with the same fixes; a
    notebook can't be in the production path (§3, §4.9). (iii) Reproducibility: the hashes see
    logical names, not contents, so an extract overwritten under the same name changes a model
    silently (§4.10).
- Guardrail inventory for the to-do (a subagent read the code, the main thread checked the key
  lines). A joined feature source gets no period-coverage check: only the spine
  (`dataset/panel.py:146`) and the target source (`target_factory.py:112`) do, so a source that
  ends before the validation period leaves its features null there without a message. The
  column-clash check (`panel.py:205`) is case-sensitive, while Spark isn't. Padded ids only lower
  the matched share. A weekly table on a monthly spine fails as "duplicate keys" without naming
  the period. `dataset.md` claimed that the join log prints distinct units per period; it prints
  the matched share and logs matched rows per period (fixed).
- Files: `docs/decisions.md` (D-021, D-040, D-079), `docs/roadmap.md` (verdict, backlog, OD-13,
  OD-26, CDS topics), `docs/components/monitoring.md`, `lifecycle.md`, `test_harness.md` (To-do),
  `dataset.md` (join print), `docs/architecture.md`, `docs/context/project.md`,
  `docs/glossary.md`, `docs/UPDATES.md`, `CLAUDE.md` (integrations line),
  `worknotes/timeline_proposal.md`.
- Then (the EDS's answers, 2026-10-30): Q411, Q413 kept; Q412 `deploy` prints and records the
  physical source tables (D-021 (b), `lifecycle.md`); Q414 the extract written by an upstream
  job, else a framework function (OD-26 (ii)); Q417 the to-do's table and timing (after Stage
  1's sign-off, before EDA). Q416: close the gaps after Q415, but no coverage check on joined
  sources: missing clients or periods are fine, the left join leaves nulls (`dataset.md`); left
  to fix: the case-insensitive clash check, the weekly-on-monthly hint. Q415 became a question
  back: what per-source key names cost (the spine keeps `data.keys`, another source may name
  its own, the list taking `{source, keys}`); estimated in the chat (`dataset.md` → Open
  questions).
- Then built (the EDS accepted Q415: "build all above as needed"), in parallel:
  - per-source key names (`SourceKeys`, `SourceEntry`; `sources.source_name`, `source_keys`,
    `feature_source_names`, `feature_sources_dump`; `read_keyed_source` takes the entry); a
    plain-name config's hashes and sidecar unchanged (the old example digest is reproduced by
    its plain-name variant, pinned in `test_identities.py`); the column-clash check ignoring
    case; the finer-period hint, with a new tag `first and last days` so `other days` means a
    day that is neither (code review);
  - synthetic 0.5.3: `fs_extract` (keys `customer_no` as a string, `as_of_date`; 85% of the
    clients; six trait proxies; `holding_cnt_trap_lookahead`, kind `lookahead`) with its own
    check family (all rows pass at 5k and 20k); the mart, oracle and holdings byte-identical to
    0.5.2 at seed 0 (hashed before and after);
  - `tests/test_source_mistakes.py`: 12 tests, one per planted mistake; every guardrail behaved
    as documented;
  - wiring: both example configs join the extract; the environment example, `conf/local` and
    the test fixtures map it; the dev dataset regenerated at 0.5.3 (72 s, 1.2 GB peak); notebook
    01's cells run on it (41 s; `cc_acquisition` 116,998 window rows, 64% eligible, 161
    candidates, the extract's columns among them).
- Reviews: code (two blockers fixed: the mixed-tag hint, a long line; simplifications taken),
  compatibility (safe; two stale signature lines and three doc notes fixed), silent failures
  (empty names refused at load, the keys read logged and printed, `targets: ""` no longer falls
  back to the spine, a level-values rule row, case-insensitive duplicate sources), ML audit
  (safe; taken: a joined source's missing periods printed by name, a target source keyed as its
  feature entry, the spine's key names read as `source_<name>` in an own-keyed source; parked:
  inference on a lagging extract → `inference.md`, a target lag check → `target_factory.md`;
  for M2.2: the look-ahead trap needs a tell in Feature Checks; a survival-coded coverage trap
  deferred).
- Then (the EDS, 2026-11-02): Q463 notebook 00 is not re-run (the EDA notebook replaces it in
  M2.2); Q464 the version goes to 0.3.0 at Stage 1's sign-off; Q465 (a): the EDS carries the
  look-ahead finding to the Stage 2 chat.
- A slip of mine: the mistake-test brief's wait loop (`pgrep -f pytest`) matched its own shell,
  so the agent waited about an hour; stopped and re-briefed.
- Decisions / open decisions: D-021 (b) replaced and extended, (a) under review; D-040, D-079
  extended; D-129 extended (per-source keys); OD-13 narrowed; OD-26 leaning.

### 2026-10-29 — New working rules: Fable routing, the LDS's reading, stage folders, targeted tests
- The EDS set four generic rules: (1) on a Fable session, a major task starts with a routing plan
  (each subagent piece's agent, model, effort and why) so the tokens don't all go to Fable; strong
  subagent pieces now run on Opus, Fable keeps the main thread and the ML-correctness auditor
  (the EDS, Q409); (2) the LDS reads the important
  parts of the code, not all of it, and tries the functionality and the notebooks; (3) a stage's
  worknotes folder is written for the EDS, an LDS review only on request; (4) small, targeted
  fixes run the touched modules' tests only; the full suite runs once, on the main thread, when a
  major step or a multi-module build is finished, and never per agent.
- Why: Fable sessions spent nearly every token on Fable; the LDS's 30–60 minutes are better spent
  on the logic that matters and on trying things; the full suite (about 5 minutes) on every small
  fix cost more time than it caught.
- Files: `CLAUDE.md` §1 (parallel bullets, rule 13, workflow step 2) and §9 (roles);
  `.claude/skills/delegation/SKILL.md` (§3 strong = Opus, the routing plan; §4–§6 tests;
  anti-patterns); `.claude/agents/code-reviewer.md` (own tests only);
  `.claude/skills/verification-before-completion/SKILL.md`; `.claude/commands/brief.md` and the
  sync template ("Demo next" becomes "To try"); `worknotes/README.md`;
  `docs/guides/claude_code_workflow.md`; `worknotes/timeline_proposal.md`. The live sync page
  was left as it was.
- Then (Q410, the EDS): `sync.md` is refreshed only by `/brief` or on request; `log.md`
  keeps the every-turn trigger (`CLAUDE.md` §1 step 4 and §8, `doc-sync`, `worknotes/README.md`).
- Decisions / open decisions: D-072 (i) replaced, (l) and (m) added, (h) extended.

### 2026-10-29 — Questions answered; source column names; the name rule; two example use cases
- 2026-10-29, the EDS's second message: Q407 relax the name rule; the Target Factory notebook
  must show several targets ("that was the main point"): a second config for another product;
  then clean the worknotes folder of stale notes and drain the sync page's review list to the
  one real to-do, starting the Stage 1 review.
- Code: `config/schema.py` (`USE_CASE_PATTERN` letters, digits, `_`, `-`, any case; the
  `product` / `activity` properties removed, D-128 replaced), `dataset/panel.py` (use cases
  sharing a model input differ ignoring case; a target join line names its use case),
  `dataset/contract.py` (the eligible-rows line prints its period count), `conf/base/
  td_acquisition.yml` (new: term deposit, `analysis: []`, `non_holders` on `td_flag`), the
  shared model input renamed `retail_acquisition_input` (both configs, the environment files,
  the test fixtures), the notebook (two configs: summaries, one save, the target columns, a
  per-use-case frame comparison). Notebook on the dev data: one table with
  `target_cc_acquisition` and `target_td_acquisition`; `cc_acquisition` 116,998 window rows,
  64% eligible, target mean 0.028; `td_acquisition` 124,484 rows, 94% eligible, 0.009.
- Worknotes cleaned: deleted `decisions_LDS_review.md`, `pickle_summary.md` (its six costs and
  the open Q297–Q299 moved to `lifecycle.md` → Open questions first), `handovers/
  synthetic_build.md` (its trap-to-step mapping moved to `test_harness.md`), and the stage
  folder's `questions.md`, `plan.md`, `addendum_spec.md`, `review_answers.md` (all answered
  or built; the split explanations folded into `review_guide.md`, which now stands alone).
  Kept `timeline_proposal.md`: the only home of the Phase 2 plan's detail (OD-01). References
  fixed in `README.md`, `roadmap.md`, `UPDATES.md`, `decisions.md` (D-051), `sync.md`. The
  sync page's review list drained to the Stage 1 item, which names the functions carrying the
  ML logic (the peer session's new D-072 (i)).
- Reviews of the afternoon's change: code review (approve; the notebook's income wording, a
  memory note for several large use cases, a per-config `time` print, the contract line's
  number, a hyphenated mixed-case name through Spark, the validator's docstring) and
  compatibility review (no break, no version bump; but "any case" reached case-insensitive
  places: the audit log folder on macOS and the target-column collision check). Fixed by
  treating the name case-insensitively, as written in configs but lower-cased wherever it
  becomes a folder or a column, starting with a letter or digit (D-128); reserved source
  column names matched ignoring case (`Target` read as `source_Target`); the contract line's
  `min_rows`. Full suite before the fix pass: 280 passed, 5 min 45 s; after it: 286 passed,
  5 min 13 s; ruff clean. A hyphenated target column round-trips through partitioned parquet
  (checked by hand). The notebook on the dev data: 34 s; one earlier run failed on the first
  frame collect with a Spark execution error right after another local Spark session, and
  passed alone; the cause is not pinned.
- The EDS's seven points: the sidecar sentence (explained: the schema number stayed 3 after two
  keys were added on 10-28, since no earlier schema-3 file survives), the window written
  `2025-03-01 … 2025-08-31` (fine; checked by loading it), `task` in the hashes (binary or
  regression, not the use case), `revert` 14 → 8 then 15, 16 (effective 1–8, 15, 16; checked in
  code), source columns named `target`, `split`, `eligible` (the reader served every source, so
  "the latter": handle it), missing periods (a Phase 3 wish), the use case's naming rule (no
  programmatic reason today; Q407 opened, default relax). Recorded in `review_answers.md`, now
  holding this round plus the earlier explanations the review guide points to.
- Code (one builder, then three reviewers, then a fix pass by the same builder):
  `sources.py` (`rename_reserved`; a non-key `unit_id`/`period` read as `source_<name>`, checked
  against every column, keys included; no refusal for `target`, `split`, `eligible`; the source
  log's `renamed`), `dataset/panel.py` (`read_side_columns(columns, targets, use_case,
  features)`: an upstream label, own or another use case's, dropped only when its target source
  is a feature source; a remaining `target`, `split`, `eligible` read as `source_<name>`; the
  lineage under its read names; one `drop` and one `rename` log entry, printed; the join entry
  carries `renamed`; decision names that are framework names refused), `model_input.py`
  (`saved_candidates` and `save_model_input` run the same plan; a clash fails at save),
  `target_factory.py` (a key name in `data.target.column` or `lineage` refused with the hint),
  `eligibility.py` (the error names the `source_<name>` convention).
- Reviews: code review (approve; the renames' two kinds separated in the log, the lineage's read
  names in the meta, the save-side check, tests), silent-failure audit (a label dropped by name
  when it came from a separate target source; key renames missing the lineage; decision names
  that silently missed; a key collision; the join log), ML audit (one §4.6 gap: a lineage entry
  `period` reserving the key while `source_period` stayed a candidate; the rest verified). All
  fixed. Not taken: storing the read-side plan in the meta for inference (the bundle's feature
  list suffices; inference is built in M2.4); the candidate list depending on which use cases
  share a table (an open question in `dataset.md`, decided with Feature Checks); `strata`
  naming a framework column (an open question in `eda.md`).
- Tests: a pure parametrised `read_side_columns` test (ten cases), the printouts, the refusals,
  the built target over `target`, the own upstream `target`, `saved_candidates` on both.
  Full suite: 273 passed, 1 failed (the template test read `source_<name>` in a new comment as
  an unfilled placeholder; the comment reworded, `test_config_schema.py` rerun: 38 passed);
  ruff clean; the notebook on the dev data in 27 s.
- Docs: D-129 extended; `dataset.md`, `target_factory.md`, `config.md`, `architecture.md`, the
  template; `roadmap.md` Phase 3 wishlist (missing periods); `eda.md` and `dataset.md` open
  questions; `UPDATES.md` dataset row; `review_guide.md` (status, reading order, what "right"
  looks like, the 10-29 round).

### 2026-10-28 — The Stage 1 addendum: periods, one model input for several use cases, revert
- The EDS's third round accepted everything (the hash answer; Q400 as reworked; Q405
  `target_<use_case>`; Q406 one shape) and asked for the build with subagents and one continuous
  review guide, noting that the Q401/Q403 proposals had been shortened out of the worknotes
  (lesson recorded: a to-do keeps its full proposal). `addendum_spec.md` written as the one spec
  (A periods, B the shared model input, C revert, the id cast); five builders on disjoint files
  in two waves, then four reviewers on the merged state, then four fixers.
- Code: `periods.py` (new: `Period`, `PERIODS` for month, week, day: index, inverse, start, end,
  in Python and Spark, label, typo rule; `label_by_period`, `period_labels`); `sources.py`
  (`unit_id`, `period` at the period's end, `unit_id` cast to string, `KEYS` and
  `HELPER_COLUMNS` owned here, a reserved column name refused, the log's `periods`,
  `period_tag`, `id_type`; `missing_periods`, `check_periods_covered`); `schema.py` (`Keys.period`,
  `Time.period`, `observation_window`, `target_window`, `validation_period`; the typo rule and
  the end move per period; `v ≥ tk + w` by index); `identities.py` (`task`, `period`,
  `observation_window`, `target_window` in the hashes; digests re-pinned); `target_factory.py`
  and `tasks.py` (the forward window over the period index; `null_in_window` null where the
  window is incomplete; summaries per period); `dataset/panel.py` (`load_panel(cfgs)`: the
  shared-definition check, the sources joined once, each target as `target_<use_case>`, one
  rollup for the join log and the null shares, a feature source matching nothing refused;
  `prepare_panel`: the own target kept, the other use cases' targets and upstream columns
  dropped, eligibility, candidates, contract, split; `build_panel` = both; `JoinedSource`);
  `dataset/eligibility.py` (new: the two lists, the SQL guard, the candidates);
  `dataset/contract.py` (the null callout fed by the saved share, its population named);
  `dataset/model_input.py` (schema 3; `save_model_input(cfgs | cfg)`; the refusal order: schema,
  hash version, sources/keys/period, the use case, its target spec, the periods, the target
  source's reach; `saved_candidates` without Spark); `dataset/frames.py`, `split.py` (period);
  `run.py` and `__main__.py` (several config paths, one save; entity lists must agree;
  `decide --revert-to`); `replay.py` and `audit_log.py` (`revert`: `to_seq`, the replay and the
  origins restart from the slice, the header line, `record_decision(revert_to=)`; `include`
  judged over the effective entries).
- Tests: the week and day moves and index round trips, the id cast, the reserved column, the
  old field names refused; the weekly and daily forward windows; two configs → two target
  columns, the other target and upstream column never a candidate, the shared-field refusals,
  the collision, a feature source matching nothing; read-side: a changed eligibility not
  refused, a changed target spec, a missing use case, schema 2, uncovered periods and an
  outrun target source refused; the weekly end-to-end frames; `run([a, b])`; the revert example
  and its refusals; `task` moving both hashes. Full suite 252 passed, 9 deselected, 4 min 56 s; ruff clean; the notebook
  on the dev data in 30 s (sidecar schema 3); the two-config CLI save and read-back checked.
- Docs: D-088, D-125, D-129, D-131 extended; `config.md`, `dataset.md`, `target_factory.md`,
  `architecture.md`, `glossary.md`, `lessons.md` (T19 reworded, T22), the template and the
  example config, the notebook's text, CLAUDE.md §4 in periods; "period" through every
  component doc; `UPDATES.md`; `roadmap.md`'s addendum item removed; `review_guide.md` rewritten
  as one continuous guide; `review_answers.md` third round.

### 2026-10-28 — The EDS's review of Stage 1's steps 2 and 3, applied
- 2026-10-28, the EDS's remarks (`worknotes/m2_1_foundation/review_answers.md`, one row per
  remark): Q395–Q398 at their defaults; Q399 refused ("the Target Factory must produce the labels
  for the whole time window"; the framework doesn't police a DS); `null_as` and `leavers`
  questioned; the two month-coverage functions questioned; `split.py` to be explained;
  eligibility as two lists with the second before Feature Checks; the month anchoring to become
  a parameter; the template's comments to follow one rule; a list of configs for Target Factory;
  the univariate ranking's population; two audit-log usability questions.
- Code: `schema.py` (`Eligibility` with `analysis` and `modelling` lists, names unique across
  both; `EligibilityStep` without `before`; `Target` without `null_as` and `leavers`),
  `panel.py` (`apply_eligibility(panel, eligibility)` runs the two lists as one order, the log
  entry's `kind`; `modelling_tags`; `build_panel` keeps every label), `sources.py`
  (`check_months_covered(log, first, last, role, until)`, the one check behind the spine's
  `first … v` and the target source's `first … v + w`; `month_from_number`),
  `target_factory.py` (no null or leaver handling; the coverage check shared),
  `tasks.py` and `contract.py` (the column checks without `null_as`; the callout fires above 0
  and points upstream), `split.py` (rewritten around `_hash_uniform(columns, salt, seed)`, one
  draw in [0, 1) compared with the share; one `RESOLUTION` constant), `frames.py`
  (`feature_checks` gets the window's eligible rows), the template (the comment rule in the
  reading key: short inline, long above the key, level lines inline; the ordered-sources and
  duplicate-key note; every line under 100 characters) and the example config.
- Tests: the schema's eligibility tests (two lists, names unique across both, the defaults), the
  Target Factory series without the `null_as` cases (six), `test_dataset.py` (the two lists, a
  define in `analysis` serving a `modelling` filter), the contract's callout, `test_frames.py`
  (the analysis step logged first; Feature Checks' frame is the eligible window; the model input
  labelled in every month but the last w), the golden digests re-pinned (`HASH_VERSION` 1).
- Docs: `config.md`, `dataset.md`, `target_factory.md`, `eda.md` (the ranking on the eligible
  rows of the one frame), `feature_checks.md` (the eligible population; `eligibility_constant`
  may fold into `quality`), `glossary.md`, D-029, D-030, D-129, D-131, `CLAUDE.md` §4.4, the
  notebook's guide cell, `UPDATES.md`, the roadmap backlog (the Stage 1 addendum), the plan's
  status; `review_guide.md` → Major steps 2 and 3 rewritten for the LDS (the reviewers' findings
  condensed); `review_answers.md` holds this round only.
- Open with the EDS (`review_answers.md`): Q400 one model input for several use cases (the list
  form of the two public functions, one block of columns per use case), Q401 the unit of
  analysis as a parameter (`time.period`, the key column `period`, the `time` fields renamed),
  Q402 the list names, Q403 a `revert` operation in the audit log, Q404 the summary's display
  rule. Q400 and Q401 are proposed as a Stage 1 addendum before M2.2.
- Reviews (three in parallel on the diff, read-only, while a doc agent synced the owner docs):
  code review 2 blocking (the docs, which the agent was syncing; one order test), 6
  suggestions; ML audit safe, 2 should-fix, 2 hardening; compat review: every 0.x break named,
  the sidecar's `schema_version` to 2. Taken on the main thread: `MODEL_INPUT_SCHEMA_VERSION`
  2 with the refusal naming the framework version; `_modelling_rows` restricts its months
  itself; a non-deterministic function refused in eligibility SQL (`UNSAFE_SQL`); the upstream
  tail's `before_tail` by month number; the `KINDS` indirection dropped; the coverage message
  with both dates; the Feature Checks collect entry named `eligible_window`, its own fixture and
  test; the template's `gate_metric` comment restored; tests added: an analysis step cannot use
  a modelling define, a define is never a tag, non-deterministic SQL, the modelling months
  inside the window, a labelled gap-month row never counted by the contract, the pinned hash
  draw with the boundary agreement over 200k ids, `month_from_number` round trips and a
  year-end crossing. Deferred: `label_free_months` for Feature Checks (M2.2, F3);
  `negative_downsampling`'s per-row check (a test idea, not a bug). Version kept at 0.2.0.
- Verified: `ruff check .` clean, every file formatted; the full suite 202 passed, 9 slow
  deselected, in 4 min 21 s before the reviews' fixes and 208 passed in 5 min 33 s after them
  (one run in between failed on a stale test regex for the reworded refusal, fixed); the
  notebook's code cells as a script on the `dev` dataset in 32 s, and again
  in 27 s after the sidecar bump (the analysis filter drops 6% before EDA, 64% tagged
  non-holders, the model input saved at `schema_version` 2, the window frame 116,998 rows ×
  160 columns, ≈ 0.47 GB at the peak).

- 2026-10-28, the EDS's second round (no code changed, as asked): Q401 approved as proposed,
  Q402 and Q404 at their defaults, Q403's `revert` approved for M2.2; Q400 pushed back ("one
  loop through the configs, add every target to the merged frame, filter nothing, save one
  table every config refers to") and reworked to that shape: Target Factory builds the sources
  joined plus one target column per use case; eligibility, candidates, contract and split move
  to the read side (`build_frames`), the data-definition hash leaves the sidecar (schema 3
  proposed), D-125's freeze point narrows to the data part; Q405 (the target column's name) and
  Q406 (one shape for a single config too) open. The follow-up on the split's hash answered
  with a scratchpad check on 100,000 structured ids (segment, age block, counter): the test
  share per segment and per age block within binomial noise, lag-1 autocorrelation about 0,
  chi-square over 100 bins 94 and 102 (expected 99 ± 14); found on the way: the id's type
  changes the draw (string vs long), so `unit_id` is to be cast to string at load. Recorded in
  `review_answers.md` (the hash check, Q400 reworked, the to-do list), `sync.md` and the
  roadmap's addendum item.
### 2026-10-27 — Stage 1, major step 3 built: the dataset, `run`, the notebook (version 0.2.0)
- 2026-10-27, the EDS: build step 3 now and review steps 2 and 3 together; the review guide
  combines both. Built on the main thread (the pieces depend on each other; one Spark job at a
  time on the 8 GB machine), the four reviews delegated in parallel.
- Code: `dataset/panel.py` (`load_panel`: every source through `read_keyed_source`, the spine
  checked for `first … v`, the other feature sources and the targets left-joined with a marker
  each, months from the window's first to the spine's last, one rollup for the join log and the
  window-month-without-target refusal; `apply_eligibility`: a define reused and dropped, a
  `before: eda` filter dropping with rows per month, a `before: model` filter tagging 0/1,
  `eligible`, a condition resolved against the sources' columns and earlier defines only, boolean
  required; `resolve_candidates`), `dataset/split.py` (`assign_split`, `sample_train` with the
  two options, the hashes salted `'split'` / `'sample'`, T20), `dataset/contract.py`
  (`check_contract`: unique keys, the task's checks, the null callout), `tasks.py`
  (`contract_checks` per task: both classes and the rate band; a finite, non-constant amount),
  `dataset/frames.py` (`Frames`, `build_frames` for the four stages, `_modelling_rows` with the
  null-target share per month, `estimate_collect`, `collect_frame` with the printout and the
  callout, `save_model_input` partitioned by month with `_model_input.json`, T21;
  `read_model_input_metadata` refusing another definition, split, schema or hash version;
  `saved_candidates` for the audit log), `run.py` (`STAGES`, `run`), `__main__.py` (`run`),
  `schema.py` (`negative_downsampling` needs a binary task), `audit_log.py` (a feature decision
  checked against the saved model input's candidates, else the patterns, saying so),
  `sources.py` (`month_number` shared), `notebooks/01_target_factory.ipynb`, version 0.2.0.
- Tests: `test_dataset.py` (the join and its log, a shared column, a spine gap, a target source
  matching nothing, replayed names, every eligibility rule, the candidates), `test_split.py`
  (by client, stable, near the share; the positives kept; whole clients at the share with equal
  seeds; the identity), `test_contract.py` (each refusal with its numbers, ineligible rows never
  counted, the callout), `test_frames.py` (end to end on the unit preset: the window, the
  modelling frames, the model input round trip equal to the in-memory frames, the stale-input
  refusals, the callout, regression with client sampling), `test_run.py` (the CLI run, the
  notebook's imports), a schema test; `conftest.py` gained `variant` and `write_sources`.
- Timings on the unit preset: the window frame 12 s, the modelling frames 7 s, the model input
  saved 5 s, read back 2 s; the new tests 60 passed in 86 s.
- Docs: `dataset.md` (status, requirements 1, 3, 9, the model input, the frames' meta, the
  Interface, two open questions), `target_factory.md`, `run_modes.md` (status, Interface),
  `environment.md` (`load_environment` public; the model input's path local until M2.4),
  `config.md` (status; the feature decisions' check), `architecture.md` (Public API rows),
  `glossary.md`, D-131, `data/README.md`, `lessons.md` (T20, T21), `notebooks/README.md`,
  `docs/README.md`, `UPDATES.md`, the roadmap's M2 row; `review_guide.md` (one reading order
  for steps 2 and 3, the deviations), `review_answers.md` (step 2's table kept; Q395–Q398), the
  plan's status and timeline.
- Reviews (four in parallel, read-only while the suite ran): code review (strong, high)
  approved, 11 suggestions; silent-failure audit (strong, high) 2 high, 5 medium; compat review
  (strong, high) non-breaking, 7 items; ML audit (strong, xhigh) safe, 1 medium, hardening. The
  fix pass on the main thread, every item re-tested (`review_guide.md` → Reviewers' findings,
  step 3): the model input's folder rewritten whole instead of a dynamic partition overwrite
  that left stale months; a missing model-input mapping fails loud and the pattern-check
  fallback says why; `split` / `eligible` refused as step names; a star in a call, a subquery
  and a window function refused in eligibility SQL; labels nulled outside the window and the
  validation month (Q399); months without eligible rows refused by the contract; null
  conditions counted per month; `step: eligibility` + `name` in the log; the split compared in
  JSON mode and `month` cast on read; the artifact inventory (D-007 (d)) in `architecture.md`;
  `dataset/model_input.py` split out of `frames.py`; `missing_months` shared; the smaller items.
  Justified: the notebook's repo-derived path (an editable install; a use case writes its own);
  the contract not re-run on the read path (`dataset.md` → Open questions). Deferred: a sidecar
  migration hook (roadmap backlog).
- Verified before the reviews: `ruff check .` clean, every file formatted; the full suite 203
  passed, 9 slow deselected, in 4 min 4 s (one Spark job, nothing else running). After the fix
  pass: the affected files 99 passed, the panel tests 19 passed, then the full suite 207
  passed, 9 slow deselected, in 4 min 5 s. The notebook's code cells run
  as a script on the `dev` dataset through `conf/local/environment.yml` in 32 s: the summary,
  the join and eligibility lines (64% non-holders tagged, 6% dropped before EDA), the model
  input saved under `data/05_model_input/`, the window frame 116,998 rows × 160 columns
  (≈ 0.47 GB at the peak against the 1.5 GB budget).

### 2026-10-27 — Stage 1, major step 2 reworked after the EDS's review: the rule, nulls, two kinds of eligibility
- 2026-10-27, the EDS's answers: eligibility filters split into pre-EDA (rows dropped) and
  pre-model (rows tagged; the tag columns serve as strata, e.g. holders vs non-holders), which
  answers Q394; the rule compares the current month with any forward month, so `[0, null, 1, 1]`
  is 1 and `[1, 0, 1, 1]` is 0; Q392 yes, named `flag_goes_up`, with count and amount rules kept
  separate; Q393 (A); `review_answers.md` holds the current review only, never a growing history
  (saved as a memory rule).
- Code (one agent, strong, high; the main thread read the diff): `flag_goes_up` =
  `max(forward) > value at t` cast to int (SQL null semantics; a holder at t gets 0);
  `forward_sum` = the sum of the known values; `data.target.null_as` (coalesced in the column's
  type, so a boolean flag works too; refused without a rule, and for a flag unless 0 or 1);
  `build_targets` returns `null_in_window` as a fourth column and the summary shows
  `null_value_share`; `EligibilityStep.before: eda | model` (a filter needs it, a define takes
  none); `cc_acquisition.yml` shows one filter of each kind; the template explains both and
  `null_as`; golden digests re-pinned (both change: eligibility and target gained fields). Tests:
  one parametrized test over the EDS's series, forward_sum with nulls, the refusals, a hand-made
  summary with `null_value_share` ≠ `null_share`, three schema tests; the precondition and
  strict-null tests removed. The oracle comparison holds on the non-holders (`cc_flag == 0`).
- Docs on the main thread: `config.md` (layout, requirement 6: the two kinds), `dataset.md`
  (purpose, frames, model input, requirement 1), `eda.md` (funnel, reference groups), the
  glossary, `target_factory.md` (requirements 3 and 5, Interface), D-029 (c), D-129, D-131,
  `UPDATES.md`, the plan (3.1 `apply_eligibility` tags or drops; 3.3 on `eligible = 1`; 3.4
  frames; the precondition items removed), `review_guide.md` (reverted findings, the EDS's
  review), `review_answers.md` rewritten to the current review.
- Verified: full suite 163 passed, 9 deselected (3 min 14 s), `ruff check .` clean. Code review
  (strong, high): approved; four suggestions taken (the unused `w` dropped from the rule
  signature; `null_as` cast only for a boolean column, numerics widen, with a test; the window
  count named; the `null_as` wording and the printed caption). After them: Target Factory, schema
  and code-rule tests 67 passed.
- ML audit of the rework (strong, high): safe, nothing blocking; every invariant traced through
  the eight series and the oracle. Taken: an upstream target built with a longer window than `w`
  passed the tail check (the month before the tail must now hold a value, with a test); the
  `null_in_window` docstring (false for incomplete windows). Into the plan (step 3): eligibility
  SQL may reference source columns and define names only; both kinds applied to the validation
  month; tags and helper columns out of the candidates; join misses logged; a contract callout
  when `null_value_share` > 0 without `null_as` (would-be negatives dropped as nulls). For M2.2:
  the time-alignment screen on define and tag columns (`feature_checks.md`), a label-free
  comparison for a tag that is the rule's precondition (`eda.md`). The EDS committed the rework
  as `81df5dd` before these last edits.
- Verified after the ML audit's guard: Target Factory and code-rule tests 37 passed, `ruff check .`
  clean, every file formatted.
