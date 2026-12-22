# Environment adapter
**Status:** built: the environment file, `load_environment`, `get_spark_session`, the sources, the local paths and the compat shim (M2.1, 2026-10-26); the one `entity`, the flat sources and `check_entity` (2026-12-21); `models_dir` (M2.3); the shared root and its paths, `spark.python_on`, `scores.*`, `spark_path`, the transport, `library_version`, `score_rows` in both modes, `check_environment` and the CLI `check` (M2.4 step 1, 2026-12-15; D-144). What register and inference put under `roots.shared`: built in M2.4 steps 2 (2026-12-15) and 3 (2026-12-16) · **Legacy:** `src/_compat.py`, `src/io.py` (`_read`), `src/inference.py` (`_put_file`, `_read_text`, `_fetch_dir`, `_is_hdfs`)
**Related:** [`docs/context/environment.md`](../context/environment.md) (versions, bank behaviour) · [config](config.md) (what the environment file is kept out of) ·
[dataset](dataset.md) (the collect budget, the model input) · [lifecycle](lifecycle.md) (registered versions under the shared root) ·
[inference](inference.md) (the scores under the shared root) · [model bundle](model_bundle.md) (the scoring itself) ·
[evaluation](evaluation.md) (scores in either mode) · [reporting](reporting.md) (theme) · [test harness](test_harness.md) (synthetic sources) ·
[`data/README.md`](../../data/README.md) (the layers) · [bank build FAQ](../guides/bank_build_faq.md) ·
[the move into the bank](../guides/bank_move.md) · D-011, D-021, D-024, D-079, D-088, D-100, D-130, D-131, D-133,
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
- Every file that is not a Spark table moves through the **transport**: the Hadoop file library
  the Spark session already holds, on the disk and on HDFS alike.
- The Python steps of scoring run on the driver by default (`spark.python_on: driver`).
- `python -m core_modelling check` shows, one row per check, whether a workspace can run the
  framework; `check --install` also installs the pins when a library is off its pin. It runs only
  when called and blocks nothing; every session start checks the session against the
  environment file.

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
| `threads` | Training's model libraries; `score_rows` in driver mode |
| `scores` | inference's published columns ([inference](inference.md#the-contract-of-m24-the-scores-and-the-batchs-record), D-143) |
| `theme` | nothing yet |

