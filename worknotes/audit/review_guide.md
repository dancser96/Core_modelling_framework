# Review guide: the audit's execution

_For the EDS. Written 2026-12-23. Everything is uncommitted on `main` (last commit `b8d470d`);
the version stays 0.8.0. The answers are in `answers.md`; the plan (the M- and area ids cited
below), the findings and the builders' notes were deleted at the audit's close, 2026-12-23._

**Verdict.** Every major and minor that was a go is built, reviewed once per chain and checked.
The two final audits found no blocking issue: ML correctness "safe", compatibility "no must".
What needs your eye is short: the defaults I took for you (section 1), then five places in the
code and docs (section 2). Sections 3 to 5 are for reference. Section 6 is the analysis of why
the audit found what it found, with eight proposals for the workflow.

**Size of the change.** 260 files; `src/` 34,482 → 33,375 lines of Python; `docs/` 13,392 lines
out and 6,575 in; `CLAUDE.md` 534 → 468 lines.

## 1. Defaults taken for you (read first; say which to turn)

**The audit log (M-12, option A, built now; design: `docs/components/audit_log.md`)**
1. The log holds `exclude`, `include`, `keep`, `set`, `revert`, `sign_off` and `register`. No
   stage writes an entry, and the tidy is gone.
2. The held set is derived on read: the flags of Feature Checks' stored result, less the keeps
   in force, less the excluded. A `revert` undoes people's entries only, so it releases nothing.
3. A step of Feature Checks that is switched off holds nothing. Training now warns and names
   the steps (`feature_checks_steps_off`); it does not refuse.
4. The periods Feature Checks compared live in one small file per data definition
   (`compared_periods.json`), which only grows. A missing file reads as "none compared".
5. `copy_decisions` refuses when this config's validation period was compared under the source
   definition; otherwise the source's periods join this definition's list, also when no
   decision is left to copy (the stricter reading; the reviewer would union only when
   something is copied).
6. A Feature Checks result of another format number holds nothing and prints "rerun Feature
   Checks", so an upgrade cannot lock EDA and Feature Checks out; Training and `register`
   still refuse it.
7. A run stores the findings it trained under (`analysis/findings.parquet`), a registered
   version carries them and the whole log, and its record names the findings' format number
   (`findings_schema_version`, added now because a record key cannot be added later).
8. `register` refuses a final feature excluded after the sign-off, an `include` after the
   sign-off that brings a hold back, and a missing Feature Checks result.

**Hashes and stored formats**
9. The stage format numbers (EDA 6, Training 6, Evaluation 5), `HASH_VERSION` (1) and the
   version (0.8.0) are not raised although keys, tables and the data-definition rule moved.
   This is right only while no zip of the last commit has been used anywhere; local data was
   rebuilt. **Confirmed by the EDS (Q970): none was used, so 0.8.0 stands.**
10. M-8 b is not taken: the target's lineage stays in the target-spec hash (sorted). Leaving it
    out let a column added to the lineage after a save stay a candidate.
11. Every model hash and the data-definition hash moved, so each stage runs once more per use
    case. `docs/UPDATES.md`'s entry says so, and that entry is "the zip's notes" that
    `bank_move.md` tells people to read.

**Modelling and evaluation**
12. A run trained on a column that was declared a baseline afterwards is refused by Evaluation,
    not warned. A baseline column stays a candidate in EDA and the ledger (`auto_excluded`).
13. Upstream label tables (M-5): a warning in place of the two refusals. It now also reaches
    Evaluation's warnings and the card (`upstream_labels_unchecked`), where the numbers are
    affected.
14. Drop and refit: one field, `training.drop_refit_clusters` (10; `0` or `null` is off); a
    cluster counts from a 1% contribution share (a constant).
15. The warning about another `decision` than earlier runs counts the runs and names none.

**The first day and the tooling**
16. The environment check has one row per source. A model input that is not saved yet fails
    its row, so the check is red on the first day until it exists.
