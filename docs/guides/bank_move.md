# Moving a zip into the bank

**Verdict:** the EDS's lists for a zip, and the one owner of what a first day inside takes. Section 1
is what to change before anything runs, section 2 what to look at while the first use case goes
through the stages: every check there is something a stage has just produced. Rows marked unverified
have not run inside yet.

**Related:** [getting started](getting_started.md) (the stages a use case goes through) ·
[environment adapter](../components/environment.md) (the file's keys, the check's rows) ·
[`docs/context/environment.md`](../context/environment.md) (versions, what was seen inside) ·
[lifecycle](../components/lifecycle.md) · [inference](../components/inference.md) (the scores'
folders) · [`docs/context/lessons.md`](../context/lessons.md) ·
[bank build FAQ](bank_build_faq.md) (the reasons) · D-130, D-136, D-143, D-144 · OD-06, OD-26

## 1. Before anything: what to change

### The first day, in order
1. [Copy the zip in and make it importable](#copy-in-and-make-it-importable).
2. [Write the environment file](#the-environment-file), and remove `PYSPARK_SUBMIT_ARGS`.
3. [Name that file to the command line](#the-command-line).
4. When Claude Code runs in the branch:
   [the agents' model names](#the-model-names-of-the-claude-code-agents).
5. Restart the kernel and run [the environment check](#the-first-session-and-the-check-notebook-00).
   It is red until the model input exists; every other row should pass.
6. Start the use case ([getting started](getting_started.md)), and look at each stage's output as
   section 2 says.

### Copy in and make it importable
1. Unzip `core_modelling_<version>.zip` and add its contents to a new branch of the internal
   repo; `<branch>` below is where it lands. A later zip is copied over it as is.
2. A copied branch is not importable, and `init` and the notebooks find `notebooks/`,
   `conf/base/` and `conf/local/` beside the imported package. So, from `<branch>`:
   ```bash
   pip install -e . --no-deps --no-build-isolation
   ```
   `--no-deps` because `xgboost` has no package metadata under that name, so pip would try to
   install it; `--no-build-isolation` to build with the setuptools already installed. If the
   editable install is not allowed, put `<branch>/src` on `PYTHONPATH` where the terminal and
   the notebook kernel start.
3. Check the import:
   ```bash
   python -c "import core_modelling; print(core_modelling.__version__, core_modelling.__file__)"
   ```
   Expect `0.8.0` (the first zip's version) and a path under `<branch>/src/`.

### The environment file
Copy `conf/base/environment.example.yml` to `<branch>/conf/local/environment.yml` and replace the
keys of the bank block at its end. Every key's type and default:
[keys, paths, transport](../components/environment.md#keys-paths-transport).

| Key | Inside the bank |
|---|---|
| `spark.master` | `local[<cores>]`, not `*`: other sessions share the machine |
| `spark.driver_memory` | `<memory>g`. The whole session runs in the driver, and in driver mode it holds a full period's scores until the write (no check is built) |
| `spark.shuffle_partitions` | two to three times the cores (reasoned, not measured inside) |
| `spark.time_zone` | the zone the sources' timestamps were written in: a timestamp period column written at local midnight is refused under another |
| `spark.extra` → `spark.sql.catalogImplementation` | `hive`, needed for every `{format: table}` source: under Spark's default catalog the table reads as not found |
| `spark.extra` → `spark.driver.maxResultSize` | the largest result one collect brings back |
| `spark.extra` → `spark.driver.extraJavaOptions` | e.g. `-Xss<size>m`, the driver's stack size |
| `roots.data` | `/<workspace>/<area>`: an absolute path on the workspace's disk, one entity's area |
| `roots.shared` | `hdfs://<namenode>/<shared_area>`, with its scheme: one entity's versions and scores ([why](../components/inference.md#the-folders-and-why)) |
| `entity`, `sources.<name>` | the entity's name, and per logical name `{format: parquet, path: hdfs://…}`, or a mart as `{format: table, table: <database>.<table>}` |

Also:
- no `spark.executor.*` key: a local master starts no executor (D-144 (e));
- `threads`: the cores the run is given (T58);
- `spark.python_on`: `driver` until the `python workers` row passes; both modes give the same
  scores;
- `scores.id_column` (default `cif_id`) and `scores.source`: the published scores' id column and
  `source` value;
- a path without a scheme means the workspace's disk (D-144 (b)): a crunch file's bare HDFS path
  fails with `Path does not exist: file:/…`, so write `hdfs://`;
- a `feature_store` source is refused until OD-26 is settled: read the feature store's extract,
  made by a notebook kept inside, as a parquet or table source.

**Remove `PYSPARK_SUBMIT_ARGS`.** The framework compares the session with the keys the file sets.
Where that variable or `spark-defaults.conf` launched the JVM with another `spark.driver.memory` or
`spark.driver.extra*` value, the first session stops, naming each key with both values (T60). For
any other key the file's value wins without a message, and a launch value for a key the file does
not set applies unnoticed. So remove any line that sets the variable and carry its values into the
file by hand:

| Set at launch | In the environment file |
|---|---|
| `--driver-memory <memory>g` | `spark.driver_memory` |
| `--conf spark.driver.extraJavaOptions=…` | `spark.extra` |
| `spark.driver.maxResultSize` | `spark.extra` |
| any `spark.executor.*` | nothing |

A changed driver memory takes effect only after a kernel restart.

### The command line
The notebooks find `<branch>/conf/local/environment.yml` by themselves; a command does not. Set the
variable where terminals start (e.g. `~/.bashrc`), or give each command `--env <path>`:
```bash
export CORE_MODELLING_ENVIRONMENT=<branch>/conf/local/environment.yml
```

### The model names of the Claude Code agents
Only when Claude Code runs in the branch. Each file of `.claude/agents/` names its model in its
`model:` line (`opus`, `sonnet`, or `inherit`, the session's own). The bank's Claude offers a version
of Opus and one of Sonnet, not the newest: when it refuses a name, put the name it does offer in that
line. The `delegation` skill's tables name models too (`haiku` among them): one that is not offered
becomes the Sonnet version. A later zip overwrites these edits.

## 2. Through the first use case: what to look at
Take one real use case through [getting started](getting_started.md). Nothing below is tested on
its own: at each stage, look at what the stage has just written or printed.

### The first session and the check (notebook `00`)
- **The session starts** in a fresh kernel: the file holds every setting. Refused, naming each
  key with both values: remove `PYSPARK_SUBMIT_ARGS` or align the file (section 1), and restart the
  kernel.
- **The first import** writes matplotlib's font cache under `$HOME`. An error or a warning about it:
  the home folder is read-only; set `MPLCONFIGDIR` to a folder that can be written (unverified
  inside).
- **`session` row.** It must show `catalog hive` before a `{format: table}` source is tried.
- **`default file system` row.** `hdfs://…`: `roots.shared` keeps its `hdfs://`.
- **The storage rows** (twelve with `roots.shared` set) need nothing now: they say early whether
  `06_register` and `07_inference` will publish. A failed one names the user, the access and the
  folder; access is the platform team's (D-079), and every stage up to Evaluation runs without
  it.
- **The `source <name>` rows,** one per source of the file.
  - The model input's fails until `01_target_factory` has saved it, so the check is red on a first
    day and `check` exits 1: expected.
  - Any other that fails: a wrong path or table name, or the catalog.
  - A pass read the schema only: whether the rows of a Hive table can be read shows in
    `01_target_factory`.
- **`python workers` row.** Pass: `spark.python_on: executors` may be used. Fail: stay on
  `driver` (T40).
- **`<library> version` rows.** Fail: `INSTALL = True` (`check --install`) installs the libraries off
  their pin, and no other, from the provisioned ones; restart the kernel and check again. Not
  provisioned: report the version, and the next zip pins it.

Each row: [the environment check](../components/environment.md#the-environment-check). Run the
check again after the file, the packages or the session settings change.

### The use case's folder (`init`, when used)
The folder is written; otherwise the refusal names what is missing beside the package.

### `01_target_factory`: the model input
When the config saves it to an `hdfs://` entry, `hdfs dfs -ls <path>` shows `_model_input.json`
beside the period partitions, and `02_eda` reads it: it stays on HDFS. Otherwise keep it on the
disk and report the error.

### `02_eda`: the first report
Open the report in JupyterLab, under "Trust HTML" and in an `IFrame` with `srcdoc`: the charts
draw with no internet and it opens in acceptable time. Otherwise open the downloaded HTML in a
browser and report which viewer failed. Hover over a large and a tiny value: both read well.

### `04_training` and `05_evaluation`: full size
The default budget is 60 trials. Out of memory: raise `spark.driver_memory` and
`collect_budget_gb`. Note each stage's laps.

Once, when there is time: train one config with categorical features at two values of `threads`. The
two runs' `model_hash` are equal; on the development machine they were, at 1 to 8 threads.

### The next workspace session
List `roots.data` after the session that trained has ended: the run's folders are there.
Otherwise `roots.data` moves to a folder that survives (ask the platform team); meanwhile
register in the session that trained.

### `06_register`: the first version
- **Published:** `hdfs dfs -ls -R <shared_root>/<use_case>/06_models/v001` shows the files
  `registration.json` lists, itself and their folders, nothing else.
- **Who is recorded:** `registered_by` in `registration.json` is the Hadoop short user name, and
  equals the `by` of the audit log's `register` entry (`show_decisions(cfg, env)`, as
  notebook `03` calls it). Different: report both; the version's record is the one to trust.
- **Read back:** `registered <use_case>` lists it, and the notebook's fetch copies it to the
  disk. The fetched card opens as the EDA report did and prints on one A4 sheet.
- **The shared area:** `registered` with no use case named lists every use case. One whose
  folder cannot be read has one row with the status `not readable: <the error>`, and the others are
  listed: report it.
- **Temporary space:** `register` stages the version there and reads its copy on the shared root
  back there, and every open (one per use case of an `infer` call) copies a whole version there; a
  fetch copies straight to its target folder. A cell,
  `import shutil, tempfile; shutil.disk_usage(tempfile.gettempdir()).free`, against
  `hdfs dfs -du -s -h <shared_root>/<use_case>/06_models/v001`: room for a version twice. Too
  little: set `TMPDIR` before the kernel starts (unverified inside).

### `07_inference`: the first batch
- **The result limit's text**, before scoring in driver mode, in a cell after the setup cell:
  `spark._jvm.org.apache.spark.network.util.JavaUtils.byteStringAsBytes(spark.sparkContext.getConf().get("spark.driver.maxResultSize", "1g"))`
  gives a byte count, which sizes the chunks. An error: write the size as Spark's text (`10g`).
- **Published:** the period holds a `scoring_batch_id=<call time>-v001` folder with
  `_batch.json`; a second call adds a second folder beside it. Each folder is put in place by
  one exclusive rename, unverified on HDFS until this call.
- **`read_scores(env, spark, ["<use_case>"])`** returns the newest batch per period, in seconds;
  its row count per batch comes from the parquet footers, unverified on HDFS until this call.
  Slow: name the period, and report the seconds per batch.
- **Full size:** out of memory: raise `spark.driver_memory` and `collect_budget_gb`; scoring too
  big for the driver uses `executors` once the `python workers` row passes. Note the laps.

## 3. After the first use case
Not on its path, so only once it has run through:

- **A second user** registers into the `06_models/` folder the first made, and scores a period
  the first scored. Pass: versions and a period's batches can be shared. Refused: the folders'
  permissions are the platform team's (OD-06).
- **A table over the scores:** the statement below, then a count by `period` and
  `scoring_batch_id`. Both columns filled: the statement stands. Otherwise: use `read_scores`
  meanwhile and report the error.
- **The pinned draws:** from `<branch>`, `pip install -e ./synthetic --no-deps
  --no-build-isolation`, then `pytest -k pinned` (pytest on the workspace is unverified). Fail:
  runs stay reproducible inside, but synthetic results differ from outside; report the failing
  test.

### The scores table
The framework builds no table: a use case's scores folder is one partitioned table, each batch
in `period=<yyyy-MM-dd>/scoring_batch_id=<call time>-<version>/`, the folder the use case's name
lower-cased (columns and record: [inference](../components/inference.md)).
**Unverified inside:** neither the statement nor the commands after it have run on the bank's
Hive or Impala.

```sql
CREATE EXTERNAL TABLE <database>.<use_case>_scores (
  <id_column> STRING,
  product STRING,
  activity STRING,
  score DOUBLE,
  source STRING,
  date_refreshed DATE,
  use_case STRING,
  model_version STRING,
  model_hash STRING,
  margin DOUBLE,
  framework_version STRING,
  schema_version INT
)
PARTITIONED BY (period DATE, scoring_batch_id STRING)
STORED AS PARQUET
LOCATION '<shared_root>/<use_case_lower_cased>/07_model_output';
```

- `<id_column>` is the environment file's `scores.id_column`.
- **New batches are visible** once the table knows their folders: after each batch,
  `MSCK REPAIR TABLE <database>.<use_case>_scores;` in Hive, or
  `ALTER TABLE <database>.<use_case>_scores RECOVER PARTITIONS;` in Impala. Also unverified:
  Impala may need `INVALIDATE METADATA <database>.<use_case>_scores;` for a table made in Hive,
  and `REFRESH` after Hive's `MSCK`.
- **History is kept:** a rerun of a period is a new batch beside the old one, so a query keeps
  the largest `scoring_batch_id` per period (the ids sort by time), as `read_scores` does
  ([which batch is newest](../components/inference.md#the-folders-and-why)).
- The engines skip names starting with `.`, or with `_` and holding no `=` (the staging folders,
  `_batch.json`, `_SUCCESS`); any other folder under `07_model_output/` is read as part of the
  table, and `read_scores` refuses it.

## 4. What to feed back
- what sections 2 and 3 showed, the failures first;
- each error verbatim, or as an example where it holds a name from inside;
- each stage's laps on the full-size run;
- the driver memory and the collect estimate of the first full-size collect: a warning that
  compares the budget with the driver memory is built once that share is measured (T64).

The fixes are made in the repo outside and come with the next zip, never as a patch in the branch.
Each zip carries its own version number: a zip of fixes raises the patch number (0.8.1). Evaluation,
`register` and inference compare the major and minor number only, so the runs and versions made under
0.8.0 stay usable ([the framework version](../components/inference.md#the-framework-version)).

### When a later zip goes in
1. Copy it over the branch and restart the kernel; `conf/local/` is not in it and stays.
2. Set again what it overwrote: the setup lines of the branch's own notebooks and the agents' model
   names. Notebooks `init` copied into a use case's folder are not touched.
3. Read the zip's notes (its version's entry in the log of `docs/UPDATES.md`): they name the stages
   whose numbers the fix changes. Rerun those. Results of
   the earlier version stay in use otherwise: a stage that reads EDA's or Feature Checks' result of
   another version prints one note and goes on; for Training's runs only the zip's notes say it.
4. Run the environment check: the `package` row shows the new version.
