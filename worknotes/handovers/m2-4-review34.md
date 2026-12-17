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
The closing report of the fix round was given to the EDS on 2026-12-17. The EDS then sent three
remarks (verbatim with outcomes at the end of `m2_4_bank_build/answers.md`):
- **Done, docs only, no test needed:** `docs/guides/getting_started.md` §2 (two ways to start a
  use case, both optional: `init` into a folder of its own, or in place in the branch) and
  `docs/guides/bank_move.md` (§1 what to change before anything, §2 what to look at stage by
  stage on the first use case, §3 what is off its path, §4 what to feed back). Links to the
  renamed sections fixed in `bank_build_faq.md`, `components/environment.md`, `docs/README.md`.
- **Open, nothing built:** the EDS finds a never-tidied audit log too strict: a user would delete
  the decisions folder and lose the decisions. Agreed in chat, proposed as three questions:
  - **Q908** `decide --tidy` (`tidy_log`): saves the whole log as one file beside it, then
    rewrites the folder to the entries in force, each keeping its number. In force: decisions no
    revert undid; each finding's latest flag and the latest Feature Checks run entry; the
    Training, Evaluation and sign-off entries of every run still on disk or registered; every
    register entry. Price: `read_entries` no longer demands numbers 1..n (a lost entry file is
    no longer caught), `effective_entries` goes by number instead of position, a new entry takes
    the last number plus one. Run numbers then start again above the highest run kept. Default:
    build it.
  - **Q909** the registered version's `decisions.json` holds only the entries in force for the
    registered run, with the working log's numbers (same function, the working log untouched).
    Default: yes.
  - **Q910** the tidy drops the Evaluation entries of deleted runs, so a later card no longer
    says the validation period moved (`validation_period_moved`,
    `evaluation/records/card.py`); the saved full log still holds them. Default: drop them.
  Why not a fresh log numbered from 1: entry numbers are stored in `run.json`
  (`replayed_to`), the reports, the sign-off gate and `registration.json` (`log_entries`), so a
  renumbered log leaves every run on disk pointing at the wrong entries.
- Still to mention if not acted on: the EDS's scratch cell in notebook 05 (signs off r007,
  reason "Test") should go before the commit; `LEVEL_DEFAULTS` still carries
  `training.max_iter`.
- Standing: the commit, `/bank-zip` and deleting `worknotes/m2_4_bank_build/` only on the EDS's
  word; never edit `legacy/`; no bank names anywhere; nothing for two events of one second.
