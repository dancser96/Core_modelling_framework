# Environment and bank parity

**Verdict:** we develop outside the bank on synthetic data, against pinned versions that match the
internal devcontainer. Everything environment-specific sits behind one adapter plus `conf/local/`,
so moving the code inside needs configuration, not code edits.

## Two environments

| | Outside (development) | Inside the bank (target) |
|---|---|---|
| Machines | Windows 11 PC via WSL2 (Ubuntu); MacBook (native) | Internal devcontainer (JupyterLab / VS Code) |
| Data | **Synthetic only** — generated panels that match the real schema | Real panel on Hive/HDFS |
| Spark | PySpark 3.5.8 in local mode, Java 11 | PySpark 3.5.8 with a local master on the workspace machine (D-144 (e)), Hive tables, raw `hdfs://` paths; Evaluation and inference score on the driver or on Spark's Python workers, by `spark.python_on` |
| Code | The repo | A branch of the internal repo for 0.x, one zip after another (D-144 (f)) |
| Storage | Local filesystem | Local workspace, plus HDFS for registered models and scores |
| LLM | Claude Code for development | Claude via API or Bedrock, limited tokens, not the newest models |

**Code flow is one-way.** To release: download a zip of the repo, then copy its contents into the
internal repo. Nothing comes back out: no data, no outputs, no code. Changes made inside are
reported back **in words** and re-applied here
([how](../guides/bank_move.md#4-what-to-feed-back)). After 0.x's branch, the
package is published through Nexus into the base image: images are supported for a year, and
the image a use case starts on sets its default framework version, which the use case pins and may raise within the image's year (D-024).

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
| xgboost | 3.2.0 | macOS needs `libomp` (Homebrew). Inside the bank it has no package metadata under this name: versions are read from the module (`libraries.py`) |
| flaml | 2.7.0 | Plain `flaml` |
| shap | 0.51.0 | |
| scipy | 1.17.1 | scikit-learn, LightGBM, XGBoost, CatBoost and SHAP pull it in |
| plotly | 7.1.0 | CatBoost pulls it in. Bundles plotly.js 4.1.1 |
| pydantic | 2.14.1 | v2 API only |
| pyyaml | 6.0.3 | |
| matplotlib | 3.11.2 | |

The table holds what the bank's workspace runs (read there on 2026-12-14). Newer images may move
packages forward: when the user reports new versions, update this table and `requirements.txt`
in the same change and re-run the tests.

**Also in the standard devcontainer (usable; pin in `requirements.txt` on first use, D-012; scipy,
plotly and jinja2 are already pinned):**

| Package | Version | Likely use |
|---|---|---|
| scipy | 1.17.1 | Synthetic data, statistics (also a scikit-learn dependency) |
| statsmodels | 0.14.5 | Statistical tests and intervals |
| seaborn | 0.13.2 | Exploration in notebooks (reports use plotly) |
| plotly | 7.1.0 | Report charts (D-036) |
| jinja2 | 3.1.6 | Required by pandas Styler for styled HTML tables (pinned 2026-11-04, the EDA report) |

**Dev-only tools** (`requirements-dev.txt`, never needed inside the bank): pytest, ruff,
ipykernel, nbformat and nbclient. plotly renders charts in a notebook only with nbformat; Jupyter
installs it inside the bank, but `ipykernel` alone doesn't locally (D-013). nbclient (0.11.0
installed) re-runs a notebook headless and in place (`jupyter execute --inplace <notebook>`; the EDS,
2026-11-10).

A package that other packages pull in must be pinned even before our code uses it: without a
pin, pip resolves whatever is newest that day. The package's own
`pyproject.toml` declares what `core_modelling` imports, scipy, plotly and jinja2 among them, with
ranges that hold the pins, so a wheel installed into the base image from the package index
imports the reports' modules.

**Installed on top, like FLAML:** optuna 5.0.0 (the version `pip install optuna` resolves to inside
the bank; the predefined-model tuning path, Phase 3, D-020). Its API is unverified here: check
multi-objective studies and pruning against 5.0 before relying on them.

## Known compatibility facts

- **Verified in the crunch on 3.4.3 and again on 3.5.8 (2026-12-15):** PySpark + numpy 2.x breaks
  at import of pandas-on-Spark (`np.NaN` was removed in numpy 2.0). FLAML imports pandas-on-Spark
  transitively, so `import flaml` crashes. **Fix:** restore the alias (`np.NaN = np.nan`) before
  any pyspark/flaml import. The shim belongs in the environment adapter and is imported first by
  every entry point.
- **Verified in the crunch:** the HDFS paths are raw `hdfs://…` URIs, not a local mount.
  - `pathlib` collapses `hdfs://` to `hdfs:/`.
  - `pathlib.Path.read_*` and `pickle` can't read HDFS.
  - The framework reads and writes HDFS files outside Spark through the Hadoop file library the
    Spark session holds (`transport.py`, D-144 (a)). The `hdfs dfs` CLI is available internally,
    and the framework calls no command.
- **Verified (2026-10-14, local):** FLAML 2.7.0 `AutoML.fit(estimator_list=["lgbm"], custom_hp=...)`
  searches one model family inside our own ranges (partial overrides of the default space work).
  `automl.config_history` keeps only improving trials; a per-trial history needs FLAML's log file
  (unverified).
- **Verified (2026-11-11, local, spike 2):** FLAML 2.7.0 fits xgboost 3.2.0 (binary and
  regression, 6,000 rows × 15 features with 5% nulls), and `automl.predict` equals the fitted
  estimator's own predictions exactly when FLAML gets a numpy array or `skip_transform=True`.
  **Given a DataFrame, FLAML fills numeric nulls with the column median first** (a
  `SimpleImputer` fitted on the whole frame in `flaml/automl/data.py`; it also drops constant
  columns and moves category columns first), so the saved booster scores raw nulls differently
  from what the search judged: up to 0.40 apart in probability on that frame (checked
  2026-11-11). Training therefore passes `skip_transform=True` on every fit (D-094, T38).
- **Verified (2026-11-11, local, spike 3; on PySpark 3.4.3, not re-run on 3.5.8, where the suite's collects pass):** `toPandas()` with pandas 2.2.3 and
  pyarrow 19.0.1 gives the same values with Arrow on (fallback off, as the session sets it) and
  off for the synthetic mart, holdings, extract and model input. A `date` column arrives as
  Python `datetime.date` objects (object dtype), a decimal as `Decimal` objects, a nullable
  integer as float64 with NaN and a timestamp as `datetime64[us]`. An array or struct column
  differs in container type between the two paths (not inspected further; the framework
  collects none). **Never switch Arrow off:** the non-Arrow path fails on any timestamp column
  (`TypeError: Casting to unit-less dtype 'datetime64'`). Not tested: the bank's Spark build.
- **Verified in FLAML 2.7.0:** for classification, passing `groups` turns the automatic split into
  a group split; regression also needs `split_type="group"`, or its automatic split stays by rows
  (`decide_split_type` in `flaml/automl/task/generic_task.py`). Train rows repeat clients across
  periods, so a client-grouped split is needed. The framework deals its own client folds and passes them
  to FLAML as a splitter object for both tasks (D-106).
- **Verified (2026-11-11, local, spike 1)** on 76,000 panel rows of 19,650 clients (3.9 rows
  each), `lgbm`, groups = the client:
  - classification with `groups`: holdout and 5-fold CV both put no client on both sides (0 over
    all 50 folds); `eval_method="auto"` chose a 10% holdout at this size;
  - regression: `groups` alone leaves the holdout split by rows (6,498 clients on both sides);
    with `split_type="group"` holdout and CV are disjoint; classification without groups leaks
    the same way (6,476), so the check does detect it;
  - `sample=True` trains its early trials on the first rows of the training frame in the order it
    was given, not on a random sample of rows or clients (FLAML shuffles only for the non-group
    split types): the first 10,000 rows were 10,000 clients' first period when the frame was
    sorted by period, and 2,544 whole clients when sorted by client. It runs only for a holdout
    above 40,000 rows; under CV, and below that size, every trial uses all rows, and the final
    refit always does. The framework's search always cross-validates on its own folds and keeps
    `sample` off, so the row order plays no part (D-106);
  - read in the source, not run: a class under 20 rows makes FLAML duplicate rows without their
    groups (`auto_augment`); it would fail loud on the length check.
  No sample weights in Phase 2 (D-117); the fallback stays in `docs/components/training.md`.
- **Assumed:** a source period never changes after it has been loaded (no late-arriving rows or
  restatements). Reproducibility from the resolved config + hashes depends on it (`CLAUDE.md`
  §4.10); the data-definition hash describes the data, it doesn't fingerprint it. Upstream data
  facts are the data owners' and the platform's responsibility, not the framework's (D-079): whether
  source periods are restated, when the monthly mart lands, and how storage permissions differ per
  entity. The framework states its assumption, reads tables and paths from `conf/local/`, and
  training's count check against the EDA artifact catches a restatement in between (D-088).
- **Verified (2026-11-11, local, spike 2):** non-pickle round trips of FLAML-fitted models
  (binary and regression, a numeric frame with 5% nulls), predictions compared with the fitted
  model's after reload:
  - `lgbm`: the text model (`booster_.save_model`) is bit-identical; the JSON dump
    (`dump_model`) cannot be loaded back (`LightGBMError`);
  - `xgboost`: JSON and UBJSON, into a fresh sklearn wrapper or a `Booster`, are bit-identical;
  - `catboost`: `.cbm` is bit-identical; its JSON loads back but differs by up to 2e-16 (binary)
    and 1e-13 (regression, values in the hundreds);
  - scikit-learn forests have none (D-051).
- **Verified (2026-11, local, the audit):** the same round trips hold with categorical features,
  which the framework encodes to codes before any library sees them, and for models fitted by
  Training's own function: a bundle written and loaded back scores a frame exactly as the fitted
  model does, for every family on a binary target and for `lgbm` on a regression target
  (`tests/test_bundle.py`).
- **Assumed, unverified:** no internet access from the bank's notebooks, so reports embed plotly.js
  instead of loading it from a CDN (~4–6 MB per report, not optimised in Phase 2, D-036; the model
  results report measured 5.9 MB for a binary run and 5.6 MB for a regression run). Plotly
  rendering and report opening time inside the bank's JupyterLab are also unverified; the EDS's
  JupyterLab test inside the bank shows both.
- **Reported, unverified by a run:** `pip install` works in a workspace without internet: it
  searches the libraries the platform provisions instead. The environment check's install
  relies on it ([environment](../components/environment.md#installing-a-pin)).
- **Assumed, unverified (Evaluation, M2.3 step 3):** to check or time inside the bank
  ([evaluation](../components/evaluation.md#open-questions)):
  - under `spark.python_on: executors`, Evaluation scores inside Spark through `mapInPandas`,
    rebuilding the model once per partition and setting `threads` from the task's CPUs
    (`spark.task.cpus`); verified locally only (the default, `driver`, scores on the driver);
  - `score_edges` runs two `approxQuantile` passes per binary scorer: time it on a large scores
    table;
  - `frames.rows` is computed about six times per Evaluation run;
  - the cells collected to the driver grow with the periods and the replicates: per replicate,
    at 1M rows over 12 periods, about 6,900 per-period cells and 700 pooled.

## Seen inside the bank (2026-12-14)
Two typed cells the EDS ran in a workspace notebook, and the crunch's session settings; no zip
was needed. The design that rests on them is D-144.
- **Spark runs on the workspace machine.** The master is `local[*]`: all 64 tasks of a probe
  ran on the workspace's own host, with its Python (3.11.13) and every model library. Settings
  for executors start nothing there. The crunch's session ran in a 10 GB driver with the Java
  stack size raised (`-Xss1G`) and a 10 GB result limit, all set by the session itself.
- **The machine is shared:** several Spark sessions ran on it at once in the crunch, so a
  session's cores and the model libraries' `threads` are set, not left at "all".
- **The default file system is HDFS.** A path without a scheme resolved on HDFS, not on the
  workspace's disk. By Hadoop's documented behaviour (unverified inside) an absolute one is that
  path on HDFS and a relative one is under the user's HDFS home. The framework takes absolute
  paths only and puts `file://` in front of a bare one (D-144 (b)). HDFS is authorised by Ranger, and a refused write names the user, the
  access and the folder.
- **The Hadoop library through the session works on HDFS:** a create without overwrite and a
  rename that refuses an existing name both raise `FileAlreadyExistsException`.
- **The versions the workspace runs** (a third typed cell, the same day): Python 3.11.13,
  Spark and `pyspark` 3.5.8, Java 11.0.25, Hadoop 3.3.4; numpy 2.4.6, pandas 2.2.3, pyarrow
  19.0.1, scikit-learn 1.9.1, lightgbm 4.7.0, catboost 1.2.10, flaml 2.7.0, shap 0.51.0,
  pydantic 2.14.1, pyyaml 6.0.3, matplotlib 3.11.2, scipy 1.17.1, plotly 7.1.0, jinja2 3.1.6,
  setuptools 84.0.0, pip 26.2.1. The pins above are these versions since 2026-12-15
  (D-144 (f)); the default suite and the four families' end-to-end runs pass on them, and the
  eleven canonical-size synthetic checks have not run on them. plotly moved a major version
  (6.3 to 7.1): the tests check the figures' data, not how a report looks, so the look under
  plotly 7 is judged by eye, on `02_eda`'s report opened inside ([the move into the bank](../guides/bank_move.md#02_eda-the-first-report)).
- **`xgboost` imports (3.2.0) but has no package metadata under that name,** so
  `importlib.metadata.version("xgboost")` fails there; which package provides it is
  unverified. A library's version is therefore read from the imported module, and an editable
  install inside is made with `--no-deps`.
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
one is very slow; later, iterative ones are quicker (the LDS, 2026-10-21). No durations are
known yet. A long change freeze around the year end (dates unknown) shapes the first one: it is
release 1.0 and carries only the framework, no model; a model's first deploy is a later, quicker
change request (D-021).

## Environment adapter (the seam)

All of the following live in one place (the `environment` component) and are driven by the
environment file `conf/local/environment.yml` (D-130):
- Spark session creation and settings (including Arrow)
- The compat shim
- The file transport (`transport.py`: the session's Hadoop file library, on the workspace's disk
  and on HDFS alike, D-144)
- The roots: `roots.data` (the workspace's disk, the local tier) and `roots.shared` (what leaves
  the workspace: registered versions and scores); `roots.production` is reserved for M3 (OD-06)
- Source resolution: logical source → Hive table or path (the synthetic dataset on a laptop), or the
  feature store (OD-26)
- The report theme file (not built: the environment file's `theme` must stay null; the theme
  file is release 1.0's reporting depth, roadmap → Depth per component; the corporate look after
  internalisation)

The framework code never branches on "am I inside the bank". It calls the adapter, and the config
decides.

## Runtime notes (from the crunch)

- Marts usually hold 24 months of history. A use case starts from 100–300 candidate features,
  often pre-filtered from thousands (especially with the feature store), so the framework's
  candidate lists and patterns are a second filter, not the first (the EDS, 2026-10-20).
- Threads: the environment file's optional `threads` sets the model libraries' threads in
  Training; null means every core of the machine, which on a shared node or in a container may
  be more than the run is given, so there it is set to the cores the run has
  ([environment adapter](../components/environment.md), which also says when a shared
  environment file may set it). Training records the thread count and the versions of the
  libraries it ran with in `training.json`
  ([training](../components/training.md#the-search), item 12). Measured on the development
  machine: the models were byte-identical at 1 to 8 threads for every family (LightGBM 4.6.0,
  XGBoost 3.2.0, CatBoost 1.2.8); not checked with declared categoricals or on the bank's
  hardware.
- Retail scale is ~2M rows per period × ~50 columns per model (ceiling ~5M × 400).
  Single-node pandas and FLAML are fine **if** columns and rows are pruned in Spark first. With
  multi-period observation windows this becomes e.g. ~24M unit-periods for 12 periods, beyond the row
  budget. Sampling happens only when the config declares it (D-117); when the estimate exceeds the
  budget, the collect prints a callout naming the rows, the estimate, the budget and the two
  sampling options, and proceeds (D-133; `docs/components/dataset.md`).
- `toPandas()` of the full width is the main OOM risk. Downsampling after collection won't prevent
  an OOM, so declared sampling runs in Spark before collecting (whichever sampling option,
  `docs/components/dataset.md`).
- In the crunch, FLAML was time-budgeted (Phase 2 runs on a trial budget plus seeds by default,
  D-094). At 2M rows, LightGBM tends to consume most of the budget, and other learners may barely
  run. Read `automl.config_history` / `best_config_per_estimator` to see what was actually tried.
