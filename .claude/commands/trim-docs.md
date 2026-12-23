---
description: Review the docs a session loads for history and bulk, propose the cuts as numbered questions, then apply the EDS's answers
argument-hint: "[docs to review; default: everything in the size table below]"
---

Trim the docs to the current state (`CLAUDE.md` §8 → Current state only). Run it when a stage
closes, or when a doc has outgrown its size below by about a quarter. It has two halves with a
stop between them: nothing is changed before the EDS has answered the questions.

**Sizes after the last trim (2026-12-10).** Update this table at the end of each run.

| Doc | Loaded | Size |
|---|---|---|
| `CLAUDE.md` | every session, every subagent | 37 KB |
| The memory index (`MEMORY.md`) | every session | 4 KB |
| `docs/UPDATES.md` (status table, weekly log) | every build step | 15 KB |
| `docs/roadmap.md` | planning | 37 KB |
| `docs/decisions.md` | before designing | 87 KB |
| `docs/glossary.md` | naming | 40 KB |
| `worknotes/log.md` | when detail is needed | 11 KB |

## Half 1: measure, review, ask

1. **Measure.** `wc -c` of each doc in scope and of its sections (`awk` on the `## ` headings),
   the longest rows of each table, and `git status`, so another session's uncommitted edits
   are seen. Say what a session pays for each doc and how often.
2. **Review for what is not current state.** Read `CLAUDE.md`, the status table and the roadmap
   yourself. For a doc over about 40 KB, send a `researcher` (Sonnet) for evidence only:
   structure and sizes, the longest entries, the markers of history (dated "extended / replaced
   / merged" clauses, "was X until", review rounds, Q-, R-, V- and A-numbers, one-run
   measurements), what an owner doc already states, what is stale against the code, and
   duplicates. Look for:
   - a status that tells the story of its builds and reviews;
   - backlog bullets that are built, risks and deadlines that have passed;
   - a decision row or glossary entry that carries the mechanics its component doc owns;
   - a rule stated both in `CLAUDE.md` and in a skill, an agent or a memory note;
   - memory notes the repo now records, handovers of closed topics, log entries older than
     seven working days.
3. **Ask.** Give the EDS a size table and numbered questions (continue the Q-numbering), most
   saving first, each with what is there now, an example, a default and the expected size.
   Name what was read in full and what was only sampled. Then stop.

## Half 2: apply the answers

4. **Back up and route.** Copy each doc to be cut into the scratchpad. Show the routing in one
   line: `CLAUDE.md`, the status table, the log, the handover and every decision about what to
   cut stay on the main thread; a long doc goes to `doc-writer` agents on disjoint files. For
   one long table (the decision log), give each agent a line range and let it write its rows
   to a scratch file that the main thread splices in; put the shared rules in one brief file.
5. **Check before a cut.** A still-true fact leaves a doc only when its owner doc states it.
   A `researcher` checks a log before it is shortened; a `doc-writer` greps each cut detail and
   lists what it could not place in a scratch file. The main thread then moves those facts to
   their owner docs.
6. **Cut.** Targeted edits on the current files, never a rewrite from an old copy: other
   sessions edit the same docs. Keep stable what others cite: decision IDs and their letters,
   term names, heading anchors, OD-, T- and D-numbers.
7. **Verify mechanically, then read.** Every ID and letter cited anywhere in the repo still
   exists (`grep -rhoE "D-[0-9]{3} \([a-z]+\)"`); the row counts match; no Q-, R-, V- or
   A-number is left where they were to go; anchors and relative links resolve; references to
   a deleted file are gone. Read the largest rewritten pieces in full and sample the rest, and
   say which was which.
8. **Record.** One paragraph in the week's entry of the `docs/UPDATES.md` log, a
   `worknotes/log.md` entry with the sizes before and after, the size table above, and the
   checkpoint as the last tool call. Report to the EDS: sizes before and after per doc, what
   was moved where, what was found stale and left, what is not verified.

## Limits

- No commit. A deletion of a tracked file, a doc section or a memory note is done only when
  the EDS's answer names it. `worknotes/sync.md` is not touched.
- The trim changes how much a doc says, never what is decided: a rule that looks wrong or
  dated (a plan's dates, two rows that contradict each other) becomes a question, not an edit.
- Settled, do not propose again: the update-trigger table lives in the `doc-sync` skill; a glossary
  entry has no strict length limit, it has to be concise.
