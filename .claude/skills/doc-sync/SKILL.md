---
name: doc-sync
description: Bring the repo documentation in line with the code and decisions at the end of a task, applying the update rules in CLAUDE.md §8 (owner docs, update triggers, creation rules, cross-links, the committed worknotes). Use this at the end of every task that changed code, config, dependencies, decisions or open questions, when the user says "update the docs", "sync docs", "wrap up", or before committing.
---

# Doc sync

The docs are how work continues across machines and sessions; chat history is lost. Stale docs are
worse than none. Docs describe the **current state**. History goes to the `docs/UPDATES.md` log and
to `docs/decisions.md`. The rules live in `CLAUDE.md` §8 (doc map, update triggers, when to create
a doc); this skill applies them.

**Small prompt, small diff** (`CLAUDE.md` §8). After a remark round, a question round or a rename,
sync the owner doc of each changed fact and `worknotes/log.md`, little else. The secondary docs
(UPDATES status, architecture inventory, README map, glossary wording) are synced once, at the
major step's end. Large builds are exempt.

## Steps

1. **List what changed:** `git status`, `git diff --stat`, plus the conversation's decisions,
   answered questions and new open questions.
2. **Apply the matching triggers** from `CLAUDE.md` §8. The ones most often missed:
   - a decision → in `docs/decisions.md`, extend the set row it is heavily adjacent to, or add a new
     D-row in the high-impact or the low-impact table; a superseding decision replaces the original
     row in place (same ID, no superseded rows kept); rules in that file's header;
   - an open question opened, answered or parked → its OD row in `docs/roadmap.md` (an answered OD
     row becomes a D-row and is deleted);
   - a status change → `docs/UPDATES.md` and the milestone/backlog in `docs/roadmap.md`. Both
     parts of `docs/UPDATES.md` have a size: a status row is the status, one or two sentences on
     what exists today and the pointer to its doc; the log has one entry per week or so, of one
     or two paragraphs, and a major change joins the current week's entry. What is longer
     belongs in the component doc;
   - a new or changed term → `docs/glossary.md`;
   - an artifact format or config change → the owning component doc + the `CLAUDE.md` §2 procedure.
3. **One owner per fact.** If the same fact now appears in two docs, keep it in its owner (§8 doc
   map) and replace the copy with a link.
4. **Cross-links.** Every component doc you touched has a correct **Related** line. Every new doc is
   registered in its index and linked both ways. After a rename or delete, `grep -rn "<old name>"`
   over `*.md` and fix every hit. Relative links must resolve.
5. **Style.** Edit text in place (integrate; don't append "update" sections). Verdict first,
   concise. Mark unverified claims as unverified. Roles, not names; no bank identifiers.
6. **Worknotes (shared with the Lead DS).** Add to `worknotes/log.md`, merging into the existing
   entry when the same topic was updated the same or a neighbouring day (each update keeps its
   date). This happens for every turn that settled something or produced a finding, not only for
   big changes. Don't touch `worknotes/sync.md`:
   only `/brief` or the EDS's request refreshes it (D-072 (h)).
7. **Docs guide.** If a doc was added, renamed or deleted, update `docs/README.md` (reading order,
   stage → component map).
8. **Report** the doc files touched, one line each on what changed.

## Don't

- Don't write history into any doc but the weekly log of `docs/UPDATES.md`: no "was X until", no
  review rounds, no dated "extended" clauses in a status or a decision row (`CLAUDE.md` §8 →
  Current state only).
- Don't annotate what is finished: a built backlog bullet, a passed risk or deadline is deleted.
- Don't document code that doesn't exist yet as if it did (use "planned" / "designing").
- Don't create a new doc where an existing owner doc can be extended (`CLAUDE.md` §8 creation rules).
- Don't add bank names, paths, table names or people's names, including in `worknotes/`.
