---
name: systematic-debugging
description: Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes
---

# Systematic Debugging

The rule is `CLAUDE.md` §9: a bug gets its root cause before a fix. A fix aimed at a symptom hides
the cause, and the bug comes back somewhere else. This skill is the procedure. It applies to a test
failure, a wrong number in a report, a Spark or environment error and a slow run alike, and most of
all when a quick fix looks obvious or an earlier fix did not hold.

## 1. Find the root cause

Propose a fix only after this phase.

1. **Read the whole error.** The full stack trace, the warnings above it, the line numbers and
   paths.
2. **Check `docs/context/lessons.md`.** Many PySpark, numpy, FLAML and HDFS failures are known
   traps with a known fix.
3. **Reproduce it** with the smallest command: one test (`pytest tests/test_x.py -k name`), one
   stage on the synthetic data. If it does not reproduce, gather more data; do not guess.
4. **Check what changed**: `git diff`, the config, the pinned versions, the environment file.
5. **Find the stage where it breaks.** A run crosses several boundaries: config load, the
   environment adapter, the Spark read, the dataset, the frame handed to the engine, the artifact
   written. Look at what enters and what leaves each one (row counts, columns, dtypes, nulls)
   until one boundary shows good input and bad output. Investigate that stage only.
6. **Trace a bad value back to its origin** when the error is deep in the call stack:
   `root-cause-tracing.md` in this folder.

## 2. Compare with what works

- Find similar code in the repo that works, and list every difference, however small.
- When following a pattern or a legacy reference, read it in full before applying it.
- List what the failing code assumes: config fields, environment, the grain of its input.

## 3. One hypothesis at a time

- State it: "X is the cause because Y".
- Test it with the smallest change, one variable at a time.
- If it fails, form a new hypothesis. Do not stack a second change on the first.
- When you do not understand something, say so instead of guessing.

## 4. Fix

1. **Write the failing test first**: the smallest reproduction, on real small data or local Spark
   rather than mocks (`tests/README.md`).
2. **Fix the cause with one change.** No clean-up or refactoring alongside it.
3. **Verify** with the `verification-before-completion` skill: the new test passes, it failed
   without the fix, and the tests of the touched modules still pass.
4. **Validate at the boundary** (config load, the data contract) when the cause was bad input
   (`CLAUDE.md` §1 rule 8). Do not scatter checks through every layer.
5. **After three failed fixes, stop** and question the design with the EDS. Each fix exposing a
   new problem somewhere else is the sign of a design problem, not of a fourth hypothesis.

## Who does what

- A `builder` that cannot make a test pass in two attempts stops and reports; it never weakens the
  test.
- A fix for a reviewer's finding goes back to the builder that wrote the code, unless it is a
  single edit (`delegation` §6).
- Spark and slow reproductions run on the main thread.

## When there is no root cause

If the investigation shows the issue is environmental, timing-dependent or external, write down
what was checked and handle it where it surfaces, with a clear error message. Before settling on
this, check that every step of phase 1 was done.

## Afterwards

A new bug class or environment trap goes into `docs/context/lessons.md` with the next T-number
(`CLAUDE.md` §8).
