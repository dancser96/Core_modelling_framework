# Audit: the EDS's answers

_Status: closed on 2026-12-23. Four rounds answered (Q942 to Q974); every go item is built.
The plan and the findings these answers cite by id were deleted at the close._

**Related:** [review_guide.md](review_guide.md) (what was built and why it was needed)

## Round 1 (2026-12-22)

Each question as the plan asked it, the EDS's answer word for word, and the outcome for the
plan.

### Q942

**Q942. Where the synthetic-data notebook lives.** In the working tree
`00_synthetic_data.ipynb` has moved from `notebooks/review/` to `notebooks/` (uncommitted, not
the audit's change). There `init` copies it into every new use case, and three test
assertions and six doc lines still say `review/`. Is the move meant? **Default:** no, it goes
back to `notebooks/review/`.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** The notebook goes back to `notebooks/review/`. At execution the two
  copies are compared first: if the copy at `notebooks/` differs from the tracked one, it is
  moved, not discarded.

### Q943

**Q943. From when a changed hash recipe raises `HASH_VERSION`.** D-088 (the identities: what
each hash covers) and `config.md` say from the December pre-release; D-007 (c) (until release
1.0 a stored format changes in place, with no version bump and no migration), `CLAUDE.md` §2
and `identities.md` say from release 1.0. M-8 changes several recipes. **Default:** from
release 1.0, so M-8 bumps nothing; D-088 and `config.md` are corrected.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** From release 1.0: M-8 bumps nothing, and D-088 and `config.md` are
  corrected.

### Q944

**Q944. Whether M2.4 and the review of Training and Evaluation are closed.** By the findings,
`UPDATES.md`'s log records the EDS's review of the whole of 0.8.0 on 2026-12-22 and the
Training and Evaluation review as closed on 2026-12-10, while the status table, the roadmap,
the bank build FAQ and two component docs still say "in the EDS's review". **Default:** both
are closed; every status line says so, with its date.

- **The EDS's answer:** "Yes, it’s closed"
- **Outcome for the plan:** M2.4 and the review of Training and Evaluation are closed; every
  status line says so, with its date (M-17 a).

### Q945

**Q945. Whether two names are the bank's own.** `cif_id` is the committed default name of the
scores table's id column, and "PSB" is a segment code in the synthetic data; `CLAUDE.md` §3
keeps bank names out of the repo. Renaming `cif_id` moves a stored format, free only before
the first row inside; renaming "PSB" needs the synthetic data regenerated. **Default:**
neither is internal, both stay.

- **The EDS's answer:** "Both stays"
- **Outcome for the plan:** No rename: `cif_id` and "PSB" stay.

### Q946

**Q946. What travels in the zip besides the framework.** `/bank-zip` leaves out only
`legacy/`, so `worknotes/` (the sync page, the log with the EDS's answers, this audit once
committed), `.claude/` and the two laptop setup guides go in. **Default:** `worknotes/` is
left out and the shipped docs' links to it are reworded; `.claude/` and the guides travel.

- **The EDS's answer:** "I think your default is the right option. As there is Claude (just not as
  good) in the bank as well, assume everything needs to move that is needed for further
  Claude-aided development"
- **Outcome for the plan:** `worknotes/` stays out of the zip; `.claude/`, `CLAUDE.md` and the
  guides travel. Three things follow from the EDS's rule, each proposed in the plan:
  `worknotes/README.md` alone travels, since six tooling files write to that folder by its rules
  (M-3 i); the auto-memory outside the repo is carried into a guide (M-20 g); Q965 asks what the
  bank's Claude is.

### Q947

**Q947. The names list for `/bank-zip`.** The command's only names scan reads
`conf/local/names_scan.txt`, which does not exist, so no zip has been scanned for a name yet
(M-3 i). The list holds people's and the bank's names, so only the EDS can write it (the
folder is gitignored). **Default:** the EDS writes it before the next zip, and the command
stops without it.

- **The EDS's answer:** "I don’t understand this question"
- **Outcome for the plan:** Not answered: explained in round 2 and asked again under the same
  number.

### Q948

**Q948 (M-4). Should a column declared as a baseline be left out of the features
automatically?** Today the new model trains on the score of the model it replaces unless a
person excludes the column in the audit log. **Default:** yes, as the lineage columns are;
the variant keeps it trainable and warns.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** Yes: a declared baseline column is left out of the features (M-4).

### Q949

**Q949 (M-13). Drop and refit: remove it, or keep the cluster level with a proper test?** It
takes a sixth to a half of a Training run, nothing is chosen on it (D-140 (e): it is evidence
only), and its rule detects a real rise of one fold SD 14% of the time. **Default:** remove
it (option A).

- **The EDS's answer:** "Option C, but with one tweak that there is a setting for max cluster
  number (=max refits), default at 10, and the number of clusters analyzed is the lower of this
  parameter and how many clusters are “significant value” - does this make sense?"
