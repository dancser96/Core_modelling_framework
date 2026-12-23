# Handover: audit (the full audit before the move into the bank)
_Written: 2026-12-23 · branch: main · last commit: b8d470d · **the audit is closed**_

## State
- **Closed on the EDS's word (2026-12-23).** Every go item of the audit is built, reviewed and
  checked; the eight workflow changes (Q971) are in `CLAUDE.md`, the review agents and the
  skills; M2.4 is closed at version 0.8.0.
- **Nothing is committed.** The EDS commits (Q969). The working tree holds the whole audit.
- **Records that stay:** `worknotes/audit/review_guide.md` (what was built, what to read
  first, section 6: why the audit found what it found) and `worknotes/audit/answers.md`
  (Q942 to Q974, word for word). Both go on the EDS's word.
- **Deleted at the close (Q973), never committed:** the plan, the findings, the builders'
  notes and the design note of the audit log. What they held that stays true is in the owner
  docs, in `docs/roadmap.md` → Backlog ("Kept against the audit of 2026-12-22") and in
  `docs/context/lessons.md` → Build-process lessons.

## Last checks (each run after the last edit it covers)
- Full suite: 1689 passed, 15 deselected (before round 3; rounds 3 and 4 changed no package
  code: one test docstring, `tests/clean_folder_run.py`, docs and the `.claude/` files).
- `python tests/clean_folder_run.py`: exit 0 in 478 s.
- `python .claude/scripts/check_docs.py`: 0 hits, 117 known, 0 stale.
- `ruff check .`: clean.

## Open, for whoever resumes
- Before the first zip: `pytest -m slow`, the first-day checks and spike 5 travel with it.
- `training.md` (663 lines) and `test_harness.md` (702) are over the 600-line cap and listed
  in `.claude/scripts/check_docs_known.txt`; an edit to either fails the check until the
  entry's count is updated or the doc is cut.
- The next question number is Q975 (`worknotes/README.md` holds the highest).
- No agent and no background job is running.