Every key with its type and default: [the contract](#the-contract-of-m24-keys-paths-transport).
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
(the audit-log entries in force for the run) names a run (D-142 (c)). The local tier can stay local because inside the bank
every Spark task runs on the workspace machine, so Spark writes a run folder's tables to the
workspace's disk as on a laptop ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).
The layers under each root: [`data/README.md`](../../data/README.md).

### How a path reaches storage
1. A path function joins the root and the parts as text: `data_path` under `roots.data`,
   `shared_path` under `roots.shared`. Never `pathlib` (T2).
2. Before Spark or Hadoop sees the path, `spark_path` puts `file://` in front of a path without a
   scheme. Without it Hadoop would resolve the path on the session's default file system, inside
   the bank HDFS: an absolute path as the same path on HDFS, a relative one against the user's
   HDFS home (the framework takes only absolute paths and URIs).
3. Spark reads and writes the parquet tables. The transport reads, writes, lists, copies, renames
   and removes every other file. Every publish rests on its two exclusive operations: a create
   that refuses an existing file and a rename that refuses an existing name. Registered versions
   and scoring batches publish alike: a staging folder of the call's own beside the versions
   (`06_models/_staging-<token>`) or beside the period folders
   (`07_model_output/_staging-<batch id>`), then `move_into_place`; on a failure `discard`
   removes the staging folder.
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
- `environment.py`: the file's schema, `load_environment`, `get_spark_session`, `check_entity`, `read_source`,
  `spark_path` and the path functions (`data_path` and the local tier's folders; `shared_path`,
  `registered_dir`, `scores_dir`).
- `transport.py`: ten functions: eight on the session's Hadoop classes and the two publish steps
  that versions and batches share, `move_into_place` and `discard`.
- `model/scoring.py` → `score_rows`: scoring in either mode; what a score is belongs to the
  [model bundle](model_bundle.md). `dataset/frames.py` → `count_chunks` sizes driver mode's
  chunks ([dataset](dataset.md)).
- `environment_check.py` → `check_environment`; `__main__.py` → the CLI `check`.
- `libraries.py` → `library_version`.
- `_compat.py`: the `np.NaN` shim.

### How it is checked
- `tests/test_environment.py`: loading and every refusal of the file, and a session created
  under an overriding `PYSPARK_SUBMIT_ARGS` refused; `tests/conftest.py` gives one real local
  session per test run (T15).
- `tests/test_transport.py`: the transport on local folders through the real Hadoop classes.
- `tests/test_scoring.py`: both modes score and count a trained run's rows equal to the last bit,
  with a budget small enough to force several chunks.
- `tests/test_environment_check.py`: every check passes on the laptop, a root that cannot be
  written gives failed rows, and `CHECKED_VERSIONS` equals the pins of `requirements.txt`; a
  version off its pin names the way out, and with install on (pip stubbed) a good install asks
  for a restart and a failed one shows pip's last line.
- Inside the bank, `check_environment` covers what the laptop cannot: HDFS, its permissions and
  Spark's workers. What to look at inside, stage by stage, and what each result decides:
  [the move into the bank](../guides/bank_move.md#2-through-the-first-use-case-what-to-look-at).

## Level 3: Details

### Requirements and design constraints
1. **The session**: the public `get_spark_session(env)` (D-024) creates or gets the Spark
   session from the file's `spark` settings, with Arrow on (its silent fallback off), ANSI mode
   off (`spark.sql.ansi.enabled`: a value a cast cannot parse becomes a null, which scoring's
   type conversions count, where ANSI mode would raise), the UI off and the app name set; these
   are `FIXED_SPARK_KEYS`, which `spark.extra` refuses. It detects a session process-wide (`getActiveSession` is
   thread-local). For a local master, a new session first sets `PYSPARK_PYTHON` to the driver's
   interpreter, unless the variable is already set, so that Spark's local Python workers import
   the framework and the model libraries (T40); a cluster's workers are the cluster's to
   configure.
   - **Every setting of the file is compared with the session**, a session the function has just
     created as well as a running one. Each key is read where its value holds:
     - a setting fixed when the driver's JVM launches (`spark.driver.memory` and every
       `spark.driver.extra*` key) from the JVM's system properties: a new session's conf repeats
       what the builder asked, even when `PYSPARK_SUBMIT_ARGS`, `spark-defaults.conf` or an
       earlier session of the same process decided another value (T60);
     - a `spark.sql.*` key from the runtime conf;
     - any other key from the SparkConf.
   - **A session just created that differs** is stopped and refused with a `RuntimeError` naming
     each key with both values and the value of `PYSPARK_SUBMIT_ARGS`. So changing the driver
     memory in the file needs a kernel restart; `spark.stop()` is not enough, since the JVM
     outlives it.
   - **A running session that differs** is refused too, never kept quietly (D-100 (c); e.g. a
     notebook's setup cell rerun with other settings): `getOrCreate()` would ignore its static
     settings and overwrite its runtime SQL ones.
   - Last, a `roots.shared` without a scheme is refused when the session's default file system
     is not the disk ([the contract](#the-contract-of-m24-keys-paths-transport)).
2. **The compat shim**: the `np.NaN` alias, applied once on package import, before any
   pyspark or flaml import (T1).
3. **Paths**: built from the roots by joining text, never with `pathlib` (T2), and never relative
   to the working directory (T5). `roots.data` is the area of the file's `entity` (D-136): one
   environment file serves one entity. Several files may share one laptop root, each with its
   entity's local tier: the data-definition hash, which carries the entity,
   keeps their `04_feature` folders apart, and a run's `run.json` records its entity. A shared
   root holds one entity's versions and scores, since versions are numbered per use case and a
   score row carries no entity ([inference](inference.md#the-folders-and-why)); on a laptop
   with `roots.shared` null that root is `roots.data`, so a second entity's versions and scores
   need a `roots.shared` of their own. No check guards it: one person working two entities
   side by side is very unlikely (`CLAUDE.md` §1 rule 1).
   Under each root: use case, then layer, with no entity segment. `roots.shared` takes the same
   shape, and `spark_path` goes in front of every path Spark or Hadoop sees (D-144 (b), (c)).
   What each root accepts and the shared paths: [the contract](#the-contract-of-m24-keys-paths-transport).
4. **The transport**: files move through the Hadoop file
   library the session holds, reached through the session's own JVM handle, as Spark reads
   tables. It works the same on the workspace's disk and on HDFS, so the laptop's tests check the
   code that runs inside. An exclusive refusal raises `FileExistsError`; any other failure raises
   `OSError` opening with the Java exception's class and message, which inside the bank names
   the user, the access and the folder. A create that meets another writer's still-open file on
   HDFS may raise `OSError` (`AlreadyBeingCreatedException`) instead of `FileExistsError`: read
   from Hadoop's source, not seen inside, so unverified; a lost race fails either way. It never closes Hadoop's file-system object, which Spark
   shares, and changes no permission (D-079). On the disk it uses Hadoop's raw local file system,
   so a file it writes has no `.crc` file beside it; a parquet folder Spark wrote keeps Spark's
   own `.crc` and `_SUCCESS` files, and `copy_tree` copies them as they are. The two exclusive
   operations are refused by the NameNode itself on HDFS, in one step. On a disk the Hadoop
   library checks first and acts second: the laptop's tests show the refusal, not that two
   writers cannot both pass, so a shared root that several people write to must be on HDFS.
5. **The entity and its sources**: the file names one `entity` at its top (the config's name
   rule), and `sources.<logical name>` maps each logical source of the config's `data.sources`
   to a parquet path or a table. Another entity is another file; a file that still keys its
   sources by entity is refused at load, naming the flat form. `check_entity(cfg, env)` refuses a
   config whose `entity` differs from the file's; `load_entries` (so every audit-log function,
   `resolve_config` included), `read_keyed_source`, the model input's path
   (`dataset.model_input`), `list_runs` and `run` (before the Spark session) call it (D-034). The example, for `entity_a`, maps
   `retail_mart` (the governing spine), `retail_fs_extract` (a source with its own key names),
   `retail_holdings` (the target source) and `retail_acquisition_input` (the model input shared
   by `cc_acquisition` and `td_acquisition`). On a laptop they point at the synthetic dataset in
   `data/01_raw/` and `data/05_model_input/`; inside the bank a source is a table or a parquet
   path, and a relative path is refused (T5). A source on HDFS is written with `hdfs://`; the
   model input's path may carry a scheme, Spark reads and writes it
   through `spark_path`, and its sidecar `_model_input.json` (inside the table's folder) is
   written, found and read through the transport ([dataset](dataset.md)).
   In the first release a source can also be the feature store (D-021); a `feature_store` format
   is refused at load until OD-26 is settled. One use case config shows the three source
   settings (the feature store, other sources, both); outside the bank only the other-sources
   setting runs, on synthetic data, and the two feature-store settings ship commented out.
6. **Where the Python steps run** (D-144 (d)): `score_rows` scores the rows where
   `spark.python_on` says and counts the encoder's nulls and unseen levels beside
   ([the signature](#the-contract-of-m24-keys-paths-transport)). The rows must hold `unit_id`,
   and both modes refuse a frame with no rows (a row with nulls is scored).
   - `driver`: the rows, pruned to the kept columns, the features, the group column and
     `unit_id`, are persisted, counted and split into hash buckets of `unit_id`, as many as
     `count_chunks` gives: each chunk's collect stays inside `collect_budget_gb` and the running
     session's result limit (`spark.driver.maxResultSize`; [dataset](dataset.md#interface)). No
     key sizes a chunk. Each chunk is collected, scored by `score_frame` on `threads` and counted;
     the chunks' scores go back to Spark as one frame, which the caller writes once. The run
     prints the rows and the chunk count. The chunks exist because one collect would not fit:
     5 million rows × 50 features is about 2.0 GB of Arrow, over Spark's default 1 GB result
     limit. The chunks must hold every row, or a count check fails
     loud. A session with Arrow off or its fallback on is refused: off Arrow, a null target would
     come back from pandas as NaN, which a null filter keeps.
   - **The budget sizes one chunk only.** The driver's JVM holds every row's kept columns and
     scores until the one write, so `spark.driver_memory` must cover them: about 200 MB of
     scores per 5 million rows.
   - `executors`: `mapInPandas` runs `score_frame` on Spark's Python workers, and the counts take
     a second Spark pass. The driver ships the bundle's bytes in the function's closure, never a
     path, so a worker needs no access to the folder. Each partition refuses a model library
     version other than the driver's, builds the bundle once from the bytes (verifying
     `model_hash` again), writes nothing to disk and predicts on its task's CPUs
     (`spark.task.cpus`): LightGBM and XGBoost otherwise take every core of the host, which the
     executor's other tasks share.
   - In both modes Evaluation codes an ordered categorical's baseline position on the driver,
     once per distinct value, and joins it back ([evaluation](evaluation.md#baselines)), so
     nothing in Evaluation runs Python on Spark's workers under `driver`.
   - Scores and counts are equal in both modes to the last bit, with one exception no feature
     has today: pandas holds an integer column as floats in a chunk or batch with a null, so an
     integer-typed categorical's level above 2^53 can code differently from mode to mode. The
     mode is recorded in `evaluation.json` and in each batch's record
     ([inference](inference.md#the-contract-of-m24-the-scores-and-the-batchs-record)).
7. **The model libraries' threads**: `threads`, optional, a strict positive integer (`4`,
   not `"4"` or `4.0`) or null. Training runs its search, every fit and every predict on that many
   threads; null means every core of the machine, which on a shared node or in a container may be
   more than the run is given, so there it is set to the cores the run has. It enters no hash and
   no config; Training records it and the libraries' versions in `training.json`
   ([training](training.md#the-search), item 12). The key is new in 0.5.0 and the schema refuses
   unknown keys, so set it only once every use case sharing the file runs 0.5.0 or later.
8. **Library versions**: read from the imported module, never from package metadata,
   since inside the bank a library can import with no metadata under its name
   ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).
9. **The environment check**: [below](#the-environment-check).
10. **The report theme** (not built; the key is reserved): `theme` is kept for the corporate
    look that comes after internalisation. Nothing reads it, so a value is refused at load
    (built); reports use the neutral theme.

Design constraints:
- Plain functions: `environment.py` is one module and the transport is its own; neither is
  split for its length alone, only for a logical reason.
- No `hdfs dfs` command anywhere: the command line checks first and acts second, so two people
  could both pass the check, a folder moved onto an existing one lands inside it, and it cannot
  be tested outside the bank (D-144 (a)). pyarrow's HDFS client is no alternative: it always
  overwrites and needs `libhdfs`, which does not load on the laptop (T63).
- The transport reaches Hadoop through the session's private attributes `spark._jvm` and
  `spark._jsc`: not an official PySpark interface and absent under Spark Connect, so it needs a
  classic session, which the bank's notebook has
  ([seen inside the bank](../context/environment.md#seen-inside-the-bank-2026-12-14)).
- Local-I/O helpers accept `str | Path` and coerce at the boundary (T4).
- The adapter never derives `spark.driver.maxResultSize` from the collect budget; the printout's
  callout names the setting (D-133). Driver mode reads the limit, never sets it.

### The environment file (D-130)
`conf/local/environment.yml` (gitignored) holds the environment facts only, under its own schema.
An unknown key fails loud, so a modelling field can't hide there. It is loaded beside the config,
by a path argument or the `CORE_MODELLING_ENVIRONMENT` variable, never from the working directory
(T5). The hashes exclude it (D-088); the resolved config's housekeeping block records the values a
run used. Each stage's json records the entries of the sources the config reads (`sources`,
`sources_digest`), so a later stage refuses one read from a source that has since moved: another
path or table is other data, though the data definition is the same (D-137). Credentials
references, if any, also live here and never in the repo.

The example, with placeholders, is `conf/base/environment.example.yml`; the laptop's file points
at the synthetic `dev` dataset. It ends with the bank block as comments: a local master,
`driver_memory`, and in `spark.extra` the result limit and the driver's Java option. It has no
`spark.executor.*` key, since a local master starts no executor (D-144 (e)).

### The contract of M2.4: keys, paths, transport
Register, inference and the notebooks build on exactly these names (D-144).

**The environment file's keys.** `schema_version` stays 1 (D-007 (c)): each old form is refused
by name, so a file written for 0.6 loads once `roots.registered` is deleted, `entity` is added at
its top and the sources are listed flat.

| Key | Type and default | Holds |
|---|---|---|
| `schema_version` | integer, required | `1` |
| `entity` | text, required | the one entity whose data the roots and sources hold; a config of another entity is refused (`check_entity`) |
| `spark.master` | text, `local[*]` | the master; inside the bank a local master too (D-144 (e)) |
| `spark.driver_memory` | text, `2g` | the driver's memory, where a local master does all the work |
| `spark.shuffle_partitions` | integer, `8` | Spark's shuffle partitions |
| `spark.time_zone` | text, `UTC` | the session's time zone |
| `spark.extra` | mapping, empty | any other `spark.*` setting; the named and fixed keys are refused here |
| `spark.python_on` | `driver` or `executors`, `driver` | where scoring and the encoding shares run (D-144 (d)); enters no hash |
| `roots.data` | absolute path, required | the workspace's disk: the local tier; a URI is refused at load |
| `roots.shared` | absolute path or URI, null | the one shared root, in the data root's shape; null means `roots.data`. A path without a scheme is refused by `get_spark_session` when the session's default file system is not the disk, where Hadoop would resolve it on that file system |
| `roots.production` | null | reserved for M3; a value is refused, as nothing reads it |
| `roots.registered` | gone | refused by name, with "use `roots.shared`" |
| `sources.<name>` | `{format: parquet, path}` or `{format: table, table}` | the physical source behind a logical name; a path may be a URI. Keyed by entity: refused |
| `collect_budget_gb` | number above 0, `1.5` | the collect budget (D-133); in driver mode it also sizes a scoring chunk |
| `threads` | strict positive integer or null | the model libraries' threads |
| `scores.id_column` | text, `cif_id` | the name of the id column in the published scores table (D-143 (f)); `run_inference` refuses the name of another scores column before anything is scored, since the scores schema is Inference's |
| `scores.source` | text or null, null | the value of the scores table's `source` column: a name from inside the bank, so it lives here only |
| `theme` | null | reserved; a value is refused |

**The paths.** All in `environment.py`, joined as text (T2).

| Function | Returns |
|---|---|
| `shared_path(env, use_case, layer, *parts) -> str` | `<roots.shared or roots.data>/<use_case>/<layer>/<parts…>`, the use case lower-cased as in `data_path` |
| `registered_dir(env, use_case, *parts) -> str` | `shared_path(env, use_case, "06_models", …)`: `v003` sits here |
| `scores_dir(env, use_case, *parts) -> str` | `shared_path(env, use_case, "07_model_output", …)` |
| `spark_path(path) -> str` | the path as Spark and Hadoop must see it: a URI unchanged, a path without a scheme with `file://` in front (D-144 (b)) |

Every path handed to Spark or to the transport goes through `spark_path`; a code rule in
`tests/test_code_rules.py` holds every `.parquet(` call in `src/` to it.

**The transport** (`transport.py`). Each function takes `spark` and plain text paths, runs on
the session's own Hadoop classes, and works on the workspace's disk and on HDFS alike.

| Function | Does | Refuses |
|---|---|---|
| `exists(spark, path) -> bool` | whether a file or folder is there | |
| `list_names(spark, folder) -> list[str]` | the names directly under a folder, sorted; a missing folder is empty | |
| `read_bytes(spark, path) -> bytes` | one file's bytes | a missing file |
| `write_bytes(spark, path, data) -> None` | creates the file, its parent folders included | an existing file (`FileExistsError`) |
| `copy_tree(spark, source, target) -> None` | copies a folder, inside the JVM, either side the disk or HDFS; the target is a staging name of the caller's own, published by `rename_exclusive` | an existing target (`FileExistsError`) |
| `rename_exclusive(spark, source, target) -> None` | renames a file or folder within one file system, making the target's parent folder first | an existing target of the same kind (`FileExistsError`); a folder onto a file, or a file onto a folder, is an `OSError` |
| `remove_tree(spark, folder) -> None` | removes a folder and what is in it | |
| `move_into_place(spark, staging, target, taken, published) -> None` | a publish's last step: renames the caller's staging folder to `target` by `rename_exclusive`. Any other error is re-raised with the note `published` when `target` is there, since it may have come after the rename | a taken `target` (`FileExistsError` with the message `taken`, the Java one in its chain) |
| `discard(spark, folder, error) -> None` | after a failed publish or fetch, removes the folder the call made; a folder that is not there is left alone. `error` stays the one raised, with a note that the folder is removed or may be left | |
| `current_user(spark) -> str` | the session's Hadoop user name: "who" in a version's and a batch's record | |

Any other failure raises `OSError`, and its message opens with the Java exception's class and
message; a removal or a copy that the library reports as not done raises too. `FileExistsError`
also covers a file that sits where a parent folder would have to be made. `read_bytes` is for
records, not for tables. The transport never closes Hadoop's file-system object (Spark shares it) and changes
no permission.

**Scoring in either mode** (`model/scoring.py`): `score_rows(env, spark, folder, rows, keep,
group=None) -> tuple[DataFrame, pd.DataFrame]` scores `rows` (one row per client and period,
`unit_id` among the columns) by the bundle at `folder`. It returns:
- the scores as a Spark frame, one row per input row: the `keep` columns with their Spark
  types, then `OUTPUT_COLUMNS` (`margin`, `score_raw`, `score`) as doubles;
- the encoder's counts as pandas, `group, feature, rows, nulls, unseen`, by group and then in
  the bundle's feature order. `unseen` is a nullable integer, null where the feature's kind has
  no unseen level (a numeric). A row whose `group` is null is scored and not counted; with
  `group=None` every row counts as one group.

The columns are checked and the bundle is read and verified once on the driver before Spark
runs. Both results are equal to the last bit under `driver` and `executors`
([requirement 6](#requirements-and-design-constraints)).

**Library versions** (`libraries.py`): `library_version(name) -> str`, read from the imported
module, since a library inside the bank may have no package metadata under its name.

### The layout under the roots
Under `roots.data`, the local tier (built):
- `<use_case>/04_feature/<data_definition_hash>/`: the decision audit log under `decisions/`,
  `eda/`, `feature_checks/`, `ledger.parquet` and `_ledger.json`;
- `<use_case>/06_models/r007/` (the run number: `r` and at least three digits): local-tier runs,
  Evaluation's scores table included ([model bundle](model_bundle.md#the-run-folder)).

Under `roots.shared`:
- `<use_case>/06_models/v003/`: a registered version, numbered per use case and never reused
  ([lifecycle](lifecycle.md), D-142);
- `<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/`: one scoring batch
  ([inference](inference.md#the-folders-and-why), D-143).

The model input sits wherever its source entry names (D-131): on a laptop under
`data/05_model_input/` (the example uses `05_model_input/retail_acquisition/entity_a`, one table
shared by two use cases), inside the bank an `hdfs://` path. It is always a
parquet source, since its sidecar sits inside the table's folder.

### The environment check
`check_environment(env, spark, install=False) -> pd.DataFrame` (public, `environment_check.py`)
returns one row per check with the columns `check`, `passed`, `found` and `decides`. It runs
only when called, by the command or by notebook `00_environment_check`: no stage calls it, and
a failed row blocks nothing. What every session start checks is the session against the
environment file (`get_spark_session`, req. 1). The rows, in order:

| `check` | Looks at | Decides |
|---|---|---|
| `session against the file` | the session's settings, compared as `get_spark_session` compares them (req. 1) | whether the session is the one the file asks for |
| `package` | the package's version and where it was imported from | which code the workspace runs |
| `default file system` | the session's `fs.defaultFS` | what a path without a scheme means, and so whether `roots.shared` needs a scheme |
| `<root> write`, `exclusive create`, `exclusive rename`, `copy`, `removal` | the five storage operations through the transport, for `roots.data` and, when set, `roots.shared`, in a fresh folder `<root>/_check-<token>` that the removal takes away | whether the framework can write, and publish, under that root |
| `<root> disk round trip`, `Spark parquet` | on the root publishing goes to (`roots.shared`, else `roots.data`), before its removal: a small tree copied from a `tempfile.mkdtemp()` folder into the check's folder and back to the disk with equal bytes (the temp folder removed after), and three rows written as parquet by Spark and counted back | whether `register` (a version copied from and to the disk) and `infer` (a batch written by Spark) can work there |
| `python workers` | a probe through `mapInPandas`: the workers' Python and model-library versions against the driver's; host and interpreter shown, not compared | whether `spark.python_on: executors` is usable |
| `<library> version` | one row per pin of `requirements.txt` (`CHECKED_VERSIONS`, which a test holds equal to the pins), the version read from the imported module (`libraries.py`) | whether the workspace runs the versions the framework was checked on; a failed row names the way out, the check with install on ([installing a pin](#installing-a-pin)) |

A check the workspace refuses (an `OSError` from the transport, an `ImportError`, a `Py4JError`,
a `PythonException` from a worker, and the `IllegalArgumentException` or
`SparkRuntimeException` PySpark raises as its own classes on a Spark write) is a failed row
carrying the error's message on one line (of a Java message its first line, since a failed
Spark job appends the task's stack), never an exception: reporting is the function's job. Any other error is a bug and is raised.

#### Installing a pin
With `install` off, a library off its pin is a failed row whose `decides` names the way out: run
the check with install on (`check --install`, or `INSTALL = True` in notebook
`00_environment_check`). With `install` on and at least one library off its pin, the check runs
one `pip install --no-input` of every pin in `CHECKED_VERSIONS` with the running interpreter
(installing one library alone may move another; with no input it cannot wait on a prompt), then
one fresh interpreter reads every version, and every version row is rebuilt from that read. With
install off, or every library at its pin, no process is started. The rows:
- **pip fails:** each row off its pin shows pip's last line and says to ask the platform team
  for the pins; rows that passed stay.
- **A library now at its pin** stays failed, since the running session still holds the old
  module: `decides` reads "installed: restart the kernel and run the check again, since this
  session and Spark's Python workers still run the old version".
- **A library still off its pin, or moved off it by the install,** fails, saying to ask the
  platform team for it.
- **A library at its pin throughout** stays passed.

So the command still exits 1 after a good install, and the run after the restart is the one that
passes. Inside the bank pip searches the provisioned libraries, not the internet
([unverified](../context/environment.md#known-compatibility-facts)).

The CLI: `python -m core_modelling check [--env PATH] [--install]` loads the environment file
(the argument, else `CORE_MODELLING_ENVIRONMENT`), starts the session through
`get_spark_session`, prints the whole table and exits 1 when any check failed, else 0;
`--install` sets `install`. Since the session comes from
`get_spark_session`, a session that differs from the file, or a `roots.shared` without a scheme
on a default file system that is not the disk, stops there with its fix named, before any row.

### Code and versions inside the bank
0.x runs from a branch of the internal repo, and every zip that goes in carries its own version
number (D-144 (f)). The package is made importable by an editable install
(`pip install -e . --no-deps --no-build-isolation`) or, as the fallback, by putting
`<branch>/src` on `PYTHONPATH`; nothing in the code depends on which, and `check_environment`
prints where the package came from. Spark's workers need the import only under `executors`. The
pins follow the versions the workspace has installed
([`docs/context/environment.md`](../context/environment.md) → Pinned versions).

### Interface
Built: `core_modelling/_compat.py`, the `np.NaN` alias applied on package import (T1; checked
2026-12-15: `pyspark.pandas` under the pinned PySpark 3.5.8, which `import flaml` pulls in, still
uses `np.NaN`, absent from the pinned numpy 2.4.6).

Built: `core_modelling/libraries.py`, `library_version(name: str) -> str`: the module's
`__version__`, for a package name as in `requirements.txt` (`scikit-learn` and `pyyaml` map to
their modules). Training, the bundle and scoring call it.

Built in `core_modelling/environment.py`:
- `EnvironmentConfig` (Pydantic, `extra="forbid"`): `entity: str` (the config's name rule), `spark: SparkSettings` (master,
  driver_memory, shuffle_partitions, time_zone, extra, python_on), `roots: Roots` (data, shared,
  production), `sources: dict[str, Source]` (logical name → `{format, path | table}`; keyed by
  entity: refused, `_refuse_sources_by_entity`), `collect_budget_gb: float` (above 0), `threads: int | None` (strict, above 0; null:
  every core, req. 7), `scores: ScoreSettings` (id_column, source), `theme: str | None` (null
  only until the theme is built; req. 10). Every key: [the contract](#the-contract-of-m24-keys-paths-transport).
- `load_environment(path: str | None = None) -> EnvironmentConfig` (public, D-024: the
  notebooks' setup cell calls it): the argument, else `CORE_MODELLING_ENVIRONMENT`, else fail
  loud naming both.
- `get_spark_session(env: EnvironmentConfig) -> SparkSession` (public, D-024): req. 1.
- `check_entity(cfg, env) -> None`: refuses a config whose `entity` differs from the file's,
  naming both and the environment file to use (req. 5).
- `find_source(env, name: str) -> Source`: the entry, failing with the known names.
- `read_source(spark, env, name: str) -> DataFrame`: parquet by path or a table.
- `data_path(env, use_case: str, layer: str, *parts: str) -> str`: `<roots.data>/<use_case>/
  <layer>/<parts…>`, in that argument order, the use case lower-cased (names differing only in
  case share one folder on every file system), joined as strings (T2).
- `feature_dir(env, cfg, *parts: str) -> str` (public since 0.3.0, for the helper
  notebook `review/00_eda_fc_helper`): `<use_case>/04_feature/<ddh>` through `data_path`, `<ddh>` the
  12-character data-definition hash, so the entity enters only through the hash; with parts, a
  folder in it: `feature_dir(env, cfg, "eda")` and `"feature_checks"` are the stage
  folders, the ledger sits in `feature_dir(env, cfg)` itself. One function in place of a
  separate `stage_dir`, so the ledger needs no parent of a stage path.
- `audit_log_dir(env, cfg) -> str`: `feature_dir(…, "decisions")`.
- `models_dir(env, cfg, *parts: str) -> str`: the path of `<use_case>/06_models/` and what is
  under it, through `data_path`; the runs of every data definition of a use case sit side by
  side, with no data-definition segment, since a run's `run.json` records the hashes
  ([model bundle](model_bundle.md#code-map)).
- `tests/conftest.py`: the `spark` fixture, one real session per test run through
  `get_spark_session` (T15), and `unit_env`, an environment on the written `unit` preset.

Built: `shared_path`, `registered_dir`, `scores_dir`, `spark_path`, the transport and
`score_rows` of [the contract](#the-contract-of-m24-keys-paths-transport), and
`check_environment` with the CLI `check` [above](#the-environment-check).

### Lessons from the crunch
T1–T5 (`docs/context/lessons.md`).

## Open questions
- Whether storage permissions differ per entity or domain under the shared root, and what
  production's root needs in M3 (OD-06; permissions are the platform's, D-079).
