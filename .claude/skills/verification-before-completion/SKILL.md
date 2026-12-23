---
name: verification-before-completion
description: Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output before making any success claims; evidence before assertions always
---

# Verification Before Completion

The rule is `CLAUDE.md` §9: nothing is done, fixed or passing without output from a command run
after the last edit. The EDS acts on such a claim without re-running anything, so a claim made
without evidence is passed on as fact. This skill is the procedure.

## The evidence, by task size

Sizes are those of `CLAUDE.md` §1 → Task sizes.

- **Small prompt or minor step:** a run, after the last edit, of the tests of the touched modules
  and of `ruff check` on the touched files. A minor step adds the reviews of `CLAUDE.md` §1 step 3.
- **Major step or multi-module build:** the full suite once, on the main thread in the background
  (D-072 (m)), and the specialised subagents of §1 step 3 on the whole diff.
- **A subagent's result:** its report is a claim. The evidence is the diff, read by whom
  `delegation` §6 names, and the tests of its files run again.

## Before a claim

1. Identify the command that proves the claim.
2. Run the whole command after the last edit.
3. Read the full output: the exit code and the failure count.
4. If the output confirms the claim, state the claim with the evidence. If not, state the actual
   status with the evidence.

## What counts

| Claim | Requires | Not sufficient |
|---|---|---|
| Tests pass | Test output from after the last edit: 0 failures | An earlier run, "should pass" |
| Lint clean | `ruff check` output on the touched files: 0 errors | A partial check |
| Bug fixed | The original symptom, tested: gone | The code changed |
| Regression test works | It fails without the fix and passes with it | It passes once |
| A subagent finished | The diff read (`delegation` §6), its tests run again | Its report says "success" |
| Requirements met | The plan's items checked one by one | The tests pass |
| A stage runs | The stage run on the synthetic data, its artifacts read | The unit tests pass |

## When to apply

Before any statement that work is complete, correct or passing, however it is worded: in a report
to the EDS, before a commit, when moving to the next step or delegating, and when passing on a
subagent's result.
