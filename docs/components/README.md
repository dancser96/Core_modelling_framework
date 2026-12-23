# Components

One doc per component or versioned artifact. Each describes the **current state** and the **Phase 2
target**, and is updated in the same change as the code (`CLAUDE.md` §8). Which doc belongs to which
stage, and the order to read the docs in: [`docs/README.md`](../README.md). Status values:
`docs/UPDATES.md`.

## Index

[audit_log](audit_log.md) · [config](config.md) · [dataset](dataset.md) ·
[environment](environment.md) ·
[eda](eda.md) · [evaluation](evaluation.md) · [feature_checks](feature_checks.md) ·
[feature_ledger](feature_ledger.md) · [inference](inference.md) · [lifecycle](lifecycle.md) ·
[llm_assist](llm_assist.md) · [model_bundle](model_bundle.md) · [monitoring](monitoring.md) ·
[reporting](reporting.md) ·
[run_modes](run_modes.md) · [target_factory](target_factory.md) · [test_harness](test_harness.md) ·
[training](training.md)

## Template for a new component doc

Use the **new-component** skill. When to create a new doc at all: `CLAUDE.md` §8. A new, renamed or
deleted component doc also updates the stage map in `docs/README.md`.

Every component doc reads **top-down in three levels**, so a reader can stop early and still know
most of it (D-072):
- **Level 1: Summary**, at most 40 lines. It gives the key things, roughly two thirds of what
  there is to know.
- **Level 2: How it fits together**, at most 120 lines. With Level 1 it gives 80% of what there
  is to know. It covers the main relationships and connections:
  - what drives what, and how the parts depend on each other;
  - how one run flows;
  - the function structure in brief;
  - how it is checked.
- **Level 3: Details**, the rest. Every number, rule and requirement, the code map, the
  interface and the maths, in Level 2's order.

**Size and what stays out.** A doc is at most about 600 lines; one that needs more holds a
second component and is split. The caps are absolute, so a longer doc does not earn a longer
summary.
- **A rule is stated once**, in its area section or as a requirement, never in both; the other
  place links to it.
- **The interface is the public functions, the CLI and a link to the config section**, one
  line each. Private functions are in the code, where their docstrings own them; the code map
  names each module's one job and its main functions, without signatures.
- **No list of tests.** "How it is checked" names the kinds of check and the test files.
- **No measurement tables or simulation studies inside the rules.** A rule gives its constant
  and one sentence of why; the measurement behind it is one line with its date.
- **No milestone tags and no build history**: the status line is the state and a date
  (`CLAUDE.md` §8, "Current state only").

**No flowcharts or ASCII diagrams**, because they don't wrap on small screens. Use a numbered list
for a flow, nested bullets for a tree and a narrow table for a mapping. History stays out: it
belongs in `docs/UPDATES.md` and `docs/decisions.md`. `environment.md` is the worked example.

```markdown
# <Component>
**Status:** legacy-only | designing | stub | built | tested | blocked · **Legacy:** <files or "none">
**Related:** <links to the docs this depends on and that depend on it> · D-nnn · OD-nn

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
At most 40 lines. What it does and why it is a standalone unit, what goes in and what comes
out, who uses it, the key numbers, how to run it.

## Level 2: How it fits together
At most 120 lines. One ### per area:
- the main relationships (what drives what, how the parts depend on each other);
- how one run flows (a numbered list);
- the function structure in brief (folders, main functions);
- how it is checked.

## Level 3: Details
### Requirements and design constraints
Numbered, testable requirements; invariants (CLAUDE.md §4), task-agnostic shapes, simplicity notes.
A rule that an area section states is linked from here, not repeated.

### <One section per area, in Level 2's order>
The details: every number and rule.

### Code map
Each module's one job and main functions, without signatures (nested bullets, not a tree
drawing), the call flow of one run, and a reading order for review. For a design: the planned
layout.

### Interface
The public functions (one line each, as `docs/architecture.md` lists them), the CLI and a link
to the config section.

### Lessons from the crunch
Links to docs/context/lessons.md entries (T#).

## Open questions
Component-only questions here; cross-cutting ones as OD rows in docs/roadmap.md.
```
