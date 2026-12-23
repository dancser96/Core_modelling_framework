# notebooks — guided interface

The framework ships one **guided** notebook per stage. It is the interactive interface to the
package functions and a way to learn how things work under the hood (D-039,
`docs/components/run_modes.md`).

**Hard rules for the framework's notebooks**
- No function or class definitions. Logic lives in `src/core_modelling/`.
- The shipped notebooks call only the Public API (D-024: stage functions, `run`, the config schema,
  the decision audit log's functions and the adapter's Spark-session function; the table in
  `docs/architecture.md`). A small test checks it.
  Exception: `review/00_modelling_helper`, a code-reading aid: it calls internal functions to
  show what each one returns and is not in the test's list. It still defines nothing and is
  committed without outputs.
- The top level holds what a use case runs: the stage notebooks, `00_audit_log` and
  `00_environment_check`. `review/` holds the notebooks for reviewing the framework itself (its
  code and the synthetic data); `init` copies none of them.
- One notebook per stage, **never** one per use case. To work on another use case, change the config
  path in the first cell and rerun.
- A notebook is rewritten in place. No copy of the old version or its outputs is kept anywhere
  unless the EDS asks: outputs come back by rerunning, and git has the committed version.
- Every notebook has the same shape:
  1. **Guide cell:** what this stage is for, what to look at, which decisions to record in the
     decision audit log (`record_decision`, D-125), and links to the docs. Written as
     instructions, not commentary. A guide cell says what the step shows and what to look for or
     decide. Nothing a data scientist knows, nothing the output states itself, nothing that only
     applies when something goes wrong (a warning explains itself where it fires), and no name,
     feature or value of the shipped example. Where a view has a chart and a table, the chart
     comes first. Guide cells cite no decision (D-nnn), trap (T-nn) or worknotes: the reader is a
     data scientist new to the framework, not its maintainer.
     Text lives in the markdown cells: a code cell displays tables, charts and at most a Markdown
     heading per item, never a paragraph of guide text rendered as an HTML output, and no
     machine-specific numbers (budgets, run times). A line of run facts the package builds (a
     run's opening, its summary, its warnings) may be shown as a cell's HTML output, since it is
     the run's output, not guidance. An optional cell may call a pinned library the package does
     not import (notebook 05's `shap` plots from the stored contributions).
  2. **Setup cell:** environment adapter (compat shim + Spark) and config load.
  3. **One call per step:** `run_<stage>(cfg)` or another Public API function, each preceded by a
     short markdown cell saying what to check in its output.
  4. **Display cells** that render the artifacts the functions produced.
- Reports are produced by package functions from the resolved config, not assembled here.
- Clear outputs before committing (they may contain data, a machine's name or a home path).
  Exception: `review/00_synthetic_data` is committed with its outputs, since it only ever shows
  synthetic data (D-064). `tests/test_code_rules.py` enforces both.

**Exploring in your own copy is encouraged.** Copy a notebook and play: pivots, filters, extra
charts. But nothing a production run, registered model or report depends on may live in a notebook.
Anything worth keeping moves into the config, an audit-log entry or the package.

**Release examples:** the same notebooks, run end to end on the synthetic dataset, outputs included.

## The notebooks
The order a use case runs them in, and what to set by hand:
[getting started](../docs/guides/getting_started.md#3-the-notebooks-in-order).

| Notebook | Purpose |
|---|---|
| `00_environment_check` | whether this session can run the framework, one row per check; needs no config |
| `00_audit_log` | the decision audit log on a throwaway copy: record, undo and read entries. After `01_target_factory` when the config names a model input, else after `02_eda` |
| `01_target_factory` | the targets of one or more use cases, and the model input saved |
| `02_eda` | the data-analysis report, view by view, and four functions for views of your own |
| `03_feature_checks` | the findings per step, checks on the rows behind them, and the decisions recorded or copied from another data definition |
| `04_training` | one trained run: the search, the selection, the calibration, the sign-off view, the runs so far |
| `05_evaluation` | one run judged on test and validation: the report, the model card, two runs compared, the sign-off |
| `06_register` | a signed-off run published as a version, and the card of a fetched copy |
| `07_inference` | registered versions scored on one period, and the scores read back; needs no config |
| `review/00_eda_fc_helper` | what EDA and Feature Checks stored, table by table, beside the code that wrote it; read-only |
| `review/00_modelling_helper` | what the modelling functions return on the use case's own rows, and what a trained and evaluated run holds |
| `review/00_synthetic_data` | a visual tour of the synthetic data (dev only, temporary) |

`03_feature_checks` ships with its decision lists empty, so on the shipped example the three static
attributes (`income`, `onboarding_channel`, `subsegment`) stay held and `04_training` trains without
them until a person keeps them.

`promote` (M3) and `08_monitoring` come with their stages. No notebook deploys: the change-request
process runs `deploy` (D-033). `init` copies the top level's notebooks and the config template into a
use case's folder and sets the lines that name the config
([getting started](../docs/guides/getting_started.md#2-a-use-case)). They ship inside the wheel from
M5 (D-137).
