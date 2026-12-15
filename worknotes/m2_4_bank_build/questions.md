# M2.4, the bank build: the design, and what is still open
**Status:** the design rounds are closed (2026-12-14). Rounds 1 to 3 (Q794–Q874) are answered
and recorded, as asked, in [answers](answers.md). The decisions are in `docs/decisions.md`
(D-142 register, D-143 inference and the scores, D-144 the bank environment) and the scope in
`docs/roadmap.md`. The component docs take the design with the build. The build plan is
[plan](plan.md), written on the EDS's word on 2026-12-14 and waiting for approval.
**Related:** [answers](answers.md) · `docs/roadmap.md` → "M2.4: the bank build (exact scope)" ·
`docs/components/lifecycle.md`, `inference.md`, `environment.md`, `model_bundle.md`

## Still open
Nothing is open in the design. Cell C's output arrived on 2026-12-14 and Q874 took its default;
both are recorded in [answers](answers.md). The pins move in the build's first minor step
([plan](plan.md)).

---

## Where each part of the design stands

| Part | State |
|---|---|
| Target rules for the ten use cases | settled (Q847): all ten are `flag_goes_up`; `flag_goes_down` is added |
| The transport | settled (Q849, Q867): the Hadoop library alone, confirmed inside by cell A; the second pass failed on a folder that did not exist |
| Roots and paths, the model input | settled (Q853 in part, Q855): `roots.shared`, the data root's shape under it, a path without a scheme is the workspace's disk |
| Evaluation's table, the session's settings | settled (Q866): the master inside is `local[*]`, the table stays in the run folder, the crunch's settings have a place in the environment file |
| Library versions, the import inside | settled (Q868, Q869): ten pins move to the workspace's versions, Spark 3.5.8 among them; a library's version is read from the imported module |
| Driver mode | settled (Q804–Q807) |
| `register`: the gate | settled (Q856, Q857): an evaluated, named, signed-off run, registered as it was trained |
| `register`: what a version holds, its record, integrity, the card, fetching | settled (Q811, Q813–Q817, Q819); its name Q854, its reports Q858; no run number in a version's documents (Q870) |
| Retiring a version | not built; Phase 3 wishlist |
| Inference: registered versions only, named by use case, the latest by default, one period per call, any period, the checks, reruns, reinference, another table for one call | settled (Q820–Q827, Q832–Q836, Q859) |
| The scores: labels, the id column, failures | settled (Q860, Q861, Q864) |
| The scores: folders and columns | settled (Q871, Q872): `period=…/scoring_batch_id=…/`; twelve columns in the files and two from the folder names (the "thirteen" of Q872 was a miscount of Q863's table) |
| The overview | left out (Q865); a one-page model card in its place, in M2.4 (Q873, Q874) |
| For users: where files live, `init`, fixes coming back, notebooks 06, 07 and the environment check | settled (Q838, Q839, Q851, Q852) |
| Before the move: the pinned draws, the level-factor hash, `definition.json` | settled (Q842, Q843) |
| Closing items: the review of every JSON file, the list of what to test inside, the run-through | in the build plan's last major step (Q843, Q845, Q846) |
| Left out of M2.4 by decision | promote, deploy and the production tier; Monitoring and PSI at scoring; scoring an unregistered run; the wheel packaging; a `retire` command; Hive tables over the scores; the overview |

## Built without a question
- A builder for one period's eligible feature rows, below `prepare_panel`: the sources at that
  period, the join, eligibility; no label, no window contract, no split. A test asserts that
  for a period inside the window it gives the rows and values Training and Evaluation get
  (`CLAUDE.md` §4.9).
- The target source is read at the scored period only, never its forward window (§4.1).
- One scoring function for both modes, through `score_frame`; the prior-shift offset and the
  calibration are the bundle's and nothing at scoring changes them (§4.7).
- The null and unseen-level counts come out of the encoder instead of being dropped.
- The scored period is always named, like the run at `register`: no "latest period" default.
- A version is copied from HDFS to a temporary local folder before it is loaded, and its hashes
  are checked there: neither `pathlib` nor the bundle's loaders read HDFS.
- The feature rows a batch scored are not stored. They are rebuilt from the sources, which
  assumes, as everywhere, that a source period never changes once loaded (§4.10).
- "Who" in a version's record and a batch's record is the session's Hadoop user name.
- A version number is never reused: the next one is one above the highest of the version
  folders and of the log's `register` entries, so a folder removed by hand leaves a gap.
- The type conversion at scoring (Q827 as amended): text to number when every non-null value
  parses, a whole number to text for a categorical; scored, warned and recorded. Refused when a
  value would be lost or a converted categorical matches no trained level.
- The level-factor bootstrap's new hash is SHA-256 once per client and a fixed integer mix per
  replicate, so it stays as fast as pandas' hash.
- The model input's sidecar stays `_model_input.json` inside the table's folder, read and
  written through the transport. Inference never reads the model input (D-131).
- Both tasks: one `score` column; only the range check looks at the task.
- `CLAUDE.md` §3 loses "local models only in dev mode": inference scores registered versions.
- The stale statements the cross-doc sweep found are corrected in the stage's doc sync.
- `flag_goes_down` (binary), the mirror of `flag_goes_up`: 1 when the flag is 1 at t and 0 in
  some period t+1 … t+w, else 0; null when the flag at t is null or no forward flag is known.
  A client with no row in the target window has no label, as under every rule. Where closing a
  product removes the client's row, the source has to code the closed state as 0; the summary
  shows the share of incomplete windows.
- A path without a scheme always means the workspace's disk. The adapter puts `file://` in
  front before Spark or Hadoop sees it, because inside the bank a bare path is the user's HDFS
  home (cell A). A source on HDFS is written with `hdfs://`, or as a table; `roots.shared`
  without a scheme is refused wherever the session's default file system is not the disk.
- The transport never closes Hadoop's file-system object: it is the one Spark itself reads
  and writes with, and Hadoop hands every caller the same one.
- The per-call `sources=` argument of the scoring call (Q859) and the missing overview (Q865).
- `init <folder> --config <name>` writes into the folder it is given; no folder convention.
- The log's `register` entry is written after the version is published, and the version's
  copy of the log is taken before it.
- The records that travel into a version (the bundle's manifest, the card's record, the drift
  reference's sidecar) are written without the run's number from the start, so `register`
  copies them byte for byte; `run.json` and the stage records stay local and keep it. The
  batch's record names a version and its hashes, never a run.
- A transport error opens with the Java exception's class and message (inside the bank it
  names the user, the access and the folder).
- A new session is checked against the environment file after it is created too, so a
  `PYSPARK_SUBMIT_ARGS` left in the workspace that overrides a setting is reported.
- The bank's block in the example environment file: a local master, `driver_memory`, and in
  `extra` the result limit and the driver's Java option; no `spark.executor.*` key, since a
  local master starts no executor.

## The cells for Q848
Typed into a notebook inside the bank that has a `spark` session. Change only the first line of
cell A, to a folder on HDFS you may write to. Cell A leaves nothing behind.

**Cell A: files on HDFS through the session**
```python
SANDPIT = "hdfs:///<a folder you may write to>"
jvm, conf = spark._jvm, spark._jsc.hadoopConfiguration()
Path = jvm.org.apache.hadoop.fs.Path
base = Path(SANDPIT + "/cm_probe")
fs = base.getFileSystem(conf)
print("defaultFS:", conf.get("fs.defaultFS"), "| file system of the path:", fs.getUri())
print("a bare path means:", Path("cm_probe").getFileSystem(conf).makeQualified(Path("cm_probe")))
fs.mkdirs(Path(base, "a"))
out = fs.create(Path(base, "a/file.txt"), False)
out.write(bytearray(b"ok"))
out.close()
try:
    fs.create(Path(base, "a/file.txt"), False)
    print("PROBLEM: a second create did not fail")
except Exception as exc:
    print("second create refused, as it should:", exc.java_exception.getClass().getSimpleName())
fc = jvm.org.apache.hadoop.fs.FileContext.getFileContext(base.toUri(), conf)
keep = spark.sparkContext._gateway.new_array(jvm.org.apache.hadoop.fs.Options.Rename, 1)
keep[0] = jvm.org.apache.hadoop.fs.Options.Rename.NONE
fc.rename(Path(base, "a"), Path(base, "b"), keep)
fs.mkdirs(Path(base, "a"))
try:
    fc.rename(Path(base, "a"), Path(base, "b"), keep)
    print("PROBLEM: a rename onto an existing folder did not fail")
except Exception as exc:
    print("rename onto an existing folder refused, as it should:", exc.java_exception.getClass().getSimpleName())
print("left in the folder:", sorted(s.getPath().getName() for s in fs.listStatus(base)))
fs.delete(base, True)
print("result limit:", spark.conf.get("spark.driver.maxResultSize", "1g (Spark's default)"))
```
On the laptop it printed: both refusals with `FileAlreadyExistsException`, and
`left in the folder: ['a', 'b']`.
Inside the bank (2026-12-14) the first pass printed the same, with the default file system
and the path's both on HDFS, a bare path resolved to the user's HDFS home, and
`result limit: 10g`. A second pass in the same notebook cell failed at the first `mkdirs`
(Q867).

**Cell B: Python on the executors**
```python
def probe(_):
    import importlib, socket, sys
    out = [socket.gethostname(), "python " + sys.version.split()[0]]
    for name in ["pandas", "pyarrow", "numpy", "scipy", "lightgbm", "xgboost", "catboost"]:
        try:
            out.append(name + " " + importlib.import_module(name).__version__)
        except Exception as exc:
            out.append(name + " FAIL " + type(exc).__name__)
    yield " | ".join(out)

answers = spark.sparkContext.parallelize(range(64), 64).mapPartitions(probe).collect()
for line in sorted(set(answers)):
    print(answers.count(line), "tasks:", line)
```
One line per distinct answer. Every line should show Python 3.11 and a version for all seven
libraries; a `FAIL` on any host means the Python steps stay on the driver.
Inside the bank (2026-12-14): 64 tasks, one line, the workspace's own host; Python 3.11.13,
pandas 2.2.3, pyarrow 19.0.1, numpy 2.4.6, scipy 1.17.1, lightgbm 4.7.0, xgboost 3.2.0,
catboost 1.2.10 (read from a photo; Q866, Q868).

**Cell C: the versions the pins follow** (Q868)
```python
import sys
from importlib.metadata import version
print("python", sys.version.split()[0], "| spark", spark.version,
      "| java", spark._jvm.System.getProperty("java.version"),
      "| hadoop", spark._jvm.org.apache.hadoop.util.VersionInfo.getVersion())
for name in ("numpy pandas pyarrow pyspark scikit-learn lightgbm catboost xgboost flaml shap "
             "pydantic pyyaml matplotlib scipy plotly jinja2 optuna setuptools pip").split():
    try:
        print(name, version(name))
    except Exception as exc:
        print(name, "MISSING", type(exc).__name__)
```
Twenty lines. On the laptop: Python 3.11.16, Spark 3.4.3, Java 11, Hadoop 3.3.4, the pinned
versions, and `optuna MISSING`. Inside the bank (2026-12-14): Spark 3.5.8 and ten libraries
newer than the pins; the table is in [answers](answers.md) → "After round 3".

---

## Checked on 2026-12-14
- Both cells above ran on local Spark 3.4.3.
- Both cells ran inside the bank the same day; what they printed is recorded in
  [answers](answers.md) under Q848, without names from inside.
- Where the run's number sits in the files a version would copy: the titles and summary of the
  Training and Evaluation reports (`evaluation/views/report.py`, `summary.py`,
  `reporting/training_views.py`), the card's title (`reporting/card.py`), a `run_id` field in
  the run's records (`run.json`, Evaluation's meta, the card's record, the drift reference's
  sidecar) and the audit log's entries (`config/audit_log.py`).
