# Skills and subagents

**Verdict:** skills and subagents don't make a strong model smarter. They make it follow *this
project's* procedures consistently, and they let a fresh-context reviewer catch what the author
missed. All of them live in the repo (`.claude/`), so every machine and any future collaborator
gets them through git.

## Which mechanism for what

| Mechanism | Loaded | Use for |
|---|---|---|
| `CLAUDE.md` | Every session, always | Rules that apply to everything (keep it lean) |
| Skill `.claude/skills/<name>/SKILL.md` | Only when relevant (matched by its description) or asked for by name | Repeatable procedures and checklists |
| Subagent `.claude/agents/<name>.md` | When delegated to; runs in its own fresh context | Independent review / audit without polluting the main context; delegated building, research and doc writing |
| Hook `.claude/hooks/<name>`, wired in `.claude/settings.json` | Automatically, on a harness event | What must happen every time without anyone remembering it |

## Current inventory

| Kind | Name | Purpose |
|---|---|---|
| Skill | `simplicity-review` | Checklist review, against the code-light rules, of code the main thread wrote itself; a delegated piece gets the `code-reviewer` only |
| Skill | `doc-sync` | Brings the docs in line at the end of every task. Owns the update triggers (which doc a kind of change touches) and the rules for creating, renaming or deleting a doc; includes the `worknotes/` log (the sync page only through `/brief`) |
| Skill | `holistic-review` | Cross-component review against goals, architecture, every component doc and the decision log, so no component is extended in isolation: before a major step's plan, and at its end on the whole step, by a subagent in a fresh context (D-072 (j)) |
| Skill | `new-component` | Adds a new component with its doc, config section, tests and status row |
| Skill | `bank-parity-check` | Checks deps, imports and IO against the bank environment |
| Skill | `delegation` | Splits a task into parallel subagent pieces, keeps research apart from design, routes each piece by the cost of a wrong answer (cheaper models only for mechanical, fully checked work), and sets the brief and report format (D-072) |
| Skill | `brainstorming` *(vendored, rewritten)* | From an unsettled idea to a design the EDS approves once: starts from the decision log and the component doc; for major steps adds research, critique and a holistic review |
| Skill | `systematic-debugging` *(vendored, rewritten)* | The procedure behind `CLAUDE.md` §9: root cause before any fix, one hypothesis at a time |
| Skill | `verification-before-completion` *(vendored, rewritten)* | The procedure behind `CLAUDE.md` §9: no "done" or "passing" claim without output from after the last edit; the evidence by task size |
| Command | `/revise-claude-md` *(vendored)* | Captures session learnings into CLAUDE.md or the right doc |
| Command | `/brief` | Briefing for the daily Lead DS sync; refreshes the shared `worknotes/sync.md` |
| Command | `/handover <topic>` | Writes a chat handover for one topic to `worknotes/handovers/<topic>.md` |
| Command | `/resume <topic>` | Resumes a topic in a new chat from its handover |
| Command | `/efficiency` | Runs `.claude/scripts/session_usage.py` and reports where the tokens went: by model, thread, context size, cache rewrites and subagent (D-072 (q)). It prices a model by its exact name and stops on one missing from the script's `PRICE` table |
| Command | `/trim-docs` | Reviews the docs a session loads for history and bulk, proposes the cuts as numbered questions and applies the EDS's answers (`CLAUDE.md` §8 → Current state only); at each stage's close |
| Command | `/bank-zip` | The zip for the copy into the internal repo: a scan for home paths, email addresses and the EDS's names list (without `conf/local/names_scan.txt` the report says the names were not searched), then the committed tree without `legacy/` and `worknotes/`, whose `README.md` travels. For a zip of fixes it runs the `compat-guardian` on the diff since the last zip |
| Subagent | `code-reviewer` | Fresh-context review of every minor step's diff for simplicity, clarity, structure |
| Subagent | `ml-correctness-auditor` | Leakage, time separation, evaluation and calibration invariants |
| Subagent | `compat-guardian` | Forward compatibility: config schemas, public API, artifact formats |
| Subagent | `silent-failure-hunter` *(vendored)* | Swallowed exceptions, silent fallbacks, data coercion that hides failures |
| Subagent | `builder` | Builds one minor step from a brief: code and its tests in the files the brief names. Opus, `high` (Sonnet for a fully specified step outside `CLAUDE.md` §4); carries the §1 rules, the test and no-Spark rules, the report format and the stop rule, and the essence of `bank-parity-check`, `systematic-debugging`, `verification-before-completion` and `new-component`'s consistency rules, because a skill is only applied when someone loads it (D-072 (o)) |
| Subagent | `researcher` | Gathers and checks evidence against the pinned versions, with a source for every claim; never designs. Sonnet, `high` |
| Subagent | `doc-writer` | Writes docs from substance given in the brief, to the §8 style; never decides what is true. Opus, `high` |
| Script | `.claude/scripts/check_docs.py` | Checks the docs against the tree: links and anchors, the paths, functions and config fields a doc cites, the size caps of the component docs and of `CLAUDE.md` (480 lines). Accepted false hits are listed in `check_docs_known.txt`. `doc-sync` runs it |
| Script | `tests/clean_folder_run.py` | The close check of a major step: a use case from a clean folder through every notebook, then the rerun and a second use case on the saved model input (`tests/README.md`) |
| Hook | `keep_awake.sh` | Before every tool call: keeps the Mac awake for an hour, so background agents are not stalled by idle sleep (`lessons.md` T41). Does nothing on Linux and WSL |
| Hook | `compact_gate.py` | Before an auto-compaction: lets it through only when the main thread's last tool call wrote a handover, or at 400k tokens. After a compaction: adds that handover back. After each main-thread tool call: a context gauge, one line on crossing 200k and one per request from 300k until a checkpoint (D-072 (p)) |
| Plugin | `pyright-lsp` | Live Python type checking for Claude (enabled in `.claude/settings.json`; optional local `pyright`) |

Vendored items are adapted to this repo; sources, commits and local changes are in
`.claude/skills/SOURCES.md`.

**Deliberate exception to "everything lives in the repo":** Anthropic's `skill-creator` is used as
the account's synced skill (user level), not vendored. It is
~250KB with scripts that call `claude -p`, open a browser and load CDN assets: too heavy to review
and not something to ship in the bank zip. `pyright-lsp` is likewise a marketplace plugin, because
it is LSP configuration with no files to vendor.

## Adding a skill or subagent

Only for a *repeated* procedure: a one-off belongs in the prompt.

1. Write `.claude/skills/<name>/SKILL.md` or `.claude/agents/<name>.md`, with an existing one as
   the model. The `description` decides when it triggers, so it names the situations and
   keywords. A subagent gets the fewest tools that do the job. It cites the `CLAUDE.md` section
   it applies and adds only what that section does not say.
2. Ask for a task that should trigger it, and tighten the description if it doesn't.
3. Add it to the inventory above; commit when the EDS asks.

**From another repo: vendor it.** Copy the folder into `.claude/skills/<name>/`, record the source
URL, commit and license in `.claude/skills/SOURCES.md`, and **read every file**: a skill is
instructions, possibly scripts, that run with your permissions. Adapt it to this repo's rules or
drop it. Never add one that fetches remote content or instructions at runtime, and no all-in-one
kit (D-013).

**Candidates, when the need is real:** `config-migration` (the first `schema_version` bump),
`use-case-onboarding` (a business intake into a validated config), `release-to-bank` (the first
real release; until then `/bank-zip`), `test-hardening` (full coverage and Sonar readiness),
`runtime-profiling` (systematic runtime work).
