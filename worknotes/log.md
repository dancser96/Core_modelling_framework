# Log
Verbose trail behind `worknotes/sync.md`, newest first. Updates on the same topic from the same or
neighbouring days share one entry, each keeping its date. Template and rules: `worknotes/README.md`.

### 2026-12-18 — M2.4's working notes swept into the docs, then deleted
- **Deleted on the EDS's word** ("Yes, delete both and update the README"):
  `worknotes/m2_4_bank_build/` and every handover under `worknotes/handovers/`. Git keeps them
  at `6a0314a`; the paths this log names below are in that commit.
- The EDS asked what in `worknotes/handovers/` and `worknotes/m2_4_bank_build/` is worth keeping.
  Three readers checked about 450 facts against the docs, the configs, the notebooks and the
  code; the main thread read the handovers. About 400 were already in an owner doc.
- **The EDS's answers (Q911 to Q916), verbatim.** Q911 (fix the wrong doc lines): "Yes to all".
  Q912 (where the "To try" walk goes): "It can go with the folder for now, at this point we are
  focusing on the bank merging heavily anyways". Q913 (roadmap rows for the unrecorded work):
  "Yes, except for the Entities (will do soon). If other than the slightly long code, there's no
  logical reason for rearranging the modules, there's no need for that." Q914 (the facts into
  their owner docs): "Yes to all". Q915 (three working rules into `CLAUDE.md`): "Yes to the
  first two; I would not put the review guide as a base rule". Q916 (is `cif_id` the bank's own
  name): "Yes, that's the customer identifier name usually" (read as: the usual, generic name;
  it stays).
- **Wrong lines fixed.** D-142 (c), (d), D-125 (e) and the roadmap's register row said a version
  holds the whole audit log (it holds the entries in force for its run, since the tidy); D-003
  (b) capped a step at 300 to 400 lines; D-100 (a) lacked `file_name` and `allowed_params`; D-132
  said key features differ by level (they do not; `evaluation.slices.top_pct` does); the
  decision log's preamble said what the LDS reads; the roadmap called the workspace's disk
  unverified (the EDS confirmed it); the FAQ said the refusals "were run" on HDFS; the WSL2
  guide named PySpark 3.4.3; notebook `07_inference` headed reinference as section 5 (now the
  appendix, after the closing note); three pointers into the folders.
- **No module is rearranged for its length alone** (the EDS): the backlog's split of
  `config/schema.py` at 1,000 lines is deleted and `environment.md`'s 300-line trigger is gone.
- **New rows.** The 1.0 hardening gains keyword-only optional arguments; Monitoring's open
  questions gain `read_batch_record` as a public function, a score chart in notebook 07 and the
  id column's name per folder; lifecycle's gain a hash of the record itself. The facts the EDS
  confirmed from inside, four trap rows (T61 to T64), the sizes and the laptop's timings went to
  their owner docs.
- **Two rules into `CLAUDE.md`** (D-072 (y), (z)): questions never point ahead and open in plain
  words (§9); nothing is built for a very unlikely case (§1 rule 1).
- Not kept, on the EDS's word: the "To try" walk and the run-through's runbook; the entities
  simplification gets no row (the EDS does it soon).

### 2026-12-17 — The EDS's review of steps 3 and 4: the fix round
- **Third remarks (same day).** The two guides are reworked on the EDS's word:
  `getting_started.md` §2 gives two ways to start a use case, both optional (`init` into a
  folder of its own, or in place in the branch); `bank_move.md` is "what to change before
  anything" and "what to look at, stage by stage, on the first use case", with no check that has
  no output of its own.