- The framework stores the package's version in every record (`framework_version`) and no git
  hash anywhere.
- The guided notebooks find the repo from `core_modelling.__file__`, so an editable install
  and a `src` folder on the path both work.
- The crunch's session, from the EDS's photos: `PYSPARK_SUBMIT_ARGS` with `--driver-memory 10g`
  and `--conf spark.driver.extraJavaOptions=-Xss1G`; the builder with the result limit and
  five `spark.executor.*` keys. With the master `local[*]` the executor keys start nothing.
- Run on local Spark: a session built from the environment file with
  `extra: {spark.driver.extraJavaOptions: -Xss16m}` started its JVM with `-Xss16m` and
  `-Xmx<driver_memory>`, so the crunch's three acting settings need no code.
- The failed second pass of cell A was `AccessControlException: Permission denied …
  access=WRITE, inode="/"`: the path's first folder did not exist, so HDFS checked the root.
  The stack names Ranger as the authoriser.
- Spark reads `period=…/scoring_batch_id=…` folders back as a date and a text column, also when
  the files hold the same two columns, and skips `_batch.json`. pyarrow fails when the two
  columns are in both places (`Field period has incompatible types: date32[day] vs string`).
- The run folder's `analysis/` copy holds EDA's and Feature Checks' tables, not their reports
  (`run_artifacts.py`, `read_analysis_copy`).
