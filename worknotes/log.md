# Log
Verbose trail behind `worknotes/sync.md`, newest first. Updates on the same topic from the same or
neighbouring days share one entry, each keeping its date. Template and rules: `worknotes/README.md`.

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
