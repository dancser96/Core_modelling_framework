# M2.4 major step 1, the spec and the ground: review guide
**Status:** built 2026-12-15, uncommitted, in the EDS's review 1: the first remark round is
answered and its fixes are in (2026-12-15; the remarks verbatim with their outcomes:
[answers](answers.md) → Review 1). From review 1 on the step's contract is frozen and step 2
builds on it; step 2 starts on the EDS's word.
**Related:** [the plan](plan.md) (§5 major step 1, §11 the defaults) ·
[environment](../../docs/components/environment.md) · [lifecycle](../../docs/components/lifecycle.md) ·
[inference](../../docs/components/inference.md) · [model bundle](../../docs/components/model_bundle.md) ·
D-142, D-143, D-144

## 1. What the step delivered
- **The pins** are the workspace's versions (PySpark 3.5.8, numpy 2.4.6, plotly 7.1.0 and the
  rest of `requirements.txt`); library versions are read from the imported module
  (`libraries.py`).
- **The spec**: the contract sections of `environment.md`, `lifecycle.md`, `inference.md` and
  `model_bundle.md`, the Public API rows and the table of every JSON file with one owner per
  fact (`docs/architecture.md` → Artifact inventory). Steps 2 and 3 build against them.
- **The ground**, in code:
  1. the environment file's new keys (`roots.shared`, `spark.python_on`, `scores.*`) and the
     session check;
  2. the transport (`transport.py`): files on the disk and on HDFS through the session's own
     Hadoop classes;
  3. `spark_path` in front of every path Spark sees, and the model input on a path with a
     scheme;
  4. `score_rows`: scoring on the driver in chunks (the default) or on Spark's workers, equal to
     the last bit, with Evaluation rewired to it;
  5. `check_environment` and `python -m core_modelling check`.

Tests: the full suite after the last code edit, 1,393 passed in 25 minutes (15 slow tests
deselected, as always); the four model families end to end on the new pins, 4 passed in 16
minutes (run before the fix round, which touches no Training code); `ruff check` clean.

## 2. Defaults taken while building: veto by number
Each is in the plan's §11 with its reason. The ones that change behaviour you can see come first.

| No. | Default |
|---|---|
| A216 | The session check also covers a session it just created, and reads driver memory and the `spark.driver.extra*` keys from the JVM's system properties (T60). A driver memory set outside the file (`PYSPARK_SUBMIT_ARGS`) is refused naming the variable, and a changed driver memory needs a kernel restart: `spark.stop()` and a new session are refused, where before they ran on with the old memory. |
| A215 | Recording a feature decision on a config that names a model input starts or reuses a Spark session: only a session reads a sidecar on HDFS. |
| A217 | `score_rows` refuses a frame with no rows in both modes (a row with nulls is scored); driver mode refuses a session with Arrow off or its fallback on (off Arrow a null target returns as NaN and would enter every metric). |
| A211 | One environment file serves one framework minor version: 0.6 refuses the new keys, this build refuses `roots.registered`. `roots.data` with a scheme is refused at load. |
| A218 | `local_path` refuses a URI with a `ValueError` (it was `NotImplementedError`, "until M2.4"). The audit log's test of an `hdfs://` data root is dropped: the environment file refuses that root at load, which `tests/test_environment.py` holds. |
| A219 | The environment check lists every pin of `requirements.txt`; a test holds the two equal. |
| A214 | `score_rows` counts the encoder's nulls and unseen levels per `group`; a row whose group is null is scored and not counted. Evaluation's encoding shares stay on the rows with a known target. |
| A204 | `register` refuses a run trained by another minor framework version. |
| A205 | `_batch.json` records `id_column`. No name check of its own: step 3's `scores_table` checks once that the table's column names are unique, before anything is scored. |
| A206 | Decision tables printed in reports show an entry's number and operation, never a run's number. |
| A207 | Two people registering one use case in the same seconds: the second fails naming the number and runs `register` again. No rewrite and no retry is built (review 1). |
| A208 | The card's registered parts: `sign_off` = `signed_by`, `signed_at`, `reason`, `entry`; `lifecycle` = `state`, `model_version`, `registered_at`, `registered_by`. |
| A209 | The one-page card's performance block shows the declared metric and the task's first headline metric. |
| A210 | Target Factory's `occurrences` counts each rule's own event: 0→1 under `flag_goes_up` (as built), 1→0 under `flag_goes_down`. |
| A212 | Staging folders are `_staging-<token>` (versions) and `_staging-<batch id>` (scores). |
| A213 | `hash_version` does not move for the wider feature signature. |
| A200–A203 | The removals of the JSON-file table: `bundle.json` loses `output_columns`; the EDA and Feature Checks run tokens are owned by `run.json`; one "when it was trained", the manifest's `written_at`; the card loses `parent_metrics` with `parent_run`. They are built in step 2. |

Two questions, both answered in review 1:

- **Q875, a NaN target.** Settled: a NaN target is no label, like a null, and a few of them
  never stop a run; a target with no known value at all fails. Today Target Factory stops on
  one NaN in the target column, and the binary contract check lets a NaN in a ready-made
  target through as known. Both change in step 2 (m2.1, with the ML auditor).
- **Q876, `environment.py` at 378 lines.** Settled: no module is rearranged until M2.4's last
  major step is done.

## 3. What to read, in order
About an hour. The tests are not on the list except one.

1. **`docs/components/environment.md`**: Level 1 and 2, then "The contract of M2.4" and
   requirements 1, 4 and 6. Right: every rule you settled in D-144 is there once, and nothing
   says "specified" except what steps 2 and 3 build.
