# worknotes — shared working notes (committed)

Working notes for **the EDS and the Lead DS**. They are committed, so they sync
between machines and the Lead DS can read them before the daily ~1h sync. Claude maintains them. They
are **never loaded at session start**; they are read only when asked (`CLAUDE.md` §0, §8).

| File | Purpose | Written | Read |
|---|---|---|---|
| `sync.md` | The sync page: what happened in short, what the LDS should review and weigh in on, questions, what changed in the last 2 and 7 working days | Refreshed only by `/brief` or when the EDS asks (D-072 (h)) | Before each sync; `/brief` |
| `log.md` | The verbose trail, newest first: what changed, why, files, decisions | Appended when a turn settles something or produces a finding; the last 7 working days only, older entries deleted at each `/brief` (git keeps them) | When the detail behind a sync item is needed |
| `handovers/<topic>.md` | A chat handover, one file per topic, so several topics can run in parallel. Also the checkpoint Claude writes at the end of each minor step of a build (D-072 (p)) | `/handover <topic>`, or Claude at a minor step's end (overwrites that topic's file) | Via `/resume <topic>`; added back automatically after an auto-compaction |
| `<stage>/` (now `m2_3_modelling/`: `questions.md`, the design questions' closed form: the research note, which is kept through the stage, the settled design in one table and what the spec and the plan need; `answers.md`, the 68 settled questions with the EDS's answers verbatim and an index of their outcomes; `plan.md`, the build plan of the planning phase, no longer used since 2026-11-24: every default of it still open to veto is in the review guides; `review_guide.md` and `review_guide_3.md`, the EDS's review guides for Training and for Evaluation, each in reading order with the open questions and every default still open to veto (A82 to A164); `review_iteration.md`, the log of that review's iterations: the EDS's remarks and answers as written, the answer to each in short, the questions that came up and the update batch with its state; `audit_steps_2_3.md`, the independent audit of Training and Evaluation of 2026-11-22: numbered potential fixes, refactors and issues; `audit_answers.md`, the EDS's answers to it of 2026-11-23, verbatim, with the questions Q676 to Q686 and their answers; `pruning_noise_share.md`, how often importance pruning meets a noise share of zero, what it costs and the sizing that avoids it (Q690, Q691); `hashes_and_compatibility.md`, every hash and seeded draw, what moves each and how compatibility across releases is handled (Q687 to Q689, OD-29); `prototype_explain_charts.py.txt`, the chart prototype the build started from) | The folder of the stage being built: its design questions with defaults, the answers record, the agreed build plan, the review guide. Written for the EDS, the active developer and the decision-maker; an LDS review joins it only when the EDS asks for one (D-072 (i)). One stage is built at a time. When the EDS closes the stage the folder is deleted whole, without waiting for the LDS (D-072 (n)): what lasts has moved to the owner docs, the lessons and the stage's FAQ (`docs/guides/eda_fc_faq.md` for M2.2), and git keeps the rest | At the start of each stage, updated through it | The EDS answers the questions, approves the plan and reviews with the guide |
| `cds_pulse_check.md` | One page for the Chief DS: what is built and what it replaced in the crunch, the code's size, the key features and the decisions behind them | Written 2026-11-20 on the EDS's request; a snapshot, not kept current | The CDS, at the check-in; deleted afterwards on the EDS's word |
| `lds_run_guide.md` | The steps for the LDS to run EDA, Feature Checks, Training and Evaluation locally on the latest `main`, and the five things to look out for | Written 2026-11-10, updated at M2.2's close (2026-11-11); Training and Evaluation added 2026-11-20 | The LDS; deleted when the LDS has finished trying |

**Rules**
- These files are visible to the Lead DS and the Chief DS. No bank data, no internal identifiers, no people's names
  (roles only).
- They are not a second source of truth. Decisions go to `docs/decisions.md`, open questions to
  `docs/roadmap.md` (OD-nn), and status to `docs/UPDATES.md`. The notes link to them by number.
- Keep `sync.md` short enough to read in five minutes. Detail goes to `log.md`.
- A new topic's questions and plan get their own file here, registered in the table above. Never
  append them to a file another chat is writing, such as the current stage's `questions.md`;
  that file gets a one-line pointer at most. Question numbers still continue across files
  (`CLAUDE.md` §8, References).
- A stage's questions, plan and review files hold the current round only. An answered round
  leaves its file once its outcomes are in the owner docs, the log and the stage's answers
  record; no file grows into a history.

**Writing `sync.md` for the LDS.** The EDS works on the framework about 6 hours a day; the LDS spends
30–60 minutes. The LDS reads the design and the important parts of the code, not all of it, tries
the functionality and the notebooks, and reviews; they never write code (D-072 (i)).
- **Windows count working days (Monday to Friday).** The 2-day window opens at the start of the
  second-to-last working day up to today and runs to now, so weekend work always falls inside it
  (on a Monday: Friday to Monday). The 7-day window opens at the seventh-to-last working day.
  Each section heading carries its dates.
