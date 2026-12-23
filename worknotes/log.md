# Log
Verbose trail behind `worknotes/sync.md`, newest first. Updates on the same topic from the same or
neighbouring days share one entry, each keeping its date. Template and rules: `worknotes/README.md`.

### 2026-12-22 — The full audit before the move: the plan is written, nothing is changed
- **What was asked.** A full independent audit (bugs and workflows, over-engineering, the
  design, the docs), with a plan of majors and minors before any change, so that the EDS only
  says which items are a go.
- **What ran.** 26 read-only agents (22 on Opus, 3 on Sonnet, the ML-correctness audit on
  Fable), 383 numbered findings and two scripted lists. The main thread verified the S1 claims
  and ran the whole flow in a clean sandbox: nine notebooks, the CLI's decisions and sign-off,
  register and scoring, all passing.
- **Verdict.** No wrong statistic, no §4 invariant broken on the default path, the four
  families score identically after a save and load, the code matches the bank's pins. Three S1:
  the first stage's save of the model input stops `run` when use cases share a saved table
  (M-1); EDA stops on a regression target whose mean is not positive (EDA-01); the Spark session
  never asks for the Hive catalog (M-3 a, which only the bank can settle).
- **The plan** (a working file, deleted at the audit's close on 2026-12-23): twenty majors (M-1 to M-20) with score, default,
  routing and tokens; about 75 code minors and the doc corrections, by area; what is not
  proposed; questions Q942 to Q960 with defaults; the execution order. Three sets: A, what has
  to be in the version moved in (about 7.5M tokens); B, design cuts that are cheapest before
  the move (1.8M); C, what can follow (about 10M, 6M of it the docs' bulk). The evidence per
  id was in the findings files, deleted with the plan.
- **The EDS's first answers (2026-12-22),** word for word with their outcomes in
  `worknotes/audit/answers.md`; the plan carries them.
  - Decided: M-11 a to d go; the time budget goes (M-10 g); drop and refit stays as the cluster
    level behind one setting, ten refits at most (M-13); the short template is not cut (M-6 c);
    in the synthetic package only `REVIEW.md` goes (M-19 b to e not taken); the tests are
    called normal, no longer light (D-014 follows with the execution); `worknotes/` stays out
    of the zip and what Claude-aided development needs travels.
  - Defaults taken: Q942 to Q945, Q948, Q953, Q954, Q957 to Q960.
  - Open: Q947 and Q951 (explained and asked again) and Q961 to Q965; M-10 a, M-10 b and M-14
    wait for the EDS's word after the explanations of what each loses.
  - Found while answering: the `thresholds` view is the list under one fixed score threshold,
    not a second method for the capture view's numbers, so the plan now keeps it (Q964). On
    run r008 only the four largest clusters show a measurable loss rise in drop and refit, and
    the rule in use missed the largest of them.
- **The EDS's second answers and the go (2026-12-22),** word for word in `answers.md`, round 2.
  - Sets A, B and C and every minor are a go, to be executed lean (targeted tests, one full
    suite at the close).
  - Differing from the defaults: M-12 option A is built now, with the tidy; M-10 a is not taken
    (the warnings of reinference stay, so reinference stays); a cluster is significant from a
    1% share; no names list for the zip for now.
  - Defaults: drop and refit on at 10 clusters, `0` or `null` off; the left-out fields join the
    short template; the `thresholds` view stays. The Claude inside the bank offers Opus and
    Sonnet.
- **Execution, wave 0 (2026-12-22).** The reviewers run no test that starts Spark, the
  `compat-guardian` names a hash or format change once a zip has moved in, the agents' no-op
  `autoCompactWindow` line is gone (M-20 a to c). `00_synthetic_data.ipynb` is back in
  `notebooks/review/` (the two copies were identical). Both synthetic datasets are regenerated
  (M-19 a). The design of M-12 A (now in `docs/components/audit_log.md`): the held set is Feature
  Checks' stored findings less the keeps, the compared periods live in one small file per data
  definition, and old logs are not read.
- **Execution, waves 1 to 4: the code (2026-12-22).** One workflow per wave, builders on Opus
  with one `code-reviewer` per chain and a fixer for its must and should findings; about 9.5M
  subagent tokens.
  - Wave 1: M-12 A with its tests and notebooks, M-1, M-5, M-3 (a to d, g to i), M-14 part 1
    (fifteen views), the environment and flow fixes, the EDA and view minors.
  - Wave 2: M-7 (`copy_decisions`), M-6, M-8 (a, c, e to g, j to l), M-10 (b to e, g: the level
    fills nothing and `config/levels.py` is gone), M-13 (`training.drop_refit_clusters`, a 1%
    share), M-15, the Feature Checks and training minors. The data-definition hash and every
    model hash moved.
  - Wave 3: M-4 (baseline columns leave the feature set, same-rows comparison), M-14 part 2
    (no full html card), M-11 a to d (the module moves), M-8 d, h, i, M-20 d to g, the pins
    (`EXAMPLE_PINS`, `STORED_FORMATS`). One real bug found by a failing test and fixed:
    `_apply_set` crashed on an empty `housekeeping`.
  - Wave 4: M-9's five rows, the dead-code sweep, M-18 a to c; the `silent-failure-hunter`
    on the whole diff: approve, no must, no should.
  - Not taken: M-8 b (`lineage` stays in the target-spec hash, sorted), M-18 e. Parallel
    chains with strict file ownership left the tree broken across their borders twice; from
    wave 3 a chain owns a topic and an integration builder closes the borders.
- **Checks on the finished code (2026-12-22/23).** The full suite: 1,683 passed in 25:47; the
  15 slow tests: passed in 16:45; `ruff check src tests`: clean; the run from a clean folder (a use case made by `init`, the
  example config, its own data root): the environment check and the notebooks 01 to 07 ran
  through, with a sign-off and `register` between them, in about five minutes. The slowest
  fixtures (M-18 d):
  `test_modelling_acceptance`'s set-ups at 328 s and 88 s, `test_card` at 139 s.
- **Execution, wave 5: the docs (2026-12-22/23).** On the main thread: the component-doc
  template with absolute caps (40 / 120 / about 600 lines); `CLAUDE.md` without its repeats
  (534 → 468 lines; the update triggers and the doc-creation rules now live in the `doc-sync`
  skill, the doc map is `docs/README.md` §1, the review agents are named once in §1 step 3);
  the decision rows (D-014, D-088, D-125, D-134 rewritten; twelve more edited); `UPDATES.md`
  (223 → 113 lines); the roadmap (476 → 382; OD-29 folded into D-088). Eleven `doc-writer`s
  and a notebook-text builder took the component docs, the guides and the READMEs: the wrong
  facts, the code changes sorted by doc (the builders' notes, deleted at the close) and the cut
  to the caps in one pass each; `config.md` split off `components/audit_log.md`.
- **Kept against a finding.** The three "information item" rows of the roadmap's Chief DS
  topics (DOCST-17 asked to delete them): they are still to be raised.
- **The close (2026-12-23).**
  - The two final audits on the finished code: ML correctness "safe", no blocking issue, three
    invariants weakened; compatibility "no must". Built from them: `copy_decisions` refuses
    when this config's validation period was compared under the source definition and
    otherwise carries the source's compared periods over; a `compared_periods.json` or a
    Feature Checks result of another format number is refused or read as holding nothing; an
    audit-log entry without its format number is refused; Training warns about Feature Checks
    steps that were off (`feature_checks_steps_off`); the upstream-label note reaches
    Evaluation's warnings and the card (`upstream_labels_unchecked`); a registered record
    names its findings' format number (`findings_schema_version`). Declined, with reasons:
    `worknotes/audit/review_guide.md` → section 3.
  - The docs after the wave: the decision log trimmed (19 rows; D-009 merged into D-141 (e)),
    `training.md` cut to 661 lines, and a fact check of the rewritten component docs and bank
    guides against the code: 57 wrong or misleading statements, each verified and corrected.
    Two of them were texts users see: the contract's null callout counted "the target
    source's rows" where the code counts the spine's, and `eda.bins` still offered `null`.
  - Checks after the last code edit: the full suite, 1,689 passed in 25:29; `ruff check src
    tests synthetic` clean; 869 links and 297 anchors resolve. The slow tests (15 passed) ran
    before the close fixes, which touch none of their paths.
  - Tokens, 2026-12-22 and 23, at list prices as a common unit: $331; Fable 28% (the main
    thread and two ML audits), Opus 69%, Sonnet 3%.
- **State.** Built, reviewed and checked; nothing is committed. The EDS's review starts from
  `worknotes/audit/review_guide.md`; the open questions are Q966 to Q970 in the report.
- **The analysis of causes (2026-12-23, the EDS asked).** Section 6 of the review guide: why
  the audit found what it found (a property held where a test or a script checked it, and
  drifted where only a rule asked for it), where the main thread and the EDS each were wrong,
  and eight proposals for the workflow.
- **Round 3 (2026-12-23): the EDS's answers to Q966 to Q971** (word for word in
  `worknotes/audit/answers.md`). M2.4 is closed; no zip of 0.8.0 was used, so the version
  stands; the EDS commits; the vendored `claude-md-improver` skill is deleted.
  - **All eight workflow proposals are adopted and built** (on point 3: the price informs, it
    rarely decides against a good change). `CLAUDE.md` (480 lines, now its cap): a major step
    ends in a clean-folder run and a whole-component read per touched component; a plan
    carries a budget; a reviewer marks each finding likely or unlikely and names what can go;
    a new stored key gets its pin in the same step; Levels 2 and 3 of a component doc are
    written at a major step's end from the code. New: `tests/clean_folder_run.py` and
    `.claude/scripts/check_docs.py` with `check_docs_known.txt` (117 accepted hits; it found
    one wrong config path in `modelling_faq.md`, corrected). Changed: the agents
    `code-reviewer`, `silent-failure-hunter`, `compat-guardian`; the skills `holistic-review`,
    `simplicity-review`, `doc-sync`, `delegation` (the "25–30%" figure restored);
    `/revise-claude-md`.
  - **The takeaway scan before the audit files go** (two agents): about 40 items no tracked
    doc held. They are now in `docs/roadmap.md` → Backlog ("Kept against the audit of
    2026-12-22"), `docs/context/lessons.md` → Build-process lessons (the causes and the two
    audits compared), `audit_log.md`, `training.md`, `dataset.md`, `feature_checks.md`,
    `eda.md`, `monitoring.md`, D-136 and the `delegation` skill. The audit files stay until
    the EDS's word. The findings files hold 374 numbered findings, not the plan's 383.
  - **Open:** Q972 (pointers to the reviewing agent back in §2 and §4?), Q973 (delete the
    audit files now?), Q974 (two sentences on the bank's process that travel in the zip).
- **The clean-folder run, in its final form, passes** (2026-12-23): 478 s end to end, exit 0, on
  the `dev` dataset. Its first version failed at its last step, by the script's own fault: it
  saved the second use case alone onto the model input both examples share, which Target
  Factory refuses with a message that names the way out (`run a.yml b.yml`). The second pass
  is now one `run` with both configs: the first one's second run, the new one's first.
- **The audit is closed (2026-12-23, the EDS's word).** Round 4, word for word in
  `worknotes/audit/answers.md`: no pointer back in §2 and §4 of `CLAUDE.md` (Q972); the
  audit's working files are deleted (Q973: the plan, the findings, the builders' notes and the
  design note of the audit log; they were never committed); the two sentences on the bank's
  process stay in the zip (Q974). The review guide and the answers stay until the EDS says
  otherwise. Nothing is committed: the EDS commits.
- **Seen on the way.** The working tree holds an uncommitted move of `00_synthetic_data.ipynb`
  to `notebooks/`, where `init` copies it into every use case (Q942). `/bank-zip`'s names list
  `conf/local/names_scan.txt` does not exist, so no zip has been scanned for a name (Q947).

### 2026-12-22 — The pre-move round closed: the answers, the review notebooks moved, worknotes cleared
- **The EDS's answers (Q936 to Q941), verbatim**, each after its question and default.
  - Q936 (a run trained by another major or minor number of the framework is passed over by
    Evaluation and refused when named; default: keep it): "Default". Recorded in D-139 (d).
  - Q937 (should `register` refuse a shared root that already holds another entity's versions;
    default: yes): "I find it extremely unlikely one will solve two entities parallel, no need
    for additional checks". No check; `environment.md` requirement 3 says so.
  - Q938 (should Evaluation warn when its `decision` differs from the one Training resolved,
    since a config-file edit after results leaves only two unequal hashes; default: a warning in
    the report and on the card, no refusal): "Default". Decided and not built: `docs/roadmap.md`
    → Backlog.
  - Q939 (after a tidy drops the entries of a deleted, unregistered run its number can be given
    again; default: the tidy keeps the highest run's entry): "Not agreeing with the default, if
    user deletes a run, it's gone, I don't think it'll be so confusing if the next one gets the
    replacement run number (replacement being the same as a deleted one)". Nothing changes in
    the code; `model_bundle.md` already said the numbers are free again, and
    `review/00_modelling_helper`, which said "never given twice", follows.
  - Q940 (the short template: `target_window` as a placeholder and `training.categoricals`
    added; default: leave both as they are): "Default".
  - Q941 (`00_audit_log` stays runnable on the example, with one line telling a new use case to
    set `FEATURE`; default: yes): "Default".
- **Defaults taken while building, put first in the review guide; the EDS raised none of them.**
  A run is evaluated by the version that trained it (Q936). A model input another entity saved
  is refused on read and before an overwrite. The tutorial shows `tidy_log` as text and does
  not run it. The name lookup knows which candidates are supported, so `strata.variables` and
  `eda.key_features.include` on an unsupported column are refused at entry. EDA checks names
  against the saved model input only, never the previous EDA's ledger. A `set` on a field that
  names columns starts a Spark session; a non-empty `training.search_space` imports the model
  libraries at config load; `schema.REPORT_VIEWS` repeats the report's view names under a test.
- **The EDS's two asks, verbatim:** "Please move the notebooks which are just for review
  purposes to a subfolder in notebooks to keep the highest level user-clean. After that, save
  what's important takeaway from worknotes and clear it up otherwise".
- **The notebooks.** `00_eda_fc_helper`, `00_modelling_helper` and `00_synthetic_data` moved to
  `notebooks/review/`. `init` copies the top level only, so the EDA and Feature Checks helper
  no longer lands in a new use case's folder (it did before). `getting_started.md` now names
  `00_audit_log`, which it lacked.
- **The sweep.** The plan, the review guide, the handover and this log's 12-21 entry were
  checked against the owner docs. Added: the Q936 rule to D-139 (d); Q938 to the backlog; the
  unchecked shared root to `environment.md`; an open question in `evaluation.md` (the card
  reads any `keep_fraction` below 1 as sampling that moved the class balance, the audit's low
  finding); two lessons in `docs/context/lessons.md` (what a person types is checked where they
  type it; a plan's claim about what stops working is run, not reasoned). The rest was already
  in the decision rows, the component docs, `docs/UPDATES.md` and OD-31.
- **Deleted on the EDS's word.** `worknotes/pre_move_round/` (the plan and the review guide)
  and `worknotes/handovers/pre_move_round.md`: never committed, so git does not keep them; the
  spec as approved and every answer are in this log. `worknotes/cds_pulse_check.md` (the
  0.4.0 snapshot for the Chief DS's check-in): git keeps it at `946e3c7`. This log's entries
  before 2026-12-14, by its seven-working-day rule.
- **The LDS's run guide** was deleted in the same clear-up and restored the same day on the
  EDS's word ("restore/update the LDS run guide to the current state"): `worknotes/lds_run_guide.md`
  now covers 0.8.0 from the data to the scores (the environment file created again, the local
  config copy, `00_audit_log`, `06_register`, `07_inference`, the review notebooks' folder).
- **Q938 built** on the EDS's word ("Yes, build the Q938 warning"): `_decision_warnings` in
  `evaluation/records/meta.py` compares the evaluating config's `decision` with the one in
  Training's resolved config of the run and writes one warning naming the changed fields
  (`decision_changed_after_training`); it reaches the report and the card through the
  existing warnings list, with no new key and no refusal (D-141 (l)). `tests/test_card.py` and
  `tests/test_evaluation.py` pass with Spark (51); on the example's `r008` it is silent for
  the unchanged config and names `baselines` when they are edited. The `ml-correctness-auditor`
  was not run on it: nothing is fitted, selected or read from data.
- Still open: the sign-off and `register` of `r008` (the EDS's); the sync page
  is still the one of 2026-11-20 (`/brief` refreshes it); 0.8.0 was committed afterwards (`b8d470d`).

### 2026-12-21 — The LDS's review notes (up to Evaluation, before M2.4), checked against 0.7.0
- **Scope.** The LDS ran the notebooks up to Evaluation on the version before M2.4, so the sync
  page's review items stay open. Overall: very comprehensive, well beyond the existing use
  cases; with this many combinations of config, entity and decision path, get it out early so
  people get used to it and test it.
- **Agreed by the EDS and the LDS (direction settled, design in Q917 to Q921).**
  - **Entity becomes one top-level field** like `use_case` and `domain`; one YAML never serves
    several entities. Today: `entities: {<entity>: {sources}}` in the config, an `entity`
    argument on every public function, CLI command and notebook (475 mentions in 33 modules),
    and `sources.<entity>` in the environment file.
  - **Two config templates:** the present one stays as the reference (every field, every
    explanation); a short, copyable one has inline comments only and values filled in where
    that makes sense.
- **The audit log is the biggest pain point:** complex, introduced late, and easy to break.
  The LDS ran the call of `02_eda` §9 as printed, `set={"features.kinds": {"<column>":
  "categorical"}}`, could not find the way back (`03_feature_checks` §9 has the revert) and
  deleted everything. **Reproduced** on a scratch root with the shipped config:
  - a `set` checks its value against the schema only, which knows no column names, so the
    placeholder was accepted; so were unknown names in `training.monotone`,
    `eda.key_features.include`, `strata.variables` and `training.selection.protect`;
  - an `exclude` of an unknown name is refused against the saved model input's candidates, so
    the two kinds of entry differ;
  - every later stage then fails when the frames are built (`detect_kinds`), naming the
    setting but neither the entry nor the way back;
  - `revert_to=0` restored the config, so the recovery works and was only not found.
- **The LDS's asks on it:** a notebook of its own that introduces the audit log and points to
  the revert; shorter wording throughout (several passages read more than once), with a
  rewrite of `keep` in `03_feature_checks` §9 as the example. His draft ties the protection
  from automated selection to the findings named; in the code a keep settles the named
  findings and protects the feature as a whole (D-134), so the text needs his shape with that
  corrected.
- **Checked, nothing to build.**
  - Run folders: `<use_case>/04_feature/<ddh>/` appears per data definition, not per run (the
    LDS's `28f8bc322919` is the shipped config's data-definition hash); runs are
    `<use_case>/06_models/r007/` (D-136, D-139). His `XX_model_runs/<use_case>/<ddh>` rests on
    the misreading.
  - The model card's empty sign-off: the run's card is written by Evaluation, before the
    sign-off; the registered copy carries it (D-142 (d)), and the run's copy now reads "not
    registered". He has not seen `06_register`.
  - Collecting a signed-off model's documents in one place: a registered version's folder is
    that (bundle, resolved config, card and one-page card, the three reports, the drift
    reference, the entries in force), and `fetch_registered` copies it to
    `<use_case>/08_reporting/<version>/`.
- **Suggested by the LDS, open (Q927).** The summary's baseline table (`05_evaluation` §3) also
  shows the model's train numbers, so "Limits of these numbers" can lose text.
- **The EDS's own.** The top-level `README.md` becomes a good high-level explanation (its
  status line still says 0.4.0 with register and Inference "next"). A guide to the hashes: what
  each covers, which settings follow each other, what is saved where and how a run is
  reproduced; it may use visual elements, an exception to `CLAUDE.md` §8 Style for this guide.
- **Critique.** Two templates drift unless a test ties them. Filling a level-filled null in the
  short template makes it explicit, so a level move no longer refills it (D-132). The entity
  change moves the config's shape, every public signature and the pinned digests, so it
  belongs before the zip moves into the bank or not until 1.0 (`CLAUDE.md` §2).
- **The EDS's answers (Q917 to Q930), verbatim.** Q917: "Default". Q918: "Default". Q919:
  "Default, with the addition to save for you as a rule to keep both of them up-to-date". Q920:
  "Default". Q921: "Default, these are the ones I meant as exceptions not to fill". Q922:
  "Default". Q923: "Default, and in addition do a sweep throughout the code whether a similar
  issue like this could happen (free-text input which should actually be "pick from a list" is
  not checked upon)". Q924 to Q929: "Default". Q930: "It's not that urgent to move the zip into
  the bank, so all of these changes and some more potentially should happen now".
- **Where they went.** D-034 (one entity per config and per environment file), D-043 (e) (the
  two templates), D-125 (h) (a `set` checks names; the undo is printed), D-072 (aa) (diagrams in
  the hashes guide); `CLAUDE.md` §8: a config field changes both templates in the same change,
  and the style rule names the guide as its exception. All are decided and not yet built; the
  sweep of Q923 and the entity's reach are being read by two research agents before the plan.
- **The two research reads (the entity's reach; the sweep of Q923)** fed the plan: four major
  steps (the entity, checks on entry, the first-time user, the docs), version 0.8.0.
  The sweep's main finds beyond the reproduced one: the same name fields written in the YAML
  are refused only after expensive work (a `skip_views` typo after a whole Training fit); a
  candidate pattern that matches nothing is skipped silently and patterns are case-sensitive,
  so a mistyped `exclude` leaves a forward-looking column among the candidates; with no saved
  model input (the template's default) feature entries are checked against the patterns only.
  **Asked: Q931 to Q935** (one name check at entry and before any Spark job · a pattern
  that matches nothing is refused · the small ones · what stays as it is · `run()`'s result,
  `infer`'s entity, stored fields and no migration).
- **The EDS's answers (Q931 to Q935), verbatim:** each "Default", then "Plan is approved, start
  executing all stages together at once". Read as: the four major steps run through without a
  stop for review between them, as parallel as file ownership allows; one review at the end.
- **The spec as approved (Q917 to Q935, each with the default the EDS took).**
  - **Q917, the entity in the config.** `entity: <name>` at the top beside `use_case` and
    `domain`; the sources move to `data.sources`; the `entity` argument and the `--entity` flag
    go everywhere; a use case on two entities is two config files. The entity stays inside the
    data-definition hash and no folder changes.
  - **Q918, the entity in the environment file.** The file names one `entity`, its `sources` are
    flat (`sources.<logical name>`), and a config of another entity is refused.
  - **Q919, the two templates.** `TEMPLATE.yml` becomes the short one and is what `init` copies;
    the present file becomes `TEMPLATE_reference.yml`. A test loads both and fails when the short
    one holds a key the reference lacks or a filled value that differs from the default. Both are
    changed in the same change (`CLAUDE.md` §8, written).
  - **Q920, the short template's content.** Every field a person sets or commonly changes, values
    filled, one inline comment each, about 80 lines; `feature_checks`, `training.search_space`
    and `monitoring` are left out with one line pointing to the reference.
  - **Q921, its nulls.** `training.max_iter`, `evaluation.slices.top_pct` (level-filled) and
    `decision.metric`, `training.objective`, `training.calibration.method` (derived from the task
    and the decision) stay `null` with an inline comment saying what they become; everything else
    is filled.
  - **Q922, run folders.** No change. The hashes guide says up front that a new folder means a
    new data definition, not a new run.
  - **Q923, a `set` checks names.** A `set` on a name-carrying setting is checked at record time
    against the known columns, as `exclude` and `keep` are. The EDS added a sweep for every
    free-text input that should be picked from a list; its findings are step B.
  - **Q924, the undo is shown.** Every `record_decision` prints its entry number and the one-line
    call that undoes it; the late errors say an audit-log `set` is undone with `revert_to`.
  - **Q925, the audit-log notebook.** `00_audit_log.ipynb`, copied by `init`, on the example use
    case: what an entry is, the five operations, a wrong entry and its revert, correcting a
    reason, the tidy and the listing; it reverts its own entries at the end. The decision
    sections of notebooks 02 to 05 shrink to their own calls plus a pointer.
  - **Q926, the wording pass.** The guide cells of notebooks 01 to 07 in the LDS's shape (one
    line per verb, then short bullets), no behaviour change. `keep` reads: "settles the findings
    named in `findings=[...]`; with no open finding left the feature returns to training, and
    automated selection will not drop it", then: a different finding raised later holds it
    again; the same finding with new values does not; a feature in two rows stays held until
    both are settled.
  - **Q927, train numbers in the baseline table.** The model's row of the summary's table
    (`05_evaluation` §3) gains train (out-of-fold) columns from the card's
    `training.train_metrics`; lines 1 and 2 of "Limits of these numbers" become one line on why
    out-of-fold is optimistic. Parts stay columns.
  - **Q928, card and collected documents.** No new function. The run's card says "sign-off and
    lifecycle are filled on the registered copy" in place of "not registered".
  - **Q929, docs.** `README.md`: what the framework is, the lifecycle as one numbered list, the
    three interfaces, where to start, status by pointer to `docs/UPDATES.md`.
    `docs/guides/identities.md`: the hashes, with Mermaid diagrams (rendering inside the bank is
    unverified; committed SVG is the fallback).
  - **Q930, timing.** All of it now, before the move.
  - **Q931. One name check, at entry and before any Spark job.** One function checks every
    name-carrying field of the resolved config against the known columns. It runs when a `set`
    or a feature entry is recorded and when a stage opens, before its first Spark job. The list
    comes from the saved model input's sidecar, else from the feature ledger once EDA has run,
    else there is none and the call says so. `skip_views` and the search-space parameter names
    need no data and are checked at config load and at record time. Default: yes.
  - **Q932. A candidate pattern that matches nothing is refused.** Today a mistyped or
    wrong-case `exclude` silently leaves a column among the candidates, which is how a
    forward-looking column gets in. Default: when the panel is built, an `include` or `exclude`
    pattern that matches no source column is refused by name; matching stays case-sensitive.
  - **Q933. The small ones.** Default: a person's entry takes a `stage` only from the stage
    names; `monotone` and `order` on a feature outside the set in force get the warning `protect`
    gets; `list_registered` names each use case it found nothing for; the three wrong hints are
    corrected.
  - **Q934. Left as they are.** Default: `domain` stays a free label (domains are configuration,
    never names in code, `CLAUDE.md` §3; the template's comment keeps the three usual values); a
    `set` keeps replacing the whole value at its path, and the new printout shows from → to;
    `spark.extra` stays unchecked (Spark's own keys).
  - **Q935. What the entity change does to four things the answers did not name.** Default:
    `run()` returns its stages' results directly, no longer keyed by entity; `infer` and
    `registered` read the entity from the environment file; every stored artifact keeps its
    `entity` field, so no format changes; runs and registered versions written by 0.7.0 are
    re-created, with no migration (D-007 (c): until release 1.0 a config shape changes in
    place), while EDA and Feature Checks folders and audit logs stay valid because the
    data-definition hash keeps its value.

- **Built, 2026-12-21 (0.8.0, for the EDS's review; nothing committed).** The four steps of
  the plan in one go, with a review guide for the EDS.
  - **What the reviews changed.** Five `code-reviewer` passes and the three specialists on
    the whole diff. Their blocking findings, all fixed: the audit-log writers and the model
    input's read path reached no entity check; EDA's name check read the previous EDA's
    ledger and could lock EDA out; the pattern refusal ran after the read side's drops and
    renames and refused legitimate excludes; the limits line called the in-sample number an
    "upper bound" (false; it now says "optimistic too"); the short template's `sampling`
    comment; the tutorial ran a real tidy on the user's log; the model input's sidecar
    recorded its entity and nobody read it back; 0.7.0 runs were still evaluated under 0.8.0.
  - **Findings older than this round, left for the EDS** (Q937 to Q939):
    `register` into a shared root holding another entity's versions; a config-file edit of
    `decision` after results leaves only two unequal hashes; a run number can be given again
    after a tidy. OD-31 opened (stored configs are re-validated on read).
  - **The ML-correctness audit:** safe; the data-definition and target-spec hashes recomputed
    from the committed code and from the tree are equal for both example configs.
  - **The example use case** ran Training and Evaluation under 0.8.0 as `r008`, with the model
    hash of the 0.7.0 model; its sign-off and `register` are the EDS's.
  - **The full suite:** 1672 passed, 1 failed. The failure was a test's hand-written sidecar
    without `entity` (`tests/test_frames.py`), which the new entity check reads; the fixture
    was corrected and the test passes. The suite was not run again in full.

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
