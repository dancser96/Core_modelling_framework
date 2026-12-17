# M2.4, the bank build: the build plan
_Written 2026-12-14, approved by the EDS on 2026-12-15 with its defaults as written · from the settled design: `docs/decisions.md` D-142
(register), D-143 (inference and the scores), D-144 (the bank environment), [answers](answers.md)
(Q789–Q874) and [questions](questions.md) (where each part stands, what is built without a
question, the cells) · the plan's own defaults, A183–A219, are in §11 · checked on 2026-12-14 by a fresh-context review against the settled design,
the code it names and its own file ownership; its findings are applied_

**Where it stands (2026-12-16): approved; steps 1 and 2 are built and in review, step 3 is being built.** Four
major steps, each ending in the EDS's review with a review guide: the spec and the ground; the
records and register; inference; for users and the move. Thirty-two minor steps, each ending in
a review subagent. Each major step is a batch with its own chat: it owns its files, and what the
next step builds on is listed in §4, so a second chat builds the next step while the EDS reviews
the current one (§3). Fable orchestrates each chat, writes the three pieces that need the whole
picture and runs one ML audit per step that touches a `CLAUDE.md` §4 path; Opus and Sonnet build
the rest (§7).

| Major step | State | Chat (handover) | Review 1 | Review 2 | Closed |
|---|---|---|---|---|---|
| 1 The spec and the ground | built 2026-12-15; review 1's fixes are in | `m2-4-s1` | 2026-12-15 | | |
| 2 The records and register | built 2026-12-15; taken as reviewed on the EDS's word ([guide](review_2.md), kept) | `m2-4-s2` | 2026-12-16 | 2026-12-16 | |
| 3 Inference | built 2026-12-16; reviewed together with step 4 ([guide](review_3_4.md)) | `m2-4-s3` | | | |
| 4 For users and the move | built 2026-12-17 (0.7.0); reviewed together with step 3 ([guide](review_3_4.md)) | `m2-4-s4` | | | |

Each chat sets its row when it starts, at each review and when the step closes.

## 1. What is built, and what is deliberately left out
**Built (version 0.7.0 at the end):** the nine pieces of `docs/roadmap.md` → "M2.4: the bank
build (exact scope)", nothing cut (Q796):
1. the transport through the Hadoop file library, and one shared root;
2. the paths Spark touches (`file://` in front of a path without a scheme; the model input on
   `hdfs://`);
3. driver mode (`spark.python_on`);
4. `register`, with a listing and a local fetch of versions;
5. inference from registered versions, with reinference;
6. the one-page model card;
7. for users: `check_environment`, `init`, notebooks `00_environment_check`, `06_register`,
   `07_inference`, the bank setup guide with the list of what to test inside;
8. before the move: the pins on the workspace's versions, the pinned draws, the level-factor
   hash, `definition.json`, the review of every JSON file, the whole-stage reviews, the
   run-through, `/bank-zip`;
9. the target rule `flag_goes_down`.

Both tasks run through every step: nothing in register or inference is task-specific, and the
regression variant registers and scores in the tests.

