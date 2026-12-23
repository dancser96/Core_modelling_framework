# Updates — state and major changes

**Read the status table first each session.** It is the source of truth for "where are we" and
says only what exists today: per row the status, one or two sentences and the doc that owns the
detail. The log is a timeline: one entry per week or so, of one or two paragraphs, newest first.
How something works, and why, lives in the component docs and `docs/decisions.md`; the plan,
milestones and open decisions in `docs/roadmap.md`. Reading order: `docs/README.md`. The
day-to-day sync page for the Lead DS and the verbose log: `worknotes/`.

## Status

Status values: `legacy-only` (exists only in legacy) · `designing` · `stub` (interface only) ·
`built` · `tested` · `blocked`. Target depth per component: `docs/roadmap.md` → Phase 2 plan (D-022).

| Item | Status | Notes |
|---|---|---|
| Repo bootstrap (docs, skills, agents, requirements, package skeleton) | built | |
| Design baseline (docs rebuilt after three review rounds + Lead DS notes) | built | 2026-10-12; milestone M0 |
| Environment adapter (Spark session, compat shim, transport, paths, sources, the environment check) | built (2026-12-15) | The environment file with its one entity and that entity's sources, the Spark session and its check against the file, the local and shared paths, the transport on the disk and on HDFS, scoring on the driver or on Spark's workers (`spark.python_on`) and `check_environment` with the CLI `check` (D-144). The production root comes with M3. `components/environment.md`, `context/environment.md` |
| Config spine (single file, automation levels, decision, entity, identities, migrations) | built (2026-12-22) | One YAML file per use case with `schema_version`, two automation levels, the identities (hashes) and the fields of every stage up to Inference; people's decisions live in the decision audit log. `components/config.md`, `components/audit_log.md` |
| Synthetic data (`synthetic/`, ~100k × 24 months) + local-Spark harness | tested (0.6.0, 2026-11-10) | A feature mart of 166 columns, a feature-store extract stand-in, an oracle, and a trap and a control for every Feature Checks finding; the canonical dataset passes every check row, `dev` (20k) all but 4 of 1,374, which are statistical rows at its size. It goes into the bank as code, never as data (D-041). `components/test_harness.md` |
| Target Factory (targets only, optional) | built (thin; M2.1) | `run_target_factory` builds one target column per use case from the rule families `flag_goes_up`, `flag_goes_down` and `forward_sum`, on month, week or day data, and labels every period that has a complete forward window. `components/target_factory.md` |
| Dataset: observation window, client-grouped split, OOT validation, sampling | built (thin; M2.1, extended in M2.3) | The model input is the sources joined plus one target column per use case; eligibility, candidates, the contract and the client split are derived on read (D-131). `build_frames` gives each stage its frame, with client folds for Training and the test split and validation period for Evaluation. Advanced sampling in Phase 3 (D-117); window ablation OD-17. `components/dataset.md` |
| EDA (worth running first; low-prevalence aware) | built (M2.2, closed 2026-11-11) | One snapshot period collected whole and the window as one Spark counts table, one statistics engine on counts (concordance, shares, PSI), the report, and the bin edges that Training copies (D-135–D-138). `components/eda.md`; questions and answers: `guides/eda_fc_faq.md` |
| Feature Checks (correctness and quality only) | built (2026-11-11) | Five steps in a fixed order over EDA's artifacts write the finding table of flags and notes, the proposed decisions and the report. A flag holds the feature out of training at both automation levels until a person keeps or excludes it (D-134). `components/feature_checks.md` |
| Feature ledger | built (2026-11-16) | One wide row per candidate per data definition, with held / kept / excluded derived at render time from the audit log and Feature Checks' findings; each training run adds its per-run ledger. `components/feature_ledger.md` |
| Model bundle, families, encoder, scoring, runs (`model/`, `runs.py`) | built (M2.3) | Four families behind `FAMILIES` with non-pickle round trips, the encoder, the bundle under one `model_hash`, one scoring path in pandas and inside Spark, and numbered runs read through one contract check (D-139). `components/model_bundle.md` |
| Training (FLAML path; predefined + Optuna in Phase 3; selection, encoding, calibration) | built (2026-12-10) | `run_training` fits one model on the train split and writes a numbered run, for binary and regression: the gate, selection's four rules (floor, cluster, pruning, `unused`), one FLAML search per family on client folds, calibration, drop and refit, the bundle, the per-run ledger and the sign-off table (D-139, D-140). `components/training.md` |
| Evaluation (stratified metrics, compatibility table, comparison) | built (2026-12-10) | `run_evaluation` scores a run's test split and validation period inside Spark and writes the metrics with client-bootstrap intervals, baselines, strata and slices, the explanation tables, the drift reference, the report of fifteen views and the model card; `compare_runs` sets two evaluated runs side by side (D-141). `components/evaluation.md`; questions and answers: `guides/modelling_faq.md` |
| Reporting (self-contained HTML, plotly, chart rules) + model card | built (partial) | The writer, chart primitives, blocks and theme, with the EDA, Feature Checks and model results reports, each one HTML file with plotly.js embedded once, and the model card as `model_card.json` with one printable page. Monitoring's report is not built. `components/reporting.md` |
| Lifecycle: register / promote / deploy, registry tables, inventory | `register` built (2026-12-15); the rest designing | `register` publishes a trained, evaluated and signed-off run as the next version of its use case under the shared root, whole or not at all, with `registration.json` as its record; `list_registered`, `fetch_registered` and `open_version` read versions back (D-142). `promote`, `deploy` and the production tier follow in M3 (D-022). `components/lifecycle.md` |
| Inference (batch-scoped, the batch's record, reinference) | built thin (2026-12-17) | One call scores registered versions on one period and publishes one batch per use case, each whole or not at all; `read_scores` returns the newest batch per period, and a stored call can be scored again (D-143). Output ends at the framework's own scores table; consumable tables are built outside (D-016). `components/inference.md` |
| Monitoring (four layers: frame deep, content light) | designing; its drift reference is built with Evaluation | The frame is M3's (D-022). Frame vs content (D-040); no data observability feed (D-021); tooling and dashboards are the platform / MLOps team's (D-079); downstream design still largely open |
| Feature store integration (upstream) | designing | First release, limited to M2.1 Foundation in Phase 2 (D-021). Leaning: an example notebook inside the bank loads features and saves them as a dataset joined like any other source, with little build outside (OD-26) |
| Data observability (at deploy) | designing | Nothing to build: every deploy points the model's source tables at that framework, a step of the change request (D-021) |
| CLI / Python API / guided notebooks / experiment sweeps | built (thin) | `run` takes one or several configs and runs the asked stages in order, from Target Factory to Evaluation; also `decide`, `runs`, `show-run`, `check`, `register`, `registered`, `infer` and `init` (a new use case's folder). Guided notebooks 01–07, `00_audit_log` and `00_environment_check`; three review notebooks under `notebooks/review/`; experiment sweeps later (D-024, D-039). `architecture.md` → Public API; `components/run_modes.md` |
| Second task type: regression | built from Target Factory to Inference | The regression side of every per-task spec entry up to Evaluation is built (D-020, D-050), and a regression run registers and is scored; the later stages follow with M3 and M4 |
| LLM-assisted modelling branch | designing | Phase 3 (D-017) |
| Full test coverage + CI/Sonar readiness | designing | By release 1.0 (M5); until then a normal suite with the pinned hashes and stored formats (D-014). `tests/README.md` |

## Open questions

All open decisions are tracked as OD-nn rows in [`docs/roadmap.md`](roadmap.md#open-decisions),
together with the topics to raise with the Chief DS.

## Log (a timeline, newest first)

- **2026-12-22 — The audit before the move (0.8.0).** An independent audit of the whole project
  (the workflows, the code, the design, the docs, the tooling) and its fixes, built in one go on
  the version that moves in. The audit log now holds only what people decided, and Feature
  Checks' stored findings hold features, so the log needs no tidy (D-125, D-134);
  `copy_decisions` carries decisions to a new data definition. A column declared a baseline
  never trains (D-134, D-141 (k)); an automation level fills no default (D-132); a Feature
  Checks step left out runs with its defaults (D-137); drop and refit is one field (D-140); the
  model results report has fifteen views and the card is its json and one page (D-141). The
  data-definition hash and every model hash moved (D-088), so each stage runs again once per
  use case. Modules moved to the stage that uses them, the tests are named a normal suite
  (D-014), the component docs were cut to a template with size caps, and `CLAUDE.md` handed its
  update triggers to the `doc-sync` skill. The first-day path (the environment check, then the
  guided notebooks from Target Factory to Inference, with a sign-off and `register`) ran from
  a folder made by `init`, on synthetic data. Facts cut with no other owner (Training's
  timings of selection and search, the tools' search ranges, the optimiser and encoder survey)
  stay readable at commit `b8d470d`. The EDS closed M2.4 on 12-23. The workflow
  changed with it: a major step now ends in a run from a clean folder
  (`tests/clean_folder_run.py`) and a whole-component read per touched component, a plan
  carries a budget, every review also names what can go, and `.claude/scripts/check_docs.py`
  checks the docs' links, cited names and size caps.
- **2026-12-21 — The pre-move round, after the LDS's review of the notebooks (0.8.0).** One
  entity per config and per environment file (D-034, D-129, D-130); names and choices checked
  where they are entered (D-125 (h)); two templates kept in step by a test (D-043 (e));
  notebook `00_audit_log`, and the review notebooks under `notebooks/review/`; Evaluation warns
  when the `decision` changed since the run was trained (D-141 (l)); a top-level `README.md`
  and `docs/guides/identities.md`. The rule for a 0.x upgrade: a run is evaluated, compared and
  registered by the major and minor number that trained it, and nothing is migrated before
  release 1.0 (D-007 (c)), so the config and the environment file are changed as the refusal
  says and the stages run again.
- **2026-12-11 → 12-18 — M2.4, the bank build (0.7.0).** The business wants the crunch's
  insights refreshed within weeks, so on 12-11 the EDS re-drew the Phase 2 plan around the bank
  (D-022): M2.4 is the last build before 0.x moves in as a trial, the EDS then redoes the
  crunch's ten use cases inside (M2.5) beside the 1.0 build-out (M3, M4), and release 1.0 (M5)
  is dated when the build-out closes. Built in four major steps: the ground (the pins on the
  workspace's versions, the transport, the shared root, scoring on the driver, the environment
  check; D-144), the records and `register` (D-142), inference (D-143), and the users' side
  (notebook `07_inference`, `init`, `getting_started.md`, `bank_move.md`, `bank_build_faq.md`).
  The run-through on canonical took three use cases from their configs to registered versions
  and one scoring call; the EDS's reviews closed with a fix round on 12-17.
- **2026-12-09 → 12-10 — M2.3's review closed at 0.6.0; the Claude configuration audited.** The
  EDS's review of Training and Evaluation ran a second iteration and a last batch (selection's
  fourth rule, three search refusals became warnings, the importance measures reworked; D-140,
  D-141) and closed on 12-10. Process now follows the task's size, and the docs were cut to the
  current state (D-072 (a), (w)).
- **2026-11-11 → 11-24 — M2.3 Modelling designed, built and audited.** The design of Training,
  Evaluation, the model card, the bundle and the sign-off closed on 11-13 after three question
  rounds (four families, monotone constraints, no gates). Step 1 (the spec with Foundations)
  was built on 11-14, Training on 11-16, Evaluation on 11-17 at 0.4.0, each for a binary and a
  regression target (D-139–D-141). An independent audit of both (11-22) found no leak and no
  split or time violation; its approved fixes were built at 0.5.0.
- **2026-10-30 → 11-11 — M2.2 Understanding designed, built and closed (0.3.0).** EDA, Feature
  Checks, the feature ledger and Reporting were designed by 11-02 (D-134–D-137) and built in
  three major steps by 11-07; a codebase review of the whole package followed on 11-10
  (D-136–D-138), and the EDS closed the stage on 11-11. Synthetic data 0.6.0 gives every
  Feature Checks finding a trap and a control (D-064). The Phase 2 plan was agreed on 11-10;
  the EDS is the decision-maker and nothing waits for the LDS's review (D-072 (n)).
- **2026-10-25 → 10-30 — M2.1 Foundation built; the integrations narrowed.** The config spine
  and the environment adapter, Target Factory, then the dataset with `run` and the first guided
  notebook, at 0.2.0 (D-129–D-133); the unit of analysis became a configurable period. On 10-30
  the EDS narrowed the integrations: nothing is built for data observability (D-021), and the
  feature store leans towards an example notebook (OD-26).
- **2026-10-19 → 10-23 — Synthetic data accepted (M1); the Phase 2 scope shaped; the planning
  thread closed.** The LDS accepted the generator on 10-21. The CDS leaves the design to the EDS
  and the LDS, and a person signs off every feature; Phase 2 modelling is binary and regression
  with FLAML only. The decision audit log was designed, the decision log compacted to one row
  per active decision (D-072 (g)), and EDA and Feature Checks use all clients with the split
  after them (D-030).
- **2026-09-30 → 10-17 — Repo bootstrapped; the design baseline (M0); synthetic data built.**
  The repo got `CLAUDE.md`, the docs tree, skills and subagents, pinned requirements and an
  empty package, with the crunch code under `legacy/propensity_crunch/`. The baseline of 10-12
  rebuilt the docs from three review rounds and the LDS's notes (Data Creation became Target
  Factory, Tracking became Monitoring); each use case pins its framework version.