2. **`src/core_modelling/transport.py`** (168 lines, whole). Right: every Hadoop call sits
   inside `_java_errors`; the two exclusive operations are `write_bytes` (a create that never
   overwrites) and `rename_exclusive`; a removal or a copy reported as not done raises; the
   module docstring says where the operations are atomic (HDFS) and where they only check
   first (the disk).
3. **`src/core_modelling/environment.py`**: `Roots` and its three validators, `LAUNCH_KEYS`,
   `_running_value`, `_setting_differences`, `get_spark_session`, `_check_shared_file_system`,
   `spark_path`, `shared_path`. Right: one comparison for a new and a running session; no
   setting compared against a value that only echoes the request.
4. **`src/core_modelling/model/scoring.py`**: the module docstring, `score_rows`,
   `_score_on_driver`, `_count_encoding`. Right: both modes call the same `score_frame` and
   the same `_count_encoding`; the driver path releases the persisted rows on every exit and
   fails loud when the chunks do not hold every row.
5. **`src/core_modelling/evaluation/metrics/scores.py`** → `score_parts`, and
   `metrics/baselines.py` → `_with_positions`. Right: nothing in Evaluation runs Python on
   Spark's workers under `driver`.
6. **`src/core_modelling/environment_check.py`** (276 lines): `CHECKS`, `ROOT_OPERATIONS`,
   `REPORTED_ERRORS`. Right: a refusal by the workspace is a failed row with the Java message;
   anything else raises.
7. **`git diff -- src/core_modelling/dataset/model_input.py`**: the sidecar through the
   transport, the static overwrite pinned on the write.
8. One test worth reading:
   `tests/test_scoring.py::test_both_modes_score_and_count_the_trained_runs_rows_alike`.

To try:
- `python -m core_modelling check --env conf/local/environment.yml`: every row passes on the
  laptop; point `roots.shared` below a regular file and its five rows fail with the Java
  message.
- Set `spark.python_on: executors` in `conf/local/environment.yml`, reload the environment
  file and run `05_evaluation` again on an evaluated run (no restart: it is no Spark
  setting): the same scores, and `evaluation.json` records the mode.
- `PYSPARK_SUBMIT_ARGS="--driver-memory 1g pyspark-shell"` before a notebook's setup cell,
  with an environment file that asks for another driver memory: the session is refused naming
  both values and the variable. With the same value in the file it starts.

## 4. What the reviews found
Each code piece had the `code-reviewer`; driver mode had the ML auditor; the whole diff then had
`compat-guardian`, `silent-failure-hunter` and `code-reviewer`, with a skeptic on each finding.

Fixed in the one fix round:
- **A session in dynamic partition-overwrite mode kept the model input's old sidecar**, so a
  second save replaced the data and then failed on the sidecar. The save pins the static mode.
- **PySpark raises some Java exceptions as its own classes** (an unknown name service is an
  `IllegalArgumentException`), which passed the transport's error mapping and would have
  crashed the environment check instead of giving a failed row. They are `OSError` now, with a
  test.
- Earlier, from the transport's own review: a removal and a copy that Hadoop reports as not
  done (a `false`, no exception) raise; the stream closes before a partial file is removed.
- Nits: `rename_exclusive` raises when the parent folder cannot be made; `library_version`
  names a module without `__version__`; `read_model_input_metadata` takes the session as a
  required argument; five stale docstrings ("until M2.4").

Justified, no change:
- `__version__` stays 0.6.0 until step 4's close, as the plan has it. If a zip of this state
  went into the bank earlier, the version would be raised first.
- A source path without a scheme now means the workspace's disk also inside the bank
  (D-144 (b)); only `roots.shared` is checked against the session's default file system. An
  old environment file whose bare source path meant HDFS fails at the first read with Spark's
  "Path does not exist: file:/…".
- Through the CLI the `session against the file` row cannot fail: `get_spark_session` stops
  first, with the fix named. The row serves a session the caller built.

## 5. Open risks
1. **Driver mode holds all scores in the driver's JVM until the one write.** The collect
   budget sizes one chunk only. At inference scale `spark.driver_memory` must cover every
   row's kept columns and scores; no check is built.
2. **The exclusive operations are atomic only on HDFS.** On a disk Hadoop checks first and
   acts second, so the laptop's tests show the refusal, not that two writers cannot both pass.
   A shared root several people write to must be on HDFS.
3. **A create that meets another writer's still-open file on HDFS** may arrive as an `OSError`
   (`AlreadyBeingCreatedException` inside a `RemoteException`), not a `FileExistsError`. Read
   from Hadoop's source, not seen inside. No caller depends on the difference: a lost race
   for a version fails either way (A207), only the message differs.
4. **The session check inside the bank.** If the workspace's launcher sets the driver's
   memory, the environment file must name the same value, or the first session is refused.
5. **The ML auditor ran on driver mode as built, not again on the whole diff**: the model
   input's change moves IO only.

## 6. To verify inside the bank
For the setup guide's test list (step 4):
- `check` with `roots.shared` on `hdfs://`: the ten storage rows, the `default file system`
  row (`hdfs://…`), the `python workers` row;
- the session check on the workspace's own session;
- a model input saved to an `hdfs://` path shows `_model_input.json` beside the partitions;
- Arrow is on in the workspace session (driver mode refuses the session otherwise);
- `spark.driver.maxResultSize` reads as Spark's size text (`count_chunks` parses it with
  Spark's own parser).

## 7. Carried into step 2
- A parquet folder Spark wrote carries `.crc` and `_SUCCESS` files, which `copy_tree` copies: a
  version's `files` list must name exactly what is staged.
- The removals A200–A203.
- `tests/test_split.py` still names Spark 3.4.3 beside the pinned draw; m2.5 touches that draw.