- **The audit log can be tidied** (the EDS, Q907 to Q910: a log that cannot be tidied gets
  deleted, and the decisions with it). `tidy_log(cfg, entity, env)` / `decide --tidy` saves the
  whole log as `decisions_before_tidy_<UTC time>.json` beside the folder, then removes the
  stage-written entries no longer needed. Each kept entry keeps its number, because `run.json`,
  the reports, the sign-off gate and `registration.json` store entry numbers; so the log may
  have gaps and no longer demands 1..n. Kept: every decision and every revert (the code review
  showed that dropping a reverted pair loses what a kept run was trained under), each finding's
  latest flag and the flags in force when each kept run was trained, the Feature Checks run
  entries that carry the compared periods (§4.4), the entries of runs on disk or registered,
  their sign-offs, the register entries. Run numbers of deleted runs are
  free again. A registered version's `decisions.json` holds the entries in force for its run.
  The price, stated to the EDS: a lost entry file is no longer caught, and a later card no
  longer counts a deleted run's validation period as an earlier look.
  **Tests:** the full suite once, 1,628 passed, none failed (28 min; it started before the
  review's fix); after the fix, the register, runs, audit log, command-line, decisions and
  ledger tests, 173 passed (one new register test's own assertion was corrected first).
- Two remark rounds on `m2_4_bank_build/review_3_4.md`, verbatim with outcomes at the end of
  `m2_4_bank_build/answers.md`. Settled, and built in this round:
  - **Training budget:** `training.max_iter` is 60 at both levels (D-132: the levels now differ
    at three points).
  - **The sign-off gate goes by entry number alone** (D-142 (a)): a final feature excluded or
    held by an entry after the sign-off refuses the run until it is signed off again; a held
    feature's entry is the later of its latest flag and its latest `include`. Registering is
    the user's step once things are wrapped up, so back-and-forth before it stays free.
  - **An exclusion is recorded once** (D-125): a second `exclude` of an excluded feature is
    refused, and `update_reason` (`decide --update-reason N`) rewrites a person's decision
    reason in place, written through a temporary file. A reason feeds no hash.
  - **A scoring call names its use cases** (D-143): the command line refuses `infer` with none
    before a session starts. "The plan" is now "choosing the versions" (`choose_versions`,
    `inference/choice.py`, printed `To score:`).
  - **Batch id** `<call time UTC to the second>-<version>` (`20261217T010203Z-v001`), no random
    token, and nothing is built for two calls of one second (the EDS, three times: it does not
    happen). A batch folder of the earlier form is refused by `read_scores`.
  - **A categorical converted for scoring is no refusal** any more: unseen values are a data
    matter, and the threshold is Monitoring's.
  - **`check_environment(env, spark, install=False)`** (D-144 (f); `check --install`, notebook
    00's `INSTALL`): one `pip install` of every pin when a library is off its pin, then the
    versions read again in a fresh interpreter. A library brought to its pin still fails the
    row until the kernel is restarted. Inside the bank pip searches the provisioned libraries
    (the EDS's report; unverified by a run).
  - **The one-page card:** a train (out-of-fold) column, a table of the configured slices, the
    considerations as sentences; the card stores `performance.slices` and each consideration's
    `text`, and a card written before is refused with "run Evaluation again".
  - **`init --entity`**; notebook 07 displays the outcome and keeps scoring a batch again as an
    appendix.
  - **Two guides** in place of `bank_setup.md`: `docs/guides/getting_started.md` (a new user's
    first use case) and `docs/guides/bank_move.md` (the move and what is tested inside).
- Not built, on the EDS's word: anything for entities (their simplification is its own chat
  after M2.4 closes), a local version label (the move is an as-is copy; the EDS feeds back what
  the bank needs changed).
- Code review of the round (three reviewers): a hole in the gate (an `include` after the
  sign-off that holds a feature again), fixed; the install could wait on a prompt, fixed. A
  reviewer's finding on two calls of one second was first built for and then taken out.
- Tests: the full suite once, **1,623 passed, none failed** (31 minutes; the 15 slow tests
  deselected as always); after the same-second code was taken out, the inference batch,
  inference, command-line and code-rule tests again: 31 passed. `ruff check .` has one error,
  a scratch cell of the EDS's in notebook `05_evaluation`.
- Open with the EDS: whether a registered version's copy of the audit log is cut to the
  entries in force (the working log stays whole: run numbers, the validation periods earlier
  runs scored and the gate read its old entries).

### 2026-12-17 — M2.4 major step 4 built: for users and the move (0.7.0)
- On the EDS's word of 12-16: step 2 is taken as reviewed (its worknotes kept), steps 3 and 4
  are reviewed together from one guide, `m2_4_bank_build/review_3_4.md`, merged along the path a
  use case takes (five parts, the same in every section; defaults A237–A263 and questions
  Q884–Q898 per part in its §3).
- Built: notebook `07_inference`; notebooks 01 to 06 with every example value as a named top
  line; `docs/guides/bank_move.md` (22 rows of what can only be tested inside), `docs/guides/getting_started.md` and
  `docs/guides/bank_build_faq.md`; `__version__` 0.7.0; `/bank-zip` asks for a raised patch
  number on a later zip.
- The stage reviews (holistic, compatibility, bank parity, an ML audit of the fix rounds; a
  verifier each) found no blocker. Fixed: one order through the sign-off gate (exclude, sign
  off, include, exclude); `recipe_hash`, `feature_signature` and `observation_window` bound on
  open; the registered card's writer; `read_scores` against the record's use case, period and
  id column; reinference warnings for the model library and the framework number; the
  eligibility screen; ANSI mode fixed off; two more rows in `check`; `init` on a URI and on a
  one-string cell; `save_model_input` refuses to drop another use case's target. D-134 now
  points to D-142 (a) for the gate; D-142 (b) and (d) say what the code does.
- The run-through on canonical, on a scratch root: card by notebooks 00 to 07, term deposit
  and a regression use case by the command line, each to `v001`; one `infer` call for the
  three in 29 s; reinference and `executors` mode equal for every client. Two findings: the
  examples' 200-trial budget did not finish Training in 90 minutes on the laptop (`max_iter:
  50` used: Training 1,186, 616 and 138 s), and a train collect inside the collect budget ran
  out of Java heap at a 2 GB driver (3 GB used).
- Tests: the full suite ran once on the final state, after the last code edit: **1,596 passed, none failed** (26 minutes; the 15 slow tests deselected as always); `ruff check .` is clean. The slow tests ran afterwards with no agent running: **15 passed, none failed** (22 minutes; the four model families through the search and the canonical-size checks).

### 2026-12-16 — M2.4 major step 3 built: inference
- Built: `dataset/scoring_rows.py` (the period's eligible feature rows, by the panel's own
  join, read-side and eligibility code), `inference/plan.py`, `run.py`, `checks.py`,
  `batch.py`, the CLI's `infer`, notebooks `00_environment_check` and `06_register`. Review
  guide: `m2_4_bank_build/review_3_4.md` (defaults A237–A256, questions Q884–Q889).
- The proof: on the validation period every eligible client is scored once and each labelled
  one gets exactly the score and margin Evaluation stored, for both tasks and three use cases
  in one call. Finding on the way: a batch also holds the eligible clients without a known
  label (3,193 published against 3,099 stored on the card's validation period); Evaluation's
  validation rows are the labelled ones only.
- The close: five audits (the ML chain, compatibility, silent failures, a review of
  `run_inference`, the build against the committed spec), each finding checked by a second
  agent: 37 findings, 36 confirmed, no blocker, no wrong score. One fix round followed.
- What the audits changed: the plan reads only the chosen version's record; reinference is
  refused when another model sits under a stored name and warns where sources differ; a
  version's record is bound to its verified content on open (use case, entity, task);
  `_batch.json` records the model library and the scores' schema version;
  `scoring_reference.matched_share` is per period over the window (versions registered
  locally before are registered again); `read_scores` counts each batch against its record.
- For 1.0 (roadmap, the hardening): scoring a version an earlier framework registered is
  blocked today by the resolved config's hash being recomputed with the reader's code; two
  candidates are noted (verify by files and stored scheme numbers; a scoring fixture in each
  version).
- Tests: the full suite on the final state, 1,558 passed and none failed (27 minutes; the
  slow tests deselected); `ruff check .` clean.

### 2026-12-16 — Step 2, the EDS's first remarks: the sign-off is the last word, a lighter `register`
- The remarks and both rounds of answers verbatim: `m2_4_bank_build/answers.md` → Review 2.
- Q878 settled the other way round from its default: `register` refuses a run when an
  `exclude` or an open flag on one of its final features is later than the sign-off in force
  (the signer has not seen it); signing off again registers it as trained. Decisions between
  training and the sign-off stay named in the printout, the record and the card (D-142 (a)).
- Q879: the default (the signature does not cover an unordered categorical's coding or kept
  levels). Q880: the refusal of a categorical of mixed value types stays.
- The EDS: scoring a registered model on an updated framework matters from 1.0, since use
  cases stall after an MVP and are picked up later. Recorded as a 1.0 requirement: every
  registered version is read and scored by every later framework version (D-047, D-143 (a),
  the roadmap's 1.0 hardening). 0.x keeps the refusal of another major or minor number.
- `register` made lighter on the EDS's word: the check of the staged copy against the gate's
  reads is dropped; the read-back of the copy before the rename and the recovery of a lost
  entry stay. `lifecycle.md` → Limits names the case the check guarded.
- The EDS tries the functionality after the last stage: the "To try" lists stay in the review
  guides, and the plan's m4.5 gathers them.
- Tests: the 79 the stopped full run had not reached, with the changed `register` and card
  tests (ten files and `test_code_rules`): 143 passed in 10 minutes. After the last edit (the
  wording of the framework-version refusal): `test_register`, `test_versions` and
  `test_code_rules`, 35 passed; `ruff check .` clean. With the stopped run's 1,417 every test
  of the suite has passed on this step's code, though not in one run; the four families' slow
  test has not run in this step.
- A `code-reviewer` on the sign-off rule found one false refusal: the rule compared entry
  numbers, and a Feature Checks rerun writes a finding's flag again whenever another feature
  joins or leaves it, so a feature the signer had seen held looked new. `register` now
  compares states (not excluded at the sign-off, or held for a finding that did not hold it
  then). The rest was sound: the gate's sign-off is the latest in force, a `revert` cannot
  mislead the comparison, the three ways out work. After the fix: `test_register` and
  `test_code_rules`, 27 passed; `ruff check .` clean. Findings: `review_2.md` §4.

### 2026-12-15 — M2.4 major step 2 built: the records and `register`
- The EDS asked for step 2 after review 1. State per piece: `worknotes/handovers/m2-4-s2.md`;
  the review guide: `m2_4_bank_build/review_2.md`.
- Built: the target rule `flag_goes_down` and a NaN target as no label; `product` and
  `activity`; no travelling file names a run (manifest 2, encoder 2 with `raw_type`,
  `bundle.json` 2, card 4, drift sidecar 3); the sign-off's signature over each final
  feature's name, kind, level order and direction (`signed_features` in the entry); Training's
  copy of the two reports and the one-page card; the pinned draws, the level-factor hash and
  `definition.json`; the version store (`lifecycle/versions.py`); `register` with its record
  (`register.py`, `record.py`); the CLI's `register`, `registered` and `init`.
- Defaults A220–A236 (the plan's §11). Two change the frozen contract of a version: the
  scoring reference's per-feature shares are the test split's, not train's after sampling
  (A224), and the registered card lists the decisions made after the sign-off (A225).
- Reviews: a `code-reviewer` per piece (three blocking findings fixed: an old sign-off that
  still covered a run, a lost-entry recovery that matched on the model hash alone, a staged
  copy not checked against the gate's reads); the ML auditor (safe; A224, A225) and
  `compat-guardian` (EDA 6, Feature Checks 5, Evaluation 5: older reports name runs), each
  finding checked by a second agent; the `silent-failure-hunter` (three high: a published
  version could end without its log entry and without a word, in two ways, and the advice for
  a damaged version led nowhere); a `code-reviewer` on the fix round (no blocker, eight
  suggestions applied).
- Open for the EDS: Q878 (should `register` refuse a run with a decision later than its
  sign-off; default no), Q879 (should the signature cover an unordered categorical's coding
  and kept levels; default no), Q880 (keep the refusal of a categorical of mixed value types;
  default yes).
- The 5-hour limit stopped two Opus agents at about 18:00; both were resumed after the reset.

### 2026-12-15 — Two workflow changes after step 1, and review 1's first remarks
- `/efficiency` after step 1: the Fable share was 59% against the 25–30% ceiling, 52% of it
  the main thread. The EDS asked for both changes proposed:
  1. the context gauge speaks from 200k, not 250k (`NOTICE_AT` in
     `.claude/hooks/compact_gate.py`), so a checkpoint comes earlier;
  2. a delegated code or test piece's diff is read in full by the `code-reviewer`, whose
     brief carries the builder's brief; the main thread reads the findings, the hunks they
     name and the interfaces between pieces. Docs, and §4 code no auditor is due on, stay
     with the main thread (D-072 (x), the `delegation` skill §6, `CLAUDE.md` §1 and §9).
- Review 1, the EDS's first remarks (verbatim in `m2_4_bank_build/answers.md` → Review 1):
  Q876 is answered (no module is rearranged until M2.4's last major step is done). Found
  while answering Q875: Target Factory already stops on one NaN in the target column, and
  the binary contract check lets a NaN in a ready-made target through; the EDS wants neither
  (a NaN is no known target, and a few must not stop a run).
- The EDS accepted the answers; the fixes are in: `_URI` is `_HAS_SCHEME`; `_java_errors`
  returns a `Generator` (the editor's stubs deprecate `Iterator` under `@contextmanager`);
  "empty rows" reads "a frame with no rows"; A205 is one uniqueness check of the scores
  table's column names (step 3); a lost race for a version number fails and `register` is
  run again, with no retry (A207, `lifecycle.md`); a NaN target as no label is a piece of
  m2.1. The feature store's extract stays a preprocessed source, its production route open
  (OD-26). Tests of the touched modules: 21 passed; `ruff` clean. Step 2 is not started.

### 2026-12-15 — M2.4 major step 1 built: the pins, the contracts, the ground
- The EDS approved the build plan with its defaults as written (A183–A199) and asked for
  step 1. State per minor step: `worknotes/handovers/m2-4-s1.md`.
- Built: the ten pins on the workspace's versions (Spark 3.5.8, numpy 2.4.6, plotly 7.1.0),
  the `.venv` reinstalled; `libraries.py` (`library_version`, read from the module) in place
  of `importlib.metadata.version` at its three call sites; `transport.py` (written, tests
  written).
- Found: the `np.NaN` alias is still needed under Spark 3.5.8 (`import pyspark.pandas` fails
  without it on numpy 2), so `_compat.py` stays; Spark 3.5.8 no longer warns about
  `typing.io` and warns about `is_categorical_dtype` instead (the two filters in
  `pyproject.toml` follow); plotly 7.1.0 bundles plotly.js 4.1.1.
- Written: the contract sections ("The contract of M2.4") in `environment.md`,
  `lifecycle.md`, `inference.md` and `model_bundle.md`, and four Public API rows. The key
  names of `registration.json` and `_batch.json` and a version's file names are set there.
- Built after the contracts (the ground): the environment file's new keys (`roots.shared`,
  `spark.python_on`, `scores.*`; `roots.registered` refused by name, a URI refused for
  `roots.data`), `spark_path` in front of every path Spark sees, the shared path functions;
  the model input on a path with a scheme, its sidecar through the transport; `score_rows`
  in both modes (the driver in chunks, or Spark's workers), Evaluation rewired to it, with
  the encoder's counts taken in the same call; `check_environment` and the CLI `check`.
- Found, and now rules:
  - A new Spark session's conf repeats what the builder asked, also where
    `PYSPARK_SUBMIT_ARGS` or an earlier session of the process decided the driver's memory
    (T60). The session check reads those settings from the JVM's system properties and covers
    a session it just created; a changed driver memory needs a kernel restart.
  - On the disk, Hadoop 3.3.4's two exclusive operations check first and act second; only
    HDFS refuses in one step. A shared root several people write to must be on HDFS (in the
    contract); the laptop's tests show the refusal, not the race.
  - PySpark re-raises some Java exceptions as its own classes (an unknown name service is an
    `IllegalArgumentException`), which passed the transport's error mapping until the close's
    review; they are `OSError` now.
  - A session in dynamic partition-overwrite mode kept the model input's old sidecar, so a
    second save failed after replacing the data; the save pins the static mode.
  - A parquet folder Spark wrote carries `.crc` and `_SUCCESS` files, which `copy_tree`
    copies: step 2's `files` list must name exactly what is staged.
- Decided while building, to veto by number in review 1: A200–A219 (plan §11). Among them:
  a feature decision on a config that names a model input uses a Spark session (A215);
  `score_rows` refuses empty rows, and driver mode a session off Arrow (A217).
- The close: `code-reviewer` per piece, the ML auditor on driver mode, then
  `compat-guardian`, `silent-failure-hunter` and `code-reviewer` on the whole diff with a
  skeptic per finding (two important findings held and are fixed, nine nits taken, four
  justified); the `bank-parity-check` clean; the four families train on the new pins; the
  full suite passes (1,393); the review guide is `worknotes/m2_4_bank_build/review_1.md`.
- Files: `requirements.txt`, `pyproject.toml`, `src/core_modelling/{libraries,transport,
  environment,environment_check,artifacts,_compat,__main__}.py`, `dataset/{model_input,
  frames}.py`, `model/scoring.py`, `evaluation/` (`run`, `compare`, `metrics/{scores,
  baselines}`, `explanation/explain`, `records/meta`), their tests, the helper notebook,
  `conf/base/environment.example.yml`, the component docs, `docs/context/environment.md`,
  `CLAUDE.md` §5, the `bank-parity-check` skill, T1, T40 and T60.

### 2026-12-11 → 2026-12-14 — The Phase 2 plan re-drawn: M2.4 is the bank build
- 2026-12-11, the EDS's direction: the business wants the crunch's insights refreshed within
  weeks. Three stages: (1) the next build wraps the code up for the bank, not an official
  release: it redoes what the crunch did and a few data scientists try it, with a proper
  inference part and a register part (to HDFS) and nothing of productionisation; (2) the EDS
  works inside the bank on the ten use cases while the remaining parts of 1.0 are built;
  (3) one more sweep of the backlog, then the plan for release 1.0.
- `docs/roadmap.md` redrafted: the three stages, milestones M2.4 (the bank build), M2.5 (in the
  bank), M3 and M4 (the 1.0 build-out; M3 takes `promote`, `deploy`, the production tier, the
  monitoring frame, the exit points and the calibration checks), M5 (the sweep and release 1.0,
  dated when M4 closes). M5a and M5b are gone; M3 and M4 keep their meaning, so the component
  docs' references hold. OD-08 and OD-23 moved to medium-term.
- M2.4's exact scope (roadmap → "M2.4: the bank build"): eight pieces (transport, Spark-side
  tables, driver mode, register, inference, the overview across use cases, for users, before
  the move), a left-out table saying where each item goes, four done-when points, four major
  steps.
- Found while sizing it, all in the scope:
  - on a cluster Spark cannot write to the workspace's local disk, so `save_model_input` and
    Evaluation's scores table as built would fail inside the bank (pieces 1 and 2);
  - Evaluation runs Python on executors in three places (`score_spark`, the explanation counts,
    the baseline position); the crunch never did, the bank's executors are unverified and 0.x
    is not in their image (piece 3);
  - of the test hardening the EDS decided on 11-24 for "before the move" (OD-29), neither the
    pinned draws nor the level-factor hash is built: the bootstrap still uses pandas' hash
    (piece 8).
- Open, asked with defaults (the roadmap's "Open points of this scope" holds them): Q789 where
  0.x keeps its artifacts inside the bank (default: the crunch's layout, the local tier in the
  workspace, which replaces D-136's "every artifact at once"); Q790 driver mode built without
  waiting for a check inside (default: yes); Q791 what an upgrade of 0.x inside must keep
  (default: the use cases stay on 0.7.x, fixes only, no migration before 1.0); Q792 the ten use
  cases' rollup features (default: read from the crunch's panel or the mart, nothing built);
  Q793 the dates (default: M2.4 12-14 – 12-23, the move at its close, M2.5 to about the end of
  January, release 1.0 dated when M4 closes).
- 2026-12-11, the EDS's answers to Q789–Q793, applied (the record with each question as asked
  is `worknotes/m2_4_bank_build/answers.md`): the crunch's storage layout, with the reports
  also saved to HDFS with the registered version (D-136 edited); the driver mode is built
  without waiting; nothing migrates before 1.0 and the use cases inside stay on 0.7.x (D-007
  (c) and `CLAUDE.md` §2 edited); no rollup features; the dates stand as yardsticks. The
  roadmap's "open points" are folded into the scope.
- 2026-12-11, M2.4's design round opened: nine research pieces sent out (three on the repo's
  own code, five on best practice, one sweep across the docs), all on Opus; the questions
  continue from Q794.
- 2026-12-11, the research is in and round 1 is asked: Q794 to Q846 in
  `worknotes/m2_4_bank_build/questions.md`, with the facts and the sources they rest on.
  Nothing is built and no owner doc changed.
  - Findings that change the scope's wording: the `hdfs dfs` commands cannot claim a version
    number exclusively and nest a folder put onto an existing one, while the Hadoop API through
    the session's JVM can and runs on local paths too (Q798); on a cluster a bare path means
    HDFS to Spark and the local disk to Python, so Evaluation's scores table needs a root of
    its own (Q799, Q800, Q803); a plain `manifest.json` among score files breaks every reader
    (Q831).
  - Findings in the code: a sign-off survives a later exclusion or flag and covers a
    same-name run under other kinds or constraints (Q810); no function gives one period's
    eligible rows without labels and the split; a category arriving as a number scores as
    `__other__` for every row (Q827); a source lacking the scored period scores as nulls
    (Q826); the stored resolved config is never compared with `run.json`'s hash (Q813).
  - Found beside it: notebooks 04 and 05 are committed with outputs and home paths, so
    `test_notebooks_are_committed_without_outputs` fails on HEAD (Q844).
- 2026-12-14, round 1 answered and round 2 asked (Q847 to Q865). The answers are recorded as
  asked in `m2_4_bank_build/answers.md`; the owner docs take both rounds in one batch when
  round 2 closes.
  - Settled by the EDS: nothing is cut from the scope; one HDFS root beside `roots.data`, of
    the same shape, in place of three keys; inference scores registered versions only, and
    there is no dev mode; a run is registered as it was trained, with later log entries named
    in a warning, not refused; all four reports travel with a version; a type that converts
    without loss is converted and warned about at scoring; what passed is published when one
    use case fails (the dilemma kept as OD-30); 0.x runs from a branch, with no packaging;
    removing a version's folder retires it (a `retire` command on the Phase 3 wishlist).
  - Settled by the EDS with the LDS: the scores are laid out use case first, earlier batches
    are kept, and the framework builds no Hive table over them (OD-18 updated).
  - Found while preparing round 2: the per-task table holds two target rules, `flag_goes_up`
    and `forward_sum`, so a retention target (a flag going down) and a threshold on a forward
    count cannot be written in a config (Q847); only one crunch config left the bank, so the
    other nine cannot be checked here.
  - Checked on local Spark: the two cells the EDS can type inside the bank (the Hadoop file
    API through the session; the executors' Python); `period=`/`scoring_batch_id=` folders
    read back as a date and a text column; pyarrow fails when the files hold those columns too.
  - Done on the EDS's word: the outputs of notebooks 04 and 05 cleared (65 and 183); the
    notebook test passes.
  - The EDS on the round: the questions pointed ahead to later ones, which made ordered
    reading hard. Round 2 is ordered so that none does, and each says what it is about.
- 2026-12-14, round 2 answered the same day and round 3 asked (Q866 to Q873); recorded in
  `m2_4_bank_build/answers.md`. The owner docs wait for round 3.
  - Settled by the EDS: all ten targets are `flag_goes_up`, and `flag_goes_down` is added for
    churn; the Hadoop library alone as the transport; versions `v001`… per use case, never
    named after or counted by runs; a version names no local run; the sign-off match takes
    kind, level order and direction; Training copies the EDA and Feature Checks reports; one
    optional table override per scoring call; `product` and `activity` optional in the config;
    the scores' id column set in the environment file, default `cif_id`; a failed use case is
    printed, not stored; the overview is left out, a printable one-page model card is to be
    designed instead.
  - Seen inside the bank (the two cells, run by the EDS): a second create and a rename onto an
    existing folder are both refused; a path without a scheme is the user's HDFS home; the
    result limit is 10 GB; every one of 64 tasks ran on the workspace machine, with Python
    3.11.13 and all seven libraries, four of them newer than the pins (read from a photo:
    numpy 2.4.6, scipy 1.17.1, lightgbm 4.7.0, catboost 1.2.10).
  - Open, round 3: whether the session's master is local, which would keep Evaluation's table
    in the run folder and every run number off HDFS (Q866); a second pass of cell A that
    failed at `mkdirs` (Q867); the pins (Q868); how the package is imported inside (Q869);
    run numbers inside the files a version copies (Q870); the period folder (Q871); the
    scores' columns (Q872); when the one-page card is designed (Q873).
- 2026-12-14, round 3 answered: the design rounds are closed. The build plan waits for the
  EDS's word.
  - Settled by the EDS: the session's master inside the bank is `local[*]`, so Evaluation's
    table stays in the run folder and no run number reaches HDFS; the pins follow the
    workspace's versions; reports and the card stop printing run numbers, and the audit log is
    the one file in a version that names runs; the scores keep the `period=` folder; fourteen
    columns; the one-page model card is built in M2.4 in a simple version.
  - Found: the crunch's session set five `spark.executor.*` keys that start nothing under a
    local master, so it ran in its 10 GB driver; the three settings that act (driver memory,
    the result limit, the Java stack size) pass through the environment file as it is (run on
    local Spark). Cell A's failed second pass was a permission error on a folder that did not
    exist, not the transport.
  - Into the owner docs: D-142 (register), D-143 (inference and the scores; OD-18 closed and
    its row deleted), D-144 (the bank environment); D-016, D-091, D-111, D-125, D-128, D-136
    and D-137 edited in place; the roadmap's scope (nine pieces: the overview out, the
    one-page card and `flag_goes_down` in), its done criteria and first-day checks;
    `CLAUDE.md` §3 loses "dev mode"; `docs/context/environment.md` → "Seen inside the bank".
    The component docs take the design with the build.
  - Open: the workspace's versions (cell C in `m2_4_bank_build/questions.md`) and the content
    of the one-page card (Q874).
- 2026-12-14, the workspace's versions arrived, Q874 took its default, and the EDS asked for
  the build plan (not the build).
  - Found in cell C's output: the bank runs **Spark 3.5.8**, not the pinned 3.4.3, and ten
    libraries are newer than the pins (plotly by a major version). `xgboost` imports there but
    has no package metadata under that name, so every Training run would have stopped at
    `importlib.metadata.version("xgboost")`: the build reads a library's version from the
    imported module. The table is in `m2_4_bank_build/answers.md` → "After round 3", the facts
    in `docs/context/environment.md` → "Seen inside the bank".
  - Checked: the workspace's versions install together in a throwaway environment on the
    laptop and the package imports under them. Under them the default suite passes unchanged
    (1,377 passed, none failed, 26 min 17 s) and the four families train end to end with the
    bundle's round trip (4 passed, 14 min 48 s). Not run: the eleven canonical-size synthetic
    checks. The laptop's `xgboost` has its metadata, so the failing version call is not
    reproduced outside. The repo's `.venv` and pins are untouched.
  - The plan: `worknotes/m2_4_bank_build/plan.md`, waiting for approval. Four major steps, each
    a batch with its own chat (the spec and the ground; the records and register; inference;
    for users and the move), 32 minor steps, the plan's defaults A183–A199. The pins move in
    its first minor step; `requirements.txt` is untouched until then.
- Why: the EDS's message of 12-11; the plan of 11-10 could no longer hold its dates.
- Files: `docs/roadmap.md`, `docs/decisions.md`, `docs/glossary.md`, `docs/context/project.md`,
  `docs/UPDATES.md`. Left for M2.4's doc sync: "December pre-release" in `CLAUDE.md` §7,
  `config.md`, `eda.md`, `feature_checks.md`, `tests/README.md` and one test docstring, and the
  "M2.4" mentions in component docs and code comments that name `promote`, `deploy`, the
  production root or "every artifact at once".
- Decisions / open decisions: D-022 (replaced in place), D-021 and D-014 (wording); OD-06,
  OD-08, OD-18, OD-23, OD-29 updated.

### 2026-12-10 — The docs a session loads cut to the current state
- The EDS's answers to Q767–Q778, applied; nothing committed. The rule from now on: a loaded
  doc says what exists today, and history stays only as a timeline.
- `docs/UPDATES.md`: 61 KB → 15 KB. A status row is the status, one or two sentences and the
  pointer to its doc (18 KB → 7 KB); the log is one entry per week or so, of one or two
  paragraphs (44 KB → 7 KB, ten entries). The M2.3 entries' facts were checked against the
  owner docs first.
- `docs/roadmap.md`: 42 KB → 37 KB. Status cells cut to a phrase, the expired risks, the done
  spikes and the learn-sessions bullet removed, the backlog bullets that were built or only
  repeated the depth table deleted, the identities bullet merged into OD-29. A "dates under
  revision" paragraph opens the Phase 2 plan: **re-dating is the next planning step**.
- `CLAUDE.md`: 40 KB → 36 KB. §10 names only what the file refers to (the inventory is
  `docs/guides/skills_and_agents.md`), §12 maps the non-doc folders, "Parallel by default"
  keeps three rules and points to the `delegation` skill, the intro points to the project
  doc's scope. The update-trigger table stays in §8 (Q774).
- `doc-sync` checks the two sizes of `docs/UPDATES.md`.
- This log pruned to the last 7 working days (from 12-02); the handovers `claude-harness.md`
  and `synthetic-0.6.0.md` deleted; five memory notes the repo fully covers deleted (parallel
  subagents, major and minor steps, no build-stopping questions, no sampled analysis, the
  sync page checks), six others kept because each holds a rule the repo lacks.
- The EDS's answers to Q779–Q788, applied the same day:
  - `docs/decisions.md`: 149 KB → 88 KB, all 71 rows and every cited letter kept. A row is the
    rule, one sentence of why and a pointer; Status is `decided` or `soft` and the date of the
    last change; the Q-, R-, V- and A-numbers, the path to each decision and the one-run
    measurements are out; D-072 is one clause per letter with its owner, (h) agrees with (n),
    and a new (w) holds the current-state rule; the preamble's "extend and date" rule replaced.
  - `docs/glossary.md`: 47 KB → 40 KB. Concise definitions with pointers, a "Retired names"
    table, planned terms marked, the `Frames` entry corrected, duplicates merged, Manifest in
    two senses, five new terms (redundancy cluster, family of features, stratum, part, client
    fold).
  - Seven facts that lived only in a decision row or a glossary entry moved to `training.md`,
    `model_bundle.md`, `evaluation.md`, `eda.md` and `target_factory.md`. The selection
    docstring in `config/schema.py` names four rules.
  - The guidelines: `CLAUDE.md` §8 → "Current state only", two lines in `doc-sync`, and the
    command `/trim-docs` (measure, review, questions, stop, apply, verify, record).
- Left for the EDS: D-003 (b) still caps a step at 300–400 changed lines, against `CLAUDE.md`
  §1 rule 13 and D-072 (a); D-100 (a) lists seven `FAMILIES` functions, `model_bundle.md`
  nine; D-132 (2) and `config.md` → Decision points disagree on whether key features differ
  by level.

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

### 2026-12-09 → 2026-12-10 — The review of Training and Evaluation: iteration 2, the closing batch, the close
- 2026-12-10, the stage closed and its notes processed on the EDS's word: what lasts merged
  into `docs/guides/modelling_faq.md`, `config.md` (Identities: every hash and seeded draw),
  `training.md`, `evaluation.md`, `model_bundle.md`, the roadmap's backlog and T58, T59;
  `worknotes/m2_3_modelling/` and three handovers deleted (git keeps them at `294976a`). A
  check of all 68 recorded answers and the audit answers found none missing from the docs.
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