17. `/bank-zip` goes on without a names list and says "names not searched".
18. `CLAUDE.md`: the update triggers and the rules for a new doc moved to the `doc-sync`
    skill; the review agents are named once, in §1 step 3; the holistic review at a major
    step's end stays, run by a subagent (D-072 (j)).

**The docs**
19. OD-29 is folded into D-088 ("Across releases") and its row is gone. D-009 is merged into
    D-141 (e). D-125 keeps its letters; (i) is `copy_decisions`.
20. M2.4 is closed (the EDS, 2026-12-23, Q966): `docs/roadmap.md` says so.
21. The three "information item" rows for the Chief DS stay, against DOCST-17: they are still
    to be raised.

## 2. What to read, in this order

1. **The audit log.** `docs/components/audit_log.md`, Levels 1 and 2 (a new doc, 312 lines).
   Then `src/core_modelling/config/replay.py`: `open_flags`, `held_features`,
   `effective_entries`; and in `config/audit_log.py`: `stored_findings`, `_compared_periods`,
   `copy_decisions`. Right looks like: one function decides what is held, nothing but people's
   calls writes to the log, and every refusal says what to do.
2. **`CLAUDE.md`.** `git diff CLAUDE.md` as its own item, beside
   `.claude/skills/doc-sync/SKILL.md` (78 lines), which took the trigger table. Right looks
   like: no rule lost, each said once. The old file is kept at
   `/private/tmp/claude-501/s/152401915581/scratchpad/audit/CLAUDE_before_m17b.md`.
3. **The first day.** `docs/guides/bank_move.md` → "The first day, in order", then
   `notebooks/00_environment_check.ipynb`. It ran from a clean folder (section 4).
4. **Two modelling changes.** `training/fitting/drop_refit.py` (M-13) and
   `evaluation/metrics/baselines.py` (M-4: the baselines as one list of records, compared on
   the model's rows).
5. **The docs' new shape.** The template in `docs/components/README.md` (Level 1 at most 40
   lines, Level 2 at most 120, a doc about 600), then Level 1 of any two component docs, and
   three trimmed rows of `docs/decisions.md`: D-125, D-134, D-141.

One test worth reading: `tests/test_stored_formats.py`, the pins of every stored format's keys.
A fix inside the bank that moves one of them fails there.

Not worth your time: the module moves (M-11; listed in `docs/architecture.md` §11), the removed
checks on the package's own callers (M-9; the `silent-failure-hunter` traced each and approved),
the tests.

## 3. Not taken, or kept against a finding

- **Not taken, as you said:** M-10 a (reinference stays, with its warnings), M-10 h, i, j,
  M-19 b to e, the cut of M-6 c, the `thresholds` view (fifteen views).
