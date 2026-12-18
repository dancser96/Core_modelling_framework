# Handover: m2-4-review34 (M2.4: the fix round of the EDS's review of steps 3 and 4)
_Checkpoint written 2026-12-17, fourth of the round, the round's last. Resume with `/resume m2-4-review34`._

## State
The EDS committed steps 3 and 4 as `8cc4cbf` ("M2.4 pre-review"); the working tree is this fix
round only, uncommitted. The EDS reviewed from `worknotes/m2_4_bank_build/review_3_4.md` in two
remark rounds on 2026-12-17; both are verbatim, with outcomes, at the end of
`worknotes/m2_4_bank_build/answers.md`. The EDS's word: "Proceed with all changes as proposed
or directed, except for the still open few points". Ultracode is off.

**Every agent of the round has reported; none is running.** The code and the docs are in their
final state for the round. What was built is one table: `review_3_4.md` §0 ("After the
review"), and the log entry "2026-12-17 — The EDS's review of steps 3 and 4: the fix round".

## Verified so far (output seen after the last edit of each file)
- Builders' non-Spark runs after their review fixes: inference 30 passed; gate and audit log
  82 passed; check 5 passed; card 17 passed; init 23 passed (main thread).
- `ruff check .`: one error only, the EDS's own scratch cell in `notebooks/05_evaluation.ipynb`
  (cell 34, `sign_off(cfg, ENTITY, env, "r007", reason="Test")`); `ruff format --check src
  tests`: clean. The package imports.
- Both doc writers' diffs read in full by the main thread; three stale lines outside their
  files fixed (`docs/components/environment.md` staging name, `docs/roadmap.md` row 7, four
  round numbers in test docstrings of `tests/test_reporting.py` and
  `tests/test_target_factory.py`).

## Tests of the round: done
- The full suite once: 1,623 passed, none failed (31 minutes, 15 slow deselected), on the state
  before the same-second removal below.
- After the removal: `tests/test_inference_batch.py tests/test_inference.py tests/test_cli.py
  tests/test_code_rules.py`: 31 passed. Nothing is running.

## After the EDS's third word on same-second events (2026-12-17)
The EDS: "This is the third time I'm telling you how unlikely that two registrations (or any
events) would happen in the same time, how much code did you write just to provide for that?"
Taken out of `inference/batch.py` on the main thread, **while the suite was running** (so the
suite's result does not cover these edits): the per-call staging token (`_staging_name`,
`import secrets`; staging is `_staging-<batch id>` again), `find_batch`'s refusal of several
batches of one time, the tie comment, the same-second wording of the taken-name message (now
"<target> exists; this call published nothing"); in `tests/test_inference_batch.py` the
staging-name test removed and the publish-twice test renamed
`test_a_published_batch_is_never_overwritten`. Docs follow (`inference.md`,
`environment.md`, `review_3_4.md` §0, the log). It was about 25 source lines, one 10-line test
and about 10 doc lines, added on a reviewer's "blocking" finding against the EDS's word.
Memory saved: `feedback_no_same_second_provisions.md`. `ruff check` clean on both files.

## Next
The audit log's tidy (the EDS: "Q908 to Q910 default, build it") is built, documented and
tested; the report was given to the EDS on 2026-12-17. Nothing of it is committed: the EDS
committed `f4cf922` "M2.4 post-review" before it, and left `.claude/commands/bank-zip.md` out.
- **What holds:** `tidy_log(cfg, entity, env)` in `runs.py` (`decide --tidy`) saves the whole
  log as `decisions_before_tidy_<UTC time>.json` beside the folder and removes the stage-written
  entries no longer needed; `entries_in_force(entries, runs, signatures)` in `config/replay.py`
  is the rule; `register` writes `export_log(entries_in_force(entries, {run},
  {signing.signature}))`. Entry numbers are kept, so logs may have gaps (`read_entries`,
  `replay`, `effective_entries`, `_revert_fields`, `update_reason`, `_check_excludable`,
  `resolve_config(upto=)` go by number).
- **Two points differ from the questions, both told to the EDS:** every decision and revert
  stays (the code review's blocking finding); Feature Checks run entries stay when they carry a
  compared period no kept one has (§4.4).
- **Tests after the last edit:** `tests/test_register.py` 24 passed; register, runs, audit log,
  command-line, decisions and ledger tests 173 passed (with the one test fixed); full suite
  before the fix round 1,628 passed; `ruff check .` and `ruff format --check src tests` clean.
- **Accepted, told to the EDS:** a lost entry file is no longer caught; a new entry reuses a
  number when the tidy dropped the log's last entries; a deleted run's validation period is no
  longer counted on a later card.
- **Waiting for the EDS:** the commit of the tidy, `/bank-zip`, deleting
  `worknotes/m2_4_bank_build/`. `LEVEL_DEFAULTS` still carries `training.max_iter` (mentioned).
- Standing: never edit `legacy/`; no bank names anywhere; nothing for two events of one second.
