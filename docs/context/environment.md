# Environment and bank parity

**Verdict:** we develop outside the bank on synthetic data, against pinned versions that match the
internal devcontainer. Everything environment-specific sits behind one adapter plus `conf/local/`,
so moving the code inside needs configuration, not code edits.

**Related:** [environment adapter](../components/environment.md) (the file's keys, the session, the
check) · [the move into the bank](../guides/bank_move.md) · [lessons](lessons.md) (the traps) ·
D-012, D-020, D-024, D-130, D-144

## Two environments

| | Outside (development) | Inside the bank (target) |
|---|---|---|
| Machines | Windows 11 PC via WSL2 (Ubuntu); MacBook (native) | Internal devcontainer (JupyterLab / VS Code) |
| Data | **Synthetic only** — generated panels that match the real schema | Real panel on Hive/HDFS |
| Spark | PySpark 3.5.8 in local mode, Java 11 | PySpark 3.5.8 with a local master on the workspace machine (D-144 (e)), Hive tables, raw `hdfs://` paths |
| Code | The repo | A branch of the internal repo for 0.x, one zip after another (D-144 (f)) |
| Storage | Local filesystem | Local workspace, plus HDFS for the model input, registered models and scores |
| LLM | Claude Code for development | Claude via API or Bedrock: a version of Opus and of Sonnet, not the newest models, limited tokens |