- The model input's place is the environment file's source entry for `data.model_input`
  (`data/README.md`); the layout under a root is `<use_case>/<layer>/`.
- The per-task table holds two target rules: `flag_goes_up` and `forward_sum` (`tasks.py`).
- `legacy/` holds one crunch config, `fx_activation`.
- The level-factor bootstrap's weights use `pd.util.hash_pandas_object`
  (`statistics/calibration.py`, `_client_weights`); every Spark draw uses `xxhash64`.
- Impala matches parquet columns to table columns by position unless
  `PARQUET_FALLBACK_SCHEMA_RESOLUTION=name` is set (its documentation; not run).

## What the research found (round 1)
Nine research pieces (three on the repo, six on practice and the pinned versions). The facts the
questions rest on; sources are at the end.

**Storage and Spark**
- Spark writes two paths that are not sources (the model input, Evaluation's scores table) and
  reads three. Every Python touch on those paths (the sidecar, `exists`, `rename`, `rmtree`) is
  `pathlib` today.
- Hadoop resolves a bare path against `fs.defaultFS`: the local disk on a laptop, HDFS on a
  cluster. So inside the bank one bare path would mean the workspace's disk to Python and HDFS
  to Spark (read from Hadoop's defaults; not run on a cluster).
- Changing a source's entry in the environment file moves `sources_digest`, and EDA, Feature
  Checks and every run made before are then refused (D-137: another path or table is other
  data). Inside the bank the environment file has to be right before the first EDA.

**HDFS access from Python**
- Only the Hadoop Java API has the two exclusive operations the NameNode makes atomic: create
  without overwrite, and rename that fails when the target exists (file or folder). It is
  reached through the Spark session's own JVM and runs unchanged on a local path, where every
  call below was run.
- The `hdfs dfs` commands check on the client and then act, so two people can both "win"; a
  folder put or moved onto an existing folder lands inside it; exit code 1 means both "no" and
  "error"; each call starts a JVM (0.7 s locally, about 1.5 s measured elsewhere).
- pyarrow's HDFS client always overwrites, needs `libhdfs` and a hand-set classpath, and does
  not load on the laptop.
- A plain rename behaves differently on HDFS and locally (HDFS returns false or nests; local
  overwrites). The fail-if-exists rename raises on both.

**Spark writes**
- A parquet write is not atomic. `overwrite` with `partitionBy` deletes the whole root first
  (T6, T7). Two jobs writing under one root share `_temporary/0`, and the first to finish
  deletes it. A failed `errorifexists` write leaves an empty folder that blocks the retry.
- Spark, Hive, Impala and pyarrow skip names starting with `_` or `.`; a plain `manifest.json`
  among parquet files breaks all four.
- Partition values are type-guessed: `007` reads back as the integer 7, `2026-08-01` as a date.

**Python on the executors**
- The three places (the scoring, the encoding shares, the baseline position) need, on every
  node, Python 3.11, pandas, pyarrow, numpy, scipy, all three model libraries whatever the
  bundle's family, and `core_modelling`. Spark supplies none of them. Only our own package can
  be shipped after the session has started.
- On the driver, 5 million rows × 50 features is about 2.0 GB of Arrow, over Spark's default
  1 GB result limit; chunks stay under it.
- On the pinned LightGBM, XGBoost and CatBoost the margins were bit-identical at 1 and 8
  threads, whole and in 7 chunks, and after save and reload (run on the laptop).

**Register**
- Everything `register` needs is on disk. Nothing yet builds the audit-log part, writes a
  `register` entry or re-checks a sign-off.
- A sign-off is matched by the feature names in order, nothing else. Three later events go
  unseen: a final feature excluded, a new flag on a final feature, and a retrain with the same
  names under other kinds, level orders or monotone constraints.
- `evaluation/` (the card, the drift reference, the report) is outside the run folder's
  contract, and nothing compares the stored resolved config with `run.json`'s hash.
- Sizes on synthetic data: a run is 26 MB, of which the per-row tables are about 15 MB; the
  three reports are 6.0, 6.0 and 5.4 MB. The EDA and Feature Checks reports are replaced by a
  rerun and belong to a run only through its run tokens.

**Inference**
- Nothing carries an inference period, and no function gives one period's eligible feature
  rows: every path also builds labels, runs the window's contract and assigns the split.
- Eligibility itself runs on any period. The examples' eligibility reads the target column at
  the period (`cc_flag = 0`), so scoring needs the target source at the scored period.
- Nothing refuses a source that lacks the scored period: its columns score as nulls.
- A number arriving as text is refused; a category arriving as a number is scored as
  `__other__` for every row, silently. The unseen-level counts are computed and then dropped.

**Packaging and the repo**
- The wheel holds no notebook and no config file; the notebooks' setup cells work on an
  editable install only.
- Notebooks `04_training` and `05_evaluation` are committed with outputs and home paths, so
  `test_notebooks_are_committed_without_outputs` fails and `/bank-zip`'s names scan would stop.

## Sources
**HDFS and Hadoop** (3.3.4, the version in PySpark's jars; the bank's build is unverified)
- File-system specification, rename and create:
  https://hadoop.apache.org/docs/r3.3.4/hadoop-project-dist/hadoop-common/filesystem/filesystem.html
- NameNode: `FSDirRenameOp.java`, `FSNamesystem.startFileInt`, `FSDirWriteFileOp.startFile`;
  the shell: `CommandWithDestination.java`, `Mkdir.java` (tag `rel/release-3.3.4`).
- Permissions, quotas, snapshots: the HDFS permissions, quota and snapshot guides of r3.3.4.
- Delta Lake's `HDFSLogStore.java` (rename without overwrite as the commit); Luigi's and
  MLflow's HDFS clients; pyarrow 19.0.1 `_fs.pyx`, Arrow's `hdfs.cc`, Hadoop's `libhdfs/hdfs.c`.
- Run locally: the shell from PySpark's jars and the API through a py4j gateway, on local
  paths.

**Spark 3.4.3** (tag `v3.4.3`; read, not run, unless said)
- Committer and save modes: `SparkHadoopUtil.scala`, `FileOutputCommitter.java`,
  `InsertIntoHadoopFsRelationCommand.scala`, `HadoopMapReduceCommitProtocol.scala`,
  `SQLConf.scala`; SPARK-37210, SPARK-28945, SPARK-27030.
- Hidden files and partitions: `HadoopFSUtils.scala`, `ParquetUtils.scala`,
  `PartitioningUtils.scala`; Hive's `FileUtils.java` (2.3.9, 3.1.3); Hive DDL manual.
- Python on executors: `pyspark/context.py`, `pyspark/worker.py`, `PythonWorkerFactory.scala`,
  the vendored cloudpickle; the 3.4.3 packaging and Arrow guides; Cloudera's Spark-with-Python
  and Spark-pushdown pages.
- Driver side: `conversion.py`, `TaskSetManager.scala`, `ArrowConverters.scala`.

**Registries and governance**
- MLflow 3.18.1 (`mlflow-skinny`): `entities/model_registry/`, `store/model_registry/`;
  https://mlflow.org/docs/latest/ml/model-registry/
- SageMaker `CreateModelPackage`; Azure ML model management; Vertex AI models; Kubeflow model
  registry's logical model; GTO; `model-signing` 1.1.1; SLSA v1 provenance.
- PRA SS1/23, Principle 1.2 (the inventory's fields); SR 11-7 and its 2026 replacement SR 26-2;
  Mitchell et al. 2019, model cards.

**Batch scoring**
- Breck et al., the ML Test Score; Google's Rules of ML (#8, #31, #32, #37); Google's MLOps
  guide (schema and value skews); TFDV's anomalies; SageMaker Model Monitor's violations;
  Deequ.
- Failure policy: dbt `build`, Dagster asset checks, Iceberg's audit branch, Azure ML's
  `error_threshold`, SageMaker batch transform's errors.
- Manifest fields: OpenLineage's run and dataset facets; W3C PROV-O.
- PSI's cut-offs: Yurdakul and Naranjo (the fixed 0.10 and 0.25 have no statistical support).
- Run on the pinned LightGBM 4.6.0, XGBoost 3.2.0 and CatBoost 1.2.8: identical margins across
  threads, chunks and reload.

**The repo**: `dataset/model_input.py`, `evaluation/metrics/scores.py`, `evaluation/run.py`,
`evaluation/compare.py`, `artifacts.py`, `environment.py`, `runs.py`, `run_artifacts.py`,
`config/audit_log.py`, `config/replay.py`, `model/scoring.py`, `model/encoder.py`,
`dataset/panel.py`, `dataset/eligibility.py`, `reporting/card.py`; the run `r006` of
`cc_acquisition` on disk.
- Impala's `PARQUET_FALLBACK_SCHEMA_RESOLUTION`:
  https://impala.apache.org/docs/build/html/topics/impala_parquet_fallback_schema_resolution.html