- **The essence, not the process.** "In short" and the 2-day bullets summarise what the updates
  and the EDS's key decisions are (how flags behave, whether the analysis is sampled, …), never
  how many question or review rounds it took. No timelines, dates of future reviews or estimates
  on the page; those live in the stage's plan and `docs/roadmap.md`.
- **"In short" first: what actually happened, in plain words.** Three to eight lines on the 2-day
  window: what was settled, built or found, and what it means for the LDS. Context only: no D-,
  OD- or Q-numbers and no paths; the references sit in the bullets below.
- **Review list: most important first, then newest, without tags.** One bold line above the list
  points to the open decisions the EDS wants the LDS's view on (the EDS decides them, D-072 (n)):
  the short-term open decisions in `docs/roadmap.md`,
  by OD-number. The EDS's key decisions get as much room as the open ones: each recent key
  decision is a review item ("Decision: …", its D-number and owner doc, the feedback wanted). An
  open decision never appears as a review item or a tag; the items are things to read,
  each short (about three lines): what, where, the feedback wanted. "Where" is precise: the
  doc's Level 1 plus the few sections and tables that carry the decision (by heading), never a
  whole doc. A code item names the few
  functions that carry the ML logic (`path` → `function`), never a whole module or "the code in
  full". An item stays until the EDS says the LDS has finished it (that news usually arrives a day
  later), or the EDS drains the list.
- **"To try": what the LDS can run themselves.** A notebook or a command, and what to look for.
- **The two recent-changes sections focus on what matters.** Only important changes and updates
  that change the LDS's picture (design, scope, findings, something ready to review, a blocker),
  never an info dump: pick, don't list everything. No tooling, package versions, machine setup or
  "notes recorded" items; the detail stays in `log.md`.
- **Last 2 working days: a soft ceiling of 40 lines and a hard ceiling of 50** (lines of the file,
  heading included; count them before finishing). One bullet per topic, merging same-topic updates
  across the window. A bullet that leaves the window moves down into the 7-day recap as one line.
- **Last 7 working days: a terse recap kept for circling back**, for working days 3–7, at most one
  page. One line per topic (date or date range, what, where to look). Lines that leave the window
  are removed.

**Writing `log.md`.** Verbose and log-like, newest first. Updates on the same topic from the same
or neighbouring days share one entry: the title carries the date range, each update keeps its date
as a sub-bullet, and the entry sits where its latest update falls.
- The notes go into the same commit as the work they describe (commits only when the EDS asks).

## `sync.md` template

~~~markdown
# Sync page
_For the EDS and the LDS · last updated: YYYY-MM-DD · last sync: YYYY-MM-DD_

**In short (MM-DD to MM-DD):** <three to eight lines in plain words: what happened, what it means for the LDS; no references>

## For the LDS: to review (most important first, then newest)
**Your view wanted on: the short-term open decisions** in `docs/roadmap.md` → Open decisions (OD-nn, OD-nn, …)
- [ ] **<what to review>** — <path> — feedback wanted: <the specific question>

## Questions for the LDS
- <question> (OD-nn) — <one line of context; our leaning>

## Open questions for both of us
| Question | Context | Current leaning | Needs |
|---|---|---|---|
| <question> (OD-nn) | <one line> | <leaning> | <who decides / forum> |

## Last 2 working days (MM-DD to MM-DD)
- **<topic> (MM-DD(→ MM-DD))**: <what changed and why it matters to the LDS> — look at: <path / D-nnn>

## To try
- <what to try> — `<notebook or command>` · what to look for

## Last 7 working days (MM-DD to MM-DD)
- MM-DD(–MM-DD) — **<topic>**: <one line> — <D-nnn / OD-nn / path>
~~~

## `log.md` entry template

~~~markdown
### YYYY-MM-DD(→ YYYY-MM-DD) — <topic>
- YYYY-MM-DD, <update>: …
- YYYY-MM-DD, <later update on the same topic>: …
- Why: …
- Files: …
- Decisions / open decisions: D-nnn, OD-nn
- Still open: …
~~~

## Handover template (`handovers/<topic>.md`)

~~~markdown
# Handover: <topic>
_Written: YYYY-MM-DD HH:MM · branch: <branch> · last commit: <sha>_

## Goal
## State (done / in progress / not started; uncommitted files)
## Decisions in that chat (not yet in docs/decisions.md)
## Open questions (with the user's latest leaning)
## Running agents (name, what each is doing, what to do with its result; "none" otherwise)
## Next steps (1–3 concrete actions, with files and functions)
## Gotchas (dead ends, constraints easy to forget)
## Read first (docs and files, in order)
~~~