- **Outcome for the plan:** M-13 is built in the EDS's variant: the cluster level only, one
  setting for the most clusters refitted (default 10), and only clusters of a significant
  contribution share are refitted. It makes sense; two details are open, Q961 (is the step on by
  default) and Q962 (what counts as significant).

### Q950

**Q950 (M-10 g). Does any use case need a wall-clock cap on the search (`time_budget_s`)?** A
run that hits the cap cannot be reproduced, and today only tests set the field. **Default:**
the field stays.

- **The EDS's answer:** "Let’s get rid of the time budget altogether from the parameters too"
- **Outcome for the plan:** M-10 g is a go: `training.time_budget_s`, its two warnings, the timed
  branches, trap T45 and the second value of `reproducible_to` go; `max_iter` and `trials` bound
  the search.

### Q951

**Q951 (M-12). The audit log without the stages' entries: now, after the move, or not at
all?** **Default:** option A after the move; M-2 and M-7 go now and stay valid under it.

- **The EDS's answer:** "If I go with A for M-12, how will the held features behave once a model
  is getting registered, how will they be saved as held (but effectively excluded from modelling)?
  If we go with A, are you suggesting for M10.f (tidy) to be removed?"
- **Outcome for the plan:** Not answered: both points are explained in round 2 and Q951 stays open
  (the default is still option A after the move).

### Q952

**Q952 (M-6 c). Should the short template shrink to the required fields and the few a first
use case sets?** It shows 59 fields where a first config needs 16. The reference template
keeps every field with its default and the explanation of it. **Default:** yes.

- **The EDS's answer:** "My problem with shortening it too much is that then the user is back to
  the long template to even know what can be set. For me, the short template should be short in
  understanding, usage and overview, not short for parameters; this is why I asked for the values
  to be preset when that makes sense"
- **Outcome for the plan:** No cut. M-6 c is rewritten: the short template stays the list of what
  can be set, each field with its preset, and the two examples follow it. Q963 asks whether the
  fields it leaves out today join it.

### Q953

**Q953 (M-15). Should `client_constant` become a note in place of a flag?** On the example it
holds three features that carry 41.8% of the contribution share once kept, and no metadata
says which features are static by nature. It changes what is held (§4.6). **Default:** it
stays a flag until the first real data.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** `client_constant` stays a flag until the first real data.

### Q954

**Q954 (M-6 d). Should a `threshold` decision default to Platt calibration, as `probability`
does?** `training.md` picks log loss for `threshold` because the score is cut as a
probability, yet only `probability` gets a calibration. A new default moves the
resolved-input hash of such configs. **Default:** no change; the template says what each
decision type sets.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** No new default for `threshold`; the template says what each decision
  type sets (M-6 d).

### Q955

**Q955 (M-18 f). Is "light" still the right word for the tests?** The suite is 0.85 test
lines per package line, about 1,800 of them on how charts and pages look; D-014 (light tests
now and at the pre-release, every function tested by release 1.0) calls it light.
**Default:** the tests stay, and D-014's wording is corrected to what holds.

- **The EDS's answer:** "Yeah, I think we should call tests normal now. By the way, is that
  standard that test length equal code length?"
- **Outcome for the plan:** The tests stay and are no longer called light: D-014, `CLAUDE.md` §7
  and `tests/README.md` are reworded (M-18 f). The question is answered in round 2: yes, it is
  usual.

### Q956

