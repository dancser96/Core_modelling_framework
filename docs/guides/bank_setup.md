# Setup inside the bank: from the zip to a first run

**Verdict:** the pre-release runs from a branch of the internal repo on the workspace machine,
where Spark runs with a local master. The zip brings the code and the examples. You add two
things: the environment file in `conf/local/` and your use cases' folders. The rows
marked unverified have not run inside yet, and the last section lists what only a run inside
can show.

**Related:** [environment adapter](../components/environment.md) (the environment file, the
transport, `check_environment`) · [`docs/context/environment.md`](../context/environment.md)
(versions, what was seen inside) · [lifecycle](../components/lifecycle.md) (register, the
shared root) · [inference](../components/inference.md) (the scores and their folders) ·
[`notebooks/README.md`](../../notebooks/README.md) · [`docs/context/lessons.md`](../context/lessons.md)
· [bank build FAQ](bank_build_faq.md) (the reasons) · D-130, D-136, D-143, D-144 · OD-06, OD-26

## 1. From the zip to an importable package
The zip `core_modelling_<version>.zip` holds the committed tree without `legacy/`: `src/`,
`conf/base/`, `notebooks/`, `tests/`, `synthetic/`, `docs/`, `worknotes/`, `.claude/`,
`.vscode/`, `CLAUDE.md`, `README.md`, `.gitignore`, `pyproject.toml` and the two requirements
files. It does not hold `conf/local/` or `data/` (both are gitignored, so only their READMEs
travel), any generated data, or a virtual environment.

1. Copy the zip's contents over a branch of the internal repo. The path where it lands is
   `<branch>` below. Keep each zip until the next one is in.
   - **A later zip:** copied over the branch, it would leave behind every file the new zip no
     longer holds (a renamed module, an old notebook or test). First remove the previous zip's
     files from the branch (their list: `unzip -Z1 <previous zip>`), keeping `conf/local/` and
     everything the zip never held, then copy the new zip in. The exact commands are yours to
     choose.
2. In a terminal on the workspace, from `<branch>`:
   ```bash
   pip install -e . --no-deps --no-build-isolation
   ```
   `--no-deps` keeps pip from resolving the libraries. The workspace has them all, but
   `xgboost` has no package metadata under that name, so pip would try to install it with no
   internet to reach. `--no-build-isolation` builds with the setuptools already installed.
3. Fallback, if the editable install is not allowed: put `<branch>/src` on `PYTHONPATH` in the
   environment that the terminal or the notebook kernel starts from. Nothing in the code depends
   on which way you choose.
4. Check the import without Spark:
   ```bash
   python -c "import core_modelling; print(core_modelling.__version__, core_modelling.__file__)"
   ```
   Expect the zip's version (`0.7.0` for the first) and a path under `<branch>/src/`. The compat shim for numpy 2 is
   applied when the package is imported (T1).

`init` and the notebooks find the examples and `conf/local/` relative to the imported package,
so the package must be imported from the branch. A copy installed some other way has no
`notebooks/` beside it, and `init` refuses it. Spark's Python workers need the import only
under `spark.python_on: executors` (section 3).

