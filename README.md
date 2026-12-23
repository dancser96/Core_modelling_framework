# core_modelling

The unit's standard way to build, ship and maintain models. It is a versioned Python library
driven by one config file per use case, and you use it through guided notebooks, a CLI and a
Python API. It replaces the bespoke project of two to four months per use case: a registered
candidate takes days to a few weeks of DS effort, and production follows through the
change-request calendar. It is domain-agnostic: retail, SME and corporate are configuration.

Why it exists, and what it changes: [project context](docs/context/project.md).

## How a use case flows

Each stage runs on its own from the config and writes its own artifacts. All are built except
the three marked.

1. **Target Factory** (optional): builds the target column and saves the model input.
2. **EDA**: describes the population, the target and the features; writes its report and starts
   the feature ledger.
3. **Feature Checks**: checks every candidate for quality, leakage, time alignment, stability
   and redundancy; writes the findings, the proposed decisions and its report.
4. **Training**: selects features and fits one model on the train split; writes a numbered run
   with the model bundle and the sign-off table.
5. **Evaluation**: scores the test split and the validation period against declared baselines;
   writes the model results report and the model card. A person then signs off the features.
6. **register**: publishes a signed-off run as the next version of its use case.
7. **promote**: chooses a registered version for production. Not built yet.
8. **deploy**: the change-request process moves the promoted version to production. Not built
   yet.
9. **Inference**: scores registered versions on one period; writes one scoring batch per use
   case to the scores table.
10. **Monitoring**: health, drift, realised performance and impact of a live model. Not built
    yet; its drift reference is written by Evaluation.

Which doc covers which stage: [stage map](docs/README.md#2-stages--components).

## How you work with it

- **Guided notebooks**, one per stage, for interactive work and for learning how things work.
  `init` starts a use case in a folder of its own, with the config template and the notebooks:
  ```bash
  python -m core_modelling init <folder> --config <use_case> --entity <entity>
  ```
- **The CLI**, for the same steps without a notebook:
  ```bash
  python -m core_modelling run <folder>/<use_case>.yml        # Target Factory to Evaluation
  python -m core_modelling register <config> --run <run>
  python -m core_modelling infer <use_case>… --period <last day>
  ```
- **The Python API**, for scripts and your own notebook copies:
  ```python
  from core_modelling.run import run
  run("<folder>/<use_case>.yml", stages=["eda", "feature_checks"])
  ```

The config names its one entity itself. The notebooks, in order: [notebooks](notebooks/README.md);
the interfaces: [run modes](docs/components/run_modes.md).

## What keeps it trustworthy

- **One config and its decision audit log per use case.** The config holds the intent; every
  later decision is an entry ([config](docs/components/config.md),
  [audit log](docs/components/audit_log.md)).
- **Identities.** Hashes tie every artifact and score to its config, data definition and code
  version ([identities](docs/guides/identities.md)).
- **Honest splits.** Train and test are split by client, and the model is judged out of time on
  a later validation period ([dataset](docs/components/dataset.md)).
- **Flags hold, people decide.** A Feature Checks flag holds a feature out of training until a
  person keeps or excludes it, and a person signs off every feature before a model is
  registered ([hold-out](docs/components/feature_checks.md#flags-act-the-hold-out)).
- **Calibrated scores.** Calibration is fitted on out-of-fold predictions inside the train
  split, never on test or validation
  ([calibration](docs/components/training.md#fold-models-and-calibration)).
- **Reports that open anywhere.** Each report is one self-contained HTML file, and every model
  has a generated model card ([reporting](docs/components/reporting.md)).

## What you get

- **The data-analysis report:** the EDA and Feature Checks reports, with the feature ledger.
- **The model results report:** metrics per period and segment against the declared baselines.
- **The model card:** the model's facts as JSON and as one printable page.
- **A registered version:** an immutable, hashed version of the use case under the shared root.
- **The scores table:** scoring batches in long format, each traceable to its version and config.

## Start here

**Using it inside the bank**
- Your first use case: [getting started](docs/guides/getting_started.md). Moving a zip in:
  [the move into the bank](docs/guides/bank_move.md).
- How something behaves, and why: the questions and answers on
  [EDA and Feature Checks](docs/guides/eda_fc_faq.md),
  [Training and Evaluation](docs/guides/modelling_faq.md) and
  [the environment, `register` and inference](docs/guides/bank_build_faq.md).
- What each hash covers and what a change reruns: [identities](docs/guides/identities.md).
- What a term means: [glossary](docs/glossary.md).

**Building it**
- New machine: [macOS](docs/guides/setup_macos.md) or
  [Windows 11 / WSL2](docs/guides/setup_windows_wsl2.md), then:
  ```bash
  python3.11 -m venv .venv && source .venv/bin/activate
  pip install -r requirements-dev.txt
  pytest
  ```
- Rules for code and docs: [CLAUDE.md](CLAUDE.md). They apply to humans too.
- Which doc owns what, in reading order: [docs guide](docs/README.md).
- Where things stand: [UPDATES](docs/UPDATES.md). What is next and undecided:
  [roadmap](docs/roadmap.md). Why things are the way they are: [decisions](docs/decisions.md).
- How we work with Claude Code: [workflow](docs/guides/claude_code_workflow.md) and
  [skills & agents](docs/guides/skills_and_agents.md).
- For the sync with the Lead DS (outside only, not in the zip): [sync page](worknotes/sync.md).