**Q956 (M-19). Three deletions in the synthetic package.** (1) `synthetic/REVIEW.md`, the
guide of two reviews that closed in October, once its oracle table and known limits are
checked into `test_harness.md`. (2) The tour notebook `00_synthetic_data.ipynb`, which the
docs call temporary "until EDA exists" (SYNTH-06). (3) The realism checks and the loan trap
columns, M-19 d and e (D-041: the generator's checks are shared by tests and a notebook).
**Default:** (1) yes; (2) and (3) wait.

- **The EDS's answer:** "You are only allowed to delete from the synthetic package which does not
  influence anything downstream and also would not make it harder to pick up and continue
  developing"
- **Outcome for the plan:** Applied to M-19: `synthetic/REVIEW.md` goes, once its oracle table and
  known limits are in `test_harness.md` (no code reads it). The tour notebook stays, and M-19 b
  (the regression oracle), c (the dirty-data and extra-column switches), d (the realism checks)
  and e (the loan trap columns) are not taken: e changes the mart, and b, c and d are what a
  developer picks the generator up with.

### Q957

**Q957 (M-17 b). Should `CLAUDE.md` lose its repeats?** About 110 of its 534 lines state a
rule a second or third time or copy a skill; the update triggers would move into the
`doc-sync` skill. Every session and every subagent loads the file. **Default:** yes, and the
EDS reads that diff on its own.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** Yes: `CLAUDE.md` loses its repeats, and the EDS reads that diff alone.

### Q958

**Q958 (ML-03). Under `client_sample`: compute the prior-shift offset, as §4.7 is worded, or
keep it at zero and reword §4.7 and D-049 (one offset rule for every sampling option)?**
**Default:** compute it.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** The prior-shift offset is computed under `client_sample` (ML-03).

### Q959

**Q959 (FLOW-02). Should the CLI find the clone's environment file by itself, as the
notebooks do?** Today every CLI command in the guides fails without `--env` or
`CORE_MODELLING_ENVIRONMENT`, and no guide names them. D-130 (the environment file is loaded
by a path argument or that variable, never from the working directory) would change.
**Default:** no; the guides name the option.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** No change to the CLI; the guides name `--env` (FLOW-02).

### Q960

**Q960. The findings folder.** `worknotes/audit/findings/` holds the 26 findings files this
plan cites by id (5,000 lines, 530 KB). **Default:** it stays beside the plan until the
execution closes, is then deleted with the plan, and never travels in a zip.

- **The EDS's answer:** "Default"
- **Outcome for the plan:** `findings/` stays beside the plan until the execution closes, is
  deleted with it, and never travels in a zip.

### The EDS's notes beside the answers

- "M-10.a - what exactly are we losing with this one going?"
  - **Outcome for the plan:** Explained in round 2; M-10 a waits for the EDS's word.
- "M-10.b - what exactly are we losing with this one going?"
  - **Outcome for the plan:** Explained in round 2; M-10 b waits for the EDS's word.
- "M-14. Explain what current report items we would be losing with your default proposal"
  - **Outcome for the plan:** Explained in round 2, view by view. Reading the two views again
    changed the proposal for one of them: the `thresholds` view is kept (Q964). M-14 waits for the
    EDS's word.
- "M-11 - all four are a go"
  - **Outcome for the plan:** M-11 a, b, c and d are a go.
- "Please record the answers, then reply inline to whatever’s outstanding, don’t start executing
  yet"
  - **Outcome for the plan:** Recorded here and in the plan; nothing is executed.

## Round 2 (2026-12-22)

The questions as asked are in round 2 of the plan's "Questions for the EDS"; each is repeated
here in one line.

- **Q946 (what travels for Claude-aided development: `worknotes/README.md` alone, the
  auto-memory's rules carried into a guide).**
  - **The EDS's answer:** "Accepting your proposal"
  - **Outcome for the plan:** M-3 i ships `worknotes/README.md` alone; M-20 g is a go.
- **Q947 (will the EDS write `conf/local/names_scan.txt`, and should `/bank-zip` stop without
  it?).**
  - **The EDS's answer:** "This third list is not needed for now"
  - **Outcome for the plan:** No list. The command keeps its two searches, reads the list only
    when the file exists, and otherwise prints that names were not searched and goes on (M-3 i).
- **Q949 and Q961 (is drop and refit on by default at 10 clusters, `0` off?).**
  - **The EDS's answer:** "Yes, as you said, with the non-zero number it is on, 0 (or None)
    switches it off"
  - **Outcome for the plan:** `training.drop_refit_clusters: 10`; `0` or `null` switches the
    step off (M-13).
- **Q951 (the audit log without the stages' entries: now, after the move, or not?).**
  - **The EDS's answer:** "Okay, let’s go with option A then (now)"
  - **Outcome for the plan:** M-12 option A is built now, before the move, as a major step of
    its own; the tidy (M-10 f) goes with it. M-2's fix of the `revert` is then built inside A,
    not as a separate change.
- **M-10 a (reinference by `from_batch`).**
  - **The EDS's answer:** "Let’s keep the warnings please"
  - **Outcome for the plan:** M-10 a is not taken. The three warnings compare a new batch with a
    stored one, so they exist only with `from_batch`: reinference stays as it is, with its
    warnings and its record keys. (The main thread's reading; the EDS can correct it.)
- **Q962 (a cluster is significant from which contribution share?).**
  - **The EDS's answer:** "Let’s set it to 1%"
  - **Outcome for the plan:** The constant is 1% (M-13).
- **Q963 (should the short template also show the fields it leaves out today?).**
  - **The EDS's answer:** "Default"
  - **Outcome for the plan:** Yes: Feature Checks' five steps and the five training fields join
    the short template with their presets; `monitoring` joins when a stage reads it (M-6 c).
- **Q964 (should the `thresholds` view stay?).**
  - **The EDS's answer:** "Default"
  - **Outcome for the plan:** It stays, with one caption sentence; fifteen views (M-14).
- **Q965 (what is the Claude inside the bank?).**
  - **The EDS's answer:** "A version of Opus and Sonnet is available"
  - **Outcome for the plan:** `.claude/` travels unchanged; the agents name `opus` and `sonnet`,
    and the one agent that inherits the session model runs on what the session offers.
    `bank_move.md` gets the first-day step for a model name that is not offered (M-3 j).

### The go

- **The EDS's words:** "Both sets A, B and C are a go, and the minors as well, please start
  executing. One request: This is a large piece of work which will cost me many tokens. If
  possible, try to not waste too many tokens on running tests and side-quests too much, try to
  keep it lean and reasonable while executing."
- **Outcome for the plan:** Every item of sets A, B and C and every minor is a go, except
  M-10 a (above) and what round 1 did not take (M-19 b to e, M-10 h, i, j). M-10 b and M-14 are
  a go with their sets. The execution runs lean: targeted tests per wave, one full suite at
  the close, no review round beyond the plan's, no work outside the plan's items.

## Round 3 (2026-12-23, after the execution's report)

- **Q966 (is M2.4 formally closed?).**
  - **The EDS's answer:** "Yes, it’s closed"
  - **Outcome:** `docs/roadmap.md` says "Closed (2026-12-23)" for M2.4, and the log of
    `docs/UPDATES.md` says so.
- **Q967 (may the vendored `claude-md-improver` skill be deleted?).**
  - **The EDS's answer:** "Yes"
  - **Outcome:** The skill's folder (three files) and its rows in `SOURCES.md` and
    `skills_and_agents.md` are gone.
- **Q968 (when do the audit's working files go?).**
  - **The EDS's answer:** "Default, but before you delete them, scan once more for potential
    takeaways to save, because I won’t ever push those to GitHub"
  - **Outcome:** Two agents scanned the plan, the answers, the M-12 design, the findings and
    the builders' notes for what no tracked doc holds; the takeaways went into the owner docs.
    The files stay until the EDS's word (the default).
- **Q969 (shall I commit?).**
  - **The EDS's answer:** "I will commit"
  - **Outcome:** Nothing is committed by the main thread.
- **Q970 (was a zip of the last commit, 0.8.0, used anywhere?).**
  - **The EDS's answer:** "No, it wasn’t used"
  - **Outcome:** The version stays 0.8.0 and no format number is raised (default 9 of the
    review guide stands).
- **Q971 (which of the eight workflow proposals of the guide's section 6.5 to adopt?).**
  - **The EDS's answer:** "Accepting all, with the only note that for point 3, while it’s good
    to think of price, it will rarely be an obstacle of a good update"
  - **Outcome:** All eight are built into `CLAUDE.md`, the review agents and the skills; the
    guide's section 6.5 says where each lives. Point 3 reads: the price informs, it rarely
    decides against a good change.

### The EDS's questions on the `CLAUDE.md` diff, and a note

- **The questions, word for word:** "Why did you delete rows 134-137 detailing Fable’s job and
  the details around model choice? · Many times you were removing skills calls, is that a good
  idea? · Are doc maps and update triggers stored elsewhere that you deleted the whole tables?
  · Why did you remove lines 400-406 “How to create a new doc”?"
- **Answered in chat (2026-12-23):** each moved text was checked against its new place. The
  Fable rows are in the `delegation` skill §3 (the "25–30%" figure was missing there and is
  restored); the calls are said once, in §1 step 3 and §8; the doc map is `docs/README.md` §1
  and the update triggers and "A new doc" are in the `doc-sync` skill, word for word.
- **The note, word for word:** "You might have thought that my issue with all the things you
  refactored now is the price now, which is not true, it was actually reasonable, so good job
  on this; I just wanted to understand better why so may things have been found now when there
  have already been one full refactoring sometimes earlier."
- **Outcome:** The guide's section 6.2 gained "Why the audit of November did not find these".

## Round 4 (2026-12-23, the close)

- **Q972 (should §2 and §4 of `CLAUDE.md` each get back a one-line pointer to their reviewing
  agent?).** Default: no, it is said once in §1 step 3 and the file is at its cap.
  - **The EDS's answer:** "Default"
  - **Outcome:** No pointer is added.
- **Q973 (the takeaways are saved: delete the audit's working files, `findings/`,
  `doc_changes/`, `plan.md` and `m12_design.md`?).** Default: on the EDS's word, with the
  links that would dangle fixed; the review guide and this file stay until the EDS has
  committed.
  - **The EDS's answer:** "Yes, audit is over, we can delete"
  - **Outcome:** The two folders and the two files are deleted (they were never committed, so
    git holds no copy). The review guide and this file stay until the EDS says otherwise.
- **Q974 (two sentences on the bank's process travel in the zip, in
  `docs/context/environment.md` and `docs/roadmap.md`: keep or remove?).** Default: keep, they
  name no bank and no person.
  - **The EDS's answer:** "Default"
  - **Outcome:** Both sentences stay.