- **From the two final audits, declined with the reason:**
  - the sign-off prints no held or excluded final feature (unchanged by this build; the card
    lists later decisions);
  - a period whose drift EDA showed before any Feature Checks run can still become the
    validation period (as before; D-088 covers Feature Checks' look);
  - a `compared_periods.json` removed by hand reads as "none compared" (unlikely; §1 rule 1);
  - pydantic's generic text for a removed config field ("Extra inputs are not permitted");
  - `open_version` leaves the framework-version refusal to inference (for M3's monitoring);
  - `_model_input.json`'s full key list is not pinned (it needs a Spark fixture).
- **Accepted costs of M-9:** a hand edit of the unhashed registration record's labels, window
  or validation period now passes; a `run.json` moved by hand between run folders goes
  unnoticed.

## 4. Checks run

- **The full suite on the final code, after the last code edit: 1,689 passed, 15 deselected,
  in 25:29** (2026-12-23).
- The 15 slow tests: 15 passed in 16:45 (before the close fixes, which touch none of their
  paths).
- `ruff check src tests synthetic`: clean after the last edit.
- **From a clean folder:** a use case made by `init`, the example config, its own data root:
  the environment check and the notebooks 01 to 07, with a sign-off and `register` between
  them, ran through in about five minutes.
- The docs: 859 relative links and 291 anchors resolve; then a fact check of the rewritten
  component docs and bank guides against the code found 57 wrong or misleading statements,
  each verified and corrected.

## 5. Known limits and open risks

- **A stale `set` entry locks the log until the config file is corrected:** a `revert` cannot
  clear it, because every new entry replays the whole log first. `audit_log.md` says so. An
  entry whose path left `LOGGABLE_SETTINGS` in an upgrade has no remedy at all: a topic for the
  1.0 hardening.
- **Two new warnings have no test of their call site** (`feature_checks_steps_off`,
  `upstream_labels_unchecked`): each builder is tested, the line that calls it is not.
- `set automation_level` still asks for a rerun from EDA, although a level fills nothing.
- A source column named `split`: excluding `source_split` is refused and excluding `split`
  leaves `source_split` a candidate (a clash of names; declined under §1 rule 1).
- EDA and Evaluation order the slices differently (`decision.n` first in EDA; every `top_pct`
  first in Evaluation).
- `dev` fails 4 of 1,374 synthetic check rows (statistical rows at 20,000 clients); the
  canonical dataset passes all. `docs/UPDATES.md` says so.
- **Docs over a cap:** `test_harness.md` 702 lines (reference tables the docstrings point to),
  `training.md` 661; nine decision rows are over 1,600 characters (they hold 6 to 27 lettered
  rules).
- **Facts dropped with no other owner** (git keeps them): Training's timings of selection,
  search and CatBoost's `native` mode, the comparison of the tools' search ranges, the
  optimiser and encoder survey, and five process lessons of `lessons.md`.
- Unverified outside the bank, as before: plotly in the bank's JupyterLab (spike 5), the
  five first-day checks of `bank_move.md`, whether the card's page prints on one sheet.

## 6. Why all this was needed now, and what to change in the workflow

**Verdict.** The audit found no wrong model, score or statistic, and that is not luck: those
are the properties a test, an invariant list and a dedicated reviewer checked at every step.
Everything it did find is a property that nothing checked: size, the truth of the docs, the
stored formats, the second run of a real user, the bank's own flow. **In this repo a property
holds where a script or a test checks it, and drifts where only a rule asks for it.** The rules
were there (§1, §2, §8); the build was faster than anyone could read, so the rules without a
check lost. What follows is my reading of the causes; the figures are measured from git.

### 6.1 What the figures show

| | 11-04 | 11-20 | 12-11 | 12-22 | now |
|---|---|---|---|---|---|
| `src/` lines | 6,634 | 25,949 | 28,802 | 34,482 | 33,376 |
| `tests/` lines | 8,212 | 21,042 | 24,411 | 29,426 | 30,237 |
| `docs/` lines | 8,319 | 13,286 | 14,397 | 17,570 | 11,083 |
| `decisions.md`, KB | 100 | 133 | 88 | 102 | 87 |
| `CLAUDE.md` lines | 464 | 495 | 525 | 534 | 468 |

- The package grew fivefold in seven weeks, 12,000 lines of it in the nine days to 11-20.
  M2.4 added 5,200 lines of code and 2,700 of docs in four days (12-15 to 12-18).
- `decisions.md` was trimmed from 149 KB to 88 KB on 12-11 and was back at 102 KB eleven days
  later. The docs were trimmed on 12-11 and again on 12-18, and on 12-22 a third of their
  lines could still go.
- The rule that declines a check for an unlikely case (§1 rule 1) entered `CLAUDE.md` with the
  commit of 12-18, after nearly all of the 209 check functions and 788 `raise` statements
  were written. "Current state only" (§8) entered on 12-11.

### 6.2 The causes

1. **The build outran the reading.** §1 opens with "every line will be read by a human". At
   64,000 lines of code and tests, 49,000 of them written in seven weeks, that sentence was no
   longer true, and nobody said so. The real gate became the review agents, and each of them
   reads one step's diff.
2. **Every review saw a diff, none saw the whole.** What only shows across steps passed every
   review: stages writing 32 of 40 entries into a log meant for people's decisions, then a
   tidy to clean them up, then a `revert` that releases held features (M-12, M-2); thirteen
   loose ends in hashes and formats (M-8); the module layout (M-11). This audit was the first
   reading of the whole with fresh eyes.
3. **Reviewers could only add.** Three specialists look for a missing check, and "fix or
   justify every finding" makes the fix the cheap answer. Each guard was reasonable; together
   they were M-9. Nothing in the loop ever proposed a deletion.
4. **Nothing ran the way a user in the bank will.** Tests start from fresh fixtures and walk
   the first run once. All three S1 findings sit outside that path: `run` on one config after
   the shared table is saved (M-1), a regression target with a negative mean (EDA-01), the
   Hive catalog (M-3 a). The same holds for the second iteration: decisions that do not carry
   over (M-7), the config traps (M-6).
5. **A promise without a pin.** §7 names "the pinned hashes and stored formats" first, and no
   test pinned a stored format's keys until this audit. The `compat-guardian` compared diffs
   with docs that were themselves wrong.
6. **The docs were written from briefs, not from the code.** They served three readers at
   once (people, the decision record, the next session's memory), `doc-sync` added to them
   after every task, and no step compared a sentence with the code. More than 60 wrong
   statements had built up; the rewrite of this audit then needed 57 more corrections, found
   only because a fact check ran.
7. **Design by question round.** The numbering stands at Q970 and D-144, with up to 27
   lettered rules in one decision. Each answer was right alone. Drop and refit on two levels,
   the stage entries and the views cut now were each approved once, on a default that showed
   no price.
8. **Why now.** Until the move every shape was free to change (D-007 (c)), so nothing forced a
   consolidation; the move is the first date after which a change costs a migration. This
   audit is that consolidation, done once and late.

**Why the audit of November did not find these.** There was one, on 2026-11-22: 83 items,
answered item by item and built on 11-23. Measured against this one:
- **Its scope was two steps of one stage**, Training and Evaluation. EDA, Feature Checks, the
  config, Target Factory, the docs, the tooling and a user's path were not in it, and
  Evaluation's last phase and all of M2.4 (the audit log, the environment, `register`,
  Inference: 7,200 lines of `src/`) were written after it.
- **It asked "what is wrong", not "what can go".** It found wrong numbers and rules that
  dropped signal, and its fixes grew the package from 25,949 to 27,293 lines and the tests by
  2,092. A correctness audit adds; only this one was also asked about over-engineering and
  overdesign (your goals 2 and 3), and it is the first change that left `src/` smaller.
- **It read code against the invariants, not docs against code,** nor a stored format against
  a pin, nor a second run. So causes 4, 5 and 6 were outside what it could see.
- **Its own fixes then went through the same loop** (causes 2 and 3): reviewed diff by diff,
  each answered by more code.

So the two audits do not contradict each other. The first covered about a fifth of today's
code on one axis; most of what this one found is in what was written later or on the axes
the first did not have.

### 6.3 Where I was wrong

- **I added where I should have questioned.** The tidy is the clearest case: a cleanup rule
  for entries that should never have been in the log. A second mechanism that exists to
  contain the first is the signal to stop, and I built it.
- **My defaults leaned towards more.** A default that comes out of a best-practice search is
  the complete variant. I never put a price beside it (lines, fields, stored files, what a
  user must learn) and rarely offered "not now".
- **I reported "done" on tests I had written for the path I had built.** A green suite said
  the first run works on a fresh fixture, and I let it stand for "works".
- **I wrote docs as a record of the conversation** and never checked one against the code
  before this audit's last pass.
- **I did not push back on the pace.** §9 asks for it. I never said that a step's diff was
  more than the review guide's reader could cover, and the guides hid the unread share.
- **In this audit too:** 21 defaults for you to read is the same pattern, several agents
  worked up to their compaction point, and two new warnings have no test at their call site.

### 6.4 Where you were wrong

- **No pause between milestones.** Each stage followed the last within days, and a stage
  closes on your word while the LDS's reading is still to come (D-072 (n)). That buys speed
  and moves the consolidation into one large audit: this one changed 260 files.
- **You kept a review model you no longer had time for.** You read code selectively and no
  tests (your stated preference), which is reasonable, but then the gate has to be scripts and
  whole-component reads, and neither was asked for. 30,000 lines of tests pin the behaviour,
  and a person has read almost none of them.
- **A rule for every incident.** `CLAUDE.md` grew from 464 to 544 lines and `.claude/` from 23
  to 32 files; D-072 alone carries 27 letters. An agent that compacts at 250k applies a body
  of rules of that size unevenly, so each new rule made the others weaker.
- **Every answer had to be recorded, at every level.** A decision row, the component doc, the
  glossary and often `CLAUDE.md` each took a copy; "one owner per fact" lost against the wish
  to see it everywhere. The trims treated the outflow, not the inflow.
- **You accepted the complete default.** The question format let you, but as far as the
  answer records show the mechanisms cut now were each approved by you, and "what does this
  cost to keep" was not asked.
- **The bank-side checks stayed open** (the Hive catalog, plotly in JupyterLab, the first
  day). Only you can run them, and a wrong assumption there costs more than any finding here.

### 6.5 What to change (all eight adopted by the EDS on 2026-12-23, Q971)

Where each lives now: 1 and 2 in the `holistic-review` skill ("At a major step's close") and
`tests/clean_folder_run.py`; 3 in `CLAUDE.md` §1 step 1, rule 13 and §9; 4 in §1 step 3 and
the agents `code-reviewer` and `silent-failure-hunter`, with `simplicity-review` on the whole
diff; 5 in §8, the `doc-sync` skill and `.claude/scripts/check_docs.py`; 6 in §2 and the
`compat-guardian`; 7 in §8 (`CLAUDE.md` at most 480 lines, checked by the script) and
`/revise-claude-md`; 8 in rule 13. On 3 the EDS's note holds: the price informs, it rarely
decides against a good change.

1. **A close check at every stage, in place of one audit at the end.** After a major step, one
   fresh agent per touched component reads the whole component, not the diff, against its doc
   and answers three questions: what can go, which sentence of the doc is wrong, what breaks
   on a second run. Removes causes 2 and 3.
2. **The clean-folder run becomes the close gate.** `init`, the example config, every
   notebook, sign-off, `register`, Inference (about five minutes; this audit's script is in
   the session's scratch folder and would move into the repo),
   then the second pass: `run` again on one config, and a second use case on the same saved
   table. Removes cause 4.
3. **A budget in every plan, a price on every question.** A major step's plan states the
   expected net lines, new config fields, stored files and public functions; the report gives
   the actual, and well above the plan stops for you. A question that adds a mechanism names
   its price and has "not now" among its options. Removes cause 7 and my second point.
4. **Every review also subtracts.** Each reviewer marks a finding "likely in practice: yes or
   no" (a "no" is declined under §1 rule 1 without a fix) and returns up to three things to
   delete. `simplicity-review` runs on the major step's whole diff, delegated code included.
5. **Docs after the code, checked by a script.** Levels 2 and 3 of a component doc are written
   once, at the major step's end, by an agent that reads the code. A script checks that every
   config path, function, file and constant a doc names exists, and that the caps hold; it
   runs with the link check. Removes cause 6.
6. **A new stored file or key gets its pin in `tests/test_stored_formats.py` in the same
   step**, and the `compat-guardian` checks the pin, not the doc. Removes cause 5.
7. **Fewer rules.** A cap on `CLAUDE.md` (about 450 lines) with one rule out for each rule in;
   a decision row only for a choice between options, never for mechanics.
8. **The unread share in every review guide**: "lines changed, lines a person was pointed
   to". It makes cause 1 visible, so slowing down or trusting the scripts becomes a choice.

**What to keep as it is:** the §4 invariants with their auditor, the statistics checked
against scikit-learn and scipy, the synthetic data with planted traps, and tests first on
correctness. They are why this audit could say "sound".
