# Environment adapter
**Status:** built; the production root (M3), the report theme and the feature store source (OD-26) are not (2026-12-22) · **Legacy:** `src/_compat.py`, `src/io.py` (`_read`), `src/inference.py` (`_put_file`, `_read_text`, `_fetch_dir`, `_is_hdfs`)
**Related:** [`docs/context/environment.md`](../context/environment.md) (versions, bank behaviour) · [config](config.md) (what the environment file is kept out of) ·
[dataset](dataset.md) (the collect budget, the model input) · [lifecycle](lifecycle.md) (registered versions under the shared root) ·
[inference](inference.md) (the scores under the shared root) · [model bundle](model_bundle.md) (the scoring itself) ·
[evaluation](evaluation.md) (scores in either mode) · [reporting](reporting.md) (theme) · [test harness](test_harness.md) (synthetic sources) ·
[`data/README.md`](../../data/README.md) (the layers) · [bank build FAQ](../guides/bank_build_faq.md) ·
[the move into the bank](../guides/bank_move.md) · D-011, D-021, D-024, D-034, D-079, D-088, D-100, D-130, D-131, D-133,
D-136, D-142, D-143, D-144 · OD-06, OD-26

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
The single seam between the framework's logic and the place it runs: a laptop, or the DS's
**workspace** inside the bank (the notebook machine, with its own disk, on which Spark runs with
a local master). Framework code never checks where it is running; it calls this module, and the
**environment file** decides (`conf/local/environment.yml`, D-130).

- The file names one `entity`: a config of another entity is refused.
- `roots.data` is the workspace's disk. The local tier (feature folders, audit log, ledger, run
  folders) always stays there.
- `roots.shared` is the one place for what leaves a workspace: registered versions and scores,
  on HDFS inside the bank. Null on a laptop, where it means `roots.data`.
- A path without a scheme always means the workspace's disk; a path on HDFS carries `hdfs://`.
- Under the shared root, every file but the tables Spark writes moves through the **transport**:
  the Hadoop file library the Spark session already holds, on the disk and on HDFS alike. So does
  the model input's sidecar; the local tier is read and written with `pathlib` and pandas.
- The Python steps of scoring run on the driver by default (`spark.python_on: driver`).
- `python -m core_modelling check` shows, one row per check, whether a workspace can run the
  framework; `check --install` also installs a library that is off its pin. It runs only when
  called and blocks nothing; every session start compares the session with the environment file.

To start a session: `env = load_environment(path)`, then `spark = get_spark_session(env)`; the
notebooks' setup cell does both.

## Level 2: How it fits together

### What the environment file drives
| Part of the file | Read by |
|---|---|
| `entity` | `check_entity`, before the audit log, a source, the model input or the runs are read |
| `spark` | `get_spark_session`; `spark.python_on` by `score_rows` |
| `roots` | the path functions |
| `sources` | `read_source`: Target Factory's sources and the model input |
| `collect_budget_gb` | the collect printout (D-133); in driver mode the scoring chunk size too |
| `threads` | the model libraries in Training, in Evaluation's explanations and in driver-mode scoring |
| `scores` | inference's published columns ([inference](inference.md), D-143) |
| `theme` | nothing yet |

