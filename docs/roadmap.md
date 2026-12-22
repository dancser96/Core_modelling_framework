# Roadmap

**Verdict:** Phase 2 reaches release 1.0 in three stages (D-022). First M2.4, the last build
before the bank: 0.x does what the crunch did, with `register` to HDFS and inference from
registered versions, and moves into the bank's internal repo as the **pre-release: a trial, not an
official release**. Then two tracks side by side: inside the bank the EDS redoes the crunch's ten
use cases on 0.x and a few data scientists try it; outside, the 1.0 build-out adds what release
1.0 still needs. Last a backlog sweep and release 1.0, the first change request (D-021), dated
when the build-out closes. It is milestones per stage, not a task board (D-022). Release 1.0 also
integrates, thinly, with the feature store, and a production model's source tables are pointed to
the data observability framework at deploy; LLM-assisted modelling comes in Phase 3 (D-021). This
file holds the plan and the **open decisions**. Current status lives in `docs/UPDATES.md`; settled
decisions in `docs/decisions.md`.

Roles and the daily Lead DS sync: `docs/context/project.md` → People and rhythm. Sync preparation:
`/brief`.

## Phases

| Phase | Ends when | Status |
|---|---|---|
| Original plan, Phases 0–1 | — | Overtaken by the crunch |
| Crunch | First products scored end to end | Done (`legacy/propensity_crunch/`) |
| **Phase 2** | The definition of done below is met: release 1.0 | **In progress** |
| Phase 3+ | — | [Phase 3 wishlist](#phase-3-wishlist) below |

**Phase 2 definition of done:** owned by `docs/context/project.md` → Scope (D-021). In short: new
use case → production scores with only a config and the guided notebooks; every component at least
thin, plus the integrations of D-021; LLM-assisted modelling comes in Phase 3.

## Depth levels (D-022)

| Level | Meaning |
|---|---|
| **Full** | Every planned capability; documented |
| **Deep** | The main capabilities built and working on synthetic data; known gaps listed in the component doc |
| **Thin** | Works end to end with minimal features; real interface, config section and artifacts |
| **Stub** | Config section, artifact schema and interface exist; the body does the minimum or raises a clear "not implemented" |

Tests are a milestone criterion, not part of a level: light at the pre-release, every function and
CI / Sonar by release 1.0 (D-014).

## Phase 2 plan
Set on 2026-12-11 (D-022). The business wants the crunch's insights refreshed within weeks, so
the bank comes before the rest of the build. The dates are yardsticks, not commitments.

1. **Stage 1, the bank build** (M2.4, 12-14 – 12-23): what 0.x still lacks to do the crunch's
   work inside the bank, then a run-through and the move.
   [Exact scope](#m24-the-bank-build-exact-scope) below.
2. **Stage 2, two tracks side by side** (from the move, through January into February):
   - **inside the bank** (M2.5): the EDS redoes the crunch's ten use cases on 0.x and refreshes
     their scores; a few data scientists try it; feedback comes back in words;
   - **outside** (M3, M4): the 1.0 build-out, which adds what M2.4 left out and takes in the
     feedback.
3. **Stage 3, the sweep and release 1.0** (M5, dated when M4 closes): the backlog swept, the 1.0
   hardening, a run-through, then release 1.0, submitted as the first change request; production
   follows once it clears.

Why this shape:
- Real use cases on real data, on a version that does what the crunch did, show what to deepen
  before the rest is built, and the business gets refreshed insights from the same work.
- 0.x inside the bank is a trial: it promises nothing (D-007 (c)), writes only to the workspace
  and the sandpit, and has no production step. Whoever uses it is told so.
- The skeleton comes first: M2.4 and M3 make every stage thin end to end before M4 deepens, so
  problems between stages surface early. The exit points (`glossary.md`) come close to final in
  M3, since the downstream teams plan on them and from release 1.0 they only grow (D-007).
- A run-through precedes each move into the bank, the pre-release's and release 1.0's, so the
  release checklist is tested once before it counts.

| # | Milestone | Dates | Done when | Status |
|---|---|---|---|---|
| M0 | Design baseline | to 10-12 | Docs rebuilt from three review rounds and the LDS's notes | Done 2026-10-12 |
| M1 | Synthetic data + local Spark harness | 10-13 – 10-21 | `synthetic/` (~100k × 24 months, traps, oracle) generated into `data/01_raw/`; Spark fixtures; the second task chosen | Done 2026-10-21, accepted by the LDS |
| M2 | The walking skeleton, as far as the bank: stages M2.1–M2.5 below | 10-26 – end of January | `run` end to end on synthetic data, from Target Factory to scores from a registered version; nothing the crunch did is missing (D-037); the crunch's ten use cases redone inside the bank | In progress |
| M3 | 1.0 build-out, part 1: the rest of the lifecycle and the exit points | January, beside M2.5 | `promote` and `deploy` to a production-tier path and inference from it, on synthetic data; the monitoring frame; the LDS has reviewed the exit-point shapes; calibrated scores match the oracle's probabilities on synthetic data (D-049) | — |
| M4 | 1.0 build-out, part 2: depth and integrations | into February, after M3 | Each item closed by the EDS, the bank track's feedback among them | — |
| M5 | Backlog sweep → release 1.0, the first change request (D-021) | Set when M4 closes | The definition of done (D-021), plus CI / Sonar; shared formats freeze from its first row in the bank (D-007) | — |

**M2's stages:**

| Stage | Dates | Goal | Status |
|---|---|---|---|
| M2.1 Foundation | 10-26 – 11-02 | One config gives the train, test and validation frames, with eligibility and split logs | Closed by the EDS (0.2.0) |
| M2.2 Understanding | 11-03 – 11-13 | The traps are flagged, the EDA + Feature Checks report opens offline and reads well, the ledger shows each feature's trail | Closed by the EDS 2026-11-11 (0.3.0) |
| M2.3 Modelling | 11-16 – 12-10 | A calibrated model beats the baselines and never the oracle; the four families round-trip without pickle; no CV fold mixes a client's rows (D-106) | Closed by the EDS 2026-12-10 (0.6.0) |
| M2.4 The bank build | 12-14 – 12-23 | Register to HDFS and score from registered versions, on a cluster as on a laptop; packed and ready to move | Built (2026-12-17, version 0.7.0), the run-through on canonical done; steps 3 and 4 in the EDS's review, the zip on the EDS's word |
| M2.5 In the bank | From the move to about the end of January | 0.x runs inside the bank; the crunch's ten use cases are redone and their scores refreshed; a few data scientists have tried it | — |

### M2.4: the bank build (exact scope)
**Goal.** 0.x does inside the bank what the crunch did end to end (D-037), for the same ten use
cases, and is fit for a few data scientists to try: the stages from Target Factory to Evaluation
as built, then `register` to HDFS and scoring from registered versions. Nothing of the production
tier. It closes at version 0.7.0.

**In scope**

| # | Piece | What is built | Why now |
|---|---|---|---|
| 1 | Transport | Python reads, writes, lists, copies and renames files through the Hadoop file library the Spark session holds, in one place in the environment adapter, for the workspace's disk and an `hdfs://` path alike (T2–T4, D-144); the environment file gains one shared root, `roots.shared` | Inside the bank, registered versions and scores live on HDFS |
| 2 | Paths Spark touches | A path without a scheme means the workspace's disk and reaches Spark with `file://` in front; the model input's place may be an `hdfs://` path, its sidecar written through the transport; Evaluation's scores table stays in the run folder | Inside the bank a path without a scheme resolves on HDFS, and Spark runs on the workspace machine (seen there on 2026-12-14) |
| 3 | Driver mode | The scoring and the encoding shares run on the driver in chunks or on Spark's workers, chosen in the environment file (`spark.python_on`, default `driver`); the baseline position needs no Python on the workers in either mode | Spark's workers inside the bank have the model libraries (seen on 2026-12-14) but not yet the framework; the crunch scored on the driver |
| 4 | Register | `register`: its gate (a named run, evaluated and signed off, registered as it was trained); a version `v001`… per use case under the shared root, published whole by one rename and hash-verified at every open, holding the bundle, the resolved config, the audit-log entries in force for its run as one file, the model card, the drift reference and the three reports; `registration.json` as its record; a listing and a local fetch of versions (D-142) | The crunch's promoted store, as an explicit, gated step (D-033) |
| 5 | Inference | Scoring for one or many use cases: each one's latest or named registered version, on one named period; eligibility and features from the version's resolved config (`CLAUDE.md` §4.9); the checks before a score is written; one batch folder per use case and call, kept beside the earlier ones, with its record; reinference from a stored batch; registered versions only (D-143) | The crunch's scoring, manifest and reinfer (T6, T7) |
| 6 | The one-page model card | A printable one-page form of the model card, simple in this version; no overview across use cases is built | A model is easier to discuss with others from one page |
| 7 | For users | Guided notebooks 06 (register), 07 (inference) and `00_environment_check`, thin; `init <folder> --config <name> [--entity <name>]`, which copies the notebooks and the config template out of the clone; two guides, a new user's first use case and the move of a zip into the bank with the list of what to test inside; the bank's session settings in the example environment file | A few data scientists start without the EDS beside them |
| 8 | Before the move | The test hardening decided under OD-29 (the seeded draws pinned by tests; the level-factor bootstrap on a hash the framework owns); `definition.json` beside each audit-log folder; a review of every JSON file the framework writes, each duplicate removed; the pins moved to the versions the workspace has; the review agents and a fresh-context holistic review on the whole stage; the full suite once; the run-through; `/bank-zip` | From the move on, configs, decisions and runs are kept inside the bank |
| 9 | A target rule | `flag_goes_down`, the mirror of `flag_goes_up` | Churn; the ten use cases are all `flag_goes_up` |

Both tasks: nothing in register or inference is task-specific (the column is `score`), so a
regression run registers and scores as a binary one does.

**Left out, and where it goes**

| Left out of M2.4 | Goes to |
|---|---|
| `promote`, `deploy`, the production tier, `production.json`, the production retrain check | M3 |
| The registry tables (M3) and the model inventory (OD-14) | M3, M4 |
| Monitoring beyond the drift reference Evaluation already writes | M3 |
| The scores table's and the manifest's shapes close to final (0.x's are thin and promise nothing) | M3 |
| Labels for scored periods | M4 |
| MLflow, the feature store, the data observability step | M4 |
| HDFS for the local tier (the audit log, EDA, Feature Checks, the runs) | Not planned: it stays in the workspace, as the crunch's runs did |
| Migrations, hash stability across releases, typed parquet schemas, the frozen run folder, scoring a version an earlier framework version registered | M5, the 1.0 hardening |
| Tests for every function; CI / Sonar | M5 |
| Notebook guidance beyond thin; the corporate theme | M3; M4 |
| Feature rollups: the crunch's Data Creation also built backward-window feature columns, the framework builds targets only | Not planned: the ten use cases read the crunch's enriched panel or the mart as sources (OD-19) |

**Where 0.x keeps things inside the bank** (D-136). The local tier (the audit log, EDA, Feature
Checks, the runs with Evaluation's scores table) stays on the workspace's local disk, where its
reports open and where Spark itself runs. HDFS takes the model input, at the place its source
entry names, and what leaves the workspace: registered versions, with their reports, and scores,
both under `roots.shared` (D-144). The workspace's disk outlives a session (the EDS's confirmation: the crunch kept
its runs there).

**Upgrades inside the bank** (D-007 (c)). The ten use cases stay on 0.7.x, which takes only fixes
that move no hash and no stored format; anything else lands in a later version they need not
adopt before release 1.0. So nothing migrates and no run folder is frozen before 1.0; a
registered version is scored with the version that registered it (D-047), and `definition.json`
(piece 8) lets a later version re-key an audit log kept inside.

**Done when**
1. On synthetic data, two use cases that share one model input go from their configs to one
   scoring batch through the guided notebooks and the CLI, and a regression use case registers
   and scores too.
2. `register` refuses a run that is not evaluated or not signed off, or whose final features
   were excluded or flagged after the sign-off, and names every such decision made between
   training and the sign-off; a registered version read back from the shared root verifies its
   hashes; a scoring call publishes one batch per scored use case; reinference from a stored
   batch gives the same scores.
3. The same runs give the same scores with `python_on` set to `driver` and to `executors`. The
   transport is tested on local folders through the same Hadoop library that reaches HDFS; its
   two exclusive operations were also run on HDFS inside the bank on 2026-12-14.
4. The run-through on canonical is done and its fix list closed, the full suite passes, and the
   zip passes the names scan and the bank-parity check.

**How it is built.** The stage opens with its design round (research, a holistic review, the
two-tier plan, `CLAUDE.md` §1) and has four major steps, each ending in the EDS's review:
(1) the spec, the transport, the paths and the driver mode; (2) the last changes to what the
built stages write, then register; (3) inference; (4) for users and the move.

### Stage 2: in the bank (M2.5) beside the 1.0 build-out (M3, M4)
**M2.5, in the bank.** The EDS's own work inside. Code flows one way, so every finding and every
change made inside comes back in words and is re-applied here before the next zip.
1. **The move:** the zip into the internal repo, the package installed in the devcontainer, the
   environment file filled (the session's settings, the sources as tables, the roots).
2. **First-day checks,** before any use case; the results go to `docs/context/environment.md`:
   - the environment check (`00_environment_check`): a write and an exclusive rename on each
     root, and `get_spark_session` against the workspace's own settings (it fails loud on any
     difference). Both exclusive operations were seen to refuse on HDFS on 2026-12-14;
   - Spark's Python workers: the model libraries import there (seen on 2026-12-14, on the
     workspace machine itself); the framework must import there too before `python_on` moves
     to `executors` (beside T40);
   - plotly in the bank's JupyterLab, opening time included, with a beeswarm hover on a large
     and a tiny value (250,000 and 1.234e-05);
   - the first import writes matplotlib's font cache into `$HOME`, on the driver and on each
     worker, which a read-only home would refuse;
   - one model from one config at two thread counts (`threads` in the environment file) with
     categorical features: the saved models were byte-identical at 1 to 8 threads for every
     family on the development machine only.
3. **The use cases:** one end to end first, from its config to a registered version and scores;
   then the other nine; then one scoring call for all ten, the refreshed insights.
4. **A few data scientists** try it on a use case of their own, from the setup guide.
5. **Feedback** is sorted as it arrives: a fix for 0.7.x (carried in as a new zip), an item for
   the build-out (M3 or M4), or the backlog (M5). The bank-size timings of Training and
   Evaluation are measured here.

**M3, the 1.0 build-out, part 1:** every stage thin end to end, the exit points close to final.
- `promote`, `deploy` and the production tier, with `production.json`, the registry events and
  tables, and the production retrain check (D-033, D-052, D-111);
- inference from the production version; the scores table's and the manifest's shapes;
- the monitoring frame: four layers, tables with flags, the report (D-040);
- calibration: the oracle check under downsampling, fitting the calibrator at the true rate,
  the curves on canonical (D-049);
- the guided notebooks' guidance, with the LDS as the proxy user.

**M4, the 1.0 build-out, part 2:** depth where the bank track showed it matters, both
integrations, regression end to end; the levels are in [Depth per component](#depth-per-component).

### Stage 3: the sweep and release 1.0 (M5)
- The [backlog](#backlog) swept: each item built, moved to Phase 3 or dropped.
- The 1.0 hardening: the hashes and their versions (OD-29), typed parquet schemas, the frozen
  run folder, migrations from the first released config, and a registered version read and
  scored by every later framework version (its record, bundle and resolved config; a frozen
  version scored by the test suite, D-047). Two candidates from M2.4's audits: an older version
  verified by its files' hashes and the scheme numbers it stores, its config hash recomputed
  only under the scheme that wrote it; and a small scoring fixture stored in each version (rows
  with their expected score), which a later framework rescores before it publishes. The public
  functions' optional arguments become keyword-only.
- Tests for every function; CI / Sonar (D-014).
- A run-through as the release rehearsal, then release 1.0 and its change request.

### Depth per component
Levels as in [Depth levels](#depth-levels-d-022). "Shape final": the output's schema is close to
final (an exit point) while its content is thin. "Nice to have": done only if the build-out has
room; the first cut. Stage 5 (integrations and release) runs in M4 and M5.

| Stage | Component | Pre-release (0.x, after M2.4) | Release 1.0 | Nice to have |
|---|---|---|---|---|
| 1 | Config spine (YAML, levels, identities, decision audit log) | deep | deep | A command showing where each resolved value came from |
| 1 | Environment adapter | deep; the transport for what Spark writes and what leaves the workspace; verified inside the bank in M2.5 | deep | — |
| 1 | Dataset (window, split, sampling) | thin (uniform negative downsampling, D-117) | deep (simple sampling: options 1, 2 or none, D-117) | — |
| 1 | Target Factory | thin (two binary rule families, lineage) | deep (other rule families, labels for scored months) | Incremental builds |
| 2 | EDA | as built in M2.2 (every view of `eda.md`); report presentable | deep (what the bank track shows is missing) | Pivot functions |
| 2 | Feature Checks | as built in M2.2: all five steps, stability included | deep | — |
| 2 | Feature ledger | thin | deep (joined with the audit log) | — |
| 2 | Reporting | thin (HTML, embedded plotly, styled tables) | deep (theme file) | — |
| 2 | Synthetic data | as accepted (M1) plus the LDS's noise, constant, redundant and very-low-fill columns (0.5.0) and a trap and a control for every Feature Checks finding, the `unstable` kind included (0.6.0) | as the pre-release | — |
| 3 | Training (FLAML) | as built in M2.3: client groups (D-106); calibration: Platt and beta for binary, the level factor for regression, with the prior-shift offset (D-049) | deep (categoricals, automated selection; fitting the calibrator at the true rate, decided in M3; retraining keeps the data definition, D-052); bundle shape final | — |
| 3 | Evaluation | as built in M2.3 (the report's views, reliability among them, D-141) | deep (comparison, stratified) | Window ablation and the sweep function |
| 3 | Model card | as built in M2.3, its sign-off and lifecycle parts filled by `register` | deep; shape final | — |
| 4 | Lifecycle (register / promote / deploy) | `register` only, thin: an immutable version on HDFS and its event | deep (promote, deploy, registry tables, inventory); records shape final (D-111) | — |
| 4 | Inference | thin: registered versions, one batch for many use cases, manifest, reinference | deep (the production version by default); scores table and manifest shape final | — |
| 4 | Monitoring | — (the drift reference only) | frame deep, content light (D-040); shape final | — |
| 4 | CLI and Python API | thin | deep | — |
| 4 | Guided notebooks | thin | deep (guidance reviewed by the LDS) | — |
| 5 | Feature store integration | — (learnt inside the bank during M2.5) | thin | — |
| 5 | Data observability (a deploy step, nothing built; D-021) | — | the step in the deploy docs | — |
| 5 | MLflow (registry, experiment tracking; if confirmed available, D-111) | — (the own records map onto it) | thin | — |
| 5 | Regression | to Evaluation, plus register and inference | end to end | — |
| 5 | Tests | invariants, migrations, bundle round trip, e2e on `unit` | every function; CI / Sonar | — |
| — | LLM-assisted modelling | — | — (Phase 3) | — |

### Work streams beside the critical path
- **The first change request** (release 1.0, the framework only, D-021): if the bank allows,
  start its first-time steps (security review of the saved formats, the deployment path) while
  the EDS is inside for M2.5, using the pre-release as material, so only the final submission
  waits for 1.0 (unverified: the freeze's dates and the process are unknown).
- **The feature store:** learnt inside the bank during M2.5, designed and integrated in M4
  (OD-26).

### Assumptions and how each block ends
- The EDS works on the framework with Claude and reviews every line; in stage 2 that time is
  split between the two tracks, the bank track first while the insights are due. The LDS reads
  30–60 minutes a day.
- The move copies code into the internal repo and needs no change request; nothing in the plan
  needs one before release 1.0. The year-end change freeze is long and its dates are unknown.
  External teams are unavailable until a session is booked, and nothing on the critical path
  depends on them before M4.
- One memory-heavy job at a time on the 8 GB Mac; the WSL2 PC takes M4's heavy comparisons.
- Each of M2.4's major steps, M3 and each M4 item ends in the EDS's review with a review guide
  (D-003); the LDS's review is input that arrives when it arrives (D-072 (i), (n)), and the EDS
  asks the LDS's view on the short-term open decisions below. A fresh-context holistic review
  closes M2.4 and M4, before their run-throughs.
- A run-through: the EDS takes one use case from config to scores through the guided notebooks
  and the CLI, on the canonical synthetic data, as a user would; the LDS reads the reports and
  the exit points. Findings become a fix list; nothing new is built.

### Risks to this plan

| Risk | Trigger | Response |
|---|---|---|
| 0.x fails on the cluster in a way synthetic data cannot show (HDFS, executors, Spark settings) | A first-day check fails | The driver mode and the crunch's storage layout are the fallbacks already built; a fix zip follows within days; the ten use cases wait for it |
| The bank track eats the build-out | Two weeks without a closed build-out step | The insights first, then M3 before M4; release 1.0 moves, and what is cut is decided at M5's sweep |
| A change made inside the bank drifts from the repo | A fix exists inside only | Reported in words the same day and re-applied here before the next zip (`docs/context/environment.md`) |
| An upgrade of 0.x orphans decisions or runs kept inside the bank | A needed fix moves a hash or a stored format | 0.7.x takes only fixes that move neither; else the use case reruns from EDA, its audit log re-keyed through `definition.json` |
| Review backlog grows | More than five items on the sync page's review list for a week | The LDS reviews designs and ML-critical code only; the EDS reviews with review guides |
| An exit point's shape changes after M3 | A downstream team needs a different shape | Cheap until release 1.0's first shared row (D-007); collect the changes before M5 |
| The build-out is too full | M4 behind plan in its third week | Cut the nice to haves, then depth in EDA and Evaluation. The integrations, regression and tests stay (D-021, D-022) unless the CDS agrees otherwise |
| Memory on the 8 GB Mac | An out-of-memory error | The `dev` preset of about 20k clients for daily work; the WSL2 PC for comparisons |
| The first change request is slow | Its first-time steps can't start before 1.0 is final | Release 1.0 reaches production later than it is ready; tell the CDS early |

## Backlog

**Phase 2** (milestone in brackets; detail lives in the component docs):
- EDA and Feature Checks: warnings as records with their advice (`{code, values, text, why,
  what_to_do}`, shown where they fire), as Training's and Evaluation's are; today they are
  sentences. It changes both stage versions, so before the 1.0 freeze (the EDS, 2026-12-09) —
  `eda.md`, `feature_checks.md`
- Training: pruning's per-client noise measurement is a simplification candidate. It doubles
  the pruning fits and decides nothing; once runs inside the bank show whether the per-client
  bar ever differs materially from the rule's, drop it or fold it into the rule (the EDS,
  2026-12-09) — `training.md` → Selection
- Feature Checks: run `client_constant` on time-varying features only, from the feature store's
  static/time-varying metadata once it exists (the EDS, 2026-11-04) — `feature_checks.md`
- A migration hook for the model input's sidecar (`_model_input.json`), like the config's
  `migrate`, once a saved model input must outlive a framework version inside the bank; until
  then its migration is a rebuild from the sources (M5 at the earliest) — `dataset.md`
- A saved model input does not notice new source columns (its hashes see logical names, D-131):
  compare the saved table's columns with the sources' at read and print the difference
  (candidate; seen with synthetic 0.6.0, 2026-11-10) — `dataset.md`
- Typed parquet schemas for every stage's tables before the 1.0 freeze (D-007): a text or list
  column that is all null is written as type `null` or `list<null>`, so a table's schema
  follows its data; fixed once in `write_parquet` for every stage (M5, with the 1.0 hardening;
  the EDS, 2026-11-17). Seen in Training's tables and in Evaluation's: `metrics.stratum` and
  `level` without configured strata, and an empty `strata` or `permutation_importance` table
  (T44) — `context/lessons.md`
- A frozen run folder per format version, from release 1.0's first run in the bank (D-007,
  D-139 (f)): one small trained and evaluated run committed with the tests, which every later
  version must open through the contract and score as it did, plus a test that the writers
  still write its format, so no format changes under an unchanged version. Until then the
  contract is tested on the run the suite writes (`tests/test_run_contract.py`). Not earlier: runs
  the pre-release trains in the bank need not survive an upgrade (the EDS, 2026-12-11) —
  `test_harness.md`
- Training and Evaluation at bank size, on the first runs inside the bank (M2.5): the seconds
  and the driver's memory of selection, the fold fits, the score cells and the bootstrap (each doc's
  Open questions), and whether to persist the panel, which every Spark action recomputes —
  `training.md`, `evaluation.md`, `dataset.md`
- Window ablation, "does a multi-month window beat a single month?" (a nice to have in M4) —
  design in `dataset.md`
- Target Factory: a `cap` on the target rule — `target_factory.md`
- EDA or Feature Checks suggests search bounds, and an objective for regression, from the data
  (M3/M4) — `training.md`
- Evaluation: the comparison report over many runs and sweeps (M4) — `evaluation.md`
- MLflow for the registry and experiment tracking, the Phase 2 goal: the own records (register's
  in M2.4, the rest in M3) map
  one-to-one onto MLflow; MLflow goes in with the other integrations (M4) once the platform / MLOps
  team confirms it is available, with `production.json` kept as the pointer through major version 1
  (D-111, OD-08) — `lifecycle.md`
- Guided notebooks and release examples (M2 thin, M3 guidance with the LDS as proxy user, M4 deep)
  — `run_modes.md`
- Feature store work stream: learn how it works inside the bank (M2.5), then design and
  integrate it (M4): limited to M2.1 Foundation, where a use case's data comes in,
  shown by one use case config in three source settings (the feature store, other sources, both), two of them commented out until inside
  the bank (D-021) — OD-26, `environment.md`
- Data observability (D-021): nothing to build; the deploy change request points a production
  model's source tables at that framework (written into the deploy docs with M3; done inside
  the bank at a model's first deploy) — `lifecycle.md`
- What shapes the build (D-021): the feature store doesn't (it is limited to the model input,
  M2.1 Foundation; feedback mechanisms are Phase 3); nor does the data observability framework, which
  watches source tables; MLflow shapes the registry build if it is integrated in Phase 2
- Config spine (M4): the replay flags the person entries that cite a superseded rule or stage
  entry; `show_decisions`' default view hides run outputs and resolved flags and filters by
  stage and by who decided — `config.md`
- Retraining in production: research (M4) — OD-27, `lifecycle.md`
- The first change request: [Work streams](#work-streams-beside-the-critical-path)

## Phase 3 wishlist
Long-term targets, not planned into Phase 2 (D-072). Each item names where it came from.
- Predefined modelling path tuned with Optuna, with the trade-off chart (D-020; the chart weighs
  train and test metrics, never validation, D-083).
- A Bayesian search inside the AutoML path: FLAML's BlendSearch (`hpo_method="bs"`, its local
  search plus Optuna's TPE proposing distant candidates) as a choice beside the default local
  search. It needs Optuna; it is untested on the pinned versions and its repeatability under a
  trial budget is unknown (the EDS, 2026-11-12, M2.3 design).
- An own client-grouped CV loop around the tuner (D-106, option D of the question on validation
  inside training).
- Pruning's constants as config fields: the noise columns per draw, the draws and the hits a
  feature needs (5, 10 and 7 in code today), with when-to-use guidance from the measured
  trade-off between kept noise and kept weak real features (`training.md` → Selection, "The
  constants are a trade-off"; D-140 (e); the EDS, 2026-12-09, M2.3 review).
- Advanced sampling (D-117): outcome-stratified client sampling with weights and the
  weight-aware statistics it needs; downsampling low-value rows with weights that calibrate back
  (the EDS rates it highest; closest known method: local case-control sampling, Fithian and
  Hastie, 2014); smart downsampling as a framework asset, researched in a literature round; the
  comparison of every option against the synthetic oracle, with no sampling as the reference.
- The cross-fitted categorical's SE from the data: check `CROSS_FIT_SE_INFLATION = 1.5` against
  more level counts, sizes and panel shapes, and possibly replace it with a permutation null
  (the level labels permuted within each client fold about 50 times, the SE the larger of the
  Hanley–McNeil SE and the permutations' spread), which adapts to each feature at about 50
  encodings per categorical (`eda.md` → Level encoding; the EDS, 2026-11-04).
- Sources with missing periods handled automatically. Phase 2 expects full coverage: the spine
  must have every period from the window's first to the validation period and the target
  source every period to the validation period + w, else the run is refused naming the
  missing periods (`dataset.md` → Time model). How a gap is filled or carried is designed then
  (EDS, 2026-10-29).
- Recency weighting of older months, revisited if the window ablation shows that older months
  hurt (D-117).
- Production retrains on moved or extended data: later months, all clients (train + test) or a
  longer window (D-052).
- Feedback mechanisms into the feature store, e.g. enrolling Target Factory's targets (D-021,
  OD-26).
- A probe that detects a model scoring differently after a library upgrade: a small fixed table
  scored at save and again at every load (D-051).
- A question: should `register` re-score the stored test split with each model's plain-data copy
  and fail loud on any difference? The format is verified once per model family, so one model
  exporting differently in a case the family's round trip didn't cover would go unnoticed
  (whether that can happen on the pinned versions is unverified). Phase 2 relies on the
  per-family check alone (D-051).
- A rank score beside the calibrated probability, for comparing scores across products (OD-28).
- Model documentation generated from the model card in the internal documentation standard (only
  after a model is trained and saved; checks that the necessary inputs exist).
- A question: which source of people logs (who signs off, who approves a model) should the
  framework build in? Phase 2 builds none; approvals stay in the PR and the change request (D-033).
- A question, asked once: should a metric gate come back (a minimum that the decision's metric
  must reach before `promote`)? No gate is built and the config has no gate fields. A model that misses a threshold is used
  anyway, so a pass or fail line would be decoration; the EDS and the LDS both prefer the
  comparison with the baselines shown, and the judgement left to the person who approves the
  promotion (the EDS, 2026-11-13, M2.3 design).
- A question: do we want to gate data to prevent the validation month's use, e.g. computing the
  validation metric only for a signed-off run, refusing to move the validation month once it was
  shown unless it moves by at least `w`, and listing every validation month a model was scored on
  on its card? Phase 2 shows it everywhere and trusts people (D-083).
- Framework-made pooled vs per-segment modelling decisions (uses the reserved `split` in the model
  key).
- Shadow challenger scoring (D-111).
- A third automation level, `manual` (D-023).
- A `retire` command for a registered version: a marker that the listing and "the latest
  version" respect, with its own event (D-111). Until then a version is retired by removing its
  folder, and its number is not used again (the EDS, 2026-12-14, M2.4 design).
- MLflow for the registry and experiment tracking, only if it isn't integrated in Phase 2 (OD-08); alerting outputs
  (acted on by the platform / MLOps team, D-079); richer monitoring content (D-040); retrain
  automation (the policy is recorded in Phase 2).
- Further panel tasks in D-081's order: multiclass, time-to-event. They keep the concordance's
  scale and thresholds: ordinal multiclass uses the formula unchanged, nominal multiclass the
  mean one-vs-rest concordance, time-to-event Harrell's C (the same pair counting over the
  pairs censoring leaves comparable). A series task defines its own ranking statistic (D-050).
- Series task family (forecasting, rolling validation).
- Spark-native training engine, only if a use case needs it (`dataset.md`).
- LLM-assisted modelling (the CDS is keen; D-017, `llm_assist.md`).
- Corporate report theme content, after internalisation; the theme-file mechanism is Phase 2
  (`reporting.md`).
- Repo rename to a domain-neutral name (D-001).

## Open decisions

Each row records who or what decides it. When one is settled, add a D-entry to `docs/decisions.md`
and delete the row here. **Short-term** rows must be settled to build M2.4 or to work inside the
bank (M2.5); **medium-term** rows are needed only from M3 on, or are parked. Each question starts
with its area.
The CDS leaves the design to the EDS and LDS (D-073), so a row is promoted to short-term when its
milestone comes up, and added to [Chief DS topics](#chief-ds-topics) when it changes scope or
direction or needs people outside the team.

### Short-term

| ID | Question | Current leaning / proposal | Decided by / forum | Detail |
|---|---|---|---|---|
| OD-06 | **Lifecycle:** folder layout per entity × domain: are storage permissions actually separate per entity, and do the registered and production roots need their own structure? The sandpit data root is settled (D-136: the root is the entity's area, then use case, then layer; `roots.shared` has the same shape, D-144 (c); `roots.production` follows in M3) | Production paths are separate from the sandpit (D-033, D-051), and permissions are the platform's, not the framework's (D-079); the question is only how the framework lays out its own outputs per entity × domain. Ours to decide (D-073) | EDS + LDS; permission facts from the platform / MLOps team | `components/lifecycle.md` |
| OD-30 | **Inference:** when one use case of a scoring call fails, are the others still published? | For now, yes (the EDS, 2026-12-14): each use case has its own scores folder, so a failed one is absent for that period and the call ends as an error naming it. The alternative is all or nothing, with every refusal named before any scoring. Both are established practice (dbt and Dagster block what follows a failed check; Azure ML's batch scoring tolerates failures up to a threshold); a partly written batch read as complete was the crunch's trap (T6) | EDS, with the LDS and the CDS | `components/inference.md` |

### Medium-term

| ID | Question | Current leaning / proposal | Decided by / forum | Detail |
|---|---|---|---|---|
| OD-02 | **Distribution:** where a use case lives (repo per use case / per domain / other) and how users get the guided notebooks | CDS hint: one repo per entity × domain would be good but may be idealistic; as the framework, or a use case in it, expands it may branch off, so likely something between that and today's repo per use case. Leaning: one repo per entity × domain by default, and a use case branches into its own repo when it grows. Either way a repo may hold several similar use cases, each a config and its audit log (D-006). That needs standardised upstream data per entity and domain, which the feature store may provide (OD-26). Not one shared repo with code folders; the notebooks would come with the package in the base image (leaning, unverified) and users copy them. Doesn't block M2: the walking skeleton's use cases live in this repo's `conf/base/` | EDS + LDS | `components/run_modes.md` |
| OD-04 | **Distribution:** release mechanics: zip → internal repo → internal CI → Nexus → base image. Who publishes; what must pass first (CI/Sonar); how often images are cut | Channel settled: the base image through Nexus (D-024). A use case can probably take a newer framework version within its image's year (D-047, soft); compatibility is about outputs (D-007). The first change request is release 1.0, the framework only (D-021) | EDS, with the platform / MLOps team (M5) | `components/run_modes.md` |
| OD-08 | **Lifecycle:** MLflow for the registry and experiment tracking in Phase 2: is it available inside the bank? | The shape is settled (D-111): the own records (register's in M2.4, the rest in M3) map one-to-one onto MLflow; MLflow goes in with the other integrations in M4 once confirmed; `production.json` stays the pointer through major version 1, MLflow a store beside the own records. Its default flavors pickle, which is fine in the sandpit but not for what is promoted (D-051). Confirm availability while the EDS is inside the bank (M2.5). MLflow fits the registry and experiment tracking better than monitoring (OD-13) | EDS + LDS, with the platform / MLOps team (D-079, OD-23) | `components/lifecycle.md` |
| OD-13 | **Monitoring:** tooling: what monitoring uses, what is shown and where dashboards live | Tooling and dashboards are the platform / MLOps team's (D-079). MLflow suits the registry and experiment tracking (OD-08), not tracking decay over time. The data observability part is settled: that framework watches a production model's source tables, pointed to it at deploy, and doesn't shape the monitoring tables (D-021, D-040; the EDS, 2026-10-30) | EDS, with the platform / MLOps team | `components/monitoring.md` |
| OD-14 | **Lifecycle:** model inventory design | In scope, possibly richer than registry tables | EDS + LDS | `components/lifecycle.md` |
| OD-17 | **Dataset:** the window ablation design | Sampling is settled for Phase 2 (D-117: only when the config declares it, for a rare target or the row budget; uniform negative downsampling or a random sample of clients; no sample weights); advanced sampling is on the Phase 3 wishlist. Ablation, now a nice to have at release 1.0: paired bootstrap on one validation month, plus a row-count-matched control and per-month models; the choice weighs train and test (D-083) | EDS | `components/dataset.md` |
| OD-19 | **Features:** whether the Phase 3 LLM loop needs a feature-aggregation spec | Phase 2: features come from upstream, including the feature store (OD-26); only the spec's shape is kept in mind. If the feature store holds feature definitions, the loop may write those instead of a framework spec. The aggregation list agreed as a starting point for such a spec: sum / mean / max / min / std over windows, count of non-zero months, months since last non-zero, ratios between windows, and trend | EDS | Phase 3; no owner doc until then |
| OD-20 | **Docs:** documentation approach for users (generated docs, pages, wiki…), and the glossary's reach | Parked: too early. The framework's own docs are written with Claude in our current documentation structure (D-021) | EDS + LDS | — |
| OD-23 | **Lifecycle:** who builds the registry and deployment, and at what point they join the project | The CDS routes downstream questions to the platform / MLOps team (D-079); to agree with that team whether they build these or advise. Until then the steps are thin but real (D-033): `register` in M2.4, `promote` and `deploy` in M3. The original plan had a part-time ML engineering lane for registration, the deployment path and drift alerting | EDS + LDS, with the platform / MLOps team | `components/lifecycle.md` |
| OD-26 | **Upstream:** feature store integration (D-021): how a use case reads from the feature store, alone or with other sources (point-in-time reads; how its entities and features map onto the data definition and its hash); how the work splits with the feature store team | Leaning (the EDS, 2026-10-30, confirmed 2026-12-15): little build outside the bank. The feature store is read through a client of its own Python package, and its extraction is preprocessed for now: inside the bank an example notebook (it exists there) loads features from the feature store, applies the format fixes and saves them as a dataset, which the environment file maps like any other source (a path or a table) and Target Factory joins to the others; the adapter then needs no `feature_store` format (refused at load today), and the outside-bank example's merge runs on a synthetic stand-in ([merges and mistake tests](components/test_harness.md#merges-and-mistake-tests)). Still to settle: (i) point in time: one row per unit per period holding the values as of that period, never today's values stamped on history (`CLAUDE.md` §4.1); (ii) production, not known yet (the EDS, 2026-12-15): inference reads the sources for every scored period, so the extract is refreshed by a job, not a notebook (`CLAUDE.md` §3), with the same fixes as for training (§4.9); leaning: the feature store team or an upstream job writes it as a table, read like any other, else a small framework function does the read and the fixes for both the notebook and inference; the notebook's instructions require one row per unit per period, as of that period; (iii) a saved period never changes afterwards, since the hashes see logical names, not contents (§4.10, D-079); (iv) which fixes the framework makes: the id cast, period tags and per-source key names (D-129, 2026-10-30); clashing columns are renamed in the extract. Limited to M2.1 in Phase 2; feedback into the feature store stays on the Phase 3 wishlist (D-021) | EDS after the work stream, with the feature store team | `components/environment.md` |
| OD-27 | **Lifecycle:** retraining in production. The CDS prefers models retrained in production rather than moved there | Shape settled (D-052): the bundle carries the recipe (`recipe_hash`); production refits it on the same window and clients, only the inference month moving, and passes a check against its evaluated parent (label-free agreement on the inference month, its own test-split AUC and calibration per window month, rows and positive events per month against the parent's EDA artifact, tolerances declared beforehand, never the validation month) before it scores. Retraining is the Phase 2 default, and deploying the fitted model without a retrain is also allowed (D-033). Still open, with the platform / MLOps team in M4: whether production has the data and compute to train; determinism; what "deployed" then records | EDS + LDS, with the platform / MLOps team (M4) | `components/lifecycle.md` |
| OD-28 | **Inference:** a rank score beside the calibrated probability? Scores are compared across products downstream (D-049); in the long run a rank or normalised score may serve that comparison better than probabilities alone | Not before release 1.0; probabilities with correct calibration until then | EDS + LDS | `components/inference.md` |
| OD-29 | **Identities:** how the hashes stay put across releases within a major. Today every hash covers fields left at their default, so one added field moves the data-definition hash and orphans a use case's EDA and Feature Checks folder, audit log and runs when its pin is raised (D-047); one global `HASH_VERSION` also guards the bundle and the sign-off, so bumping it for that refuses every stored bundle; and the "schema change, not a data change" message of D-088 is not built | Before 1.0's first row in the bank: hash only the fields that are set, with defaults and level fills frozen within a major; a version per hash family in place of the global one, read before a hash is compared, so a reader can say "the recipe changed, not your data" and checks an audit-log entry under the version that wrote it; `schema_version` out of the hashed dump; the seeded draws pinned by tests, and the level-factor bootstrap on a hash the framework owns in place of pandas'. Decided by the EDS on 2026-11-24, all as proposed: the hashes and their versions in the 1.0 hardening, the pinned draws and the level-factor hash with the test hardening before the pre-release moves (M2.4). The pinned draws, the level-factor hash and a `definition.json` beside each audit-log folder (what a recipe change needs to re-key it) are built (M2.4) | EDS | `components/config.md` → Identities, "Across releases" |
| OD-31 | **Identities:** should a stored resolved config be read as stored? Today every read of one (a run's, a registered version's) runs the load-time validators, and two of them depend on what is installed or built: `training.search_space` names against the model libraries' parameters, and `evaluation.skip_views` against the report's views. A later library pin or a renamed view could make a registered version unreadable at scoring | To settle with OD-29 before release 1.0 freezes the formats: validate on entry only, and read a stored config without the checks that depend on the installed libraries | EDS + LDS | `components/config.md`, `components/lifecycle.md` |

## Chief DS topics

The CDS leaves the design to the EDS and LDS (D-073); the design meeting of 2026-10-15 is recorded
in D-021, D-023, D-024, D-031, D-051, D-073, D-079. A topic is raised with him when it changes scope or direction, needs people outside
the team, or he asked to see it. Results are shown at check-ins.

| Topic | Raise when | Related |
|---|---|---|
| Feature store integration: a use case on the feature store, on other sources, and on both | The work stream has a design | D-021, OD-26 |
| Data observability: reduced to pointing a production model's source tables at it at deploy, since it checks tables and consumes no model outputs (information item) | Next check-in | D-021 |
| Retraining in production; models without pickle | Research results per model family | OD-27, D-051 |
| The Phase 2 plan, set 2026-12-11: 0.x moves into the bank after M2.4 as a trial, not a release, so the crunch's ten use cases are redone on it; the rest of release 1.0 is built alongside, and its date is set when that build-out closes | Next check-in | D-022, [Phase 2 plan](#phase-2-plan) |
| Automation levels (two in Phase 2), and how a use case moves between them | The config spine is built (M2.1); the mapping is D-132 | D-023, D-132 |
| Config format: YAML, and the decision audit log, both decided (information items, with the reasoning) | Next check-in | D-043, D-125 |
| Who builds and runs the downstream (platform / MLOps team) | If that team can't take it on | D-079, OD-23 |
| A scoring call in which one use case fails: publish the others, or nothing | Next check-in | OD-30 |
| LLM-assisted modelling (he is keen) | Planning Phase 3 | D-021, `components/llm_assist.md` |
