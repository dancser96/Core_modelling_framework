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
  code and the synthetic data); `init` copies none of them and they are not shipped.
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

Notebooks: `00_audit_log` (the decision audit log in one place, on the example use case, after
`01_target_factory`: what an entry is with `show_decisions`; the five operations, one
`record_decision` call each; a mistyped column name in a `set` refused with the closest names, a
valid but unwanted `set` and its undo through the `revert_to` call its printout ends with;
`update_reason`; the listing, and `tidy_log` as call text, not run; its last cell reverts to the
state before its first entry, so the settings end as they were and its entries stay as the trail;
`FEATURE` and the mistyped name are set in the setup cell; the stage notebooks' decision sections hold their own
calls, the undo call and a pointer here).
`01_target_factory` (the targets, the model input saved, the frames).
`02_eda` (nine steps: `run_eda` on one config; the report's views with how to
read each number: the choices, the headline and the warnings (the how-to-read notes in step 3's
text), the funnel, the sources per period, the target per period and by stratum, the ranking, the
key features at the decision's slices, each key feature's deep dive; one call each of the four
exploration functions `pivot_target`, `lift_by_group`, `compare_sides` and `rate_by_period`; the
report file and what only it holds (the reference groups, the correlation overview of the key
features, the value profile, the appendix); the decisions EDA can lead to as `record_decision`
text at both levels). `03_feature_checks` (ten steps: `run_feature_checks` on
one config, and the rows it judged (`build_frames`: the snapshot and every compared period's
eligible rows) to check a finding on the spot; the choices and the summary (the flags and notes per
finding, the held features with each open flag's value); one section per step in run order,
`quality`, `leakage`, `time_alignment`, `stability` (with the per-period chart) and `redundancy`
(the clusters first, one row each, then the features), each with its findings' rules and how to read
their numbers; three checks on the data (the target by value, a few clients across the periods, the
distribution per period); the proposed decisions with the `record_decision` call text, using the
`CONFIG` and `ENVIRONMENT` names the setup cell defines, each call taking any subset of a finding's
features, and a walk-through that splits one finding between a `keep` and an `exclude`, reruns the
stage and reverts the exclude; the report file and what only it holds (the per-period tables, the ledger
with decisions, the appendix); it ends with the `keep` of the three static attributes in force,
so the examples train with them). `04_training` (built in M2.3 step 2, nine steps:
`run_training` on one config, which returns the views, the tables and `training.json`'s content;
the feature set in force and the warnings; the search (the table per family, the trials and
seconds, the configuration kept); selection's four rules (floor, cluster, pruning, `unused`); the
calibration with the out-of-fold numbers and why they are optimistic; the explanation of the
out-of-fold contributions; the sign-off view, which `05_evaluation` guides; the runs so far with
`list_runs` and `show_run`; how to iterate through `record_decision`: a `keep` or an `exclude`,
other `training` settings through a `set`). `05_evaluation` (built in M2.3 step 3,
twelve steps and a closing checklist: pick a run (`RUN = None` is the latest trained run of the
data definition); `run_evaluation` and where `report.html` is; the report view by view from
`result.views` with what to look at: the summary, the metrics per period, the curves, capture and
slices, reliability and the score distribution, the strata; the explanations: importance three
ways (contribution share, permutation importance, drop and refit; per feature and per family)
and the contributions row by
row, the effects against EDA, the waterfalls, every effect with partial dependence and ICE, and a
`shap.Explanation` from the stored contributions for `shap`'s own plots; the rest of the report
(the search, thresholds, validation on test clients only); the model card; `compare_runs`,
differences on test only, validation reported and never chosen on; the feature sign-off as
`sign_off` and `exclude` call text, not run; what must be true before the run is taken further).
`00_environment_check` (needs no use-case config: `check_environment`'s table, what the session can and cannot do inside the bank; `INSTALL = True` installs a library not at its pin). `06_register` (four steps: name the run from `list_runs` and `show_run`; `register` and what must hold for it; the versions with `list_registered`; the one-page card of a copy `fetch_registered` puts under the data root's `08_reporting` layer). `07_inference` (needs no use-case config: the environment file, which names the entity, the period and the use cases to score; four steps and an appendix: `run_inference` scores the period, read from its `To score:` lines; the outcome table, displayed; the scores read back with `read_scores` and their distribution per use case as a table aggregated in Spark; the batch in short from what its score rows carry, beside `list_registered`; then Next, and the appendix, scoring a batch again with `from_batch` for a source corrected upstream or to check that a batch reproduces, compared row by row with the stored batch). Planned, created as their stages are built: `promote` (M3) and `08_monitoring`. No notebook deploys: the change-request process runs `deploy`
(D-033). The feature sign-off is recorded after training and before register, at every automation
level. At the `assisted` level the review's `keep` / `exclude` entries precede training; at
`autonomous` the held features (open flags) stay out of training until the sign-off (D-031,
D-134); notebook 03's guide says in words that, for Training, a held feature acts as an excluded
feature without a final decision. `python -m core_modelling init <folder> --config <name> [--entity <name>]` copies the stage
notebooks, `00_audit_log`, `00_environment_check` and the config template out of the clone into a use case's folder. Each notebook names
the new config by its absolute path, `07_inference`'s `USE_CASES` names the use case, and `--entity` writes the config's `entity:` line; `RUN`
in `06_register` and `PERIOD` in `07_inference` are set by hand. The notebooks under `review/` stay behind. The notebooks ship inside the wheel from M5 (D-137).

**Under `review/`** (dev only, for reviewing the framework): `00_synthetic_data` (temporary: a visual tour of the synthetic data,
with its checks in an appendix, see `docs/components/test_harness.md`; not a guided stage notebook).
`00_eda_fc_helper` (a reference while reading the EDA and Feature Checks code, not a stage: it reads both stages' stored artifacts read-only through `feature_dir`, `read_stage`, `read_ledger` and `show_decisions`, no Spark session and no entry, and shows each one's grain, columns, writers, readers and a few telling rows: `eda.json`, the counts table first, then `ranking`, `client_constant`, `correlation` and every other EDA table, the ledger, `feature_checks.json` and its five tables, the decision audit log; run `02_eda` and `03_feature_checks` first). `00_modelling_helper` (a reference while reading the modelling code, not a stage: on the use case's own train rows it calls the functions Training will call and shows what each returns, with its grain, columns and what right looks like: the features in force, the training frame with the client folds, the encoder, the four families with their round trips, the bundle with its manifest and scoring in pandas and in Spark, the run record; everything it writes goes to a temporary folder; run `02_eda` and `03_feature_checks` first; sections 7 to 9, its Training section, read a trained run without writing: `training.json`, the six tables with checks that they agree with each other (each family's budget, the out-of-fold rows, the contributions adding up to the out-of-fold margin), the per-run ledger and `analysis/`; run `04_training` first; section 10, its Evaluation section, reads an evaluated run the same way: `evaluation.json`, its tables with the contributions adding up to the scored margin, and the scores table; run `05_evaluation` first).
