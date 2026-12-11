# Handover: m2-3-review
_Written: 2026-12-10 · branch: main · last commit: `294976a` "Training and Evaluation final
phase 1 code" (everything below is uncommitted on top of it)_

## Goal
M2.3 (Training and Evaluation) is closed by the EDS at 0.6.0. This chat ended with two clean-ups
on the EDS's word: the stage's working notes merged into the docs and deleted, and the docs cut
to the current state (Q767–Q788, all answered and applied).

## State (done, uncommitted; nothing is running)
- The stage's notes merged into the owner docs and `worknotes/m2_3_modelling/` deleted with five
  handovers (git keeps them at `294976a`).
- The docs cut to the current state: `docs/UPDATES.md` 61 → 15 KB (status rows of one or two
  sentences, a weekly log), `docs/roadmap.md` 42 → 37 KB, `CLAUDE.md` 40 → 37 KB,
  `docs/decisions.md` 149 → 88 KB (71 rows and every cited letter kept), `docs/glossary.md`
  47 → 40 KB, `worknotes/log.md` pruned to 7 working days, five memory notes deleted.
- The guidelines: `CLAUDE.md` §8 → "Current state only", D-072 (w), two lines in the `doc-sync`
  skill, and the command `/trim-docs` (`.claude/commands/trim-docs.md`, with the sizes above as
  its baseline).
- One code edit: the selection docstring in `src/core_modelling/config/schema.py` names four
  rules (`ruff check` passes).

## Next steps
1. **Re-date the Phase 2 plan** in `docs/roadmap.md` (the EDS, 2026-12-10: the next session's
   work). M2.3 closed on 12-10 against a plan of 11-24 and M2.4 has not started. Stale spots left
   for it: the stages table's intro (the fortnight 11-23 – 12-06), the depth table's feature
   store row ("learn session"), OD-08 ("by 11-06"), the Chief DS topic "M2.3 – M3 moved by a
   week". The learn-sessions topic "scheduling" is now only in `docs/components/inference.md`.
2. Delete this handover when the chat ends.

## Left for the EDS (found, not changed)
- D-003 (b) caps a step at 300–400 changed lines; `CLAUDE.md` §1 rule 13 and D-072 (a) set no cap.
- D-100 (a) lists seven `FAMILIES` functions; `components/model_bundle.md` lists nine.
- D-132 (2) says key features differ by automation level; the table in `components/config.md` →
  Decision points marks them "same".
- The decision log's preamble still says "the LDS reads these in full"; `CLAUDE.md` §9 says the
  LDS reads the design and the important parts of the code.
- "Stratum" is used for the variable in Evaluation and EDA and for a level in
  `components/config.md`; the glossary defines it as the variable.
- Six memory notes repeat repo rules in part and each hold one rule the repo lacks (user role,
  Fable budget, subagents run no Spark, context by size, no policing, Mac sleep).

## Gotchas
- `tests/test_code_rules.py::test_notebooks_are_committed_without_outputs` fails: notebooks 04
  and 05 hold outputs. Clear them before the next commit.
- `worknotes/sync.md` line 89 still names the deleted review guides; the sync page is edited
  only on `/brief` or the EDS's word.
- The decision rows and glossary entries were rewritten by doc-writers; the main thread read
  D-007, D-030, D-049, D-064, D-072, D-135, D-139, D-140, D-141 and the glossary's new and
  most-changed entries in full, and checked the rest mechanically (IDs, letters, numbers).
