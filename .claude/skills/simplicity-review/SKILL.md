---
name: simplicity-review
description: Review a code diff or new code against this repo's code-light rules (CLAUDE.md §1) before presenting it to the user. Use on every minor step's diff of Python code (src/, tests/, notebooks) that the main thread wrote itself (delegated pieces go to the code-reviewer), on a small prompt only as CLAUDE.md §1 → Task sizes says, when the user asks "is this simple enough", "review this", "can this be smaller", or whenever a change feels large, abstract or clever.
---

# Simplicity review

The user reviews every line. Code that is hard to read wastes their time and becomes the
unmaintainable pipeline this repo exists to prevent. Review as if you were the reviewer, not the
author.

## Steps

1. Start with `git status --porcelain`, read the untracked files in scope
   in full, then `git diff HEAD`, and read the code you wrote top to bottom. On a minor step a
   delegated piece is not reviewed here (`delegation` §6). At a major step's end the review runs
   once more on the whole diff, delegated code included, with one question: what can go across
   the pieces (two checks of one thing, a helper per piece for one job, an option no piece sets).
2. Check it against `CLAUDE.md` §1 rules 1–13 and the checklist below. For each finding, record:
   file:line, rule, and the concrete simpler alternative.
3. Classify each finding as **blocking** (violates a rule) or **suggestion** (taste). Fix the
   blocking ones, or justify each explicitly to the user.
4. Set no numeric target. A line or word count rewards cosmetic cuts over real simplification:
   remove genuine redundancy and report what was found, never a percentage. Lean code is written
   the first time, so a builder's brief asks for the smallest readable code up front.

## Checklist

What to look for beyond the wording of §1:

- [ ] **Library first.** Is anything hand-rolled that pandas / PySpark / sklearn already does?
- [ ] **One job each.** Any function mixing IO, computation and reporting?
- [ ] **Duplication vs abstraction.** Copy-paste twice is fine. Abstracting after one use is not.
- [ ] **Notebooks.** Any function definitions or logic in the framework's notebooks? Move them to
      the package. Does any production path depend on notebook code?
- [ ] **Generality.** Any binary-only assumption leaking into shared shapes (column names, schemas)?
      Conversely, any generic machinery built for a single task?

## Output format

```
Simplicity review — <n> blocking, <m> suggestions
BLOCKING
- src/…/x.py:42 — rule — simpler alternative
SUGGESTIONS
- …
Verdict: ready / needs changes
```
