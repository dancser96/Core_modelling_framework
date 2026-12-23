---
name: holistic-review
description: Cross-component review of a proposed design or change against the project's goals, architecture, every component doc and the decision log — catches tunnel vision, knock-on effects on other stages, contradictions between docs, and gaps. Use at every major step (new component, config section, public API, dependency, or anything the user calls a significant redesign or extension), before finalising a plan that touches more than one stage, and whenever the user says "holistic review", "big picture", "what else does this affect" or "are we tunnelling".
---

# Holistic review

This project's failure mode is tunnel vision: extending one component (or porting legacy code) while
the whole drifts away from the goals. A change can be clean locally and still break another stage,
contradict a decision, or miss the point of the project. This review looks across everything. Run it
before the plan is written, and again before a big step is called done. At the end of a major step
it runs in a fresh context, on the whole run (D-072 (j)), after the component reads of the last
section.

## Inputs

Read these in order. Skim what is clearly unaffected; read closely what is affected.
1. `docs/context/project.md`: does the change move us along the "where we start → where we want to
   reach" table, or against it?
2. `docs/roadmap.md`: the phase, depth targets, and the open decisions this touches.
3. `docs/architecture.md`: stage order, tiers, config, time model, package layout.
4. Level 1 and the **Related** line of **every** `docs/components/*.md`; Level 2 or the whole doc
   only for the affected ones. All of them in full do not fit in a context window.
5. `docs/decisions.md`: settled decisions. Don't re-litigate them; flag real conflicts.
6. `docs/glossary.md`: are terms used consistently?
7. The change itself: the proposal text or `git diff`.

## Questions to answer

1. **Goals.** Which from → to rows does this advance? Does it work against any (speed,
   reproducibility, maintainability, generality, guidance, overview)?
2. **Knock-on effects.** Walk the stage chain (Target Factory → EDA → Feature Checks → Training →
   Evaluation → register → promote → deploy → Inference → Monitoring) and the cross-cutting pieces
   (config, dataset/splits, feature ledger, reporting, environment adapter, run modes, synthetic
   data). For each, say affected or not, and how.
3. **Shapes.** Does it bake in binary, single-period, single-entity, single-source or retail
   assumptions? Does it change a config schema, an artifact format or a public function? If so,
   apply `CLAUDE.md` §2 and run compat-guardian.
4. **Invariants.** Is any `CLAUDE.md` §4 invariant touched? If so, run ml-correctness-auditor.
5. **Consistency.** Do docs contradict each other or a decision? Is any term used in two senses?
6. **Gaps.** What does this make necessary that nobody has planned (tests, docs, migrations,
   synthetic-data features, report views, notebook guidance)?
7. **Simpler alternative.** Is there a smaller change that gets most of the value?

## Output

```
Holistic review — <change in one line>
Goals: advances <rows>; works against <rows or none>
Knock-on effects:
- <stage/component> — <effect> — <needed action>
Shape / compatibility risks: …
Invariants touched: …
Contradictions: <doc A vs doc B, or vs D-nnn>
Gaps: …
Simpler alternative: …
Verdict: proceed | proceed with changes (<list>) | rethink
```

Record agreed outcomes in `docs/decisions.md` and the affected docs, and add new open questions as
OD rows in `docs/roadmap.md`. Don't write a separate review document.

## At a major step's close: the component reads

Every review during the build reads a diff, so what only shows across steps passes them all: a
second mechanism that contains the first, checks that repeat each other, a doc that describes
an earlier state. At the close, before the review guide:

1. **The clean-folder run** (`python tests/clean_folder_run.py`, on the main thread, about eight
   minutes): a use case made by `init` through every notebook to a scored batch, then the rerun
   and a second use case on the saved model input.
2. **One fresh `code-reviewer` per component the step touched**, all in one message. Its brief
   names the component's package folder and its doc, and says: read the whole component, not
   the diff. A component whose code and doc pass about 10,000 lines is split in two. It answers
   three questions, each with `path:line`:
   - **What can go?** A check on the package's own callers, an option nobody sets, a mechanism
     that exists to contain another one.
   - **Which sentence of the doc is wrong?** Compared with the code as it stands.
   - **What breaks on a second run?** The rerun, a second use case on the same saved data, a
     decision changed after a run, an upgrade.
3. The main thread fixes or justifies each answer as any finding (`CLAUDE.md` §1 step 3), and
   the review guide names what was declined.