**Code flow is one-way.** `/bank-zip` builds the zip: a scan for names, then the committed tree
without `legacy/` and without `worknotes/` (its `README.md` travels). Its search for the terms of
`conf/local/names_scan.txt` is skipped when that file is missing, and the report says so. The zip is
copied into the internal repo ([the steps](../guides/bank_move.md)). Nothing comes back out: no data,
no outputs, no code. Changes made inside are reported back **in words** and re-applied here
([how](../guides/bank_move.md#4-what-to-feed-back)). After 0.x's branch, the package is published
through Nexus into the base image: images are supported for a year, and the image a use case starts
on sets its default framework version, which the use case pins and may raise within the image's year
(D-024).

## Pinned versions (bank parity — keep in sync with `requirements.txt`)

| Package | Version | Note |
|---|---|---|
| Python | 3.11 | Unlikely to move soon |
| numpy | 2.4.6 | |
| pandas | 2.2.3 | |
| pyarrow | 19.0.1 | |
| pyspark | 3.5.8 | Needs Java 8/11/17; the bank uses **OpenJDK 11.0.25** |
| scikit-learn | 1.9.1 | |
| lightgbm | 4.7.0 | macOS needs `libomp` (Homebrew) |
| catboost | 1.2.10 | |
| xgboost | 3.2.0 | macOS needs `libomp` (Homebrew) |
| flaml | 2.7.0 | Plain `flaml` |
| shap | 0.51.0 | |
| scipy | 1.17.1 | scikit-learn, LightGBM, XGBoost, CatBoost and SHAP pull it in |
| plotly | 7.1.0 | The reports' charts (D-036); CatBoost pulls it in. Bundles plotly.js 4.1.1 |
| jinja2 | 3.1.6 | pandas Styler needs it for the reports' styled tables |
| pydantic | 2.14.1 | v2 API only |
| pyyaml | 6.0.3 | |
| matplotlib | 3.11.2 | |

The table holds what the bank's workspace runs (read there on 2026-12-14). When the user reports new
versions, update this table, `requirements.txt` and `CHECKED_VERSIONS` in the same change and re-run
the tests. A package that other packages pull in is pinned too: without a pin, pip resolves whatever
is newest that day. `pyproject.toml` declares what `core_modelling` imports, with ranges that hold
the pins.

**Also in the standard devcontainer,** usable, pinned in `requirements.txt` on first use (D-012):
statsmodels 0.14.5 (tests and intervals) and seaborn 0.13.2 (exploration in notebooks; reports use
plotly).

**Installed on top, like FLAML:** optuna 5.0.0 (the version `pip install optuna` resolves to inside
the bank; the predefined-model tuning path, Phase 3, D-020). Its API is unverified here: check
multi-objective studies and pruning against 5.0 before relying on them.

**Dev-only tools** (`requirements-dev.txt`, never needed inside the bank): pytest, ruff, ipykernel,
nbformat and nbclient. plotly renders charts in a notebook only with nbformat, which Jupyter installs
inside the bank and `ipykernel` alone doesn't locally (D-013). nbclient re-runs a notebook headless
and in place (`jupyter execute --inplace <notebook>`).

## Known compatibility facts

- **PySpark + numpy 2.x** (verified on 3.5.8, 2026-12-15) breaks at import of pandas-on-Spark
  (`np.NaN` was removed in numpy 2.0), which FLAML imports, so `import flaml` crashes. The package
  restores the alias on import, before any pyspark or flaml import (T1).
- **The HDFS paths are raw `hdfs://…` URIs,** not a local mount: `pathlib` collapses `hdfs://` to
  `hdfs:/`, and `pathlib.Path.read_*` and `pickle` can't read HDFS (T2). The framework goes through
  the Hadoop file library the Spark session holds (`transport.py`, D-144 (a)). The `hdfs dfs` command
  line is available inside, and the framework calls no command.
- **FLAML 2.7.0, one family and our own ranges** (verified 2026-10-14):
  `AutoML.fit(estimator_list=["lgbm"], custom_hp=...)` searches one model family; partial overrides
  of the default space work. The per-trial history comes from FLAML's log file, since
  `automl.config_history` keeps improving trials only (T14).
- **FLAML 2.7.0 fits xgboost 3.2.0** (verified 2026-11-11), binary and regression. Given a DataFrame,
  FLAML fills numeric nulls with the column median, drops constant columns and moves category columns
  first, so the saved booster scores raw nulls differently from what the search judged. Training
  passes `skip_transform=True` on every fit (D-094, T38).
- **FLAML 2.7.0's splits** (verified 2026-11-11 on 76,000 rows of 19,650 clients): `groups` alone
  gives a client-disjoint split for classification; regression also needs `split_type="group"`, or
  its holdout splits by rows. `sample=True` trains early trials on the frame's first rows, not on a
  random sample. A class under 20 rows makes FLAML duplicate rows without their groups (read in the
  source, not run). The framework deals its own client folds, passes them as a splitter object for
  both tasks and keeps `sample` off, so none of this decides a split (D-106).
- **`toPandas()` with Arrow** (verified 2026-11-11 on PySpark 3.4.3, not re-run on 3.5.8, where the
  suite's collects pass; the bank's Spark build not tested): the same values with Arrow on and off
  for the synthetic sources. A `date` column arrives as `datetime.date` objects, a decimal as
  `Decimal`, a nullable integer as float64 with NaN, a timestamp as `datetime64[us]`. **Never switch
  Arrow off:** the other path fails on any timestamp column
  (`TypeError: Casting to unit-less dtype 'datetime64'`).
- **Non-pickle round trips of FLAML-fitted models** (verified 2026-11-11), binary and regression,
  with nulls; with encoded categoricals the bundle's round trip is a test (`tests/test_bundle.py`):
  - `lgbm`: the text model (`booster_.save_model`) is bit-identical; the JSON dump cannot be loaded
    back;
  - `xgboost`: JSON and UBJSON are bit-identical;
  - `catboost`: `.cbm` is bit-identical; its JSON differs by up to 1e-13;
  - scikit-learn forests have none (D-051).
- **Assumed:** a source period never changes after it has been loaded (no late-arriving rows or
  restatements). Reproducibility from the resolved config and the hashes depends on it (`CLAUDE.md`
  §4.10): the data-definition hash describes the data, it doesn't fingerprint it. Whether source
  periods are restated, when the monthly mart lands and how storage permissions differ per entity are
  the data owners' and the platform's (D-079); training's count check against the EDA artifact
  catches a restatement in between (D-088).
- **Assumed, unverified:** no internet access from the bank's notebooks, so reports embed plotly.js
  instead of loading it from a CDN (4 to 6 MB per report, D-036). Whether they draw and open in
  acceptable time in the bank's JupyterLab is seen on the first report
  ([the move into the bank](../guides/bank_move.md#02_eda-the-first-report)).
- **Reported, unverified by a run:** `pip install` works in a workspace without internet: it
  searches the libraries the platform provisions instead. The environment check's install
  relies on it ([environment](../components/environment.md#installing-a-pin)).
- **Not yet seen inside:** scoring under `spark.python_on: executors` (verified locally only), and
  Evaluation's Spark passes at full size: the quantile passes per scorer (`score_edges`) and the one
  that cuts a regression target's bins (`target_edges`); what to time:
  [evaluation](../components/evaluation.md#open-questions).

## Seen inside the bank (2026-12-14)
Three typed cells the EDS ran in a workspace notebook, and the crunch's session settings; no zip
was needed. The design that rests on them is D-144.
- **Spark runs on the workspace machine.** The master is `local[*]`: all 64 tasks of a probe
  ran on the workspace's own host, with its Python (3.11.13) and every model library. Settings
  for executors start nothing there. The crunch's session ran in a 10 GB driver with the Java
  stack size raised (`-Xss1G`) and a 10 GB result limit, all set by the session itself.
- **The machine is shared:** several Spark sessions ran on it at once in the crunch, so a
  session's cores and the model libraries' `threads` are set, not left at "all".
- **The default file system is HDFS.** A path without a scheme resolved on HDFS, not on the
  workspace's disk, so the framework puts `file://` in front of a bare one (D-144 (b)). HDFS is
  authorised by Ranger, and a refused write names the user, the access and the folder.
- **The Hadoop library through the session works on HDFS:** a create without overwrite and a
  rename that refuses an existing name both raise `FileAlreadyExistsException`.
- **The versions** are the pins above, beside Hadoop 3.3.4, setuptools 84.0.0 and pip 26.2.1. The
  default suite, the four families' end-to-end runs and the slow tests (the canonical-size
  synthetic checks) pass on them (2026-12-22). The tests check the figures' data, not how a report looks, so the look
  under plotly 7 is judged by eye on `02_eda`'s report.
- **`xgboost` imports but has no package metadata under that name,** so
  `importlib.metadata.version("xgboost")` fails there; which package provides it is
  unverified. A library's version is therefore read from the imported module, and pip runs inside
  with `--no-deps`.
- **`optuna` is not installed;** nothing in 0.x imports it.
- **Confirmed by the EDS from inside, not typed in a cell:**
  - the notebook's Spark session is a classic one, not Spark Connect;
  - a source is one table or path holding every period, with a period column, not one per
    monthly extract;
  - the workspace's disk outlives a session, and the crunch kept its runs there;
  - a data scientist can create folders under the HDFS sandpit, and others can read them by
    default;
  - the driver's memory and the workspace's disk can each be set to a few GB;
  - a zip gets in quickly, but each download notifies Security, so zips are kept few.

## Change requests
Every production change goes through a change request (`docs/components/lifecycle.md`). The first
one is very slow; later, iterative ones are quicker. No durations are known yet. A long change
freeze around the year end (dates unknown) shapes the first one: it is release 1.0 and carries only
the framework, no model; a model's first deploy is a later, quicker change request (D-021).

## Runtime notes
- Marts usually hold 24 months of history. A use case starts from 100–300 candidate features,
  often pre-filtered from thousands (especially with the feature store), so the framework's
  candidate lists and patterns are a second filter, not the first.
- Threads: `threads` in the environment file, set to the cores the run has on a shared node or in a
  container, caps the model libraries in Training, scoring and Evaluation's explanations
  ([environment adapter](../components/environment.md#requirements-and-design-constraints),
  requirement 7). The models were byte-identical at 1 to 8 threads for every family on the
  development machine (LightGBM 4.6.0, XGBoost 3.2.0, CatBoost 1.2.8); not re-run on the current
  pins, with declared categoricals or on the bank's hardware.
- Retail scale is ~2M rows per period × ~50 columns per model (ceiling ~5M × 400).
  Single-node pandas and FLAML are fine **if** columns and rows are pruned in Spark first. A
  multi-period window becomes e.g. ~24M unit-periods for 12 periods: above the collect budget the
  collect prints a callout with the two sampling options and proceeds, and sampling happens only when
  the config declares it (D-117, D-133; [dataset](../components/dataset.md#the-collect-d-133)).
- `toPandas()` of the full width is the main OOM risk. Downsampling after collection won't prevent
  an OOM, so declared sampling runs in Spark before collecting.
- At 2M rows, LightGBM took most of the crunch's one time budget and other learners barely ran; the
  search now gives each family a trial budget of its own (D-094, D-140 (b)).