## 2. The environment file
Copy `conf/base/environment.example.yml` to `<branch>/conf/local/environment.yml`. Replace the
keys that match the example's bank block (the comments at its end). The notebooks read the file
from that path (their `ENVIRONMENT` line). The commands read it from `--env`, which every command
but `init` takes, or from `export CORE_MODELLING_ENVIRONMENT=<branch>/conf/local/environment.yml`.
An unknown key fails loud. Every key with its type and default is in
the [environment adapter's contract](../components/environment.md#the-contract-of-m24-keys-paths-transport).

| Key | Inside the bank |
|---|---|
| `spark.master` | `local[<cores>]`. Spark runs on the workspace machine, which other sessions share, so set the cores rather than `*` |
| `spark.driver_memory` | `<memory>g`. The whole session runs in the driver. In driver mode the driver also holds every scored row until the one write, so this value must cover a full period (no check is built) |
| `spark.extra` → `spark.driver.maxResultSize` | the largest result one collect may bring back. Driver mode keeps each scoring chunk within it and the collect budget |
| `spark.extra` → `spark.driver.extraJavaOptions` | the driver's Java option, e.g. `-Xss<size>m` for its stack size |
| `roots.data` | `/<workspace>/<area>`, an absolute path on the workspace's disk. A URI is refused. It is one entity's area, so one file serves one entity |
| `roots.shared` | `hdfs://<namenode>/<shared_area>`: registered versions and scores. It must carry `hdfs://`. Where the default file system is not the disk, a path without a scheme would not mean the disk, so the session refuses it. It holds one entity's versions and scores: versions are numbered per use case and a score row carries no entity, so two entities under one shared root would interleave ([the rule](../components/inference.md#the-folders-and-why)) |
| `sources.<entity>.<name>` | the model input as `{format: parquet, path: hdfs://…}`. A mart is `{format: table, table: <database>.<table>}` |

Outside the block, for the same file:
- **No `spark.executor.*` key:** a local master starts no executor (D-144 (e)).
- **`threads`:** the cores the run is given, since the machine is shared (T58).
- **`spark.python_on`:** leave it at `driver` until the `python workers` row of the check
  passes. Both modes give the same scores.
- **`scores.id_column`** (default `cif_id`) and **`scores.source`** (a name from inside the
  bank, kept in this file only): the published scores' id column and `source` value.
- **A path without a scheme always means the workspace's disk** (D-144 (b)). A file from the
  crunch whose bare source path meant HDFS fails at the first read with Spark's
  `Path does not exist: file:/…`. Write `hdfs://` there.
- **The feature store:** a `feature_store` format is refused until OD-26 is settled. A notebook
  kept inside the bank prepares the feature store's extract, and the use case reads that extract
  as a parquet or table source.

**Remove `PYSPARK_SUBMIT_ARGS`.** Settings fixed when the driver's JVM launches can also come
from the `PYSPARK_SUBMIT_ARGS` variable or from `spark-defaults.conf`. The crunch's session cell
set them through that variable. The framework checks every setting of the file against the
session it starts, reading the JVM's own launch values (T60). Remove any line that sets the
variable, and carry each value into the file:

| Set at launch | In the environment file |
|---|---|
| `--driver-memory <memory>g` | `spark.driver_memory` |
| `--conf spark.driver.extraJavaOptions=…` | `spark.extra` |
| `spark.driver.maxResultSize` | `spark.extra` |
| any `spark.executor.*` | nothing: it starts nothing here |

If the variable stays with other values, the first session is stopped and refused. The error
names each key with both values and the variable's content. A changed driver memory takes effect
only after a kernel restart, because `spark.stop()` leaves the JVM running.

## 3. The environment check
Run `python -m core_modelling check` in a terminal, or notebook `00_environment_check`, which
reads `<branch>/conf/local/environment.yml` unless you set its `ENVIRONMENT` line. Both print one
table with the columns `check`, `passed`, `found` and `decides`. The command exits 1 when any row
failed.

A session that differs from the file never reaches the table. The command stops at the session
with the fix named (section 2), and so does a `roots.shared` without a scheme when the default
file system is not the disk.

| Row | A passing row shows | A failing row means for the day |
|---|---|---|
| `session against the file` | every setting matches, the framework's fixed ones included (Arrow on, its fallback off, ANSI mode off) | the session was built elsewhere: restart the kernel and start it from the file |
| `package` | `<version> from <branch>/src/core_modelling/__init__.py` | (never fails) a path outside the branch means another copy is imported |
| `default file system` | `hdfs://<nameservice>`: `roots.shared` needs its scheme | fails only when the setting cannot be read: what a bare path means is then unknown |
| `roots.data` write, exclusive create, exclusive rename, copy, removal | `worked in <root>/_check-<token>` | local runs cannot work: the path or its permissions on the disk |
| `roots.shared` write, exclusive create, exclusive rename, copy, disk round trip, Spark parquet, removal | as above, on HDFS | `register` and `infer` cannot publish. The local tier still runs on `roots.data`, but the model input needs access at its own `hdfs://` path, which no row covers (section 7). The message names the user, the access and the folder: access on HDFS is the platform team's, and the framework changes no permission (D-079) |
| `python workers` | the workers' host, interpreter and versions, equal to the driver's | keep `spark.python_on: driver`. Nothing is lost (T40) |
| `<library> version`, one per pin | the pinned version | the framework was not checked on that version. Report it: the pins follow the workspace ([versions](../context/environment.md#pinned-versions-bank-parity--keep-in-sync-with-requirementstxt)) |

The storage checks work in a fresh folder under each root and remove it again; the removal row
is each root's last. Two rows run only on the root publishing goes to: the disk round trip
copies a small tree from the machine's temporary folder to the root and back, as `register`
publishes a version and a fetch reads it, and Spark parquet writes three rows with Spark and
counts them back, as `infer` writes a batch. With `roots.shared` set that is twelve storage
rows; with it null, `roots.data` takes the two and there are seven. Run the check again after
the environment file, the packages or the session settings change.

## 4. A first use case
The use cases' own files (their configs and notebook copies) live on a branch of their own, and
no folder convention is built. Put a use case's folder outside every folder the zip holds, so a
zip copied over the branch writes none of its files.

1. From `<branch>`:
   ```bash
   python -m core_modelling init <folder> --config <use_case>
   ```
   It copies the guided notebooks and `conf/base/TEMPLATE.yml` into `<folder>`, writes the
   config as `<use_case>.yml` with `use_case` set, and makes the setup cells of notebooks `01` to
   `06` and of `00_eda_fc_helper` name that config by its absolute path. It never overwrites a file. The dev-only notebooks
   stay behind.
2. Fill in the config. Each line of the template says what it holds, and `conf/base/` has two
   worked examples. The logical names under `entities.<entity>.sources` must match the
   environment file's `sources.<entity>`.
3. `init` sets only the config's path. In the copies, set by hand the lines that name the
   shipped example's values:
   - `ENTITY` in the setup cell of `01` to `07`;
   - in `02_eda`, the named lines of the four exploration cells: `ROWS, COLUMNS` and `WHERE`;
     `FEATURE, BY`; `FEATURE, TAG`; `FEATURE`;
   - in `03_feature_checks`, the `FEATURE` line of each of the three data-check cells, and the
     walk-through's `KEEP` and `EXCLUDE` with their reasons and `EXCLUDE_EVIDENCE` (or skip the
     walk-through's cells);
   - in `00_eda_fc_helper`, `ENTITY`, `NUMERIC` and `CATEGORICAL` in its setup cell;
   - in `06_register`, `RUN`: the run to register;
   - in `07_inference`, `PERIOD` (the period's last day) and `USE_CASES`.
4. Run the notebooks in this order:
   1. `00_environment_check`: the table of section 3.
   2. `01_target_factory`: the targets and, when the config names one, the saved model input.
   3. `02_eda`, then `03_feature_checks`: the data-analysis report and the decisions it leads
      to.
   4. `04_training`, then `05_evaluation`, which ends with the feature sign-off.
   5. `06_register`: the signed-off run as a version on the shared root.
   6. `07_inference`: the version scored on one period.

   `00_eda_fc_helper` is a reference for reading the EDA and Feature Checks code, not a stage.
5. The command line does the same work:
   - `python -m core_modelling run <folder>/<use_case>.yml` runs Target Factory to
     Evaluation;
   - `python -m core_modelling runs <config> --entity <entity>` lists the runs, each with its
     number (`<run>` below);
   - `python -m core_modelling decide <config> --entity <entity> --sign-off --run <run>
     --reason "<reason>"` records the sign-off;
   - `python -m core_modelling register <config> --entity <entity> --run <run>` publishes the
     run as a version;
   - `python -m core_modelling infer <use_case> --period <yyyy-mm-dd> --entity <entity>`
     scores the version on one period. `--period` is the period's last day (for a month,
     e.g. `2026-11-30`); another day fails.

   `--help` on each command lists its options.

**A second use case on one model input.** Each use case gets its own `init` folder. A saved
model input that several use cases share is saved with every config that shares it: list them
all in notebook `01`'s `CONFIGS`, or give them all to one command,
`python -m core_modelling run <folder_a>/<use_case_a>.yml <folder_b>/<use_case_b>.yml --stages
target_factory`. A save that would drop the target of a use case the saved table already holds
is refused, naming that use case
([the model input](../components/dataset.md#model-input-d-131)).

## 5. A table over one use case's scores
The framework builds no table. A use case's scores folder is one partitioned table: each batch
sits in `period=<yyyy-MM-dd>/scoring_batch_id=<id>/`, and the twelve columns inside the files
are listed in [the scores contract](../components/inference.md#the-contract-of-m24-the-scores-and-the-batchs-record).
The folder is the use case's name lower-cased. **Unverified inside:** neither the statement
below nor the commands after it have run on the bank's Hive or Impala.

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

`<id_column>` is the environment file's `scores.id_column`.

- **New batches become visible** only once the table knows their folders. After each batch, run
  `MSCK REPAIR TABLE <database>.<use_case>_scores;` in Hive, or
  `ALTER TABLE <database>.<use_case>_scores RECOVER PARTITIONS;` in Impala. Also unverified:
  Impala may need `INVALIDATE METADATA <database>.<use_case>_scores;` to see a table made in
  Hive, and `REFRESH` after Hive's `MSCK`.
- **History is kept:** a rerun of a period is a new batch beside the old one, so the table shows
  every batch, and a query over it must keep the newest `scoring_batch_id` per period or reruns
  count twice. The newest batch of a period has the largest `scoring_batch_id`, since ids sort
  by their time, and `read_scores` picks it for you. It is whichever call published last, a
  reinference, a call naming an older version or one with a source override included, so a
  consumer who wants only regular calls filters on the batch's record
  ([inference](../components/inference.md#the-folders-and-why)).
- **Names starting with `.`, or with `_` and holding no `=`, are skipped by the engines:** the
  staging folders (`_staging-<id>`) beside the periods, and inside each batch folder its record
  `_batch.json` and Spark's `_SUCCESS`. A folder of any other shape under `07_model_output/` is
  read as part of the table, and `read_scores` refuses it
  ([the conventions](../components/inference.md#the-contract-of-m24-the-scores-and-the-batchs-record)).

## 6. How a fix made inside comes back
Code flows one way, into the bank. Nothing comes back out except in words
([`docs/context/environment.md`](../context/environment.md#two-environments)).
- **Data scientists edit only their use cases' folders and `conf/local/`.** The zip holds
  neither (section 4), so the next zip copied over the branch leaves them alone. A change to
  anything else would be overwritten by the next zip, or would drift from the repo outside as in
  the crunch. If the framework needs a fix, report it to
  the EDS rather than patching the branch.
- **A framework fix inside is the EDS's alone.** The EDS reports it, as an example or verbatim,
  the same day. It is made again in the repo outside, and the next zip holds it.
- **Every zip carries its own version number:** the first is 0.7.0, and the next zip raises it
  first (0.7.1). The `package` row and each score row's `framework_version` say which code ran.
  A patch zip keeps your work. `register` takes runs trained under the same major and minor
  number, and inference scores versions registered under it. A zip with another minor number
  (0.8) refuses both: retrain under it.
- **A fix made inside gets a local label.** It changes the code under an unchanged number, so
  the EDS sets `__version__` in `<branch>/src/core_modelling/__init__.py` to a local label:
  `0.7.0+inside.1`, then `+inside.2`. `register` and inference compare the major and minor
  number only, so the runs and versions made before the fix stay usable. The next zip carries
  the next patch number (0.7.1).

## 7. What can only be tested inside
Most rows take one command or one cell; the full-size, second-user, model-input and
across-sessions rows take a short run. A result to report goes to the EDS (section 6). A cell
below runs after notebook `07_inference`'s setup cell, which defines `env` and `spark` and
imports `read_scores` (`from core_modelling.inference import read_scores`). `show_decisions`
(`from core_modelling.config.audit_log import show_decisions`) is called as notebook
`03_feature_checks` calls it: `show_decisions(cfg, ENTITY, env)`.

| What | How to test | What the result decides |
|---|---|---|
| Storage on HDFS: identity, permissions and the NameNode's exclusive operations | `check` with `roots.shared` on `hdfs://`, run twice: all twelve storage rows pass both times | pass: `register` and `infer` publish as built. A failed `roots.shared` row blocks publishing until the platform team grants access, while the local tier still runs |
| What a bare path means | `check`'s `default file system` row | `hdfs://…`: `roots.shared` keeps its `hdfs://`, as the bank block has it |
| Spark's Python workers | `check`'s `python workers` row | pass: `spark.python_on: executors` may be used. Fail: stay on `driver`, the default |
| The session against the file | the first `get_spark_session` in a fresh kernel (notebook `00`'s setup cell) | starts: the file holds every setting that acts, and the framework's fixed ones hold (ANSI mode off among them). Refused: remove `PYSPARK_SUBMIT_ARGS` or align the file (section 2) |
| The result limit's text | a cell: `text = spark.sparkContext.getConf().get("spark.driver.maxResultSize", "1g")`, then `spark._jvm.org.apache.spark.network.util.JavaUtils.byteStringAsBytes(text)` (the code's own read) | a byte count: driver mode sizes its chunks from it. An error: driver-mode scoring fails loud at its chunk count, so write the size as Spark's text (e.g. `10g`) in the file |
| The versions | `check`'s `<library> version` rows | pass: the pins hold. A failed row: report the version, and the next zip pins it |
| The model input on HDFS | notebook `01` saves it to its `hdfs://` source entry, then `hdfs dfs -ls <path>` | `_model_input.json` beside the period partitions, and `02_eda` reads the input: it can stay on HDFS. Otherwise: keep the model input on the workspace's disk (its source entry a disk path) and report the error; the next zip fixes the write |
| A version published on HDFS | `register`, then `hdfs dfs -ls -R <shared_root>/<use_case>/06_models/v001` | the files `registration.json` lists, `registration.json` itself and their folders, nothing else: versions publish whole |
| A version read back | `registered <use_case>`, then notebook `06`'s fetch | the version is listed, the copy lands on the disk, and its reports open |
| A second data scientist on one use case | a second user registers into the `06_models/` folder the first one made | pass: one use case's versions can be shared. Refused: the folder's permissions are the platform team's (OD-06) |
| A second data scientist on one period | a second user scores a period another user already scored, so the `period=<date>` folder is the first user's | pass: a period's batches can be shared. Refused: the folder's permissions are the platform team's (OD-06) |
| Listing the real shared area | `registered` with no use case named, on the shared area as it is. Keep naming the use cases in `infer`: with none named it scores every use case that has a version, other teams' included | pass: the listing works. An access error on another team's folder: name the use cases until the shared area is laid out per team |
| Temporary space | a cell: `import shutil, tempfile; shutil.disk_usage(tempfile.gettempdir()).free`, against a version's size from `hdfs dfs -du -s -h <shared_root>/<use_case>/06_models/v001` | free space for a whole version, twice: `register` stages there and a read copies there. Too little: set `TMPDIR` to a folder with room before the kernel starts, since Python's `tempfile` reads it (unverified inside) |
| Who is recorded | `registered_by` in `registration.json` | the Hadoop short user name, as built. Otherwise: versions still publish; report what it holds |
| One person under one name | the audit log's `register` entry (its `by`, from `getpass.getuser()`, in `show_decisions`) beside `registered_by` (the Hadoop short user name) | equal: one person under one name in both records. Different: report both; the version's record is the one to trust |
| The pinned draws | from `<branch>`: `pip install -e ./synthetic --no-deps --no-build-isolation`, since the tests import the synthetic package, then `pytest -k pinned` (pytest is a dev tool; whether the workspace has it is unverified) | pass: the workspace's Spark draws the same clients, folds and samples as outside. Otherwise: work goes on, since a run stays reproducible on the workspace, but results on synthetic data no longer match the ones outside; report the failing test |
| `init` from the branch | section 4, step 1 | the folder is written. Otherwise the refusal names what is missing beside the package |
| A batch published on HDFS | `infer` on one period, twice | two batch folders under the period, each with `_batch.json`: batches publish whole |
| A table over the scores | section 5's statement, then a count by `period` and `scoring_batch_id` | both partition columns filled: the statement stands as written. Otherwise: read the scores with `read_scores` meanwhile, which needs no table, and report the statement's error: the statement changes, the folders do not |
| `read_scores` on HDFS | a cell: `read_scores(env, spark, ["<use_case>"])` on a use case with several batches of a full-size period | the newest batch per period, each counted in seconds. The count refuses a batch whose files no longer hold the rows its record read back. Slow: name the period, so only its batches are counted, and report the seconds per batch |
| Full size in driver mode | `run` and `infer` on a full period of a real use case | the `spark.driver_memory` and `collect_budget_gb` the file sets: raise them in the file when a run runs out of memory. When scoring does not fit the driver and the `python workers` row passed, use `executors`. Report each stage's laps |
| The local tier across sessions | after a first run, end the workspace session, start a new one and list `roots.data` | the run's folders are still there: the local tier stays on the workspace's disk as built. Otherwise: `roots.data` moves to a folder that survives sessions (ask the platform team which); until then a run is registered in the session that trained it |
| Reports with no internet | open an EDA report and a fetched card in JupyterLab, under "Trust HTML" and in an `IFrame` with `srcdoc`; print the card | charts draw from the embedded plotly.js, the opening time is acceptable and the card prints on one A4 sheet: reports work as built. Otherwise: download the HTML and open it in a browser, and report which viewer failed: it decides whether reports need a fallback without JavaScript |
