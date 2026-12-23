---
name: doc-sync
description: Bring the repo documentation in line with the code and decisions at the end of a task, applying its trigger table (which doc a kind of change touches), the rules for creating, renaming or deleting a doc, and CLAUDE.md §8 (one owner per fact, current state only, style). Use this at the end of every task that changed code, config, dependencies, decisions or open questions, when the user says "update the docs", "sync docs", "wrap up", or before committing.
---

# Doc sync

The docs are how work continues across machines and sessions; chat history is lost. Stale docs are
worse than none. `CLAUDE.md` §8 holds the rules every session needs (one owner per fact, current
state only, small prompts, references, style). This skill owns the two tables §8 points to: which
doc a kind of change touches, and how a doc is created, renamed or deleted. Which doc owns what:
`docs/README.md` §1.

## Steps

1. **List what changed:** `git status`, `git diff --stat`, plus the conversation's decisions,
   answered questions and new open questions.
2. **Apply the matching triggers** of the table below. Beyond it:
   - a decision row follows the rules in the header of `docs/decisions.md`;
   - an answered OD row becomes a D-row and is deleted;
   - `docs/UPDATES.md` sets the size of a status row and of a log entry in its header.
3. **One owner per fact.** If the same fact now appears in two docs, keep it in its owner
   (`docs/README.md` §1) and replace the copy with a link.
4. **Cross-links.** Every component doc you touched has a correct **Related** line. Every new doc is
   registered in its index and linked both ways. After a rename or delete, `grep -rn "<old name>"`
   over `*.md` and fix every hit. Relative links must resolve.
5. **Style** as `CLAUDE.md` §8 says. Mark unverified claims as unverified.
6. **Check by script:** `python .claude/scripts/check_docs.py` (links and anchors, the paths,
   functions and config fields a doc cites, the size caps of the component docs and of
   `CLAUDE.md`). Fix every hit. A false hit goes into `check_docs_known.txt` beside it, under the
   comment that says why; a doc over its cap is cut, not listed.
7. **Worknotes.** Add to `worknotes/log.md` as `worknotes/README.md` → "Writing `log.md`" says,
   for every turn that settled something or produced a finding. Don't touch `worknotes/sync.md`:
   only `/brief` or the EDS's request refreshes it (D-072 (h)).
8. **Report** the doc files touched, one line each on what changed.

A small prompt syncs the owner doc of each changed fact and the log; the secondary docs wait for
the major step's end (`CLAUDE.md` §8, "Small prompt, small diff").

**Inside a major step** the plan and a component doc's Level 1 carry the design. Levels 2 and 3
are written once, at the step's end, by a `doc-writer` that reads the code as built, never from
the briefs: a doc written from a brief describes what was asked for, not what the code does.

## Update triggers

| Trigger | Update |
|---|---|
| A turn that settled something or produced a finding | Append to `worknotes/log.md`, clear and short. The log keeps the last 7 working days; `/brief` deletes older entries (git keeps them) |
| `/brief`, or the EDS asks | Refresh `worknotes/sync.md` (rules: `worknotes/README.md` → "Writing `sync.md` for the LDS"); never otherwise (D-072 (h)) |
| A component's behaviour, interface or design changes | `docs/components/<component>.md` (Status, requirements, Interface, Open questions) |
| A config field is added, changed or removed | `docs/components/config.md` + both templates in `conf/base/` (the short one and the reference, in the same change, D-043 (e)) + the examples there; §2 procedure if breaking |
| An artifact format changes (card, manifest, scores, ledger, registry, monitoring tables) | The owning component doc + its pin in `tests/test_stored_formats.py` in the same step + the §2 procedure; run compat-guardian |
| A public function is added or changed | `docs/architecture.md` → Public API |
| A decision is made (pattern, dependency, lifecycle, naming) | `docs/decisions.md`: extend the set row it is heavily adjacent to, else a new row in the high-impact or the low-impact table; a superseding decision replaces the original row in place (same ID; no superseded rows are kept); the log holds every active decision in as few rows as reasonable. `docs/architecture.md` if structure changes |
| A question is opened, answered or parked | `docs/roadmap.md` → Open decisions (add, update or delete the OD row, in the short-term or medium-term table); component-only questions go in that doc's Open questions |
| Work item started / finished / blocked | `docs/UPDATES.md` status table (and the week's entry in its log if major); milestone/backlog in `docs/roadmap.md` |
| A new term, or a term changes meaning | `docs/glossary.md` first, then use it consistently |
| A new bug class, trap or chart-design lesson | `docs/context/lessons.md` (next T-number); chart rules in `docs/components/reporting.md` |
| An environment fact changes (versions, bank behaviour) | `docs/context/environment.md` + `requirements.txt` |
| A doc is added, renamed or deleted | `docs/README.md` (reading order and/or stage → component map) + `docs/components/README.md` index |
| A new component | New doc from the template via **new-component** + components index + stage map in `docs/README.md` + UPDATES row + roadmap backlog |
| A new skill, agent, command or hook | `docs/guides/skills_and_agents.md`; `CLAUDE.md` §10 when it refers to it |
| A rule in `CLAUDE.md` changes | The agents and skills that cite its section. They point to the section by number and restate nothing, so only the detail they add needs checking |
| Scope, goals, priorities or roles change | `docs/context/project.md` (+ `docs/roadmap.md` if phasing changes) |

## A new doc

Only when the content has a reader and a lifecycle no existing doc owns:
- a new component or versioned artifact → `docs/components/<name>.md` from the template;
- a how-to people will follow, or a closed stage's questions and answers → `docs/guides/<name>.md`;
- a cross-cutting design topic that three or more components depend on → a component-style doc,
  linked from `docs/architecture.md`.

Otherwise extend the owning doc. **Never** create per-task summaries, research notes, meeting notes or
copies of a decision: those go to `worknotes/log.md`, `docs/decisions.md` or the owning doc.

How to create, rename or delete one:
- Start with a verdict or status line and a **Related** line.
- Link both ways: the new doc links what it depends on, and the docs that rely on it link back.
- Register it: `docs/README.md` (reading order or stage map), `docs/components/README.md` for
  component docs, the table of `docs/README.md` §1 if it's a new kind of doc.
- When renaming or deleting, grep for every reference and fix them in the same change.

## Don't

- Don't document code that doesn't exist yet as if it did (use "planned" / "designing").
