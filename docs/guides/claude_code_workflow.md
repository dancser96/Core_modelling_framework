# Working with Claude Code on this repo

**Verdict:** git is the only thing that syncs between machines. Claude Code sessions are local to
each machine, so continuity comes from `CLAUDE.md`, the committed docs and small, pushed commits,
never from chat history. `CLAUDE.md` holds the process rules; this guide holds how to drive it and
[how the EDS wants Claude to work](#standing-preferences-of-the-eds).

**Related:** [`CLAUDE.md`](../../CLAUDE.md) §1, §8, §9 · [skills and subagents](skills_and_agents.md) ·
[which doc owns what](../README.md) · D-072

## Surfaces

- **VS Code extension** (main surface on both machines): side panel, inline diffs, plan review.
- **CLI** (`claude` in the integrated terminal): the same agent, useful for quick tasks. It needs the
  separate CLI install from the setup guides; the extension doesn't add `claude` to your PATH.
- **Claude Code on the web** (claude.ai/code), when travelling: it runs on a fresh clone of the
  GitHub repo. Not a backbone: pulling a cloud session back (`claude --teleport`) has open bug
  reports.

## The loop for a task

How much process a task gets follows its size, and the steps are `CLAUDE.md` §1. What you say and
do at each point:

1. `git pull`, then start a session in the repo root.
2. **Major step: "brainstorm this first".** Claude researches, critiques your ideas and its own,
   and runs a holistic review before it plans. Answer its numbered questions by number.
3. **Approve or trim the plan.** Cutting scope here is the cheapest step against slop: "what did
   you leave out?", "show me the smallest version". In the CLI, `Shift+Tab` cycles into plan mode.
4. **Let it build.** Each minor step ends in its tests and its review: the `code-reviewer`,
   and `simplicity-review` on code the main thread wrote itself; a delegated piece gets the
   `code-reviewer` only. "Delegate this" or "in parallel" calls the `delegation` skill explicitly;
   "debug this systematically" calls `systematic-debugging`.
5. **Review each major step with its review guide.** Before it reaches you, the specialised
   reviewers have read its whole diff, the full suite has run once, `doc-sync` has updated the
   docs, and a subagent with a fresh context has run a holistic review of the whole step.
6. **Docs at the end of every task: "run doc-sync".** The skill owns which doc a change touches
   and how a doc is created. It appends to the `worknotes/` log; the sync page changes only
   through `/brief` or when you ask. `/revise-claude-md` captures a session's learnings.
7. **Commit and push when you ask**, never before.

## Continuity between chats, days and machines

| Need | Use |
|---|---|
| Daily Lead DS sync (~1h): what to review and try, open questions | `/brief` (refreshes `worknotes/sync.md`; the Lead DS can read it directly) |
| A context that has grown too big; continue in a new chat | `/handover <topic>`, then `/resume <topic>` in the new chat (one file per topic, so parallel topics are fine) |
| Where are we? | `docs/UPDATES.md` |
| What's next, and what's still undecided? | `docs/roadmap.md` (milestones, backlog, OD-nn) |
| Why did we decide X? | `docs/decisions.md` (D-nnn) |

`worknotes/` is committed: push it with the work so the Lead DS sees the sync page and handovers
resume on either machine. It stays outside: the zip for the bank carries only its `README.md`.

## Context and usage

- `/clear` between unrelated tasks.
- **A build compacts itself at checkpoints, a conversation does not.** Past 300k tokens of context,
  auto-compaction goes through only right after Claude has written a checkpoint, or at 400k
  (D-072 (p)). A manual `/compact` always works. Before a break of more than an hour, run
  `/handover <topic>`: otherwise the whole context is re-written at full price when you return.
- **Keep the lid open during a build.** A hook keeps the Mac awake for an hour after each tool
  call, but a closed lid sleeps it anyway, and every wake then costs each running subagent a
  full re-write of its context (`docs/context/lessons.md`, T41).
- **`/efficiency`** after a major step shows where the tokens went (D-072 (q)).
- **Effort** is `high` by default, set per model in the user settings. `xhigh` goes to the
  ML-correctness audit and to the builders the routing plan names.
- **Models.** `/model` drops to a lighter model only for a mechanical session (renames, moving
  files), not one that writes the docs you read. Inside a session the `delegation` skill routes:
  Sonnet or Haiku for mechanical work, a fully specified step outside `CLAUDE.md` §4 and a single
  fact check; a strong model for the rest; design stays on the main thread. On a Fable session
  the routing plan comes with the plan (D-072 (l)).
- **Seeing what is happening.** `showThinkingSummaries: true` in the user settings shows the
  text of each thinking block in VS Code (otherwise only "Thought for 12s"); reload the window
  after setting it, and set it at the start of a session.

## Standing preferences of the EDS

These add to `CLAUDE.md` §9. Three neighbours own the rest: `notebooks/README.md`
(guide cells), `docs/context/lessons.md` (the traps T36, T41 and T51 for long runs on the laptop)
and the `delegation` skill (routing, briefs).

**Questions and answers**
- A block of questions left unanswered at the end of a message, or a reply the EDS calls partial,
  leaves those questions open: ask them again. They were missed, not accepted.
- "Elaborate" or "I don't understand" gets the question restated, with the problem explained and
  a worked example. A question the EDS asks back gets an answer, then the restated question.
- A long proposal is a few key bullets, with the alternatives inside the question: the EDS wants
  to choose, not to take or leave one offer.
- Where each answer went (decision rows, docs) is said in chat, not in the questions file. An
  explanation the EDS asked for also opens the next round, since chat is lost at compaction.
- An approved proposal keeps its full text (names, shapes, sizes) until it is built: a one-line
  to-do loses what was approved.
- Notes from a Lead DS sync go bullet by bullet to their owner docs. A leaning or an idea updates
  an open-decision row, never a decision row: it is not settled yet.

**Working style**
- When a design round closes, record the answers and the decisions, say what is still open, and
  stop. The build plan starts on the EDS's word, who may still have remarks.
- A setting that gives a weak but valid run gets a warning and a clear report, not a refusal:
  users are trusted with their settings. Refuse only what would give a wrong model, crash, or be
  ignored silently.
- The explanation of a default in the config templates says in plain words what it measures and
  when to move it: users are data scientists of every level.
- Test results are one line, the count and the outcome. The EDS reads code, not tests.
- A scan for leftover files also walks the gitignored `data/` and `conf/local/`, lists what
  nothing reads and asks before deleting.
- There are no time targets, but the EDS's waiting time is the cost: never sit idle while work is
  still owed.

**Machine and limits**
- Every wave, fix round, Spark batch and agent report is a boundary for a checkpoint, also in the
  middle of a minor step: without one the context grows to the ceiling.
- A brief that measures something sets a cap on time and size, and says "report what you have at
  the cap, start no second variant". An agent that reports it is waiting on its own job is
  checked once, then stopped or cut down.
- Wrap a long background run on the Mac in `caffeinate -i`: the Mac has slept through one despite
  the hook. Report a stage's own timings, never the wall-clock, which counts sleep.
- Remind the EDS at session start when the full test suite has not run for seven days.

**Documents for others** (a status piece for the Chief DS, or any reader beyond the EDS and the
Lead DS)
- Say what was done and when. No future dates, no release plan, and no mention that the framework
  is built outside the bank: the reader wants substance, not plans or process. A stage under
  review is just "in review".
- Give the library's code size split into functions, declarative data, and docstrings and
  comments. Give no size for the tests or the synthetic data.
- Put each crunch shortcut beside what replaced it, not in a section on why it takes longer.
- Name concrete mechanisms: component names with dates and generic reasons read as empty.

## Hard rules

- **Never** paste bank data, outputs, internal paths, table names or screenshots with internal
  identifiers into Claude or the repo. Describe structure in generic terms instead.
- Internal changes come back **as descriptions**. Claude re-implements them here, and the change is
  logged in `docs/UPDATES.md`.
- People are referred to by role (the Lead DS, the Chief DS), never by name, including in
  `worknotes/`.

## Moving a version into the bank

Build the zip with `/bank-zip`; move it in as [the move into the bank](bank_move.md) says. The
channel after the 0.x branch is Nexus (D-024); its mechanics are open (OD-04).
