# Docs guide

**Verdict:** the front door to the docs. It owns which doc owns what, with the order to read
them in (section 1), and the map from the canonical stages to their component docs (section 2).
A doc added, renamed or deleted means updating this page (the `doc-sync` skill).

## 1. Which doc owns what

Each fact has one owner; every other doc links to it (`CLAUDE.md` §8). Paths are relative to
`docs/`.

**Using it inside the bank**, in reading order:

| Doc | Owns | Read it when |
|---|---|---|
| [guides/getting_started.md](guides/getting_started.md) | A data scientist's first use case: the check, the use case's folder, the notebooks and the commands | Your first day |
| [guides/bank_move.md](guides/bank_move.md) | Moving a zip into the bank: what to change first, what to look at as the first use case goes through, what to feed back | A zip is moved in |
| [guides/eda_fc_faq.md](guides/eda_fc_faq.md) | Questions and answers on EDA and Feature Checks | A question on how they behave |
| [guides/modelling_faq.md](guides/modelling_faq.md) | Questions and answers on Training and Evaluation | A question on how they behave |
| [guides/bank_build_faq.md](guides/bank_build_faq.md) | Questions and answers on the environment adapter, `register` and the versions, inference and the scores | A question on how they behave |
| [guides/identities.md](guides/identities.md) | The hashes: what each covers, which folder it names, what a change reruns, how a score traces back to its model and config | A new folder appeared; what to rerun after a change; reproducing a run |
| [glossary.md](glossary.md) | Vocabulary: one meaning per term | An unfamiliar term; before naming anything |

**Building it**, in reading order:

| Doc | Owns | Read it when |
|---|---|---|
| [UPDATES.md](UPDATES.md) | Where things stand: the status per item and the weekly log | Every session |
| [`CLAUDE.md`](../CLAUDE.md) | The working rules for code, docs and process, for humans too | Before changing anything |
| [context/project.md](context/project.md) | Why the framework exists, where it starts and where it should reach, goals, scope, roles | First read; scope questions |
| [architecture.md](architecture.md) | The design: stages, time model, lifecycle, package layout, artifact inventory, Public API | Structural work |
| Component docs (section 2) | One component or versioned artifact each: requirements, rules, interface, open questions. Three levels with size caps; the template is in [components/README.md](components/README.md) | Working on that component |
| [roadmap.md](roadmap.md) | Phases, milestones, depth levels, backlog, **open decisions (OD-nn)**, Chief DS topics | Planning; what is next or undecided |
| [decisions.md](decisions.md) | The decision log (D-nnn): why things are the way they are | Before designing; when something looks odd |
| [context/lessons.md](context/lessons.md) | Traps (T-nn) and lessons | Before related code |
| [context/environment.md](context/environment.md) | Pinned versions and the bank's behaviour | Before IO or a dependency |
| [guides/setup_macos.md](guides/setup_macos.md), [guides/setup_windows_wsl2.md](guides/setup_windows_wsl2.md) | Setting up a development machine | A new machine |
| [guides/claude_code_workflow.md](guides/claude_code_workflow.md) | How we work with Claude Code, and the EDS's standing preferences | Changing how we work |
| [guides/skills_and_agents.md](guides/skills_and_agents.md) | The inventory of skills, subagents, commands and hooks, and how to add one | Adding or looking up one |
| The `README.md` beside the code: [notebooks](../notebooks/README.md), [tests](../tests/README.md), [conf/base](../conf/base/README.md), [data](../data/README.md) | The rules of that folder | Working in it |
| [`worknotes/sync.md`](../worknotes/sync.md) (outside only) | The sync page: what the Lead DS should review, open questions, recent developments | Before a sync |
| [`worknotes/log.md`](../worknotes/log.md) (outside only) | The verbose trail of the last 7 working days | The detail behind a sync item |
| `worknotes/handovers/<topic>.md` (outside only) | One chat handover per topic, also a build's checkpoint | Only through `/resume <topic>` |

"Outside only": the file is not in the zip that moves into the bank, so its link does not
resolve there. The rules for these notes: [worknotes/README.md](../worknotes/README.md).

**Shortest path for a newcomer who will build:** the project context, the glossary, the
architecture, the stage map below, the roadmap; then `UPDATES.md` for the current state.

## 2. Stages → components

Canonical stage order (D-028). Each stage has one main doc; the cross-cutting docs it relies on are
listed alongside.

| # | Stage | Main doc | Also uses | Status |
|---|---|---|---|---|
| 1 | Target Factory (optional) | [target_factory](components/target_factory.md) | config, dataset | built, thin (2026-10-30) |
| 2 | EDA | [eda](components/eda.md) | dataset, feature ledger, reporting, config | built (2026-11-11) |
| 3 | Feature Checks | [feature_checks](components/feature_checks.md) | audit log, feature ledger, reporting | built (2026-11-11) |
| 4 | Training | [training](components/training.md) | model bundle, dataset, audit log, feature ledger, config | built (2026-12-10) |
| 5 | Evaluation | [evaluation](components/evaluation.md) | model bundle, reporting, dataset | built (2026-12-10) |
| 6 | register → promote → deploy | [lifecycle](components/lifecycle.md) | audit log, model bundle, reporting (model card), environment | `register` built (2026-12-15); promote and deploy designing |
| 7 | Inference | [inference](components/inference.md) | model bundle, lifecycle, environment | built, thin (2026-12-17) |
| 8 | Monitoring | [monitoring](components/monitoring.md) | reporting, inference, dataset | designing |

[UPDATES.md](UPDATES.md) owns the status and wins if the two disagree.

**Cross-cutting docs** (used by several stages):

| Doc | Owns | Used by |
|---|---|---|
| [config](components/config.md) | The use-case definition, one file unless it bloats: automation levels, decision, entity, sections, the identities (hashes) | Every stage |
| [audit_log](components/audit_log.md) | The decision audit log: its entries, their replay into the resolved config, the held set, the sign-off, `copy_decisions` | EDA, Feature Checks, Training, Evaluation, lifecycle |
| [dataset](components/dataset.md) | Observation window, train/test/validation split, sampling | Target Factory, EDA, Feature Checks, Training, Evaluation, Monitoring |
| [feature_ledger](components/feature_ledger.md) | The per-feature trail from candidates to model | EDA, Feature Checks, Training, Evaluation |
| [model_bundle](components/model_bundle.md) | The run folder, `run.json`, the model bundle, the hashes and the one scoring path | Training, Evaluation, lifecycle, Inference, Monitoring |
| [reporting](components/reporting.md) | HTML reports, chart rules, model card and the one-page card | EDA, Feature Checks, Evaluation, lifecycle, Monitoring |
| [environment](components/environment.md) | Spark, the workspace and shared roots, transport, driver mode, paths, source resolution, the environment check | Every stage |
| [run_modes](components/run_modes.md) | CLI, Python API, guided notebooks, experiment sweeps | Every stage |
| [test_harness](components/test_harness.md) | Synthetic data and the local-Spark test harness (dev only) | Every stage, outside the bank |
| [llm_assist](components/llm_assist.md) | The LLM-assisted modelling branch (Phase 3) | Drives the stages through config and sweeps |
