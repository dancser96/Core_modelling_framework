# Docs guide

**Verdict:** the front door to the docs. It owns two things: the order in which to read them for the
full, current picture, and the map from canonical stages to component docs. Keep it current
(`CLAUDE.md` §8): a doc added, renamed or deleted means updating this page.

## 1. Reading order

| # | Doc | Read it for | When |
|---|---|---|---|
| 1 | [UPDATES.md](UPDATES.md) | Where things stand: status per item, log of major changes | Every time |
| 2 | [context/project.md](context/project.md) | Why the framework exists, where we start → where we want to reach, goals, scope, entities, roles | First read; scope questions |
| 3 | [glossary.md](glossary.md) | One meaning per term (entity vs domain vs segment, train/test/validation, register/promote/deploy) | First read; any unfamiliar term |
| 4 | [roadmap.md](roadmap.md) | Phases, milestones, depth levels, backlog, **open decisions (OD-nn)**, Chief DS topics | Planning; "what's next / what's undecided" |
| 5 | [architecture.md](architecture.md) | The map: stages, config, time model, lifecycle, package layout, Public API | Before structural work |
| 6 | [decisions.md](decisions.md) | Why things are the way they are (D-nnn) | Before designing; when something looks odd |
| 7 | Component docs (map below) | Requirements, interface and open questions per stage | When working on that stage |
| 8 | [context/lessons.md](context/lessons.md), [context/environment.md](context/environment.md) | Traps (T-nn), crunch lessons, bank versions and behaviour | Before related code, IO or dependencies |
| 9 | [guides/](guides/) | Machine setup, the Claude Code workflow, skills and agents, the [EDA and Feature Checks questions and answers](guides/eda_fc_faq.md), the [Training and Evaluation questions and answers](guides/modelling_faq.md) with the Modelling stage's research note | Setting up; changing how we work; a question on how EDA, Feature Checks, Training or Evaluation behaves |
| 10 | [guides/getting_started.md](guides/getting_started.md) | Getting started inside the bank: the check, a use case (a folder of its own or in place), the notebooks and the commands | A data scientist's first day inside the bank |
| 11 | [guides/bank_move.md](guides/bank_move.md) | Moving a zip into the bank: what to change first, what to look at as the first use case goes through the stages, what to feed back | Each zip moved into the bank |
| 12 | [guides/bank_build_faq.md](guides/bank_build_faq.md) | The bank build's questions and answers: the environment adapter, `register` and the versions, inference and the scores | A question on how the bank build behaves |
| 13 | [guides/identities.md](guides/identities.md) | The identities: what each hash covers, which folder it names, what a change reruns, how a score traces back to its model and config | A new folder appeared; what to rerun after a change; reproducing a run |
| — | [`../worknotes/sync.md`](../worknotes/sync.md) | What the Lead DS should review now, open questions for both of us | Before each daily sync |

**Shortest path for a newcomer:** 2 → 3 → 5 → the stage map below → 4. Then [UPDATES.md](UPDATES.md)
for current status. Working rules for code and docs are in [`../CLAUDE.md`](../CLAUDE.md).

## 2. Stages → components

Canonical stage order (D-028). Each stage has one main doc; the cross-cutting docs it relies on are
listed alongside.

| # | Stage | Main doc | Also uses | Status |
|---|---|---|---|---|
| 1 | Target Factory (optional) | [target_factory](components/target_factory.md) | config, dataset | built (thin) |
| 2 | EDA | [eda](components/eda.md) | dataset, feature ledger, reporting, config | built 2026-11-04 (reviews 2–4 applied 2026-11-05/06; M2.2 closed 2026-11-11) |
| 3 | Feature Checks | [feature_checks](components/feature_checks.md) | feature ledger, config (the audit log), reporting | built 2026-11-06 (M2.2 major step 3; M2.2 closed 2026-11-11) |
| 4 | Training | [training](components/training.md) | model bundle, dataset, feature ledger, config | built 2026-11-16 (M2.3 major step 2; the EDS's joint review of steps 2 and 3 pending) |
| 5 | Evaluation | [evaluation](components/evaluation.md) | model bundle, reporting, dataset | built 2026-11-17 (M2.3 major step 3; the EDS's joint review of steps 2 and 3 pending) |
| 6 | register → promote → deploy | [lifecycle](components/lifecycle.md) | model bundle, reporting (model card), environment | register built 2026-12-15 (M2.4 major step 2; the EDS's review pending); promote and deploy designing |
| 7 | Inference | [inference](components/inference.md) | model bundle, lifecycle, environment | built thin 2026-12-16 (M2.4 major step 3; the EDS's review pending) |
| 8 | Monitoring | [monitoring](components/monitoring.md) | reporting, inference, dataset | designing |

**Cross-cutting docs** (used by several stages):

| Doc | Owns | Used by |
|---|---|---|
| [config](components/config.md) | The use-case definition (one file unless it bloats) and its decision audit log: automation levels, decision, entities, sections | Every stage |
| [dataset](components/dataset.md) | Observation window, train/test/validation split, sampling | Target Factory, EDA, Feature Checks, Training, Evaluation, Monitoring |
| [feature_ledger](components/feature_ledger.md) | The per-feature trail from candidates to model | EDA, Feature Checks, Training, Evaluation |
| [model_bundle](components/model_bundle.md) | The run folder, `run.json`, the model bundle, the hashes and the one scoring path | Training, Evaluation, lifecycle, Inference, Monitoring |
| [reporting](components/reporting.md) | HTML reports, chart rules, model card and the one-page card | EDA, Feature Checks, Evaluation, lifecycle, Monitoring |
| [environment](components/environment.md) | Spark, the workspace and shared roots, transport, driver mode, paths, source resolution, the environment check | Every stage |
| [run_modes](components/run_modes.md) | CLI, Python API, guided notebooks, experiment sweeps | Every stage |
| [test_harness](components/test_harness.md) | Synthetic data and the local-Spark test harness (dev only) | Every stage, outside the bank |
| [llm_assist](components/llm_assist.md) | The later LLM-assisted modelling branch (Phase 3) | Drives the stages through config + sweeps |

The doc index with the template for new component docs: [components/README.md](components/README.md).
Status values come from [UPDATES.md](UPDATES.md), which wins if the two disagree.