**Left out, on purpose** (each with its owner): `promote`, `deploy`, the production tier and the
registry tables (M3); Monitoring and PSI at scoring (M3); scoring an unregistered run (not
planned: D-143); a `retire` command (Phase 3 wishlist); an overview across use cases (Q865); a
chart on the one-page card (after the move); Hive tables over the scores (the consumer's);
wheel packaging (M5); migrations and hash stability across releases (M5, OD-29); HDFS for the
local tier (not planned: D-136); any change to the synthetic generator.

## 2. The major steps

| Step | Builds | What the EDS reviews at its end |
|---|---|---|
| 1 The spec and the ground | The pins on the workspace's versions. The settled design in the component docs, with the table of every JSON file and its proposed removals. The environment file's new keys, the transport, the model input on `hdfs://`, driver mode, `check_environment` | The component docs as the spec of steps 2 and 3 (`lifecycle.md`, `inference.md`, `environment.md`); the JSON table and its removal list; `python -m core_modelling check` on the laptop; the transport module, 150 lines, beside cell A; one Evaluation run in both `python_on` modes with equal scores |
| 2 The records and register | Everything that changes what Target Factory to Evaluation write, for the last time before the move: `flag_goes_down`, `product` and `activity`, documents without run numbers, the wider sign-off signature, Training's copy of the reports, the one-page card, the pinned draws and the level-factor hash, `definition.json`, the JSON removals. Then `register`, the listing and the fetch | A run folder beside the version registered from it; `registration.json`; the one-page card; what `register` refuses and what it warns about; two registrations of one use case |
| 3 Inference | One period's eligible feature rows, the checks, the batch folder and its record, `run_inference`, `read_scores`, reinference | One scoring call for two use cases and the regression variant; the batch's folder read back in Spark; `_batch.json`; a use case that fails; a reinference with equal scores |
| 4 For users and the move | `init`, the three notebooks, the setup guide with the list of what to test inside, the whole-stage reviews, the run-through on canonical, the close | The notebooks run end to end; the setup guide read as someone starting inside; the run-through's timings and its closed fix list; the zip |

**The line that makes the batches independent:** once step 2's review-1 fixes are in, nothing
that Target Factory, EDA, Feature Checks, Training or Evaluation writes changes again in 0.7.
Steps 3 and 4 add modules. The one file of those stages they touch is `dataset/panel.py`, where
m3.1 splits out the join and the eligibility that scoring reuses (A199); no output moves, and
the dataset's own tests pass unchanged.

## 3. Several chats at once
A second chat builds the next major step while the EDS reviews the current one, both on `main`
in one working tree. The default moment to start it is when review 1's fixes are in, so it
builds through the EDS's second review. The pieces marked *free* in §5 may start earlier, as
soon as the step before is in review 1.

| Moment | May start |
|---|---|
| Step 1 is built and in review 1 | step 2's free pieces, m2.1–m2.6 |
| Step 1's review-1 fixes are in (C1 frozen) | the rest of step 2: m2.7–m2.9. Beside them, in the same chat: `init` (m4.1) and notebook `00_environment_check`, which need only C1 |
| Step 2 is built and in review 1 | step 3's free piece, m3.1 |
| Step 2's review-1 fixes are in (C2 frozen) | the rest of step 3: m3.2–m3.4. Beside them, in the same chat: notebook `06_register` |
| Step 3 is built and in review 1 | the setup guide (m4.3) |
| Step 3's review-1 fixes are in (C3 frozen) | notebook `07_inference`, then m4.4–m4.6 |

What keeps two chats apart:
1. **A chat edits the files of its own step** (§5 names them per minor step). Review fixes of a
   step are made by that step's chat, resumed from its handover.
2. **Files that two steps edit, in order.** `model/bundle.py`, `training/run.py`,
   `evaluation/run.py`, `run_artifacts.py`, `reporting/card.py`, `runs.py` and
   `config/audit_log.py` are edited by step 1 or an earlier stage and again by step 2. From the
   moment step 2's chat starts, it owns them: a review-1 fix of step 1 that lands in one of them
   is written as one line for the other chat in `worknotes/log.md` and applied by the owner at
   its next checkpoint.
3. **Files every step adds a few lines to.** `__main__.py` (one `_add_<command>` function and
   one dispatch line per command), `tests/conftest.py` (one fixture per step), the two example
   files in `conf/base/`. The lines go in last, when the function they wire passes its tests.
4. **Shared docs** (`log.md`, `UPDATES.md`, `decisions.md`, `roadmap.md`, `lessons.md`,
   `glossary.md`, `docs/README.md`) are
   re-read just before a targeted edit, and so is the next D-, T-, A- or Q-number before it is
   taken.
5. **One memory-heavy job on the machine at a time:** `pgrep -fl "pytest|SparkSubmit|synthetic"`
   before Spark or a suite, and a hard cap on every background run
   (`perl -e 'alarm shift; exec @ARGV' <seconds> <command>`). Spark runs only while no subagent
   is running tests.
6. **A chat starts from** the status table of `docs/UPDATES.md`, §3 and §4 of this plan, its own
   step in §5, the component docs of its step and its handover. It does not read `answers.md`
   whole: a brief names one question when a builder needs the reasoning. Then it sets its row
   in the table above.
7. **A contract that changes after it was frozen** gets a line in `worknotes/log.md`, and the
   chat that changed it fixes both sides.

Commits stay on the EDS's word. With two chats in one tree a commit takes both chats' files, so
each checkpoint says whether its own tests are green.

## 4. The contracts between the steps
The spec (m1.2–m1.5) writes each of these into its component doc with every key and column; this
section lists what the next step builds on.

**C1. The ground, read by every later step** (frozen when step 1's review-1 fixes are in).
- **The environment file.** `roots.shared` (null: `roots.data`); `roots.registered` is gone and
  a value in `roots.production` is refused until M3; `spark.python_on: driver | executors`
  (default `driver`); `scores.id_column` (default `cif_id`) and `scores.source` (default null).
- **Paths** (`environment.py`): `shared_path(env, use_case, layer, *parts)`,
  `registered_dir(env, use_case, *parts)` (`<shared>/<use_case>/06_models/…`),
  `scores_dir(env, use_case, *parts)` (`<shared>/<use_case>/07_model_output/…`), and
  `spark_path(path)`, which every path handed to Spark or Hadoop goes through.
- **The transport** (`transport.py`), each function taking `spark` and plain text paths:
  `exists`, `list_names`, `read_bytes`, `write_bytes` (exclusive), `copy_tree`,
  `rename_exclusive`, `remove_tree`, and `current_user`, the session's Hadoop user name, which
  is "who" in a version's and a batch's record. An exclusive refusal raises `FileExistsError`; any other
  failure raises `OSError` whose message opens with the Java exception's class and message.
- **Scoring in either mode** (`model/scoring.py`): `score_rows(env, spark, folder, rows, keep,
  group=None)` returns the scores as a Spark frame (the `keep` columns, `margin`, `score_raw`,
  `score`) and the encoder's counts (`group, feature, rows, nulls, unseen`).
- **Library versions** (`libraries.py`): `library_version(name)`, read from the imported module.

**C2. The run folder and the version, read by inference and the notebooks** (frozen when step
2's review-1 fixes are in).
- **The config:** top-level `product` and `activity` (optional text); no `inference` section;
  `data.target.rule` takes `flag_goes_down`.
- **The bundle:** the manifest's identity without `run_id`; each final feature's raw type
  (text, number, boolean, date) beside its kind in the encoder.
- **A version's folder,** `<shared>/<use_case>/06_models/v003/`:
  - `registration.json`, the record and the registered event in one;
  - `bundle/` (the model file, `bundle.json`, `manifest.json`) and `resolved_config.yml`
    (Training's, the one whose hash `run.json` records);
  - `model_card.json`, `model_card.html`, `model_card_page.html`;
  - the drift reference;
  - `reports/`: EDA's, Feature Checks' and the model results report;
  - `decisions.json`, the whole audit log as one file.
- **`registration.json`:** the event's id; the model key, `product`, `activity`; the version
  and an optional note; who and when; the framework version; every identity hash (model,
  config, data definition, sources, feature signature, resolved input, recipe); the task; the
  observation window, the validation period and when the model was trained; the audit-log
  entries that are the run's own, by number; the decisions made after it trained; the headline
  metrics as long rows; what scoring compares against (A198: the physical sources the model
  was trained on, each source's matched share, the eligible rows per period of the window, the
  train split's rate or mean, each final feature's null and unseen share on the test split, A224); a SHA-256
  per file. It names no run.
- **Reading a version** (`lifecycle/versions.py`): `with open_version(env, spark, use_case,
  version=None) as version:` gives the record, the bundle and the resolved config, each
  verified, and `version.folder`, the verified local copy that exists inside the block
  (scoring takes `<folder>/bundle`; A223);
  `list_registered(env, spark, use_cases=None)`; `fetch_registered(env, spark, use_case,
  version, to)`.
- The test fixtures `registered_card` and `registered_regression` (the `unit` preset) are part
  of this contract: step 3 scores them.

**C3. The batch, read by the notebooks and the run-through** (frozen when step 3's review-1
fixes are in).
- `<shared>/<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/` with the parquet
  files and `_batch.json`; the twelve columns inside the files in the order of D-143 (f), so
  fourteen with the two from the folder names (Q872's "thirteen" was a miscount).
- `run_inference(env, spark, period, entity, use_cases=None, versions=None, sources=None,
  from_batch=None)`, which prints its plan and its outcome table and ends as an error when a use
  case failed; `read_scores(env, spark, use_cases, period=None)`.

## 5. The minor steps
Every minor step: what it builds, the files it owns, the functions with their signatures, its
tests, what it leaves out, and its agent (type · model · effort; §7 says why). Steps marked ∥
run in parallel on disjoint files; a piece marked *free* may start while the step before is in
review (§3). Signatures are the plan's; a builder may merge two tied modules but never moves a
responsibility to another step. `cfg, entity, env, spark` stand for `UseCaseConfig, str,
EnvironmentConfig, SparkSession`, as in `run_eda`.

### Major step 1: the spec and the ground

**m1.1 The pins move to the workspace's versions** · main thread · Fable
- Owns: `requirements.txt`, `pyproject.toml` (the ranges, the two warning filters),
  `src/core_modelling/libraries.py` (new), `_compat.py`, the three callers of
  `importlib.metadata.version` (`training/run.py`, `model/bundle.py`, `model/scoring.py`),
  `docs/context/environment.md` (the versions table), `CLAUDE.md` §5 and the
  `bank-parity-check` skill (the versions they name), the traps in `lessons.md` that cite 3.4.
- Builds: ten pins moved (the table in `answers.md` → "After round 3"), Spark 3.5.8 among
  them; `library_version(name: str) -> str` from the imported module's `__version__`, because
  inside the bank `xgboost` imports but has no package metadata under that name, and every
  Training run would stop at that call; the `np.NaN` shim kept only if `import flaml` still
  needs it under 3.5.8.
- Then: the `.venv` reinstalled, the full suite once, the four families' round trips
  (`-m slow`).
- A fact check beside it (`researcher` · Sonnet · high): the facts under "Spark writes" and the
  hidden-file and partition rules in `questions.md` were read at tag `v3.4.3`; each is read
  again at `v3.5.8`, and only a difference is reported.
- Tried ahead on 12-14, in a throwaway environment with the workspace's versions (the repo's
  `.venv` and pins untouched): the default suite passes unchanged (1,377 passed, none failed,
  26 min 17 s), and so do the four families' end-to-end runs with the bundle's round trip
  (4 passed, 14 min 48 s). No fix is expected from the move itself: the step is the pins,
  `library_version` and the docs. Not tried: the eleven canonical-size synthetic checks, and
  the missing `xgboost` metadata, which the laptop's install does not reproduce.
- Tests (1): `library_version` returns the version of a module that has no package metadata
  (a module made in the test).

**The spec (m1.2–m1.5).** The design is settled; these steps write it where it lasts. They may
run beside m1.1.

**m1.2 The contracts** · main thread · Fable
- Owns: the key and column tables inside `docs/components/environment.md` (the environment
  file), `lifecycle.md` (a version's folder, `registration.json`), `inference.md` (the scores'
  columns, `_batch.json`), `model_bundle.md` (the manifest's identity, the raw types, the
  sign-off signature); `docs/architecture.md` → Public API (the six functions and five
  commands of Q840 without the overview).
- Leaves out: any code; the prose around the tables (m1.4).

**m1.3 The table of every JSON file** · `researcher` · Sonnet · high, then main thread · Fable
- The researcher lists every JSON file the framework writes: the file, the function that
  writes it, its keys, who reads each key, and every fact stored in two files.
- The main thread decides: one owner file per fact, and the list of removals, each a numbered
  default in step 1's review guide. The table goes to `docs/architecture.md` → the artifact
  inventory.
- Leaves out: the removals themselves (m2.7).

**m1.4 ∥ The component docs** · three `doc-writer` · Opus · high
- (a) `docs/components/environment.md`, `data/README.md`, `conf/base/README.md`. Substance: D-144, D-136; Q804–Q807, Q849, Q853, Q866, Q867, Q869;
  "Built without a question" in `questions.md`.
- (b) `lifecycle.md`, `model_bundle.md`, `config.md`, and the sentences that change in
  `training.md`, `evaluation.md`, `reporting.md`, `target_factory.md`. Substance: D-142, D-125,
  D-128, D-111; Q808–Q819, Q847, Q854–Q858, Q860, Q870, Q873, Q874, Q842, Q843.
- (c) `inference.md`, a three-level rewrite. Substance: D-143, D-016; Q820–Q836, Q859–Q864,
  Q871, Q872.
- Each works around m1.2's tables and changes none of them.

**m1.5 Propagation** (after m1.2–m1.4) · `doc-writer` · Sonnet · medium
- Owns: `docs/glossary.md` (workspace, sandpit, shared root, driver mode, transport, the
  batch's record, reinference; "dev mode" and "audit-log slice" leave), `docs/architecture.md`
  (the package layout of A187, the stage map), `docs/README.md`, the components index,
  `notebooks/README.md`, `tests/README.md`; the sentences in `dataset.md` that still say
  inference runs on the latest period and scores inside Spark, and the command lists in
  `run_modes.md`.
- Then the main thread: the spec self-review (placeholders, contradictions, scope) and
  `compat-guardian` on the formats as specified.

**Then the ground (m1.6–m1.10).**

**m1.6 The environment file and the session** · `builder` · Opus · high
- Owns: `environment.py`, `conf/base/environment.example.yml`, `conf/local/environment.yml`
  (A195), `tests/test_environment.py`.
- Builds: `Roots` (`shared`; `registered` gone; a value in `production` refused);
  `SparkSettings.python_on`; `ScoreSettings` (`id_column`, `source`) as
  `EnvironmentConfig.scores`; `shared_path`, `registered_dir`, `scores_dir`;
  `spark_path(path: str) -> str`; `read_source` through it; `get_spark_session` checks a
  session it has just created against the file too, naming `PYSPARK_SUBMIT_ARGS` when it is
  set, and refuses a `roots.shared` without a scheme when the session's default file system is
  not the disk; the example file's bank block as comments (a local master, `driver_memory`,
  the result limit and the driver's Java option in `extra`, no `spark.executor.*` key).
- Tests: the new keys load and their wrong values are refused; `roots.registered` is refused
  by name; `spark_path` leaves a URI alone; a session created under an overriding
  `PYSPARK_SUBMIT_ARGS` is refused with the setting named.

**m1.7 ∥ The transport** · main thread · Fable
- Owns: `src/core_modelling/transport.py`, `tests/test_transport.py`.
- Builds, through the session's own Hadoop classes (`spark._jvm`), as cell A ran them:
  - `exists(spark, path: str) -> bool`
  - `list_names(spark, folder: str) -> list[str]` (sorted; a missing folder is empty)
  - `read_bytes(spark, path: str) -> bytes`
  - `write_bytes(spark, path: str, data: bytes) -> None` (create without overwrite)
  - `copy_tree(spark, source: str, target: str) -> None` (inside the JVM, either side the
    disk or HDFS; the target must not exist)
  - `rename_exclusive(spark, source: str, target: str) -> None`
  - `remove_tree(spark, folder: str) -> None`
  - `current_user(spark) -> str`
- Never closes Hadoop's file-system object. To check on local Spark before anything builds on
  it: that a write to `file://` leaves no `.crc` file beside the copy (unverified).
- Tests (local folders through the real Hadoop classes): a bytes round trip; a second create
  refused; a rename onto an existing folder refused; a tree copied out and back with equal
  SHA-256 per file; a failure's message opening with the Java class.
- Leaves out: permissions (the framework changes none, Q802); any `hdfs dfs` command.

**m1.8 ∥ The model input on `hdfs://`** · `builder` · Opus · high (after m1.6, m1.7)
- Owns: `dataset/model_input.py`, `artifacts.py` (`local_path`'s message only),
  `tests/test_dataset.py` (its model-input tests), `tests/test_code_rules.py`.
- Builds: the model input's path may carry a scheme; Spark reads and writes it through
  `spark_path`; its sidecar and every `exists`, rename and removal on it go through the
  transport.
- Tests: the save and read round trip with the source's path written as `file://…`; one code
  rule, added at the step's close once m1.9 has rewired Evaluation's three calls: every
  `.parquet(` call in `src/` takes its path through `spark_path`.

**m1.9 ∥ Driver mode** · `builder` · Opus · xhigh; `ml-correctness-auditor` on this step
- Owns: `model/scoring.py`, `evaluation/metrics/scores.py`, `evaluation/metrics/baselines.py`,
  `evaluation/explanation/explain.py` (`encoding_shares`), `evaluation/run.py` and
  `evaluation/compare.py` (the wiring and their three `spark_path` lines),
  `evaluation/records/meta.py` (the mode in `evaluation.json`), `dataset/frames.py` (the chunk
  count), `tests/test_scoring.py`, `tests/test_evaluation.py`.
- Builds: `score_rows(env, spark, folder, rows, keep, group=None) -> tuple[DataFrame,
  pd.DataFrame]`. Under `executors` it is today's `score_spark` and the second counting pass.
  Under `driver` the pruned frame is persisted and split into hash buckets of the client id,
  as many as keep one chunk inside `collect_budget_gb` and the session's result limit; each
  chunk is collected, scored by `score_frame` and counted; the chunks' scores go back as one
  Spark frame. The baseline position of an ordered categorical is computed on the driver for
  each distinct value and joined, in both modes. `evaluation.json` records the mode.
- Tests: the trained fixtures scored in both modes are equal to the last bit, with a budget
  small enough to force several chunks; the counts equal in both modes; a baseline's position
  equal to the function's own on constructed levels.
- Leaves out: any change to what a score is; a chunk-size setting (Q805).

**m1.10 `check_environment`** · `builder` · Opus · high (after m1.6, m1.7)
- Owns: `src/core_modelling/environment_check.py`, the `check` command in `__main__.py`,
  `tests/test_environment_check.py`.
- Builds: `check_environment(env, spark) -> pd.DataFrame`, one row per check with its result
  and what the result decides: the running session against the file; where the package was
  imported from and its version; the default file system and what a path without a scheme
  means; a write, an exclusive create, an exclusive rename, a copy and a removal in each root;
  the probe of cell B on Spark's workers, saying whether `executors` is usable; each library's
  version beside its pin. A check that fails is a row carrying the Java message, never an
  exception: reporting is the function's job.
- Tests: on the laptop every row passes; a root that cannot be written gives a failed row.

**m1.11 The step's close** · main thread
- The Spark batch; the ML audit of m1.9; `compat-guardian` on the environment file and
  `evaluation.json`; `silent-failure-hunter` on the transport, `check_environment` and the
  model-input paths; the `bank-parity-check` skill on the step's imports and IO; one fix
  round; the full suite in the background; `doc-sync` on the step's
  docs; the log; the review guide (`review_1.md`, beside this file); `/efficiency`.

### Major step 2: the records and register
m2.1–m2.6 are *free*: they read the merged tree and none of C1. Two builders take them in
sequence, since several share files: builder B m2.1 then m2.6; builder A m2.2, then m2.4
(which needs m2.1's fields), then m2.3 (which needs m2.2's bundle and m2.6's files); m2.5 runs
beside both.

**m2.1 *free* The config's last fields and the target rule** · `builder` (B) · Opus · high;
`ml-correctness-auditor` on this step
- Owns: `config/schema.py`, `tasks.py`, `target_factory.py`, `conf/base/TEMPLATE.yml`, the two example configs and
  the two under `tests/conf/` (all five hold an `inference:` section today),
  `tests/test_config_schema.py`, `tests/test_target_factory.py`.
- Builds: `product` and `activity`, optional text at the top level, in the config hash and not
  in the data-definition hash; the `inference` section removed; `_flag_goes_down(value:
  Column, forward: WindowSpec) -> Column` in the binary task's `target_rules`: 1 when the flag
  is 1 at t and 0 in some period t+1 … t+w, else 0, with `flag_goes_up`'s null rules.
- Builds, from review 1 (Q875): **a NaN target is no label, like a null.** The NaN becomes
  null once per route, where the target column is read (Target Factory before the rule; a
  ready-made target where the dataset reads it), so every `target is not null` filter
  holds. `_check_flag_column` and `_check_amount_column` no longer stop on a NaN, the
  target summary prints how many were read as no label with a pointer upstream, an
  infinite amount stays an error, and no known target at all stays the existing error.
- Tests: the mirror cases on a constructed frame (goes down, stays up, null at t, no forward
  flag known, no row in the window); a few NaN targets among known ones pass and count as no
  label on both tasks and both routes, and a target that is all NaN fails; a config with `inference:` is refused by name; `product`
  moves the config hash and leaves the data-definition hash.

**m2.2 *free* The run's documents without its number** · `builder` (A) · Opus · xhigh
- Owns: `model/bundle.py`, `model/encoder.py`, `training/records/run_bundle.py`,
  `run_artifacts.py` (`_check_run_pieces`), `evaluation/records/card.py`,
  `evaluation/records/drift_reference.py`, `reporting/card.py` (the title),
  `evaluation/views/report.py`, `evaluation/views/summary.py`,
  `reporting/training_views.py`, `tests/test_bundle.py`, `tests/test_encoder.py`,
  `tests/test_card.py`, `tests/test_run_contract.py`.
- Builds: the manifest's identity without `run_id`; the card's record without `run_id` and
  `parent_run`; the drift reference's sidecar without it; a run folder's pieces tied by
  `resolved_input_hash` and `model_hash` in place of the run's number; titles and summary
  lines that name the use case, the entity, the model's short hash and when it was trained;
  `fit_encoder` records each feature's raw type. Format numbers per A186.
- Leaves local and unchanged: `run.json`, the stage records, the per-run ledger's sidecar, the
  audit log. Locally a run's number is its folder's name and what `list_runs` shows.
- Tests: no file among those `register` copies holds a run's number (a search of their bytes);
  a run folder whose bundle belongs to another run is still refused; a manifest of the old
  format is refused with the fix named.

**m2.3 *free* The sign-off's signature** · `builder` (A, after m2.2 and m2.6) · Opus · high
- Owns: `config/identities.py`, `config/replay.py` (the `sign_off` entry and its check),
  `config/audit_log.py` (`record_sign_off`), `runs.py` (`_readable_bundle`, `sign_off`), the
  two other callers (`training/run.py`, `model/bundle.py`), `tests/test_identities.py`,
  `tests/test_runs.py`, `tests/test_audit_log.py` (its sign-off tests).
- Builds: `feature_signature(features: list[dict]) -> str` over each final feature's name in
  order, kind, declared level order and monotone direction; the `sign_off` entry stores those
  four per feature, so its check still recomputes the signature from the entry alone.
- Tests: a retrain that changes only hyperparameters stays covered; the same names with
  another kind, level order or direction need a new sign-off.

**m2.4 *free* Training's copy of the reports, and the one-page card** · `builder` (A) · Opus · high
- Owns: `training/features/gate.py` (`save_analysis`, which writes the `analysis/` copy),
  `run_artifacts.py` (its reader), `training/run.py`, `evaluation/records/card.py`,
  `reporting/card.py`, `evaluation/run.py`, `tests/test_training.py`, `tests/test_card.py`.
- Builds: Training copies EDA's and Feature Checks' `report.html` into `analysis/` beside the
  tables it already keeps; the card's record gains `product` and `activity` (m2.1's fields); `render_card_page(card: dict) -> str`, the seven blocks of Q874,
  tables and text only, sized for one A4 page, "not registered" where the registered fields
  are empty; Evaluation writes it as `model_card_page.html` beside the card.
- Tests: a run trained after an EDA rerun still holds the report it trained against; the page
  renders from the card fixture with all seven blocks, and from a card with empty sign-off and
  lifecycle.
- Leaves out: a chart on the page; a PDF.

**m2.5 *free* ∥ The pinned draws and the level-factor hash** · `builder` · Opus · xhigh
- Owns: `statistics/calibration.py` (`_client_weights`), `tests/test_calibration.py`,
  `tests/test_split.py`, `tests/test_folds.py`, `tests/test_bootstrap.py`,
  `tests/test_counts.py`, `tests/test_explain.py`, and the expected intervals that move in
  `tests/test_evaluation_tables.py` and `tests/test_ledger_run.py`.
- Builds: the level-factor bootstrap's weights from SHA-256 of the salted client text, once
  per client, and a fixed integer mix per replicate; one golden value per seeded Spark draw
  under Spark 3.5.8 (the train sampling, the plain folds, the encoding folds, Evaluation's
  bootstrap weights, the explanation sample's order; the client split has one); one golden vector per numpy stream in use.
- Tests: those golden values. Training's intervals move once, and the trained fixtures'
  expected numbers with them.

**m2.6 *free* The audit log's part** · `builder` (B) · Opus · high
- Owns: `config/audit_log.py`, `config/replay.py` (the `register` entry's fields), `runs.py`
  (`list_runs`, `show_run`), `tests/test_audit_log.py`, `tests/test_runs.py`.
- Builds: `definition.json` beside each audit-log folder, written once by whoever starts the
  log (the full data-definition hash, its hash version, the config's schema version, the
  framework version, the use case, the entity and the hashed fields as plain data);
  `export_log(log_dir: str) -> bytes`, the whole log as one document;
  `record_register(cfg, entity, env, run: str, version: str, model_hash: str) -> Entry`;
  `list_runs` gains a `registered` column and `show_run` a line.
- Tests: `definition.json` is written once and never rewritten; an exported log read back
  equals the entries; a `register` entry changes nothing in the resolved config.

**m2.7 The JSON removals** · the builder that owns each file · Opus · high (after review 1 of
step 1, or on its defaults)
- Builds: the removals of m1.3's list as the EDS left it: A200–A203 (§11), a few lines each
  in files m2.2 and m2.4 already own.

**m2.8 The version store** · `builder` · Opus · xhigh (after C1)
- Owns: `src/core_modelling/lifecycle/` (`__init__.py`, `versions.py`),
  `tests/test_versions.py`.
- Builds:
  - `next_version(env, spark, use_case: str, logged: list[str]) -> str`: one above the highest
    of the version folders and of the versions the log names;
  - `publish_version(env, spark, use_case: str, staged: str, version: str) -> str` (the caller
    chooses the number with `next_version`, since nothing is rewritten: A207): the
    staged local folder copied to a temporary folder beside the versions, read back and every
    file's SHA-256 checked, then renamed into place by `rename_exclusive`; when another person
    took the number meanwhile, it fails naming the number and publishes nothing (A207: no
    rewrite, no retry; `register` is run again);
  - `open_version(env, spark, use_case: str, version: str | None = None) -> RegisteredVersion`
    (a small dataclass: the use case, the version, the record, the bundle, the resolved
    config): the record, the bundle and the resolved config copied to a temporary local folder
    and verified there (each file's SHA-256, the model hash, the resolved config's hash); the
    latest version when none is named;
  - `list_registered(env, spark, use_cases: list[str] | None = None) -> pd.DataFrame`;
  - `fetch_registered(env, spark, use_case: str, version: str, to: str) -> str`;
  - a temporary folder left by a killed registration is named in the listing and by
    `register`, and the framework never deletes it (Q801).
- Tests, with the shared root on a second local folder: a published version verifies when read
  back; one changed byte in any file is refused at open; a number taken between the choice
  and the rename fails naming it, and the next call takes the next number; a number the log names is not reused after its folder
  is removed; a fetched version is byte for byte the published one.

**m2.9 `register`** · `builder` · Opus · xhigh, the diff read in full by the main thread
(after m2.2–m2.8)
- Owns: `lifecycle/register.py`, `evaluation/records/card.py` (the registered copy's
  fields), the `register` and `registered` commands in `__main__.py`,
  `tests/test_register.py`, the fixtures `registered_card` and `registered_regression`.
- Builds: `register(cfg, entity, env, spark, run: str, note: str | None = None) -> dict`, in
  this order:
  1. the gate: the run is trained, evaluated (Evaluation's model hash is the bundle's) and
     signed off (m2.3's signature), and Training's `resolved_config.yml` still has the hash
     `run.json` records; else refused, saying which;
  2. the same run or the same model already registered is refused, naming the version;
  3. the decisions made after the run trained: every final feature that would now be excluded
     or held is named in one line each, and registration goes on;
  4. a staged local folder: C2's files copied, the card's `sign_off`, `lifecycle` and model
     key filled in the copy and both pages rendered again, `decisions.json` exported,
     `registration.json` written last, with what scoring compares against collected from the
     run folder (A198);
  5. `publish_version`;
  6. the local log's `register` entry, after the version is published;
  7. the printout: the version, where it is, the lines of 3, and a note when `product` or
     `activity` is unset.
- Tests: the four refusals; a later exclusion is named and the run registers; the version
  holds exactly C2's files and no run number outside `decisions.json`; the run folder's card
  is unchanged; the regression run registers.
- Leaves out: a force flag; any permission change; `promote`.

**m2.10 The step's close** · main thread
- As m1.11. The ML audit covers m2.1, m2.3, m2.5 and the gate (§4.13); `compat-guardian`
  every format of A186, `registration.json`, the `register` entry and the config;
  `silent-failure-hunter` the store and `register`. The review guide is `review_2.md`.

### Major step 3: inference

**m3.1 *free* One period's eligible feature rows** · `builder` · Opus · xhigh;
`ml-correctness-auditor` on this step
- Owns: `src/core_modelling/dataset/scoring_rows.py`, `dataset/panel.py` (the split below),
  `tests/test_scoring_rows.py`.
- Builds: `build_scoring_rows(resolved, entity, env, spark, period: date, sources: dict |
  None = None) -> tuple[DataFrame, dict]`: the sources at that period, joined and made
  eligible by the same functions the panel uses, never a second implementation; no label, no
  window contract, no split. Today `_join_sources` also checks the window's coverage,
  `_join_targets` builds the labels and `prepare_panel` assigns the split, so the join of the
  feature sources and the eligibility are first split out of `dataset/panel.py` as functions
  both paths call (A199); the dataset's own tests pass unchanged. The target source is read at the
  period only, never its forward window (`CLAUDE.md` §4.1). A source with no row at the
  period, duplicate keys, and a period with no eligible row are refused, naming the source or
  the step. `sources` replaces a logical
  source for this call. The log: per source the rows and the matched share, and the
  eligibility steps with rows in and out.
- Tests: for a period inside the window the rows and feature values equal those Training and
  Evaluation get (`CLAUDE.md` §4.9; the test to read); a source without the period refuses;
  an override reads the other table.

**m3.2 ∥ The checks at scoring** · `builder` · Opus · high (after C2)
- Owns: `src/core_modelling/inference/` (`__init__.py`, `checks.py`),
  `tests/test_inference_checks.py`.
- Builds: `convert_types(rows: DataFrame, encoder: dict) -> tuple[DataFrame, list[dict]]`
  (text to number when every non-null value parses, a whole number to text for a categorical;
  refused when a value would be lost or a converted categorical matches no trained level);
  `period_position(period: date, record: dict) -> str` (after the validation period, on it,
  inside the window, before it); `describe_scores(scores: DataFrame, task: str) -> dict`
  (rows, mean, range, deciles; a probability outside 0 to 1 is refused);
  `compare_with_training(batch: dict, record: dict) -> list[dict]` (beside the version's
  record: null and unseen shares per feature, each source's matched share, the eligible rows
  against the window's per-period range, the mean score against the train split's rate; the
  largest moves first; recorded and printed, never refused).
- Tests on constructed frames: each conversion and each refusal; the four positions.
- Leaves out: thresholds and PSI (Monitoring, M3).

**m3.3 ∥ One use case's batch** · `builder` · Opus · xhigh (after C2)
- Owns: `src/core_modelling/inference/batch.py`, `tests/test_inference_batch.py`.
- Builds: `new_batch_id() -> str` (the UTC time and a short token);
  `scores_table(scored: DataFrame, version: RegisteredVersion, env, refreshed: date) ->
  DataFrame`, the twelve columns in D-143 (f)'s order with the id column under
  `scores.id_column` (the table's column names must be unique, one check here before
  anything is scored, which also covers a clashing id column, A205); `publish_batch(env, spark, use_case: str, period: date, batch_id: str,
  table: DataFrame, record: dict) -> str`: one Spark write into a temporary folder beside the
  table, `_batch.json` inside it, the rows read back and counted, then `rename_exclusive`
  into `period=<date>/scoring_batch_id=<id>/`; `read_scores(env, spark, use_cases: list[str],
  period: date | None = None) -> DataFrame`, the newest batch per use case and period;
  `find_batch(env, spark, batch_id: str) -> dict[str, dict]`, the stored records of a batch
  by use case.
- Tests: Spark reads a use case's folder back with `period` as a date and the batch id as
  text, and skips `_batch.json`; a rerun is a second folder and `read_scores` gives the
  newer; the column order is pinned; a write that fails removes what this call staged, and a
  temporary folder left by a killed call is named by the next call and never deleted.

**m3.4 `run_inference`** · main thread · Fable (after m3.1–m3.3)
- Owns: `inference/run.py`, the `infer` command in `__main__.py`,
  `tests/test_inference.py`, the fixture `scored_batch`.
- Builds: `run_inference(env, spark, period, entity, use_cases=None, versions=None,
  sources=None, from_batch=None) -> pd.DataFrame`:
  1. the plan, printed before anything is scored: the use cases (named, or every one with a
     version, or the stored batch's), each one's version (the latest, the named, or the
     stored), when it was registered, where the period lies for it, and each source that is
     not the table the model was trained on (printed, never refused: Q859). Refused here: a run
     number where a version is expected, a version registered by another minor framework
     version, a version of another entity;
  2. per use case: `open_version`, `build_scoring_rows`, `convert_types`, `score_rows`, the
     checks, `scores_table`, `publish_batch` with the record of Q833;
  3. a use case that fails is caught, the others go on, and the call ends as an error naming
     every failed use case and why (D-143 (d)).
- Tests: one call scores two use cases that share a model input and the regression variant,
  each once; for the validation period a client's score equals the one Evaluation stored (the
  test to read); `from_batch` on the same period gives equal scores; both modes give equal
  scores; one failing use case leaves the others published and the call raising.

**m3.5 The step's close** · main thread
- As m1.11. The ML audit covers the whole chain from the bundle through a version and the
  rows to the scores, and is the stage's chain audit (A194); `compat-guardian` the scores'
  columns and `_batch.json`; `silent-failure-hunter` the caught use case and the checks. The
  review guide is `review_3_4.md` (one guide for steps 3 and 4, on the EDS's word).

### Major step 4: for users and the move

**m4.1 *free* `init`** · `builder` · Sonnet · high (built by step 2's chat, §3)
- Owns: `src/core_modelling/use_case_init.py`, the `init` command in `__main__.py`,
  `tests/test_use_case_init.py`.
- Builds: `init_use_case(folder: str, config: str) -> list[str]`: the guided notebooks copied
  out of the clone into `folder`, the config's name set in their setup cells, the template
  copied to `<folder>/<config>.yml` when absent; refused, saying why, when no `notebooks/`
  folder sits beside the package.
- Tests: the files land and the name is set; an existing config is left alone.

**m4.2 The notebooks** · `builder` · Opus · high (`00` is built by step 2's chat and `06` by
step 3's, §3; all three are reviewed here)
- Owns: `notebooks/00_environment_check.ipynb`, `06_register.ipynb`, `07_inference.ipynb`.
- Builds, thin and by `notebooks/README.md`: `00` shows `check_environment`'s table; `06`
  what the gate would refuse and why, the registration, the versions, the one-page card from
  a fetched copy; `07` the plan, the run, the batch's record in short, the score's
  distribution per use case, a reinference.
- Tests: the existing notebook tests (no outputs, the public API only).

**m4.3 The setup guide and the list of what to test inside** · main thread (the list), then
`doc-writer` · Opus · high (the guide)
- Owns: the setup guide, now `docs/guides/getting_started.md` and `docs/guides/bank_move.md`
  (registered in `docs/README.md`).
- Holds: from the zip to a first run on a branch of the internal repo; the import
  (`pip install --no-deps -e .` first, `PYTHONPATH` as the fallback); the environment file's
  bank block and the `PYSPARK_SUBMIT_ARGS` to remove; notebook `00`; `init`; the statement
  for a table over a use case's scores, as text; how a fix made inside comes back (Q852); that every
  zip carries its own version number (0.7.0, then 0.7.1); and the list of what can only be
  tested inside (Q845), each item with what its result decides.

**m4.4 The whole-stage reviews** · main thread
- One fresh-context holistic review of the whole stage (`general-purpose` · Opus · xhigh,
  with the `holistic-review` skill's questions); the two new records against m1.3's table;
  the `bank-parity-check` skill; the ML audit only on what a fix round changed since the step
  audits. One fix round.

**m4.5 The run-through** · main thread
- On canonical: the two use cases that share a model input and the regression use case, from
  their configs to registered versions, one batch and a reinference, in both modes, through
  the notebooks and the command line, each stage's own laps timed. Its fix list is closed
  before the step is reviewed.
- The EDS tries the functionality and walks the whole workflow once, after this last step
  (2026-12-16). The "To try" lists of [review 1](review_1.md) §3 and
  [review 2](review_2.md) §3, and step 3's when written, are kept for it and gathered into
  one list here; none is deleted when its review closes.

**m4.6 The close** · main thread
- The full suite and the four families' slow test; `doc-sync` with the secondary docs
  (`UPDATES.md`, the roadmap's rows, the glossary's wording); the stage's lasting questions
  into `docs/guides/bank_build_faq.md` (A196); `__version__` 0.7.0, and one line in the `/bank-zip` command that a later zip raises it
  first; the review guide (`review_3_4.md`, shared with step 3); `/efficiency`. On the EDS's word: the commit, `/bank-zip`, and this folder
  deleted.

## 6. Tests: what is written, what runs, who runs it
The rule is the EDS's: light, and no test effort that costs more tokens than the risk it
covers.
1. A builder writes the tests its minor step lists in §5, about seventy-five in all, and says
   why if it adds one.
2. A reviewer reports a missing test only for a `CLAUDE.md` §4 invariant, a §2 path or a
   public function with no test at all. A bug found in a review gets one regression test.
3. Subagents run no Spark and no command over four minutes. The main thread runs the Spark
   tests in one batch per wave (`-k`), the output to a file, the tail read.
4. The full suite runs in the background once after the pins move and once at each major
   step's end (A193): 26 minutes on a quiet machine on 12-14 (47 at M2.3's close) and a few
   hundred tokens of reading.
   Review fixes run the touched modules' tests.
5. One registered version per task and per session, and one scored batch: every Spark test of
   steps 2 to 4 reads the trained, registered and scored fixtures.
6. The EDS reads code, not tests. Two tests are marked "the test to read": m3.1's (the same
   rows as Training) and m3.4's (the same score as Evaluation).

Not testable outside the bank: the transport against a real NameNode, permissions, a path
without a scheme on a cluster, Python on real workers. Cell A ran the two exclusive operations
inside on 2026-12-14; `check_environment` runs the rest on the first day; m4.3 lists them.

## 7. The routing table (D-072 (l): Fable at 25–30% of the stage at most)

| Piece | Agent · model · effort | Why |
|---|---|---|
| The orchestrator of each step's chat (briefs from §5, integration, the Spark batches, the review guide, the report to the EDS) | main thread · Fable | the whole picture, and the EDS's word |
| m1.1 the pins; m1.2 the contracts; m1.3's decisions | main thread · Fable | commands and design; the record the EDS reads |
| m1.7 the transport | main thread · Fable | every publish rests on it and it cannot be tested on HDFS outside, so it has to be right by reading |
| m3.4 `run_inference` | main thread · Fable | the chain; it needs every contract at once |
| m4.3's list of what to test inside | main thread · Fable | judgement the EDS acts on |
| `ml-correctness-auditor` on m1.9, on step 2, on step 3's chain | that agent · Fable · xhigh | the §4 paths; audits were Fable's best use so far |
| m1.9 driver mode; m2.2 the documents and formats; m2.5 the level-factor hash; m2.8 the store; m2.9 `register`; m3.1 the rows; m3.3 the batch | `builder` · Opus · xhigh | an error here scores, registers or publishes silently wrong |
| m1.6, m1.8, m1.10, m2.1, m2.3, m2.4, m2.6, m2.7, m3.2, m4.2 | `builder` · Opus · high | specified pieces on built contracts |
| m4.1 `init` | `builder` · Sonnet · high | mechanical, fully checked by its tests |
| m1.4 the component docs; m4.3's guide | `doc-writer` · Opus · high | doc content from substance in the brief |
| m1.5 propagation | `doc-writer` · Sonnet · medium | text whose substance is settled |
| m1.1's fact check; m1.3's inventory | `researcher` · Sonnet · high | what is true, with `file:line` |
| One review per code minor step (A192) | `code-reviewer` · Opus · high | one fresh read |
| `compat-guardian` and `silent-failure-hunter`, once per major step | those agents · Opus · high | the formats; the error paths |
| m4.4's holistic review | `general-purpose` · Opus · xhigh | a read not anchored on the build |

Expected balance: Fable about a quarter, Opus about two thirds, Sonnet the rest. The share is
measured with `/efficiency` at each step's end; above 30%, the next step's orchestrator moves to
Opus and Fable keeps its named pieces and the audit.

**How the orchestrator stays small.** It briefs from §5 by reference (the step's bullet, the
component doc's section, one question number), never by pasting. It reads a builder's report
and the reviewer's findings, and a diff in full only for the xhigh rows. Fixes go back to the
builder that holds the context. It writes its checkpoint at every minor step, wave and Spark
batch, and by size above 250k tokens.

## 8. How a minor step is checked, and how a major step is reviewed
1. The builder runs its own files' tests and `ruff check` on them and reports the output in at
   most fifteen lines.
2. The main thread reads the report, and the diff where §7 says so.
3. The review subagent, spawned as each minor step lands, beside the next build.
4. Once per major step: the specialised subagents on the merged step, then **one fix round**,
   every finding fixed or justified.
5. The Spark batch, the full suite in the background, `doc-sync` on the step's docs, the log.
6. The review guide: what to read, in which order, what right looks like; the step's defaults
   to veto by number first.
7. **Review 1** by the EDS, then its fixes: from here the step's contract is frozen and the
   next chat builds on it. **Review 2**, its fixes, and the step closes on the EDS's word.

A major step never stops for a question (D-072 (s)): it takes the default, builds on, and puts
the default first in the review guide.

## 9. Order and parallelism
1. Step 1: m1.1 alone (the reinstall and the suite), with m1.2–m1.5 beside it. Then m1.6 and
   m1.7 in parallel; then m1.8, m1.9 and m1.10 in parallel; m1.11.
2. Review 1 of step 1. Chat `m2-4-s2` starts m2.1–m2.6 (two builders in sequence and one
   beside them).
3. After step 1's fixes: m2.7, m2.8, then m2.9; m2.10. `init` (m4.1) and notebook 00 beside
   them, in the same chat.
4. Review 1 of step 2. Chat `m2-4-s3` starts m3.1.
5. After step 2's fixes: m3.2 and m3.3 in parallel, then m3.4; m3.5. Notebook 06 beside them.
6. Review 1 of step 3. Chat `m2-4-s4`: m4.3, then notebook 07, m4.4, m4.5, m4.6.

No time estimate is given. The roadmap's window for M2.4 is 2026-12-14 to 12-23; what makes it
reachable is the overlap of each review with the next build.

## 10. What "done" means for M2.4
- `pytest` green on the workspace's versions; `pytest -m slow` green for the four families;
  `ruff check .` clean.
- The roadmap's four criteria: two use cases that share one model input go from their configs
  to one scoring batch through the notebooks and the command line, and a regression use case
  registers and scores; `register` refuses and warns as D-142 says and a version read back
  verifies; both `python_on` modes give the same scores; the run-through on canonical is done
  and its fix list closed.
- No file of a registered version names a run, except the audit log.
- For the validation period, inference gives each client the score Evaluation stored.
- `python -m core_modelling check` passes on the laptop and prints one screen.
- Notebooks 00, 06 and 07 run end to end, import the public API only and carry a guide cell
  before every step.
- The component docs say "built" where it is built; the zip passes the names scan and the
  bank-parity check.

## 11. The plan's defaults (veto by number) and the risks
What the EDS's review of steps 3 and 4 changed against this plan (the batch id, the named use
cases, the converted categorical, the gate, the trial budget, the check's install) is one
table: [review_3_4.md](review_3_4.md) §0.

**Defaults this plan sets.**
- **A183.** Four major steps, as the roadmap has it, regrouped: the spec joins step 1, and
  everything that changes what Target Factory to Evaluation write sits in step 2 before
  `register`. The roadmap had the pinned draws, the level-factor hash and `definition.json` in
  the last step; here they are in step 2, so those stages are frozen once step 2's review-1
  fixes are in and steps 3 and 4 only add modules.
- **A184.** The review of every JSON file starts in step 1 (the table and the list of
  removals, in its review guide), its removals are built in step 2, and the last step only
  checks the two new records against the table. Q843's outcome put the whole review in the
  last step; `register` copies those files, so a removal after it would reopen two built
  steps.
- **A185.** A version holds exactly D-142 (d)'s list (C2). Q811's first list also named the
  stage records, the aggregate tables, the per-run ledger and the `analysis/` tables. Each
  names the run, and what they document is in the card's record and the three reports, so
  they stay in the workspace. A veto makes them travel with the run's number removed.
- **A186.** Formats change in place (D-007 (c)), and each file a reader checks takes its next
  format number, so an older file is refused with the fix named (D-138): the bundle's manifest
  2, the encoder 2, the card 4, the drift reference 3, the `analysis/` copy 2. The `sign_off`
  entry changes in place and the hash version stays, so the sign-offs stored so far simply
  stop matching. A run trained before step 2 is refused
  by Evaluation and `register` and is trained again. The environment file stays at version 1:
  `roots.registered` is refused by name.
- **A187.** The new modules: `transport.py`, `libraries.py`, `environment_check.py`,
  `use_case_init.py`, `dataset/scoring_rows.py`, `lifecycle/` (`versions.py`, `register.py`),
  `inference/` (`checks.py`, `batch.py`, `run.py`); the one-page card in `reporting/card.py`.
- **A188.** `check_environment` and its command are built in step 1, since they are how the
  transport is tried; its notebook comes with the others in step 4.
- **A189.** One scoring function for both modes, `score_rows`, used by Evaluation and by
  inference; today's `score_spark` becomes its `executors` branch.
- **A190.** `list_registered` shows what is under the shared root, so a removed version is a
  gap in the numbers. Q818's outcome said the listing shows it as a row; that needs the
  workspace's log, which a listing of the shared root does not read.
- **A191.** `read_scores` takes the use cases by name (one folder per use case is one table);
  Q832's signature predates the use-case-first layout.
- **A192.** One review per code minor step: the `code-reviewer` subagent briefed with the
  `simplicity-review` checklist, as in M2.3, in place of the subagent plus the skill run on
  the main thread. The skill runs on the main thread for the pieces the main thread wrote.
- **A193.** The full suite runs once after the pins move and once at each major step's end,
  in the background.
- **A194.** The ML audits: m1.9 alone in step 1; the target rule, the signature, the
  level-factor hash and the gate in step 2; the whole scoring chain in step 3, which is the
  stage's chain audit. The close audits again only what a fix round changed.
- **A195.** m1.6 edits `conf/local/environment.yml`, the EDS's own untracked file, for the key
  that goes (`roots.registered`); nothing runs otherwise. A value in `roots.production` is
  refused until M3, as a `theme` is today: nothing reads it.
- **A196.** At the close the stage's lasting questions, the round-1 research and the three
  cells move to `docs/guides/bank_build_faq.md`, as M2.3's did to `modelling_faq.md`.
- **A197.** One handover per step's chat (`m2-4-s1` … `m2-4-s4`); the design chat's handover
  `m2-4` closes when this plan is approved.
- **A198.** `register` freezes into `registration.json` what the checks at scoring compare
  against (the physical sources, each source's matched share, the eligible rows per period,
  the train split's rate, each final feature's null and unseen share on the test split, A224), collected from
  the run folder. Q827 and Q833 list those comparisons; the settled record of Q814 did not yet
  name the values they need, and a version is all that scoring reads.
- **A199.** m3.1 splits the join of the feature sources and the eligibility out of
  `dataset/panel.py`, so that scoring reuses them instead of writing them again. It is the
  one change steps 3 and 4 make to a built stage's file, and it moves no output.
- **A200–A203, from the JSON review (m1.3, 2026-12-15; built in m2.7).** The review found
  sixteen JSON files, no fact without an owner, and four removals; the owner table is in
  `docs/architecture.md` → Artifact inventory.
  - **A200.** `bundle.json` loses `output_columns`: a constant nothing reads.
  - **A201.** The EDA and Feature Checks run tokens are owned by `run.json` (`analysis`);
    `training.json` and `_ledger_run.json` lose their copies, `_analysis.json` keeps its own.
  - **A202.** One "when it was trained": the manifest's `written_at`. `evaluation.json`'s
    `trained_at` is `training.json`'s time today, the card's is the manifest's; both take the
    manifest's, as do the titles and `registration.json`.
  - **A203.** The card loses `parent_metrics` with `parent_run` (back with M3's production
    retrain). Nothing else is removed: the unread keys of the local stage records stay.
- **A204–A219, taken while step 1 was built (2026-12-15)**, each where the spec or the code
  needed an answer the plan did not give:
  - **A204.** `register` refuses a run trained by another minor framework version; a use case
    that moves to another minor version trains again and registers under it. So
    `registration.json`'s `framework_version` is also the version that trained.
  - **A205.** `_batch.json` records `id_column`. No name check of its own: `scores_table`
    checks once that the table's column names are unique, before anything is scored, which
    covers a `scores.id_column` that is another scores column's name (review 1).
  - **A206.** The decision tables printed in reports show an entry's number and operation,
    never a run's number, so "no file of a version names a run, except `decisions.json`"
    holds for the copied reports too, and m2.2's byte search covers them.
  - **A207.** A lost race for a version number (two people registering one use case in the
    same seconds) fails naming the number, and `register` is run again. No rewrite and no
    retry is built: the EDS, review 1, "incredibly unlikely to happen in the short-medium
    term".
  - **A208.** The card's registered parts: `sign_off` = `signed_by`, `signed_at`, `reason`,
    `entry`; `lifecycle` = `state`, `model_version`, `registered_at`, `registered_by`.
  - **A209.** The one-page card's performance block shows the declared metric and the task's
    first headline metric (AUC for a binary task only).
  - **A210.** Target Factory's `occurrences` counts each rule's own event: the 0→1 changes
    under `flag_goes_up` (as built), the 1→0 changes under `flag_goes_down`.
  - **A211.** One environment file serves one framework minor version: 0.6 refuses the new
    keys, 0.7 refuses `roots.registered`. `roots.data` with a scheme is refused at load, since
    the local tier is read with `pathlib`.
  - **A212.** Staging folders are `_staging-<token>` (versions) and `_staging-<batch id>`
    (scores): names Spark, Hive and Impala skip.
  - **A213.** `hash_version` does not move for the wider feature signature, against
    `compat-guardian`'s advice at the format check: a bump would refuse every stored record
    of every hash, where A186 only lets the stored sign-offs stop matching.
  - **A214.** `score_rows` counts the encoder's null and unseen levels per `group`, and a row
    whose group is null is scored and not counted. Evaluation passes `part` where the target
    is known, so its encoding shares stay on the rows they were counted on before.
  - **A215.** A feature decision on a config that names a model input starts or reuses a
    Spark session: `saved_candidates(cfg, entity, env)` keeps its signature and gets the
    session from `get_spark_session(env)`, since `record_decision` holds none and only a
    session reads a sidecar on HDFS.
  - **A216.** The session check also covers a session just created, and reads the settings
    fixed when the driver's JVM launches (`spark.driver.memory`, `spark.driver.extra*`) from
    the JVM's system properties (T60). So a driver memory decided outside the file is refused
    naming `PYSPARK_SUBMIT_ARGS`, and a changed driver memory needs a kernel restart, where
    `spark.stop()` and a new session used to pass with the old memory.
  - **A217.** `score_rows` refuses a frame with no rows in both modes (a row with nulls is
    scored), and driver mode refuses a session
    with Arrow off or its fallback on (off Arrow a null target comes back as NaN and would
    enter every metric).
  - **A218.** `local_path` refuses a URI with a `ValueError` (it was `NotImplementedError`,
    "until M2.4"): the local tier lives on the workspace's disk for good. The audit log's
    test of an `hdfs://` data root is dropped: the environment file refuses that root at load,
    which `tests/test_environment.py` holds.
  - **A219.** The environment check lists every pin of `requirements.txt` (pyyaml and jinja2
    too), and a test holds `CHECKED_VERSIONS` equal to the pins.
  - **A220–A222, taken while step 2 was built (2026-12-15).**
    - **A220.** `product` and `activity` stay out of the resolved-input hash too (beside
      `housekeeping`), so a label set after training needs no retrain; `register` freezes the
      config's labels as they stand at registration.
    - **A221.** The retired `inference:` section (two lines) was removed from the EDS's
      untracked `conf/local/cc_acquisition.yml`, which would otherwise be refused at load.
    - **A222.** When the log's `register` entry cannot be written after a version is
      published, running `register` on the run again finds the version by its model hash and
      writes the missing entry, instead of refusing.
    - **A223.** `open_version` is a `with` block: it keeps the verified local copy of the
      version while the block runs and removes it after, since `score_rows` (frozen in step
      1) reads a bundle from a folder. Every open copies and verifies the whole version.
  - Smaller, in the contract tables: `registered_by` and `scored_by` are the session's Hadoop
    user, while `run.json`'s `started_by` stays the operating system's; versions sort by
    number and batches by the time in the id; D-052's link from a refit to its parent is
    named by the parent's `model_hash`, since a run's number does not travel into a version;
    "the four reports" of D-142 (d) are EDA's, Feature Checks', the model results report and
    the card.
- **A220–A225, taken while step 2 was built (2026-12-15)**; the review guide
  ([review 2](review_2.md)) lists them with what to veto:
  - **A220.** `product` and `activity` stay out of the resolved-input hash, so a label set
    after training reruns nothing. `register` takes both from the config passed in, into the
    record and the registered copy of the card, and compares that config with the run on the
    entity and the data-definition hash only.
  - **A221.** The retired `inference:` section is removed from the EDS's own untracked
    `conf/local/cc_acquisition.yml`, which the config's loader would otherwise refuse.
  - **A222.** `register` run again writes the missing log entry for a version already
    published with this run's own model (same entity, data definition, resolved input and
    training time). A model another run or workspace registered is refused, since the model
    hash covers the model alone.
  - **A223.** `open_version` is a `with` block that keeps the verified local copy while it
    runs.
  - **A224.** The scoring reference's per-feature `null_share` and `unseen_share` are the
    test split's, from Evaluation's features table, where C2 said "in train": the train frame
    is counted after sampling, so its null share depends on outcomes under negative
    downsampling, and a categorical's train unseen share is zero by construction.
  - **A225.** The registered card's `sign_off` block also holds `later_decisions`, and both
    card pages print one line per item beside the sign-off (extends A208). A decision later
    than the sign-off refuses the run (the EDS, 2026-12-16), so the list holds the decisions
    between training and the sign-off.
  - **A226.** `register` reads every record of the use case strictly: a version whose record
    is missing or of another format blocks later registrations of that use case, loudly.
  - **A227.** A damaged version is never repaired: train the run again and register the new
    run, since the log still names the old run as registered.
  - **A228.** The log's reader refuses a `sign_off` whose `by.kind` is not `person`.
  - **A229.** EDA 6, Feature Checks 5, Training 6, Evaluation 5: reports written before name
    runs in their audit-log appendix and would travel into a version.
  - **A230.** The record's `matched_share` is flat, for the joined feature sources only.
  - **A231.** The encoder's `raw_type` is null when train held no value; a categorical of
    mixed value types in train is refused at fit.
  - **A232.** The one-page card ranks features by their out-of-fold contribution share in
    train and cuts nothing to fit.
  - **A233.** `init <folder> --config <name>`; an existing file is left alone, the dev-only
    notebooks stay behind.
  - **A234.** An existing `definition.json` is read at every write and refused when it does
    not parse or names another data definition.
  - **A235.** A note on `register` is one line.
  - **A236.** The passed-over warning gives a count; the 1→0 occurrences column is `closures`.
- **Step 3's** (each with its reason in [the review guide of steps 3 and 4](review_3_4.md) §3):
  - **A237.** The period's position has a fifth value, `after_window`.
  - **A238.** The plan's refusals stop the whole call, all named at once.
  - **A239.** The tests score three use cases from two registered versions, copied under
    other names as consistent versions.
  - **A240.** A failed call raises an `ExceptionGroup`.
  - **A241.** The source warnings are per use case, printed when its rows are read.
  - **A242.** Nothing is published when the rows scored differ from the eligible rows counted.
  - **A243.** The outcome table carries `scoring_batch_id`.
  - **A244.** The eligibility screen also refuses the bare time functions, `curdate()`,
    `random()`, `shuffle()` and `unix_timestamp()` without an argument.
  - **A245.** Notebook 06 fetches to `<roots.data>/<use_case>/08_reporting/<version>`.
  - **A246.** Reinference: refused on another model under a stored name; no override reused;
    warnings where a source or the rows differ from the stored batch.
  - **A247.** A version's record is bound to its verified content on open (use case, entity
    through the data-definition hash, task).
  - **A248.** `_batch.json` gains `scores_schema_version`, `model_library`, `hash_version`,
    `domain`; `finished_at` is stamped at the publish; the order is write, count, record,
    rename.
  - **A249.** `scoring_reference.matched_share` is per period over the window (replaces
    A230).
  - **A250.** Inference's plan reads only the chosen version's record; the latest is the
    highest number whatever its record holds.
  - **A251.** Use-case names are read ignoring case; a name given twice is refused.
  - **A252.** `read_scores` counts each batch against its record; `find_batch` skips stray
    names.
  - **A253.** Two newest batches in one second are refused, with the fix by hand.
  - **A254.** Warnings are printed when found; the failure line carries the error's notes.
  - **A255.** The period's last-day check runs per use case.
  - **A256.** The plan has its own module, `inference/plan.py`.
- **Step 4's** (each with its reason in [the review guide of steps 3 and 4](review_3_4.md) §3):
  - **A257.** Two more rows in `check` on the root publishing goes to.
  - **A258.** `spark.sql.ansi.enabled` is fixed to false.
  - **A259.** `recipe_hash`, `feature_signature` and `observation_window` are bound on open.
  - **A260.** Notebook 07 shows the distribution as a table and the batch through its rows.
  - **A261.** The run-through's person steps were made by the main thread on synthetic data.
  - **A262.** `save_model_input` refuses a save that would drop another use case's target.
  - **A263.** The eligibility screen refuses comments, special date strings and ten more
    functions.

**Risks.**
1. **The transport meets a real NameNode only inside.** Both exclusive operations ran there on
   2026-12-14 and the code calls the same classes; `check_environment` runs the round trip on
   the first day.
2. **Spark 3.5.8 where the design read 3.4.3.** The suite already passes on 3.5.8 (tried on
   12-14); m1.1's fact check reads the facts behind the design again, and every later step
   builds on 3.5.8.
3. **plotly moved a major version** (6.3 to 7.1). The reports embed plotly.js; the suite
   passes on 7.1, which checks the figures' data and not how a report looks, so one report is
   opened in a browser in m1.1.
4. **`xgboost`'s package name inside is unverified.** The build does not depend on it
   (`library_version` reads the module); `check_environment` prints what it finds.
5. **The JSON removals** turned out small (A200–A203): four, in files step 2 already edits.
6. **Two chats in one tree:** a collision in a file two steps edit (§3, rule 2) and memory on
   the 8 GB machine (rule 5).
7. **The window.** Thirty-two minor steps and four reviews in the roadmap's nine days; M2.3's
   thirty-four took four weeks with its reviews. These pieces are smaller, and nothing is cut
   (Q796), so what gives is the date.
