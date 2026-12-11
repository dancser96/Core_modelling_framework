# Lessons from the crunch and known traps

**Verdict:** the crunch proved the spine works end-to-end. The bugs that hurt were almost all
**environment and boundary bugs** (paths, versions, write modes, HDFS) that stubbed tests couldn't
catch, plus a few **silent statistical traps**. Phase 2 answers these with a real local-Spark test
harness, an environment adapter and explicit invariants. Legacy file references are to
`legacy/propensity_crunch/`.

## Known traps (check before writing related code)

| # | Trap | What happened | Rule now |
|---|---|---|---|
| T1 | numpy 2 vs PySpark 3.4 | `import flaml` → pandas-on-Spark → `np.NaN` → crash | Compat shim before any pyspark/flaml import (`src/core_modelling/_compat.py`) |
| T2 | `pathlib` on `hdfs://` | `Path("hdfs://x")/"y"` → `hdfs:/x/y`; `_is_hdfs` silently false | HDFS paths are strings joined with `/`; only local paths become `Path` |
| T3 | Reading HDFS in Python | `pickle` / `read_bytes` can't read HDFS | Fetch to a local temp dir via `hdfs dfs -get`, then load |
| T4 | `str / str` TypeError | A temp dir (str) was passed into a function using `/` | Local-I/O functions coerce `Path(x)` at their boundary |
| T5 | cwd-relative roots | `Path("artifacts")` resolved to the notebook's cwd; logs were read from the wrong place | All roots come from config; never cwd-relative |
| T6 | Overwrite inside a loop | Per-product `mode("overwrite")` kept only the last product's scores | Collect → union → write once; assert every "ok" product landed on disk |
| T7 | Overwrite-first-then-append across runs | Run 2 wiped run 1's batch | Batch-scoped outputs (`<root>/<batch_id>/…`) |
| T8 | Backward rollup off-by-one | `rangeBetween(-m, -1)` excluded the current month | Backward includes current: `(-(m-1), 0)`; forward excludes: `(1, m)` |
| T9 | FLAML metric names | `average_precision` isn't a FLAML metric | Use FLAML's own names (`roc_auc`, `ap`, `log_loss`, …) |
| T10 | PSI on categoricals | `np.quantile` on strings crashed | Numeric-only PSI; categoricals need their own stability measure |
| T11 | Eligibility × feature | Under `is_fx_active = 0`, FX-activity features were constant 0 | A feature built from the eligibility-defining activity is dead; flag automatically |
| T12 | Target-signal leakage | The raw forward column the target was built from sat next to it in the panel | Target lineage columns are auto-excluded, not remembered |
| T13 | Hardcoded window literals | The panel-edge guard hardcoded `3` | Windows come from config only |
| T14 | FLAML trial counting | Reading the search log gave wrong counts in the crunch (a path issue), and `automl.config_history` is no substitute: it holds the improving trials only (2 of 12 on FLAML 2.7.0, measured 2026-11-16) | Training passes the log's path itself, with `log_type="all"`, and reads the trials table from that file: one JSON line per trial (`record_id`, `trial_time`, `validation_loss`, `config`), then a last line naming the best record; the count is checked against the budget |
| T15 | Stubs hide environment bugs | The smoke test passed while T1–T7 were live | Real local Spark on a synthetic panel for the e2e test |
| T16 | Fixed chart ranges at low prevalence | Calibration curves drawn on (0, 1) and binned bar charts of tiny rates showed nothing; most chart fixes made inside the bank were range fixes | Axes follow the data (`(0, 1.25 × max)` for rates); show lift vs base rate with counts. Chart rules: `docs/components/reporting.md` |
| T17 | Explainer incompatibility | SHAP errored for most of the original estimator set and had to be disabled | Decide view × model-family compatibility up front (`docs/components/evaluation.md`); never wrap a view in try/except |
| T18 | Nanosecond timestamps in parquet | pandas `datetime64[ns]` written by pyarrow is `timestamp[ns]`; Spark 3.4 fails to read it ("Illegal Parquet type"). Found in M1 step 0, outside the crunch | Period columns are dates (the framework holds a period as its last day, D-129); write any real timestamp with `coerce_timestamps="us"` |
| T19 | Date arithmetic on period keys | Spark 3: `add_months(date'2024-02-29', 1)` is 2024-03-29 and `add_months(date'2024-04-30', 1)` is 2024-05-30 (checked on 3.4.3, 2026-10-26), so month arithmetic on month-end dates drifts off the month's end and equality on the period key stops matching; a last-day month also falls outside a first-day `BETWEEN` window, and adding 7 days to a week key or 1 day to a day key hides a gap in the data as one step. Found in M2.1's review, before any code relied on it | Periods are held as their last day (D-129); every step between periods goes through the period index of `periods.PERIODS` (consecutive periods → consecutive integers, in Python and in Spark), never `add_months` or added days, so a missing period is a gap, never skipped |
| T20 | A sampling draw that shares the split's input | `client_sample` drawn from `xxhash64(unit_id, seed)` with the split drawn the same way and the same default seed would keep, among the train clients (a draw of 0.3 or more), only those below 0.5: 29% of them, not the 50% asked, and always the same slice of the split. Found in M2.1's dataset build (2026-10-27), before any run relied on it | Every draw on the keys carries its own salt (`'split'`, `'sample'`) beside the seed (`split._hash_uniform`); a test checks the client sample's share with the two seeds equal |
| T21 | A sidecar file in a parquet folder | Spark's listing skips files whose name starts with `_` or `.`, except `_metadata` and `_common_metadata`, which it reads as parquet summaries: a `_metadata.json` beside the model input's partitions failed the read with "not a Parquet file". Found in M2.1's dataset build (2026-10-27) | A sidecar in a table folder is named `_<something>.json`, never starting with `_metadata`; the model input's is `_model_input.json` |
| T22 | A hash draw on the id column's bytes | The split's draw (`xxhash64` over `unit_id`) hashes the column's bytes, so the same digits as a string (`'12345'`) and as a long (`12345`) draw differently: an upstream change of the id column's type would move every client between train and test, silently. Found by the hash check on structured ids (2026-10-28), before any run relied on it | `read_keyed_source` casts `unit_id` to string at load, so the draw is independent of the id's storage type for integer, long and string ids. A double or decimal id casts to `'12345.0'`, so an upstream move from integer to decimal still moves every client; the source log's `id_type` shows it. A test reads an integer id back as a string and the pinned draw (`'12345'`, salt `split`, seed 42 → 0.322993) is unchanged |
| T23 | A screen that flags without acting | At the `autonomous` level a flag that only annotated left leaking features in the model (M2.2 design, 2026-11-02) | Flags hold a feature out of training until a person keeps or excludes it (D-134); every check states what it changes at `autonomous` |
| T24 | Sampling the analysis population | A client sample before the collect would have made the report's statistics approximate (M2.2 design, rejected). Collecting the window instead does not fit: the `dev` window (117,000 rows × 160 columns) took about 0.5 GB at the conversion peak, the canonical one extrapolates to 2.3 GB, above Spark's default `maxResultSize` of 1 GB, and a bank window of 1–5 million clients × 200–400 columns to 10–50 GB | Window statistics are Spark aggregates (the counts table); the snapshot is collected whole; never sample the analysis population (D-135) |
| T26 | `Bucketizer` null vs NaN | With `handleInvalid="keep"` a NaN lands in the extra bucket but a NULL input gives a NULL output bucket, so "null and NaN in their own bucket" is half true; duplicate splits are refused with an unreadable message. Measured on PySpark 3.4.3 (the M2.2 facts spike, 2026-11-03) | The counts pass maps both the null bucket and the extra bucket to the one null bin (`is_null`), deduplicates the splits (`quantile_edges` does) and builds singleton bins with `np.nextafter`; ints and decimals need no cast. `-0.0` sorts below `0.0` in Java's `binarySearch`, so the pass normalises `-0.0` before bucketing (measured: unnormalised it lands in the bucket below). `F.isnan` on a string column casts it to double first (`isnan('NaN')` is true), so NaN handling is gated on float and double types |
| T27 | Wide per-client aggregates and an ambiguous target | `groupBy(unit_id)` with min, max and count over 139 columns (417 aggregates) spills 2.2 GB and fills the 2 GB heap on the Mac, while the lag pass over the same columns is fine (19 s); `F.lag` of the target beside a same-named feature column makes `F.col("cc_flag")` an `AMBIGUOUS_REFERENCE`. Spike 2026-11-03 | The client-constant shares are computed in column chunks or inside the lag window; the target is always read as `target`, never as its source column |
| T28 | Rank-once is not the pairwise-complete Spearman | Ranking every column once over its non-null rows and taking Pearson on the ranks differs from the pairwise-complete Spearman by up to 0.23 when the two columns' null masks differ; pandas' own `corr(method="spearman")` with nulls takes 123 s at 139 × 200,000. Spike 2026-11-03 | Group the columns by their null mask: rank once inside a group (exact there), rank per pair across groups; `na_option="keep"` only (`top`/`bottom` tie the nulls into ranks) |
| T29 | `association(method="cramer")` on empty marginals | scipy raises `ValueError` on a table with an all-zero row or column and needs an integer table; a one-row table returns NaN with a warning. Spike 2026-11-03 | Drop empty marginals up front and return "not compared" below 2 × 2; never catch the error (§1.8) |
| T30 | plotly ids, log axes and the Styler's dependency | A `div_id` given twice is kept twice (no deduplication); a zero quartile on a log axis is clamped to the axis floor with no warning; `DataFrame.style` needs jinja2, which the venv lacked although matplotlib was pinned. Spike 2026-11-03 | The report writer generates every id itself; a distribution with zeros never goes on a log axis without an offset or a separate zero share; jinja2 3.1.6 is pinned before the Styler path (asked of the EDS) |
| T31 | Parquet and JSON round trips of artifact values | A parquet list column reads back as numpy arrays (not lists) and an all-empty list column is written as `list<null>`; `np.datetime64.tolist()` is nanoseconds since the epoch, so a date written through the generic numpy branch becomes an integer; `json.dumps` writes NaN as a bare `NaN` token (invalid JSON) by default. Spike and m1.5's review, 2026-11-03 | `read_parquet` turns list cells back into lists; `datetime64` goes through `pd.Timestamp(...).isoformat()`; `json.dumps(..., allow_nan=False)` so a NaN fails loud and the stage writes `None` |
| T32 | Table statistics against their row oracles | The concordance from the two-way table equals the AUC of the binned values to 1e-16 and is within 0.0001 of the raw AUC at 100 bins, but the regression τ-b against a 20-bin target differs from `kendalltau` on raw rows by up to 0.009; `numpy.linalg.lstsq` on exactly collinear columns returns R² = 1 while `inv`/`solve` raise `LinAlgError`. Spike 2026-11-03 | Tests compare table statistics with the oracle on the BINNED rows (exact) and state the raw tolerance; `explained_by_others` uses `lstsq` or a 1e-6 ridge, never `inv`, capped at 1 |
| T33 | A target encoding fitted in sample flatters noise | Ordering a categorical's levels by their shrunk target rate on the same rows made a null 20–50-level code read 0.53–0.57 at ~190 events per period (shrinkage never reorders equal-sized levels, so it removes none of the optimism); a fixed best-order margin of 0.03 marked 42% of null numerics `non_monotone` at 500 events, because ordering ten groups by their own rates gains about 2 SE on noise. On a panel the same clients sit in every period with persistent labels: an encoding fitted on the other periods still read 0.57, and a window SE counted in rows marked a null numeric 12–18% of the time, and the cross-fitted value spreads about 1.4× its SE. Measured 2026-11-03 and 2026-11-04 | The level encoding is cross-fitted by client fold (each fold's levels ordered by the other folds' clients, pairs inside a fold only); the best-order margin is max(0.03, 4 SE) with every window SE on effective clients (Kish, the per-task `client_support`) |
| T34 | A collected frame's row order | `toPandas()` after joins and shuffles returns rows in no guaranteed order, so a positional seeded sample (`DataFrame.sample(n, random_state=0)`, the association's 50,000-row cap) can pick other rows on a rerun of the same data, and a FLAML fit on such a frame need not repeat. Found by the ML audit of M2.2 major step 2, 2026-11-04 (not measured: the unit preset is below the cap) | `collect_frame` sorts every collected frame by the keys in Spark (`orderBy("unit_id", "period")` before `toPandas()`, so pandas holds no second copy at the peak), so a seed alone fixes a sample (`CLAUDE.md` §4.10) |
| T35 | A "rare cell" read on quantile bins | Every bin of a numeric cut into `eda.bins` = 100 quantile bins holds about 1% of the rows by construction, so a rule "a cell below 1% of the window's rows whose rate is 5× the rest's" read every bin as rare and flagged the top bin of 51 legitimate monotone numerics on the canonical data (balances, income: 13–46% against 2.5%), while it missed the process-leak trap whose leaking value holds 1.34%. Found by measuring the build's first `rare_value_leak` on the 100k artifacts, 2026-11-06 | Rarity is judged against a dominant value, as the approved design had it: one filled value on at least 90% of the filled rows, the other values pooled, their rate against the dominant value's (Cohen's h since 2026-11-09); a rule on a binned statistic is measured on the real artifacts before it ships |
| T36 | A background test run that hangs for hours | A background `pytest` whose Spark JVM died under memory pressure (the 8 GB Mac, with the EDS's Jupyter JVMs beside it) waited on the dead gateway without failing; nothing watched it, and 5 h 45 min passed before anyone looked (Feature Checks' build, 2026-11-07) | Every background Spark test or job runs under a deadline of about twice its expected time (macOS has no `timeout`: `perl -e 'alarm shift; exec @ARGV' <seconds> <command>`), and a run past its expected time is looked at, never waited on |
| T37 | A standard error read at the estimate collapses at the edges | Hanley–McNeil's SE of a concordance taken at its own value goes to its floor (0.005) as the value nears 0 or 1, so on a thin period (2 events) a chance 1.0 reads as precise: it dominated Cochran's Q (3–4% false `concordance_unstable` on a homogeneous feature in simulation) and passed as "significant" against a threshold. Found by the ML audit of Feature Checks' build, 2026-11-09, once support guards no longer kept thin periods out | A weight or a significance test uses the SE at the reference value on the observation's own support: the pooled value for a heterogeneity test, the threshold for "past the threshold", 0.5 for a flip; the SE at the estimate is for display only |
| T38 | FLAML imputes behind the caller's back | Given a DataFrame, FLAML 2.7 fills numeric nulls with the column median before any learner sees them (a `SimpleImputer` fitted on the whole frame, so before the cross-validation split), drops constant columns and moves category columns first. The search then judges median-filled data while the saved booster, called directly, scores raw nulls: up to 0.40 apart in probability on a 6,000-row check with 5% nulls. A numpy array is passed through untouched, which is why a check on arrays misses it. Found by the M2.3 research, 2026-11-11 | `skip_transform=True` on every FLAML fit, the target as 0/1; a test asserts that `automl.predict` equals the booster on the encoded frame (D-094) |
| T39 | A custom FLAML search space with no start runs no search | `custom_hp` replaces a hyperparameter's whole spec, FLAML's own start values (`init_value`, `low_cost_init_value`) included (`flaml/automl/state.py`: `search_space.update(custom_hp)`). When every hyperparameter of a learner is overridden, by ranges or constants, and none carries an `init_value`, FLAML 2.7 raises nothing and searches nothing: every trial fits the library's defaults with an empty configuration (`config: {}` in the log, one loss throughout), and the constants in the search space are not applied either (a monotone constraint passed that way was broken on 175 of 200 rows). With only some overridden, the ones without a start begin wherever FLAML puts them (the tree count at its upper bound in the check). Found by a M2.3 design check, 2026-11-13 | Training passes a start with every ranged leaf: the default start or the config's `start`, clipped into the range (`init_value`, and `low_cost_init_value` for the size parameters). After each family's search it fails loud unless trial 1 equals the starts and, for a budget above one, the trials differ |
| T40 | Spark's Python workers are not the driver's Python | PySpark 3.4.3 starts a session's Python workers with `os.environ.get("PYSPARK_PYTHON", "python3")` (`pyspark/context.py`): `python3` from the PATH, not the driver's interpreter, and the Spark setting `spark.pyspark.python` is read only by `spark-submit`. Nothing showed it while every stage used Spark's built-ins; `mapInPandas` (scoring inside Spark) is the first code that runs in a worker, where a Jupyter kernel started outside the activated environment would import neither the framework nor a model library. Found when the bundle's Spark test was written, 2026-11-14 | For a local master the environment adapter sets `PYSPARK_PYTHON` to the driver's interpreter before the session is created, unless the variable is already set; a cluster's workers are the cluster's to configure. Inside the bank: unverified, with the model libraries on an executor (spike 5's trip) |
| T41 | The Mac sleeps under background agents | With the display off, macOS idle-sleeps within seconds while background subagents are still working, then wakes for a few seconds about every 16 minutes. In each wake every running subagent sends one request, and because a subagent's prompt cache lasts 5 minutes that request re-writes its whole context. Measured on 2026-11-16 from the session transcripts and `pmset -g log`: 248 such rewrites, about 11% of all spend at list price, about 65 agent-hours stalled, builders that showed 12 to 21 hours; on 10–14 November 59 of 62 stalls of 10–30 minutes had a sleep line inside. The 10 November rule that subagents run no Spark did not move it (23% of subagent spend before and after) | `.claude/hooks/keep_awake.sh` holds `caffeinate -i` for an hour after every tool call, the subagents' included; the lid stays open during a build, because a closed lid sleeps the Mac anyway. A subagent's command finishes within about four minutes, since a longer one re-writes its context too. `/efficiency` shows the rewrites. Reading `pmset -g log`: a `Wake  Requests` line is not a wake, only `Wake from` and `DarkWake from` lines are |
| T42 | FLAML shuffles each fold's training rows | Given a custom splitter, FLAML 2.7.0 permutes every fold's training indices before the fit unless the splitter object has an attribute `shuffle` that is false (`flaml/automl/task/generic_task.py`: `shuffle = getattr(kf, "shuffle", …)`, then `train_index = rng.permutation(train_index)`). The rows are the same, their order is not, and CatBoost depends on row order: the framework's own fold models gave a loss of 0.179268 where FLAML's trial reported 0.179686, so the fit no longer equalled the search's model. LightGBM and XGBoost did not move on the check's data. Found by the M2.3 library check, 2026-11-16 | Training's fold splitter sets `shuffle = False`; a test compares the indices FLAML hands a trial with the splitter's own; every run compares the search's best loss with the framework's fold models' mean loss over every dealing and fails loud on a difference under a trial budget (`check_judged_model`, T45) |
| T43 | The absolute error breaks monotone constraints | With a monotone constraint, LightGBM 4.6 refuses the `regression_l1` objective ("Cannot use monotone_constraints in regression_l1"), XGBoost 3.2's `reg:absoluteerror` fits without a word and breaks the constraint (34 to 383 of 7,800 swept steps went the wrong way, both growth policies), and only CatBoost's `MAE` held it. `huber` and `squared_error` held it in all four families. The likely cause, read from the libraries and not measured: for this loss both reset each leaf to the median of its rows' residuals after the tree is grown, outside the constraint's bounds. Found by the M2.3 library check, 2026-11-16 | The config refuses `training.objective: absolute_error` together with `training.monotone`, whatever the families (importance pruning fits LightGBM for every run), and points to `huber`; `check_monotone` on the reloaded booster stays as the backstop for every objective |
| T44 | An all-null column changes a table's parquet schema | pandas writes an object column whose values are all None, or a list column whose lists are all empty, as arrow type `null` or `list<null>`, so the same table has another schema when its data happen to fill that column (Training's `selection.represented_by` when no cluster drop happened; the sign-off table's and the per-run ledger's text and list columns). pandas reads them back; Spark 3.4's handling is unverified. Found by the M2.3 compatibility review, 2026-11-16 | Accepted until every stage's tables get typed schemas, with the 1.0 hardening (in `write_parquet`, for all stages at once); EDA's empty `edges` frame is typed already. A reader must not assume a column's arrow type from one run's file |
| T45 | A FLAML time budget cuts trees the log does not show | Under `time_budget`, FLAML 2.7.0 stops adding LightGBM's and XGBoost's trees at a per-fold deadline, while its log keeps the configured `n_estimators`: a trial is judged on fewer trees than its configuration names, so the configuration the framework refits is not the model the search judged. Read from FLAML 2.7.0's source by the M2.3 ML audit, 2026-11-16; not run | `training.time_budget_s` makes the run "reproducible to the recipe, not the model"; after the fold models Training compares their mean fold loss with the best trial's (`check_judged_model`): an error under a trial budget, a warning with both numbers under a time budget |
| T46 | FLAML refits the best trial on every row, whatever `retrain_full` says | With `eval_method="cv"` and `max_iter > 0`, FLAML 2.7.0 refits the best configuration on the whole frame at the end of the search (`retrain_final` is true), even with `retrain_full=False`. Found by the M2.3 search build, 2026-11-16 | Left on: one fit per family, about a quarter of one trial at five folds; Training never reads that model and refits through `FAMILIES` (D-140 (a)) |
| T47 | FLAML logs NaN for an undefined fold metric | When the metric is not defined on a validation fold (`roc_auc` or `ap` on a fold without a positive; NaN in scikit-learn 1.8), or a custom metric returns NaN or infinity, FLAML 2.7.0 logs that loss and searches on without raising; with every trial NaN its `best_config` is None. Found by the M2.3 library check, 2026-11-16 | `check_search` refuses any non-finite fold loss after each family's search; `metric_loss` refuses a non-finite loss in the framework's own fits |
| T48 | Spark's `greatest` and `least` skip nulls | A clip written as `least(greatest(col, lo), hi)` turns a null into a bound, since both functions ignore a null argument. Met in the single-feature baseline's score, where a null must stay the lowest | Guard the clip: `F.when(col.isNotNull(), F.least(F.greatest(col, lo), hi))`, so a null stays null and takes the lowest score afterwards (`evaluation/metrics/baselines.py`) |
| T49 | A package `__init__` that imports its run module makes import cycles | `evaluation/__init__.py` imports `run_evaluation`, so a module of another package that imports one constant from `evaluation` pulls the whole stage in (met between `reporting/card.py` and `evaluation`) | A constant shared across packages lives in the lower package (`statistics/`), which imports no stage |
| T50 | Metrics from binned scores need bins as fine as the decision | With top bins of 0.1% of the rows, average precision read up to 5% too low at a 1% base rate and up to 61% too low below it, and the calibration intercept drifted. Found by Evaluation's measurement on 1 to 2 million simulated rows at base rates from 0.05% to 5% | Binary's grid has 0.001% bins in the top 0.1%, cut by a second quantile pass over the top 1% (`statistics/score_cells.py::bin_quantiles`, `evaluation/metrics/cells.py::score_edges`). Measure a binned metric against its row-level value at the rarest rate in play |
| T51 | `No buffer space available` in an Arrow collect on the 8 GB laptop | Under memory pressure (sub-agents running `pytest`, or a collect right after the generator's process and a heavy session fixture) a `toPandas()` fails with `java.net.SocketException: No buffer space available (Write failed)` and pyarrow's `Invalid flatbuffers message`. The same collect passes when the test runs again (met in M2.3 under both conditions) | It is the machine, not the code: run Spark from the main thread while no agent runs `pytest`, and run the failed test again alone before looking for a code fault. A failure that repeats alone is a code fault |
| T52 | A module-level `F.col(...)` needs a live SparkContext | In PySpark 3.4.3 building a `Column` at import time (`KNOWN_TARGET = F.col("target").isNotNull()`) fails when no session exists, so importing the module without a session fails. Met in Evaluation's run module, found by the M2.3 audit, fixed 2026-11-23 | Keep such a constant as a SQL string (`KNOWN_TARGET = "target IS NOT NULL"` in `evaluation/run.py`, used as `frame.where(KNOWN_TARGET)`) or build the column inside a function |
| T53 | A comparison of two LightGBM fits is chance when `colsample_bytree` is below 1 | Two fits on frames with different columns draw different columns for every tree, so their loss difference is partly the draw: with a pure-noise candidate left out the loss rose, and importance pruning's undo check (dropped 2026-11-24) undid a drop that was right. Found by a real-data test written with the audit's fixes, 2026-11-23 | Never decide on the difference of two such fits. Drop and refit (`training/fitting/drop_refit.py`) compares fits at the kept `colsample_bytree`, so it only reports the rise beside the standard deviation of the folds' differences, and the view names a rise only when it is two such deviations above zero; at 0.6 on 20,000 rows the draw alone moved the loss as much as dropping a pure-noise column (the ML audit of 2026-11-24; not measured at bank size) |
| T54 | A noise-column yardstick needs enough splits for every column | Importance pruning keeps the features that beat the best of five noise columns. A model of the search's start size (50 trees of 4 leaves) on a wide frame cannot split every column: no noise column gets a split, the threshold is 0 and every real feature without a split looks like noise and is dropped. On simulated frames with 1,000 or more events this was the usual case. Found by the M2.3 audit, fixed 2026-11-23 | Size the pruning model to the frame, about ten offers per column (`_pruning_configuration`: 4 leaves, ⌈10 · P / 3⌉ trees, three columns a tree), and read a best noise share of 0 as "nothing was compared": the draw counts as a hit for every feature and the run warns ([training](../components/training.md#selection)) |
| T55 | A local Spark session hangs when the laptop changes network | The driver and its block manager bind to the address of the network the laptop is on when the session starts. When the laptop moves to another network, a job that fetches a block from the driver's old address neither fails nor finishes: the test run stands still at 0% CPU, with `Block Transfer Retry` threads in `jstack` and a `SYN_SENT` connection to the old address in `lsof`. Met on 2026-11-24: a full suite stood still at 946 of 1,363 tests | Start a long local run with `SPARK_LOCAL_IP=127.0.0.1`, which binds the driver to loopback; a notebook kernel takes the variable from the command that starts it. A run that already stands still is killed and the tests it never reached are rerun |
| T56 | Repeated draws on the same rows are not independent trials | Importance pruning's hit count (a feature beats the best noise column in at least 5 of 10 draws, as the bar then was; 7 since 2026-12-10) was given an error rate from the binomial: 1.5% of columns unrelated to the target kept. The draws change the noise and the tree seed, not the column or the target, so a column that fits the target a little by chance wins most of its draws: measured, about 11% are kept, 28% of those constant per client, and nearly every one that had cleared the floor on the same rows. Found by the ML audit of 2026-12-09 | Repeats on the same data take the seed out of a verdict; they do not multiply error rates. State an error rate only by construction (one draw against m noise columns: 1 in m + 1) or from a simulation, and expect a second rule on the same rows to pass what the first passed by chance: only unseen rows tell ([training](../components/training.md#selection)) |
| T57 | A hook reads the transcript before its response is stored | A `PostToolUse` hook can run before the transcript holds the response whose tool call triggered it: in 9 of 38 recorded gauge lines the hook still saw the request before (measured 2026-12-10, up to 0.4 s behind). A rule keyed on "the last response's calls" then silences a whole batch or lets every call speak. | Take what concerns the hook's own call from the hook input (`tool_name`, `tool_input`), and dedupe with an exclusive-create stamp file per `message.id`, never by the call's position in the response (`.claude/hooks/compact_gate.py`). |
| T58 | `os.cpu_count()` is the machine's cores, not the run's | On Python 3.11 `os.cpu_count()` counts every core of the host and ignores a container's CPU limit and the process's affinity. Training set every model library's thread count from it, so on a shared node or in a container each fit would ask for more threads than the run is given. Found by the M2.3 audit, 2026-11-22 | The thread count is an environment fact: `threads` in the environment file, set to the cores the run has on a shared node or in a container; null falls back to `os.cpu_count()`, and `training.json` records the count used ([environment](../components/environment.md)) |
| T59 | A temporary file named by process id is unique on one host only | Temporary siblings of a stage folder or ledger were named by process id, so two hosts writing beside one folder on a shared filesystem (HDFS, a cluster) can pick the same name. Found by the M2.3 audit, 2026-11-22 | Name every temporary sibling with a random token (`secrets.token_hex`, `artifacts.py`), never with a process id |
| T25 | Quantile bins that collapse into one bucket | `pd.qcut(..., duplicates="drop")` on a zero-inflated or discrete column puts most quantile edges on one value and leaves one bucket for everything else; fixed-width `pd.cut` on a skewed column puts nearly every row into the first bucket. Seen in EDA plot code (the EDS, 2026-11-03), before the counts table was built | The edges rule: values holding at least `1 / bins` of the rows (mass points) are singleton bins and the quantile edges are taken over the remaining values; charts merge cells by cumulative row share, never by equal width; a test asserts the bin count on constructed columns and on every synthetic numeric (`docs/components/eda.md`, D-135) |

## Statistical lessons

- **Mutual information is useless at very low prevalence.** At 0.04–0.2% positives, the kNN MI
  estimator returned near-identical values across different targets and took 30–40 min.
  Rank features with univariate AUC (base-rate agnostic) and read direction from target-rate
  deciles. Don't compute MI on downsampled data: it silently changes the joint distribution.
- **Univariate AUC floor.** Direction-agnostic AUC < ~0.515 is a drop candidate. Treat this mainly
  as a speed lever (more FLAML trials per budget). Its standard error is the
  Hanley–McNeil formula in positive events (distinct converting clients, not rows, D-082). At
  the null it is `1 / sqrt(12 · events)`, about `0.29 / sqrt(events)`: a simulation at 800 events
  measured 0.0105. The crunch's `0.5 / sqrt(events)` rule overstated it 1.7 times, so the 0.515
  floor sits about 1.5 SE above 0.5 at 800 events.
- **Downsampling.** Keep all positives; the negative:positive ratio is mostly a compute lever that
  barely moves ranking. The positive *count* is the real ceiling (e.g. ~800 for a 0.04% product
  is low-confidence at any ratio). Set the ratio per use case. Stratified negative sampling is the
  upgrade if negatives prove heterogeneous.
- **Calibration (`prior_shift`).** A log-odds offset `logit(true_rate) − logit(sampled_rate)`.
  Apply it only after downsampling. Rank metrics are unchanged. It does **not** fix a model that is
  miscalibrated in itself — check the reliability curve.
- **Contract checks before downsampling.** A base-rate floor produced false alarms on legitimately
  rare products. The real "degenerate target" guard is `nunique > 1`; the band only catches
  implausible *high* rates.
- **The event offset under a forward-window label is flat by construction.** Under
  `flag_goes_up` a unit converting in period m is positive at m−1 … m−w, one row at every offset
  1 … w (an amount under `forward_sum` alike), so the offset's distribution is flat except at
  the source's edges and gaps. When the events happen is the view that carries information:
  Target Factory reports the occurrences per period (`docs/components/target_factory.md`).
- **PR-AUC is not comparable across products.** Its floor is the base rate. Compare products on
  ROC-AUC and top-k lift.
- **Pooled AUC is inflated.** 0.85–0.95 on a heterogeneous base is not within-segment skill. Report
  segment-stratified metrics.
- **Single training month** bakes in that month's seasonality. Phase 2 trains on an observation
  window (D-030; `docs/components/dataset.md`); the model card records the window and per-period
  base rates.
- **Importance.** Permutation importance splits credit across correlated features. Native
  importance doesn't align with raw-string categoricals (FLAML encodes them internally). SHAP via
  `PermutationExplainer` works for any model but is slow — sample it. Per-level categorical tables
  are the reliable categorical view.
- **A range across periods flags noise.** At 50 events per period a concordance's null SE is
  about 0.04, so six periods show a range near 0.10 from noise alone. A range rule flags exactly
  where the data is thinnest; stability is a test weighted by 1/SE² (Cochran's Q) with a floor on
  the relative range.
- **A forward-against-backward label check separates nothing on acquisition targets.** On the
  eligible rows (non-holders) the backward label is almost always 0. With holders included, a
  legitimate holding feature and its shifted twin both predict the past event perfectly. The
  signal worth a flag is a jump at the boundary, which the lagged concordance measures.
- **The crunch's statistics, beyond T10–T16.** Every statistic ran after median imputation, so
  missingness leaked into the signal. Its PSI dropped nulls first, so a missingness shift was
  invisible. VIF silently dropped constant columns, which hid T11. Signal persistence used the
  OOT month's labels for a feature decision. The univariate AUC was implemented twice. Every
  threshold was a literal in code or a notebook. Phase 2's answers: a null is a bin of its own
  (D-029 (c)), `CLAUDE.md` §4.4, one statistics package, every threshold a config leaf.
- **FLAML search.** It is time-budgeted and cost-frugal. With large data, the cheapest improving
  learner (LightGBM) eats the budget. For a fair comparison, run learners in isolation or raise the
  budget. `sample=True` means early trials run on subsamples (measured, `environment.md`). The framework searches
  one family at a time on a trial budget, always cross-validates on its own folds and keeps `sample` off
  (D-106, D-140).

## Design lessons (kept for Phase 2)

- **Two feature views of one config.** Exploration reads the candidates; the model reads the
  survivors (candidates − exclusions). One file, and excluded features stay inspectable. Phase 2
  keeps the candidates and the rules in the config, records people's keep / exclude decisions as
  audit-log entries the run replays (D-125), and adds the feature ledger as the per-feature view.
- **EDA has to earn its place first.** In the crunch, EDA gave so little insight (and its charts
  showed nothing at low prevalence) that the notebooks were run in reverse order, checks first.
  Phase 2 keeps EDA first but changes its content, and draws clear lines: EDA understands, Feature
  Checks gates, Training selects (D-028).
- **Config-driven top-k metrics:** percentile slices plus absolute-count slices (a count larger than
  the population is skipped). Full-population stats are always reported.
- **The config saved with every run + hashes** (config hash, feature signature, model content hash)
  made every score traceable; Phase 2 saves the resolved config (D-125). The manifest linked
  scoring batches to the exact models; verify the hash before reproducing.
- **Per-use-case run pinning** as a dict `{use_case: run_id}`, never a positional list.
- **Reinference** from registered models + manifest (a new month or table with the same schema)
  worked without the local scratch runs. This is the value of a registry tier.
- **Promote-on-inference was a crunch shortcut.** Phase 2 separates promotion from inference.
- **The model card holds structured facts only** (calibration, downsampling, selected model,
  `best_config`) — no hardcoded prose caveats.
- **Notebooks as interface worked.** One notebook per stage; switch the product and rerun. Phase 2
  makes them guided (instructions on what to look at and decide) and lets users copy them to explore
  (D-039).

## Build-process lessons (Stages 2 and 3)

- **Measure the load-bearing facts before the build.** A facts spike on the pinned versions
  settled the counts design before any module was written: one explode pass over every numeric
  runs 4.5 times faster than a per-feature loop, `Bucketizer` keeps a null and a NaN in different
  buckets, the table concordance equals its row oracle. Its outcomes are T26–T32.
- **Fable on every piece spends the allowance in one step.** Major step 1 ran Fable on the main
  thread, two builders and three audits: about 40% of the output tokens and most of the weekly
  allowance. What worked after: the main thread and the builders on Opus or Sonnet, `xhigh` only
  on the two pieces where a wrong answer costs most, and Fable for one whole-stage ML audit at the
  end, where its audits had earned their cost (D-072 (l)).
- **Fold the reviews.** Major step 1 ran 15 reviews and seven fix rounds. One combined review per
  minor step (the code reviewer briefed with the silent-failure and compatibility lenses where
  they apply), the ML audit once per major step and one fix round per major step found as much.
- **A review guide lists code, not tests.** The EDS reads code. A guide names at most two tests
  per major step, marked "read this test" (M2.2: the hold-out test and the trap acceptance
  test), and lists the notebooks' guide cells as code to read.
- **Tests that read the shipped examples break when someone tries a setting.** Trying a filter
  and three key features in an example config failed six tests. The tests now read frozen
  copies in `tests/conf/`, and one cheap test loads every example in `conf/base/`.
- **A stale-file scan walks the gitignored folders too.** A 120 MB model input that nothing read
  sat in `data/` for two weeks because the scan covered tracked files only.
- **A sub-agent stopped by the usage limit keeps its work.** Resume it by message after the
  reset rather than start a new one. A review agent inherits the main thread's model unless one
  is named, so name it in the brief.
- **A test that asserts "nothing left behind" must first reach the point where something could
  be left.** The staged-scores test looked in a folder that never existed, so it passed whatever
  the code did; make the code get as far as the write, then assert.
- **Only the full run with the slow tests puts every session fixture in one process.** The four
  slow family tests passed alone and failed in the full run: they shared a data root with a
  session fixture whose EDA had read the model input, and Training refuses artifacts read from
  other data. File order had hidden it. Tests that read one data definition from different
  sources get a data root each, and the full run includes the slow tests once per major step.
- **A template comment is test input.** A comment in `TEMPLATE.yml` written as a placeholder
  (`<name>`) fails the filled-template test, so whoever edits the template runs
  `tests/test_config_schema.py`.
- **Simplifications the codebase review tried and dropped** (2026-11-10), so nobody retries them:
  fitting a categorical's fold encodings once per feature (needs a parameter with no caller); one
  dotted-path walk shared by `levels.py` and `replay.py` (an import cycle); a refusal on the
  look-ahead buffer (it could never fire); persisting the joined panel (measured: slower).
- **A stage's working notes close with the stage.** Each answer is recorded verbatim before the
  chat is compacted, and the record is deleted when the EDS closes the stage. The docs must then
  stand without the Q-numbers they cite (`CLAUDE.md` §8, References); the questions worth keeping
  go to a stage FAQ (`docs/guides/eda_fc_faq.md`).

## Legacy map (where to look)

| Concern | Legacy file(s) |
|---|---|
| Config schema, validation, two feature views | `configs/_schema.py`, `configs/_TEMPLATE.yaml` |
| Rollups / target building (now Target Factory) | `src/rollups.py`, `notebooks/Data_Creation.ipynb` |
| Spark IO, labelled frames, downsampling (now the dataset component) | `src/io.py`, `src/dataset.py` |
| Contract checks, leakage screen | `src/contract.py`, `src/leakage.py` |
| EDA / feature statistics / plots | `src/feature_stats.py`, `src/plots.py`, `notebooks/EDA.ipynb` |
| Training orchestration | `src/run.py` |
| Calibration | `src/calibration.py` |
| OOT metrics | `src/evaluate.py` |
| Importance and analysis suite | `src/importance.py`, `src/analysis.py` |
| Model card | `src/card.py` |
| Inference, promotion, manifest, HDFS transport | `src/inference.py`, `notebooks/Inference.ipynb` |
| Compat shim | `src/_compat.py` |
| Offline smoke test (stub-based) | `tests/smoke_test.py` |