Every key with its type and default: [keys, paths, transport](#keys-paths-transport).
The file holds environment facts only: the use-case config never holds a physical name, the two
are never merged, and no hash includes the file (D-088).

### Where each thing is stored
| What | Where | Inside the bank |
|---|---|---|
| Feature folders, audit log, ledger, local runs (Evaluation's scores table included) | `roots.data` | the workspace's disk |
| The model input | its source entry, a parquet path | an `hdfs://` path |
| Registered versions | `roots.shared` | HDFS |
| Scores | `roots.shared` | HDFS |

No run-numbered folder or table reaches the shared root, and only a version's `decisions.json`
(the audit log copied whole) names a run (D-142 (c)). The local tier can stay local because inside
the bank every Spark task runs on the workspace machine, so Spark writes a run folder's tables to
the workspace's disk as on a laptop ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).

### How a path reaches storage
1. A path function joins the root and the parts as text: `data_path` under `roots.data`,
   `shared_path` under `roots.shared`. Never `pathlib` (T2).
2. Before Spark or Hadoop sees the path, `spark_path` puts `file://` in front of a path without a
   scheme. Without it Hadoop would resolve the path on the session's default file system, which
   inside the bank is HDFS.
3. Spark reads the sources and writes the model input and the scores as parquet. The transport
   reads, writes, lists, copies, renames and removes the other files under the shared root, and
   reads and writes the model input's sidecar. The local tier's other files go through `pathlib`
   and pandas, never the transport. Every publish rests on its two exclusive operations: a create
   that refuses an existing file and a rename that refuses an existing name. Registered versions
   and scoring batches publish alike: a staging folder of the call's own beside the target
   (`06_models/_staging-<token>`, `07_model_output/_staging-<batch id>`), then `move_into_place`;
   on a failure `discard` removes the staging folder.
4. A registered version is copied to a temporary local folder before it is loaded, since neither
   `pathlib` nor the bundle's loaders read HDFS ([lifecycle](lifecycle.md)).

### Where the Python steps run
`spark.python_on` picks where `score_rows` scores and counts the encoder's nulls and unseen
levels (D-144 (d)):
- `driver`, the default everywhere: in chunks collected to the driver; nothing runs Python on
  Spark's workers.
- `executors`: Spark runs them on its Python workers, which must import the framework and the
  model libraries.

Both give the same scores and counts to the last bit, and the key enters no hash. Switching is
one line of the environment file, read at the next call. Inside the bank the key moves to
`executors` only once `check_environment`'s `python workers` row passes. The mechanics:
[requirement 6](#requirements-and-design-constraints).

### The functions in brief
- `environment.py`: the file's schema, the session, `check_entity`, `read_source`, `spark_path`
  and the path functions.
- `transport.py`: the file operations on the session's Hadoop classes, and the two publish steps
  that versions and batches share, `move_into_place` and `discard`.
- `model/scoring.py` → `score_rows`: scoring in either mode; what a score is belongs to the
  [model bundle](model_bundle.md). `dataset/collect.py` → `count_chunks` sizes driver mode's
  chunks ([dataset](dataset.md#the-collect-d-133)).
- `environment_check.py` → `check_environment`; `__main__.py` → the CLI `check`.
- `libraries.py` → `library_version`.
- `_compat.py`: the `np.NaN` shim.

### How it is checked
- On the laptop, with one real local session per test run (T15): `tests/test_environment.py` (the
  file's refusals, the session), `tests/test_transport.py` (local folders through the real Hadoop
  classes), `tests/test_scoring.py` (both modes equal to the last bit), `tests/test_environment_check.py`
  (the check's rows, the pins equal to `requirements.txt`). A code rule holds every `.parquet(`
  call to `spark_path`.
- Inside the bank, `check_environment` covers what the laptop cannot: HDFS, its permissions, the
  sources and Spark's workers. What to look at inside, stage by stage:
  [the move into the bank](../guides/bank_move.md#2-through-the-first-use-case-what-to-look-at).

## Level 3: Details

### Requirements and design constraints
1. **The session**: `get_spark_session(env)` creates or gets the Spark session from the file's
   `spark` settings, with Arrow on (its silent fallback off), ANSI mode off (a value a cast cannot
   parse becomes a null, which scoring's type conversions count), the UI off and the app name set;
   these are `FIXED_SPARK_KEYS`, which `spark.extra` refuses. For a local master, a new session
   first sets `PYSPARK_PYTHON` to the driver's interpreter, unless the variable is already set, so
   that Spark's local Python workers import the framework and the model libraries (T40); a
   cluster's workers are the cluster's to configure.
   - **Every setting of the file is compared with the session**, a session just created as well as
     a running one, each key where its value holds:
     - a setting fixed when the driver's JVM launches (`spark.driver.memory`, every
       `spark.driver.extra*` key) from the JVM's system properties, since the session's conf only
       repeats what the builder asked (T60); a key the JVM was launched without reads as None,
       which differs from the file;
     - a `spark.sql.*` key from the runtime conf;
     - any other key from the SparkConf.

     A key the file does not set is never compared, so a launch value for it applies unnoticed;
     a session just created takes the file's value for every key but the launch-time ones.
   - **A difference is refused** with a `RuntimeError` naming each key with both values, never kept
     quietly (D-100 (c)). A session just created is stopped first, and the message adds the value
     of `PYSPARK_SUBMIT_ARGS`. The way out is a change of the file or of what launches the JVM, and
     a kernel restart: the JVM outlives `spark.stop()`.
   - A `roots.shared` without a scheme is refused when the session's default file system is not
     the disk, since Hadoop would resolve it there.
2. **The compat shim**: the `np.NaN` alias, applied once on package import, before any
   pyspark or flaml import (T1).
3. **Paths**: built from the roots by joining text, never with `pathlib` (T2), and never relative
   to the working directory (T5). Under each root: use case, then layer, with no entity segment
   (D-136), since one environment file serves one entity.
   - Several files may share one laptop root, each with its entity's local tier: the
     data-definition hash, which carries the entity, keeps their `04_feature` folders apart, and a
     run's `run.json` records its entity.
   - A shared root holds one entity's versions and scores, since versions are numbered per use case
     and a score row carries no entity ([inference](inference.md#the-folders-and-why)). With
     `roots.shared` null that root is `roots.data`, so a second entity on the same laptop root
     needs a `roots.shared` of its own; nothing checks it.
4. **The transport** works the same on the workspace's disk and on HDFS, so the laptop's tests
   check the code that runs inside. Its functions and refusals:
   [keys, paths, transport](#keys-paths-transport).
5. **The entity and its sources**: the file names one `entity`, and `sources.<logical name>` maps
   each logical source of the config's `data.sources` to a parquet path or a table. Another entity
   is another file: `check_entity(cfg, env)` refuses a config of another one (D-034).
   - A source on HDFS is written with `hdfs://`; a relative path is refused (T5).
   - A `{format: table}` source is found only in a session with the Hive catalog, which Spark does
     not use by default: `spark.sql.catalogImplementation: hive` in `spark.extra`. Without it the
     table reads as not found.
   - The model input is always a parquet source: its sidecar `_model_input.json` sits inside the
     table's folder and moves through the transport ([dataset](dataset.md#model-input-d-131)).
   - A `feature_store` format is refused at load until OD-26 is settled (D-021).
6. **Where the Python steps run** (D-144 (d)): `score_rows` scores rows that hold `unit_id`, and
   both modes refuse a frame with no rows (a row with nulls is scored).
   - `driver`: the rows, pruned to the columns needed, are split into hash buckets of `unit_id`, as
     many as keep each chunk's collect inside `collect_budget_gb` and the session's
     `spark.driver.maxResultSize` ([dataset](dataset.md#the-collect-d-133)): one collect would not
     fit, as 5 million rows × 50 features is about 2.0 GB against Spark's default limit of 1 GB.
     Each chunk is scored on `threads` and counted, and the scores go back to Spark as one frame,
     which the caller writes once. The run prints the rows and the chunk count. Chunks that do not
     hold every row, and a session with Arrow off or its fallback on, are refused.
   - **The budget sizes one chunk only.** The driver's JVM holds every row's kept columns and
     scores until the one write, so `spark.driver_memory` must cover them: about 200 MB of
     scores per 5 million rows.
   - `executors`: `mapInPandas` scores on Spark's Python workers, and the counts take a second
     Spark pass. The bundle's bytes ship with the function, never a path, so a worker needs no
     access to the folder. Each partition refuses a model library version other than the driver's,
     verifies `model_hash` again, writes nothing to disk and predicts on its task's CPUs
     (`spark.task.cpus`), since a library would otherwise take every core of the host.
   - In both modes Evaluation codes an ordered categorical's baseline position on the driver
     ([evaluation](evaluation.md#baselines)), so nothing in Evaluation runs Python on Spark's
     workers under `driver`.
   - One exception to "equal to the last bit", which no feature has today: an integer-typed
     categorical's level above 2^53 can code differently, since pandas holds an integer column with
     a null as floats. The mode is recorded in `evaluation.json` and in each batch's record.
7. **The model libraries' threads**: `threads` caps Training's search, fits and predicts, and
   Evaluation's and inference's driver-mode scoring and explanations (contributions, partial
   dependence, permutation importance). Null means every core of the machine, which on a shared
   node or in a container may be more than the run is given (T58), so there it is set to the cores
   the run has. It enters no hash; Training records it with the libraries' versions in
   `training.json` ([training](training.md#the-search)).
8. **Library versions** are read from the imported module (`library_version`), never from package
   metadata, since inside the bank a library can import with no metadata under its name
   ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).
9. **The environment check**: [below](#the-environment-check).
10. **The report theme** (not built): `theme` is reserved for the corporate look that comes after
    internalisation. A value is refused at load, as nothing reads it; reports use the neutral theme.

Design constraints:
- No `hdfs dfs` command anywhere: the command line checks first and acts second, so two people
  could both pass the check, a folder moved onto an existing one lands inside it, and it cannot
  be tested outside the bank (D-144 (a)). pyarrow's HDFS client is no alternative (T63).
- The transport reaches Hadoop through the session's private attributes `spark._jvm` and
  `spark._jsc`: not an official PySpark interface and absent under Spark Connect, so it needs a
  classic session, which the bank's notebook has
  ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).
- `run` and the functions that read a config file accept `str | Path`. A local-tier folder is
  text, which `local_path` turns into a `Path`, refusing a URI; the json and parquet helpers take
  that `Path` (T4).
- The adapter never derives `spark.driver.maxResultSize` from the collect budget; the printout's
  callout names the setting (D-133). Driver mode reads the limit, never sets it.

### The environment file (D-130)
`conf/local/environment.yml` (gitignored) has its own schema: an unknown key fails loud, so a
modelling field can't hide there. It is loaded beside the config, by a path argument or the
`CORE_MODELLING_ENVIRONMENT` variable, never from the working directory (T5). The resolved
config's housekeeping block records the values a run used. Each stage's json records the entries
of the sources the config reads (`sources`, `sources_digest`), so a later stage refuses one read
from a source that has since moved: another path or table is other data, though the data definition
is the same (D-137). Credentials references, if any, also live here and never in the repo.

The example, with placeholders, is `conf/base/environment.example.yml`; it ends with the bank block
as comments. What to fill in there: [the move into the bank](../guides/bank_move.md#the-environment-file).

### Keys, paths, transport
Register, inference and the notebooks build on exactly these names (D-144).

**The environment file's keys.**

| Key | Type and default | Holds |
|---|---|---|
| `schema_version` | integer, required | `1` |
| `entity` | text, required | the one entity whose data the roots and sources hold |
| `spark.master` | text, `local[*]` | the master; inside the bank a local master too (D-144 (e)) |
| `spark.driver_memory` | text, `2g` | the driver's memory, where a local master does all the work |
| `spark.shuffle_partitions` | integer, `8` | Spark's shuffle partitions; with more cores, two to three times their number |
| `spark.time_zone` | text, `UTC` | the session's time zone. A timestamp period column that is not at midnight in it is refused, so it is the zone the sources were written in |
| `spark.extra` | mapping, empty | any other `spark.*` setting; the named and fixed keys are refused here |
| `spark.python_on` | `driver` or `executors`, `driver` | where scoring and the encoding shares run |
| `roots.data` | absolute path, required | the workspace's disk: the local tier; a URI is refused at load |
| `roots.shared` | absolute path or URI, null | the one shared root, in the data root's shape; null means `roots.data` |
| `roots.production` | null | reserved for M3; a value is refused, as nothing reads it |
| `sources.<name>` | `{format: parquet, path}` or `{format: table, table}` | the physical source behind a logical name; a path may be a URI |
| `collect_budget_gb` | number above 0, `1.5` | the collect budget (D-133); in driver mode it also sizes a scoring chunk |
| `threads` | strict positive integer or null | the model libraries' threads |
| `scores.id_column` | text, `cif_id` (a generic name, no bank's) | the name of the id column in the published scores table (D-143 (f)); the name of another scores column is refused before anything is scored |
| `scores.source` | text or null, null | the value of the scores table's `source` column: a name from inside the bank, so it lives here only |
| `theme` | null | reserved; a value is refused |

**The paths.** All in `environment.py`, joined as text, the use case lower-cased, so names
differing only in case share one folder on every file system.

| Function | Returns |
|---|---|
| `data_path` | `<roots.data>/<use_case>/<layer>/<parts…>` |
| `feature_dir`, `audit_log_dir` | `04_feature/<ddh>` of the use case, or a folder in it; its `decisions/` |
| `models_dir` | the use case's `06_models` on the disk, the runs of every data definition side by side |
| `shared_path` | `<roots.shared or roots.data>/<use_case>/<layer>/<parts…>` |
| `registered_dir` | the shared `06_models`, where `v003` sits |
| `scores_dir` | the shared `07_model_output` |
| `spark_path` | the path as Spark and Hadoop must see it: a URI unchanged, a path without a scheme with `file://` in front (D-144 (b)) |

**The transport** (`transport.py`). Each function takes `spark` and plain text paths.

| Function | Does | Refuses |
|---|---|---|
| `exists` | whether a file or folder is there | |
| `list_names` | the names directly under a folder, sorted; a missing folder is empty | |
| `read_bytes` | one file's bytes, for records, not for tables | a missing file |
| `write_bytes` | creates the file, its parent folders included | an existing file |
| `copy_tree` | copies a folder inside the JVM, either side the disk or HDFS, to a staging name of the caller's own | an existing target |
| `rename_exclusive` | renames a file or folder within one file system, making the target's parent folder first | an existing target |
| `remove_tree` | removes a folder and what is in it | |
| `move_into_place` | a publish's last step: `rename_exclusive` from staging to the target. Any other error carries a note when the target is there, since it may have come after the rename | a taken target |
| `discard` | after a failed publish or fetch, removes the folder the call made; the original error stays the one raised | |
| `current_user` | the session's Hadoop user name: "who" in a version's and a batch's record | |

- **Errors.** An existing target is `FileExistsError` (a folder onto a file, or a file onto a
  folder, an `OSError`) and a missing file `FileNotFoundError`. Any other failure, a removal or
  copy reported as not done included, is `OSError`. An error Java raised opens with the Java
  exception's class and message, which inside the bank names the user, the access and the folder;
  a removal, copy or folder creation reported as not done, and a taken target of `copy_tree` or
  `move_into_place`, carry the framework's own message. A create that meets another writer's
  still-open file on HDFS may raise `OSError` instead of `FileExistsError` (read from Hadoop's
  source, unverified inside); the lost race fails either way.
- **Exclusive means HDFS.** There the NameNode refuses a taken name in one step. On a disk the
  library checks first and acts second, so a shared root that several people write to must be on
  HDFS.
- It never closes Hadoop's file-system object, which Spark shares, and changes no permission
  (D-079). On the disk a file it writes has no `.crc` file beside it; a folder Spark wrote keeps
  Spark's `.crc` and `_SUCCESS` files, and `copy_tree` copies them as they are.

### The layout under the roots
The folders per root and layer: [`data/README.md`](../../data/README.md). The model input sits
wherever its source entry names (D-131): on a laptop under `data/05_model_input/`, inside the bank
under an `hdfs://` path.

### The environment check
`check_environment(env, spark, install=False)` returns one row per check with the columns `check`,
`passed`, `found` and `decides`. It runs only when called, by the command or by notebook
`00_environment_check`: no stage calls it, and a failed row blocks nothing. The rows, in order,
except that the storage rows come root by root (`roots.data`, then `roots.shared`), each root's
`removal` last, after `disk round trip` and `Spark parquet`:

| `check` | Looks at | Decides |
|---|---|---|
| `session` | the master, driver memory, time zone and catalog the session runs with; the comparison with the file is `get_spark_session`'s | whether a `{format: table}` source can be found: only in a `hive` catalog |
| `package` | the package's version and where it was imported from | which code the workspace runs |
| `default file system` | the session's `fs.defaultFS` | what a path without a scheme means, and so whether `roots.shared` needs a scheme |
| `<root> write`, `exclusive create`, `exclusive rename`, `copy`, `removal` | the storage operations through the transport, for `roots.data` and, when set, `roots.shared`, in a fresh folder `<root>/_check-<token>` that the removal takes away | whether the framework can write, and publish, under that root |
| `<root> disk round trip`, `Spark parquet` | on the root publishing goes to (`roots.shared`, else `roots.data`): a small tree copied from the disk and back, and three rows written as parquet by Spark and counted back | whether `register` and `infer` can work there |
| `source <name>` | one row per source of the file: its schema, the columns counted. No data row is read, so read access to a Hive table's files is not proven | whether a stage that reads it can run |
| `python workers` | the workers' Python and model-library versions against the driver's; host and interpreter shown, not compared | whether `spark.python_on: executors` is usable |
| `<library> version` | one row per pin of `requirements.txt` (`CHECKED_VERSIONS`), the version read from the imported module | whether the workspace runs the versions the framework was checked on |

**On a first day the check is red until the model input exists:** its `source` row fails until
`save_model_input` has written it (notebook `01_target_factory`), and the command then exits 1.
Every other row should pass.

What the workspace refuses is a failed row carrying the error's message on one line, never an
exception: an `OSError` from the transport, an `ImportError`, a `Py4JError`, a worker's
`PythonException`, and the Java errors PySpark raises as its own classes (`AnalysisException` for a
path or table that is not there, `IllegalArgumentException`, `SparkRuntimeException`). Any other
error is a bug and is raised.

The CLI: `python -m core_modelling check [--env PATH] [--install]` prints the whole table and exits
1 when any check failed, else 0. It starts also when a model library is missing, which is then a
failed row. A session `get_spark_session` refuses stops there with its fix named, before any row.

#### Installing a pin
With `install` on (`check --install`, or `INSTALL = True` in notebook `00_environment_check`) and
at least one library off its pin, the check runs one `pip install --no-input --no-deps` of those
libraries only, at their pins, with the running interpreter; a fresh interpreter then reads their
versions. `--no-deps`, since pip cannot see a library that has no package metadata inside the bank
and would install another over it. The rows of the libraries it took:
- **pip fails:** pip's last line, and "ask the platform team for the pins".
- **Now at its pin:** still failed, since the running session holds the old module: restart the
  kernel and run the check again. So the command exits 1 after a good install, and the run after
  the restart is the one that passes.
- **Still off its pin:** ask the platform team for it.

Inside the bank pip searches the provisioned libraries, not the internet
([unverified](../context/environment.md#known-compatibility-facts)).

### Code and versions inside the bank
0.x runs from a branch of the internal repo, and every zip that goes in carries its own version
number (D-144 (f)). The package is made importable by an editable install or, as the fallback, by
`PYTHONPATH` ([the steps](../guides/bank_move.md#copy-in-and-make-it-importable)); nothing in the
code depends on which. Spark's workers need the import only under `executors`. The pins follow the
versions the workspace has installed ([`docs/context/environment.md`](../context/environment.md) →
Pinned versions).

### Interface
Public (D-024, the table in [architecture](../architecture.md#public-api)):
- `load_environment(path=None)`: the file at the argument, else at `CORE_MODELLING_ENVIRONMENT`,
  else a refusal naming both.
- `get_spark_session(env)`: the session ([requirement 1](#requirements-and-design-constraints)).
- `feature_dir(env, cfg, *parts)`: a data definition's folder, for reading stored artifacts.
- `check_environment(env, spark, install=False)`: [the check](#the-environment-check); CLI `check`.

Called by the other components: `check_entity`, `find_source`, `read_source`, the other path
functions, the transport, `score_rows` and `library_version`. Configuration: the environment file's
[keys](#keys-paths-transport); the use-case config holds none of them.

### Lessons from the crunch
T1–T5 (`docs/context/lessons.md`).

## Open questions
- Whether storage permissions differ per entity or domain under the shared root, and what
  production's root needs in M3 (OD-06; permissions are the platform's, D-079).
