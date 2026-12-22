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
| Environment adapter (Spark session, compat shim, transport, paths, sources, the environment check) | built (2026-12-15) | The environment file, the session and its check against the file, the file's one entity and its sources, the local and shared paths, the transport on the disk and on HDFS, scoring on the driver or on Spark's workers (`spark.python_on`) and `check_environment` with the CLI `check` are built (M2.1; M2.4 step 1, D-144). What inference puts under the shared root comes with M2.4 step 3, the production root with M3. `components/environment.md`, `context/environment.md` |
| Config spine (single file, automation levels, decision, entity, identities, migrations) | built | One YAML file per use case with `schema_version`, two automation levels, the identities (hashes), the decision audit log and the fields of every stage built so far, up to Evaluation. `components/config.md` |
| Synthetic data (`synthetic/`, ~100k × 24 months) + local-Spark harness | tested (0.6.0, 2026-11-10) | A feature mart of 166 columns, a feature-store extract stand-in, an oracle, and a trap and a control for every Feature Checks finding; the `dev` (20k) and canonical datasets pass every check row. It goes into the bank as code, never as data (D-041). `components/test_harness.md` |
| Target Factory (targets only, optional) | built (thin; M2.1) | `run_target_factory` builds one target column per use case from the rule families `flag_goes_up`, `flag_goes_down` and `forward_sum`, on month, week or day data, and labels every period that has a complete forward window. `components/target_factory.md` |
| Dataset: observation window, client-grouped split, OOT validation, sampling | built (thin; M2.1, extended in M2.3) | The model input is the sources joined plus one target column per use case; eligibility, candidates, the contract and the client split are derived on read (D-131). `build_frames` gives each stage its frame, with client folds for Training and the test split and validation period for Evaluation. Advanced sampling in Phase 3 (D-117); window ablation OD-17. `components/dataset.md` |
| EDA (worth running first; low-prevalence aware) | built (M2.2, closed 2026-11-11) | One snapshot period collected whole and the window as one Spark counts table, one statistics engine on counts (concordance, shares, PSI), the report, and the bin edges that Training copies (D-135–D-138). `components/eda.md`; questions and answers: `guides/eda_fc_faq.md` |
| Feature Checks (correctness and quality only) | built (M2.2, closed 2026-11-11) | Five steps in a fixed order over EDA's artifacts write the finding table of flags and notes, the proposed decisions and the report. An open flag holds the feature out of training at both automation levels until a person keeps or excludes it (D-134). `components/feature_checks.md` |
| Feature ledger | built (M2.2; the per-run part in M2.3) | One wide row per candidate per data definition, with held / kept / excluded derived from the audit log at render time; each training run adds its per-run ledger. `components/feature_ledger.md` |
| Model bundle, families, encoder, scoring, runs (`model/`, `runs.py`) | built (M2.3) | Four families behind `FAMILIES` with non-pickle round trips, the encoder, the bundle under one `model_hash`, one scoring path in pandas and inside Spark, and numbered runs read through one contract check (D-139). `components/model_bundle.md` |
| Training (FLAML path; predefined + Optuna in Phase 3; selection, encoding, calibration) | built (M2.3); the EDS's review closed 2026-12-10 (0.6.0) | `run_training` fits one model on the train split and writes a numbered run, for binary and regression: the gate, selection's four rules (floor, cluster, pruning, `unused`), one FLAML search per family on client folds, calibration, drop and refit, the bundle, the per-run ledger and the sign-off table (D-139, D-140). `components/training.md` |
| Evaluation (stratified metrics, compatibility table, comparison) | built (M2.3); the EDS's review closed 2026-12-10 (0.6.0) | `run_evaluation` scores a run's test split and validation period inside Spark and writes the metrics with client-bootstrap intervals, baselines, strata and slices, the explanation tables, the drift reference, the report and the model card; `compare_runs` sets two evaluated runs side by side (D-141). `components/evaluation.md`; questions and answers: `guides/modelling_faq.md` |
| Reporting (self-contained HTML, plotly, chart rules) + model card | built (partial) | The writer, chart primitives, blocks and theme, with the EDA, Feature Checks and model results reports and the model card, each one HTML file with plotly.js embedded once. Monitoring's report is not built. `components/reporting.md` |
| Lifecycle: register / promote / deploy, registry tables, inventory | `register` built (2026-12-15, 0.7.0); the rest designing | `register` publishes a trained, evaluated and signed-off run as the next version of its use case under the shared root, whole or not at all, with `registration.json` as its record; `list_registered`, `fetch_registered` and `open_version` read versions back (M2.4 step 2, D-142). `promote`, `deploy` and the production tier follow in M3 (D-022). Evolves as built (D-073); "registered" settled (D-033); `recipe_hash`, and production retraining on the same data definition as the default deploy path (D-052); MLflow in Phase 2 is the goal (OD-08); OD-06, OD-14; retraining in production OD-27; who builds it OD-23, with the platform / MLOps team (D-079) |
| Inference (batch-scoped, the batch's record, reinference) | built thin (2026-12-17, 0.7.0), in the EDS's review | One call scores registered versions on one period and publishes one batch per use case, each whole or not at all, with the checks beside the version's scoring reference (`docs/components/inference.md`); notebook `07_inference` is its guided interface. Output ends at the framework's own scores table, the master layer; consumable tables are built outside (D-016); calibration a release requirement (D-049); the folders, the columns and the rules of scoring are settled (D-143, 2026-12-14) |
| Monitoring (four layers: frame deep, content light) | designing; its drift reference is built with Evaluation | The frame is M3's (D-022). Frame vs content (D-040); no data observability feed (D-021); tooling and dashboards are the platform / MLOps team's (D-079); downstream design still largely open |
| Feature store integration (upstream) | designing | First release, limited to M2.1 Foundation in Phase 2 (D-021). Leaning: an example notebook inside the bank loads features and saves them as a dataset joined like any other source, with little build outside (OD-26) |
| Data observability (at deploy) | designing | Nothing to build: every deploy points the model's source tables at that framework, a step of the change request (D-021) |
| CLI / Python API / guided notebooks / experiment sweeps | built (thin) | `run` takes one or several configs and runs the asked stages in order, from Target Factory to Evaluation (each training call takes a run number); also `decide`, `runs`, `show-run`, `check`, `register`, `registered` and `init` (a new use case's folder). Guided notebooks 01–07, `00_audit_log` and `00_environment_check`; three review notebooks under `notebooks/review/`; experiment sweeps later (D-024, D-039). `architecture.md` → Public API |
| Second task type: regression | built from Target Factory to Inference | The regression side of every per-task spec entry up to Evaluation is built (D-020, D-050), and a regression run registers and is scored; the later stages follow with M3 and M4 |
| LLM-assisted modelling branch | designing | Phase 3 (D-017) |
| Full test coverage + CI/Sonar readiness | designing | By release 1.0 (M5, D-014) |

## Open questions

All open decisions are tracked as OD-nn rows in [`docs/roadmap.md`](roadmap.md#open-decisions),
together with the topics to raise with the Chief DS.

## Log (a timeline, newest first)

- **2026-12-21 — The pre-move round, after the LDS's review of the notebooks up to Evaluation
  (0.8.0).** Four changes, built together and reviewed by the EDS on 2026-12-22:
  - **One entity per config and per environment file** (D-034, D-129, D-130, D-136). The config
    names its `entity` at the top and its sources under `data.sources`; the environment file
    names one `entity` with a flat `sources`; no function or CLI command takes an entity
    (`init --entity` writes the config's line). A config under another entity's environment
    file is refused, and so is a model input another entity saved. The data-definition and
    target-spec hashes keep their values, so EDA and Feature Checks folders and audit logs
    stay; the config hash moves.
  - **Names and choices are checked where they are entered** (D-125 (h)). A `set` naming an
    unknown column is refused when it is recorded, every stage checks the config's column
    names before its first Spark job (`config/names.py`), `evaluation.skip_views` and
    `training.search_space` parameter names are checked at config load, and a candidate
    pattern that matches no column is refused. Every recorded decision prints its number and
    the call that undoes it.
  - **For a first-time user** (D-043 (e)). Two templates kept in step by a test: the short
    `conf/base/TEMPLATE.yml` to copy and `TEMPLATE_reference.yml` with every field explained.
    Notebook `00_audit_log` teaches the audit log on its own, the decision sections of 02 to
    05 shrank to their calls, and the guide cells of 01 to 07 are bullets. The baselines
    table shows the model's train (out-of-fold) numbers, and an unregistered card says its
    sign-off and lifecycle are filled on the registered copy. The notebooks for reviewing the
    framework itself (the two code-reading helpers, the synthetic-data tour) moved to
    `notebooks/review/`, which `init` does not copy.
  - **Evaluation warns when the `decision` changed since the run was trained**
    (`decision_changed_after_training`, in the report and on the card; no refusal): a
    baseline or a metric edited after training results existed no longer passes silently.
  - **Docs.** A new top-level `README.md` and `docs/guides/identities.md`, the guide to the
    hashes and what a change reruns (the one doc with diagrams, D-072 (aa)).

  After the upgrade from 0.7.0: change the config and the environment file to the new shape
  (the refusal says how), rerun Feature Checks (its stored proposed calls still carry
  `entity=`) and train again: a run is evaluated, compared and registered by the major and
  minor number that trained it, so a 0.7.0 run is passed over and a 0.7.0 version is refused
  at scoring. No migration before release 1.0 (D-007 (c)).
- **2026-12-17 — The EDS's review of M2.4's steps 3 and 4: the fix round.** The training budget
  is 60 trials at both levels (D-132). The sign-off gate compares entry numbers only, an
  exclusion is recorded once and `update_reason` corrects a person's reason in place (D-142 (a),
  D-125). A scoring call names its use cases, a batch id is the call's time and the version,
  and a categorical converted for scoring is no refusal (D-143). `check_environment` can
  install the pins (`install=True`, D-144 (f)). The one-page model card gained a train
  (out-of-fold) column, the configured slices and its considerations as sentences. `init`
  takes the entity. `docs/guides/bank_setup.md` became two guides: `getting_started.md` and
  `bank_move.md`.
  The audit log can be tidied: `tidy_log` (`decide --tidy`) saves the whole log as one file
  and removes the stage-written entries no longer needed, each kept entry keeping its number, and a
  registered version carries the entries in force for its run (D-125). The move's guide is
  now what to change first and what to look at, stage by stage, on the first use case.
- **2026-12-17 — M2.4's last major step built: for users and the move (0.7.0).** Notebook
  `07_inference`; notebooks 01 to 06 run on a use case other than the example once `init` has
  set the config; `docs/guides/getting_started.md` (a first run inside) and `docs/guides/bank_move.md` (the
  move, with the list of what can only be tested there) and `docs/guides/bank_build_faq.md`. The whole-stage
  reviews (holistic, compatibility, bank parity, an ML audit of the fix rounds) found no
  blocker; their fix round closed one order that passed the sign-off gate, bound three more
  record keys on open, made `read_scores` check a record against its folder, widened the
  eligibility screen, fixed ANSI mode off, added two rows to `check` and made a model-input
  save refuse to drop another use case's target. The run-through on canonical took three use
  cases (two on one model input, one regression) from their configs to registered versions
  and one scoring call through the notebooks and the command line; a reinference and the
  `executors` mode gave every client the same score. It needed `max_iter: 50` and a 3 GB
  driver on the laptop. Steps 3 and 4 wait for the EDS's joint review; the zip follows it.
- **2026-12-16 — M2.4's third major step built: inference.** `run_inference` scores registered
  versions on one period for any number of use cases and publishes one batch per use case under
  one batch id (`<shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`, the
  scores and `_batch.json`); `read_scores` returns the newest batch per period; the CLI has
  `infer`. On the validation period every eligible client is scored once and each labelled one
  gets exactly the score Evaluation stored. The close audits (the ML chain, compatibility, silent
  failures, the build against the spec) found no wrong score; their findings changed the plan
  (only the chosen version's record has to be readable), reinference (refused when the model
  under the stored name is another), the version store (a record is bound to its verified
  content on open) and the batch's record (the model library's version, the scores' schema
  version). Step 3 waits for the EDS's review; step 4 (the notebook, the run-through, the zip)
  follows.

- **2026-12-15 — M2.4's first two major steps built: the ground, then the records and
  `register`.** Step 1 moved the pins to the workspace's versions and built the transport, the
  shared root, scoring on the driver and the environment check (D-144); the EDS's review 1
  closed the same day. Step 2 changed what Target Factory to Evaluation write for the last time
  before the move: the target rule `flag_goes_down`, a NaN target as no label, the labels
  `product` and `activity`, documents that name no run, a sign-off whose signature covers each
  feature's kind, level order and direction, the one-page card, the pinned draws and
  `definition.json`. On that it built the version store and `register` (D-142). Every stage
  format moved, so EDA, Feature Checks, Training and Evaluation run again once per use case,
  and every earlier sign-off is given again. Step 2 was taken as reviewed on 2026-12-16.
- **2026-12-11 — The Phase 2 plan re-drawn around the bank.** The business wants the crunch's
  insights refreshed within weeks, so the EDS replaced the plan of 11-10 (two build rounds, each
  followed by a run-through; a December pre-release on 12-18 with exit points close to final;
  release 1.0 by 02-19). The plan now has three stages (D-022 replaced in place): M2.4 becomes the
  bank build, the last build before 0.x moves into the bank as a trial, not an official release
  (`register` to HDFS and inference from registered versions; `promote`, `deploy`, the production
  tier and Monitoring move to M3); then the EDS redoes the crunch's ten use cases inside the bank
  (M2.5) beside the 1.0 build-out (M3, M4); then a backlog sweep and release 1.0 (M5), dated when
  the build-out closes. The roadmap holds M2.4's exact scope and its four open points.
- **2026-12-09 → 12-10 — M2.3's review closed at 0.6.0; the Claude configuration audited.** The
  EDS's review of Training and Evaluation ran a second iteration and a last batch: selection gained
  its fourth rule, three search refusals became warnings and the importance measures were reworked
  (D-140 (c), (e), D-141). The EDS closed the review on 12-10 at version 0.6.0; the stage formats
  moved, so a run trained before is trained again. The stage's working notes were deleted, and
  what lasts moved to the modelling FAQ, the Training and Evaluation docs, the roadmap and the
  config doc.

  The Claude configuration was audited and aligned (D-072 (a), (b), (o), (p), (u), (v)): process
  follows the task's size, the specialised review agents run once per major step, agents and
  skills cite `CLAUDE.md` instead of restating it, and `/bank-zip` builds the zip for the bank.
  The docs were cut to the current state on 12-10 (D-072 (w), `CLAUDE.md` §8): a status row of
  one or two sentences, this log as weekly entries, the roadmap without its expired plan items
  and built backlog bullets, a decision row as the rule with a pointer, a glossary entry as a
  concise definition. `/trim-docs` repeats the review at each stage's close.
- **2026-11-16 → 11-24 — M2.3 Training and Evaluation built, audited and reviewed once.** Training
  was built on 11-16 (major step 2; D-139 and D-140 extended, D-132: `run` with no stages trains a
  model) and Evaluation on 11-17 (major step 3, version 0.4.0, D-141 extended), each for a binary
  and a regression target, with the guided notebooks 04 and 05, the model results report and the
  model card. EDA's stage format moved, so EDA and Feature Checks rerun once per use case. The EDS
  took steps 2 and 3 in one joint review.

  An independent audit of both steps (11-22) was answered by the EDS item by item, and every
  approved fix was built on 11-23 at version 0.5.0 (D-139–D-141 extended, D-041's one exception,
  OD-29 opened). The reviews and the ML audit found no leak and no split or time violation. The
  EDS's first review iteration was built on 11-24 (D-140 (e), D-141 (f), (j), (k)); the joint
  review stayed open.
- **2026-11-11 → 11-14 — M2.3 Modelling designed; its step 1 built.** The design of Training,
  Evaluation, the model card, the bundle and the sign-off opened on 11-11 with ten research pieces
  and closed on 11-13 after three question rounds: four families in the default list, monotone
  constraints in M2.3, no gates. The build plan has three major steps: the spec with Foundations,
  Training, Evaluation. Step 1 was built on 11-14 (D-139–D-141): the config fields, the client
  folds, the encoder, four model families, the bundle and numbered runs. The EDS reviewed it on
  11-16.
- **2026-11-09 → 11-11 — M2.2 reviewed and closed; synthetic data 0.6.0.** The EDS's first review
  of Feature Checks was applied on 11-09. A codebase review of the whole package was built in four
  waves on 11-10 (D-136–D-138), and the EDS's remarks on it on 11-11 (D-137: where the data
  physically is joins each stage's identity). The EDS closed M2.2 on 11-11 at version 0.3.0; its
  working notes were deleted once the questions and answers had moved to the EDA and Feature Checks
  FAQ.

  Synthetic data 0.6.0 (11-10) gives every Feature Checks finding a trap that must raise it and a
  control that must not (D-064). The Phase 2 plan was agreed on 11-10 and moved into the roadmap
  (D-022). Working rules: the EDS is the decision-maker and nothing waits for the LDS's review
  (D-072 (n)).
- **2026-10-30 → 11-07 — M2.2 Understanding designed and built.** The design of EDA, Feature
  Checks, the feature ledger and Reporting opened on 10-30 with four research surveys and settled
  on 11-02 after four question rounds (D-134–D-137). The plan was approved on 11-03 (routing
  budget, D-072 (l)). The stage was built in three major steps: the foundations on 11-03, EDA on
  11-04 with reviews 2 to 4 applied on 11-05 and 11-06 (D-138), and Feature Checks on 11-07 at
  version 0.3.0. EDA went to the LDS's review while Feature Checks was built.
- **2026-10-25 → 10-30 — M2.1 Foundation built; the integrations narrowed.** M2.1's design settled
  on 10-26 (D-129–D-133, OD-25 closed) and was built in three major steps: the config spine and the
  environment adapter, Target Factory, then the dataset with `run` and the first guided notebook,
  at version 0.2.0 on 10-27. The EDS's reviews of 10-26 and 10-28 reworked eligibility and the
  labels, and an addendum on 10-28 made the unit of analysis a configurable period (D-088, D-125,
  D-129, D-131 extended). Synthetic data went from 0.5.0 (10-25, ten trap columns) to 0.5.3.

  On 10-30 the EDS narrowed the integrations: every deploy points the model's source tables at the
  data observability framework and nothing is built for it (D-021 (b) replaced, D-040, OD-13
  narrowed); the feature store leans towards an example notebook that saves a dataset joined like
  any other source (OD-26).
- **2026-10-22 → 10-23 — The planning thread closed; the decision log compacted.** A fourth round
  of answers on 10-22 made the Phase 2 plan the working assumption (OD-01 open until the LDS's
  review and stakeholder buy-in) and designed the decision audit log. The decision log was
  compacted from 128 to 58 rows, a superseding decision replacing its row in place (D-072 (g)). On
  10-23 the EDS answered the inconsistency sweep: EDA and Feature Checks use all clients and the
  split comes after them (D-030), one sign-off gate after training (D-031).
- **2026-10-19 → 10-21 — Synthetic data accepted (M1); the Phase 2 scope shaped.** The EDS applied
  a first review of the synthetic data generator on 10-19 and approved it; the LDS accepted it on
  10-21 (M1). The outcomes of the CDS design meeting of 10-15 were integrated on 10-20: the CDS
  leaves the design to the EDS and the LDS, and a person signs off every feature. Phase 2 modelling
  is binary and regression with FLAML only; the predefined path and Optuna move to Phase 3. A
  holistic review and its answers shaped the plan as milestones per stage, December a pre-release.
- **2026-10-12 → 10-17 — Design baseline (M0); synthetic data built.** The design baseline of 10-12
  rebuilt `CLAUDE.md`, the project, architecture, roadmap and glossary docs from three review
  rounds and the LDS's notes; Data Creation became Target Factory and Tracking became Monitoring.
  The worknotes (sync page, log, handovers) were shared with the LDS. A holistic review of the
  baseline on 10-13 settled that each use case pins its framework version. The synthetic data spec
  was completed on 10-16 and the generator built on 10-17, with the canonical dataset.
- **2026-09-30 → 10-05 — Repo bootstrapped for Phase 2.** The repo got `CLAUDE.md`, the docs tree,
  the component docs, skills and subagents, requirements pinned to bank parity and an empty
  `core_modelling` package; the crunch code moved to `legacy/propensity_crunch/`. On 10-05 the
  first vendored skills were adapted and the `pyright-lsp` plugin enabled.
