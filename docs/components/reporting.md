# Reporting and model card
**Status:** built, tested; the theme file not built; 2026-12-22 · **Legacy:** `src/card.py`, `src/analysis.py` plotting helpers
**Related:** [EDA](eda.md) · [feature checks](feature_checks.md) · [evaluation](evaluation.md) (the
tables behind the model results report) · [training](training.md) (the sign-off and search views) ·
[model bundle](model_bundle.md) (the run folder the card reads) · [lifecycle](lifecycle.md) (the
registered card) · [monitoring](monitoring.md) · [config](config.md) (`evaluation.skip_views`) ·
[audit log](audit_log.md) (the decisions a report shows) · [environment](environment.md) (theme) ·
D-012, D-020, D-031, D-032, D-035, D-036, D-083, D-135, D-136, D-137, D-141, D-142

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
One shared renderer turns a stage's results into a **self-contained HTML report** that opens offline
inside the bank: pandas Styler tables and plotly charts, plotly.js embedded once per file. Four
outputs use it or its parts:
- **EDA report,** written by EDA;
- **Feature Checks report,** written by Feature Checks;
- **model results report,** written by Evaluation;
- **model card,** written by Evaluation as `model_card.json` (every fact) and `model_card_page.html`
  (one A4 page), and rendered again by `register` for the registered version.

Every report has the same four parts, **summary → core → extended → appendix** (D-036). Its views are
the objects the notebook displays (`StageResult.views`).

## Level 2: How it fits together

### The renderer and what a stage hands it
1. A stage computes its tables, then builds its **views**: Styler tables and plotly figures made with
   the shared charts and blocks.
2. It groups the views into sections under the four parts and calls `render_report`, which returns one
   HTML page: a table of contents, an anchor per section, plotly.js once, the theme's CSS.
3. It writes the page with its other artifacts in one `write_stage` call, so a report never stands
   beside tables of another run, and a render error leaves the previous run's folder.
4. It returns a `StageResult` whose `views` are the same tables and figures, so a notebook shows what
   the report shows and never assembles a report.

### Who owns what
- **This doc:** the renderer, the chart rules, the shared charts and blocks, the views of the model
  results report and the model card.
- **The stage's doc:** its report's views ([EDA](eda.md#the-views), [feature
  checks](feature_checks.md#the-report)), and how each number is computed.

### The model results report and the model card
- **The report** is a list of fifteen views, one row each in Evaluation's `VIEWS` table. A view the
  task cannot produce reads "Not available: reason."; every view but the summary can be left out
  (`evaluation.skip_views`).
- **It renders again** from the run folder, without Spark: from Evaluation's tables and the four of
  Training's it draws.
- **The card** is generated facts, no free text: `build_card` reads the run folder, Evaluation's tables
  and the resolved config. The one page is rendered from the card's record alone.
- **No run number** appears in the report's title, Training's views or the card: they name the model by
  its short hash and the day it was trained, since run numbers are counted per workspace.

### How it is checked
The tests build every chart from a constructed table and render each report from stored tables. By eye
only: how the page looks, and whether the one-page card prints on one sheet.

## Level 3: Details

### Requirements and design constraints
1. **Self-contained HTML:** no CDN and no external link (`CLAUDE.md` §5). plotly.js is about 4.8 MB of
   each report; the size is not optimised in Phase 2 (D-036).
2. **Every report has the same structure:**
   1. **Summary,** one page for business and governance readers: the choices with their alternatives
      (`CHOICES`; when to move to one is the config template's to explain, D-032), the headline
      numbers, the how-to-read notes and the numbered warnings.
   2. **Core** views.
   3. **Extended** views.
   4. **Appendix:** the resolved config, the audit log's decisions, the timings and the stage's own
      housekeeping. The origin of each entry-written value is not in the report, nor in the stage's
      saved `resolved_config.yml`, but in the header of the file that
      `resolve_config(cfg, env, save_to=path)` writes ([audit log](audit_log.md)).
3. **Not available, never missing:** a view declared incompatible up front reads "Not available:
   reason." (D-035); it is never wrapped in try/except (T17).
4. **The model card is generated facts only,** with a versioned schema (`CLAUDE.md` §2), shaped so that a
   later generator can map it onto the internal model documentation standard.
5. **Every figure is pre-aggregated.** No row-level chart and no raw arrays in the HTML; the statistics
   behind a chart use the whole population (D-135). **Four named exceptions** draw clients from the
   explanation sample:
   - the beeswarm and the dependence scatter: at most 1,500 seeded clients per feature;
   - the waterfall: one client per chart, three charts;
   - the ICE lines: 50 sample rows, each over a grid of about 20 points.

   Any other row-level chart would be a new named exception, on a seeded sample of at most 10,000 rows
   that its caption states.
6. **No cap on figures.**
7. **Reports regenerate from the resolved config** and the stage's artifacts, never from a notebook
   (D-039). Decisions are read from the audit log when the report is written, never stored.
8. **How-to-read notes,** short paragraphs in every report, in the summary except for the model results
   report, whose appendix opens with them. EDA's five:
   - **concordance:** how well a feature orders clients by the target, 0.5 no better than chance and 1
     a perfect ordering, whichever way round; for a yes/no target the AUC of that feature alone;
     numerics are read on `eda.bins` quantile bins, and pairs inside one bin count half;
   - **lift:** a group's rate (or mean) divided by the snapshot's base, 1 the base;
   - **intervals:** 95%, Wilson for a rate, Student t for a mean;
   - **grey:** too little support, still shown; read the interval, not the point;
   - **null:** the clients without a value, their own bar or level, always last.
9. **Task-agnostic views:** what a group shows (a rate or a mean, its interval, its axis) comes from the
   per-task spec (D-050).

### The EDA report
`eda/report.html`; its views: [EDA](eda.md#the-views).

### The Feature Checks report
`feature_checks/report.html`; its views: [feature checks](feature_checks.md#the-report). It proposes no
decision for a flag, only the calls that record one.

### The model results report
`evaluation/report.html`, titled `Evaluation: <use case> on <entity>, model <short hash> trained <day>`.
How each number is computed is [evaluation](evaluation.md)'s; "the list" below is the decision's list
or the first configured slice ([slices](evaluation.md#slices)).
- **Every metric shows test and validation** (D-083), each cell as `value (low to high)`. A value the
  data leave undefined reads `undefined`; one whose metric was undefined in a bootstrap replicate
  reads `value (no interval)`.
- **Metric names** are spelled out in the baselines table and the metrics view (`ap` as average
  precision), where a regression's `deviance` is shown under its loss's name. The headline numbers
  and the one-page card show the short names; the stored tables keep the keys.
- **A view in `evaluation.skip_views`** leaves the page; in `StageResult.views` it reads "Not shown:
  evaluation.skip_views names this view."

| # | Name | What it shows | Regression |
|---|---|---|---|
| 1 | `summary` | the model and what it was scored on; the headline per part; the choices; the model beside each baseline; the limits of these numbers; the warnings | the concordance for AUC |
| 2 | `metrics` | the headline metric per period as a chart, then every metric per part and period: test's periods, validation on all of its clients, validation on its test-split clients only (not charted), test pooled, the periods' mean | the regression metrics |
| 3 | `curves` | ROC and precision–recall, one line per part, after a line on how the ROC differs from the capture curve | not available |
| 4 | `capture` | the capture curve, then two tables, "Declared slices" and "Other depths": capture, rate and lift of each list, cut inside each period | capture of the amount; the mean for the rate |
| 5 | `reliability` | the score against the observed rate in 10 groups of the score, with the calibration metrics per part and a note on a part under 200 events | 20 groups of the prediction |
| 6 | `score_distribution` | per class, its share in a score bin over the bin's share of all rows, against the score's percentile | not available |
| 7 | `strata` | per stratum level the support, AUC and observed to expected, then its share of the population, its share of the list and the capture inside it | RMSE, MAE, predicted to observed |
| 8 | `importance` | "Importance, three ways", below | the same |
| 9 | `beeswarm` | the 15 largest features' contributions, one point per sampled client | the same |
| 10 | `effects` | every effect feature's mean contribution per EDA group beside EDA's lift, below | the same |
| 11 | `waterfalls` | three clients on one x scale: the highest score, the one at the list's cut, a typical one; opens with how to read a bar under the model's link | the same |
| 12 | `sign_off` | Training's [sign-off view](training.md#the-sign-off-view), train-only: the final, held and excluded features and the wrong-sign warnings | the same |
| 13 | `search` | the best fold metric so far against seconds per family, the search per family, Training's seconds per step | the same |
| 14 | `thresholds` | the list at the score threshold that first reaches each capture depth; it takes everyone above one threshold over the whole part, so its numbers differ from view 4's | not available |
| 15 | `pdp_ice` | partial dependence and ICE of every effect feature | the same |

**The baselines table** (view 1) has one row per scorer:
- the first columns, `train (out-of-fold) <metric>`, are filled on the model's row only, by the rule of
  [the one-page card](#the-one-page-card);
- a baseline with nulls is followed by the row `model on <form> rows`, the model on the same rows;
- a cell a scorer cannot fill reads its reason. Nothing reads "passed" or "failed".

**Importance** (view 8):
- the contribution shares of the 15 largest features, test beside train out of fold;
- "Loss when a feature is shuffled or dropped", for the 20 redundancy clusters with the largest test
  share, each rise a share of the model's own loss with ± one standard deviation:
  - **shuffled**, on test: what the model as fitted relies on. It is measurable when the mean is above
    two standard deviations;
  - **dropped and refitted**, Training's folds: an upper bound on what the other features cannot
    replace. It is measurable when the mean is above t(0.95, K − 1) · SD / √K over the K folds;
- a line naming the features whose rise is measurable when dropped and refitted ("The others cannot
  replace") and, of the rest, those without a measurable loss when shuffled. The refit shows only
  large rises, so no feature is called replaceable;
- the table behind the chart; a kind that is not available gives its reason.

**Effects** (view 10):
- the features that run against EDA's lift come first, or one line says that none does; the rest follow
  under "The other effect features";
- each is headed "agrees with EDA on X% of the rows in the groups compared, opposes on Y%", or "not
  compared" ([the rule](evaluation.md#the-explanation-tables));
- a feature without EDA's lift is drawn as its contribution against its value, with the reason.

**Appendix:** how to read (the five notes on the numbers, then six on the explanations, so no view
repeats a definition), the resolved config, the audit log, the collected frames, the timings. The limits
are worded in [evaluation](evaluation.md#what-the-report-states), the warnings in each stage's doc
([evaluation](evaluation.md#evaluations-warnings), [training](training.md#trainings-warnings)).

### The model card
`evaluation/records/card.py::build_card(read, tables, meta, resolved)` builds it with the rest of
`evaluation/`. It opens with `schema_version` 4 (`CARD_SCHEMA_VERSION`), then the sections in
`CARD_SECTIONS` order.
- **What it copies is declared** in `records/card.py` (the `CARD_…` constants), so a new column of a
  stage cannot enter the card unannounced. A missing value is JSON `null`; an infinite one fails.
- **It refuses** an Evaluation of another run, model or config than the one given; a missing key or
  table; a final list in Training's sign-off table that is not the bundle's; a warning that is no
  record. What makes a run folder readable is checked when it is opened ([model
  bundle](model_bundle.md)).
- **Its shape follows the config schema:** `intended_use`, `data.split` and `performance.intervals` hold
  config sections as they are, so a change to those is a card schema change.

| Section | What it holds |
|---|---|
| `details` | the use case with `product` and `activity`, the domain, entity and task; the family; the library and framework versions; the hashes; the EDA and Feature Checks runs; the dates; the model key (null until registered) |
| `intended_use` | the decision, the slices, the population (each eligibility step), the target and its window, what the score estimates and is conditional on |
| `data` | the logical sources, the window, the validation period, the rows and events per part and period, the split, the sampling, the train folds |
| `features` | the final list with its contribution shares and directions; the held with their flags; the excluded with entry and reason; the kept with their flags, as the run itself was trained |
| `training` | the path, each family's search, the train-side metrics, the recipe, the calibration and the methods compared, what the run reproduces to |
| `performance` | the headline's names, the interval settings, every metric row, the baselines (with `unavailable` and `share_left_out`), the configured slices per part |
| `considerations` | `{stage, code, text, values}` per warning of Evaluation, then of Training, then `validation_period_moved` when earlier evaluations scored another validation period |
| `sign_off`, `lifecycle` | empty in a run folder; `register` fills them, with the model key, in the version's copy ([lifecycle](lifecycle.md)) |

### The one-page card
`render_card_page(card)` renders a `model_card.json` as one short page for an A4 sheet: tables and
text, no chart, no script. It refuses a card of another `schema_version`. In a run folder's card the
version and the registration read "not registered", and the sign-off "The sign-off and the lifecycle
are filled on the registered copy."; an unset `product` or `activity` reads "not set". Its blocks,
in `PAGE_HEADINGS` order:
1. **Header:** the use case, product, activity, entity, version, family, the day trained and the day
   registered with by whom.
2. **What it predicts:** the target and its window, what the score estimates and is conditional on, who
   is scored.
3. **Data:** the observation window and the validation period; rows and events of train (as fitted, after
   any sampling), test and validation.
4. **Performance:** the headline metrics per scorer on train, test and validation, then up to four
   configured slices (`PAGE_SLICES`) with capture, rate and lift.
   - **Train** is Training's out-of-fold number, on the model's row only and without an interval
     (`train_out_of_fold`); the caption calls it optimistic. When the train split was
     sampled, a declared metric other than the task's order metric reads "not available", since its
     value is at the sampled rate. An in-sample number is never shown as train.
5. **Features:** how many are final, held and excluded, and the eight final ones with the largest
   out-of-fold share (`PAGE_FEATURES`).
6. **To know:** the first five considerations (`PAGE_WARNINGS`); who signed off, when and why; and each
   final feature the log excluded or held between training and the sign-off
   (`describe_later_decision`). A list cut short ends in "N more in model_card.json."
7. **Footer:** the model, config and data-definition hashes in full, and the framework versions that
   trained the model and wrote the card.

### The renderer
- **A section** is `(heading, blocks)`; a block is a Styler, a plotly figure, an HTML string or a nested
  `(heading, blocks)`. Anything else fails, naming its type.
- **Reproducible byte for byte:** every table and figure takes its id from one counter.
- **Numbers read by their column's name** (`formats.format_of`), so a column reads the same in every
  report: thousands separators from 1,000, four significant digits below, never scientific notation; a
  p-value or a finding's value below 0.0001 reads "< 0.0001".
- **The headline** takes its formats from the caller, and a number without one fails.
- **No WebGL** (browsers allow 8–16 contexts per page) and no static images (the exporter needs a
  browser).
- **No templating:** strings, Styler and plotly.

### Chart rules (a living rule set: extend it whenever a chart is reviewed)
1. **Axes follow the data.** From zero (rates, means): `[min(0, 1.25 × the lowest), max(0,
   1.25 × the highest)]` over the plotted values, every estimate and the supported bars'
   interval ends (and a reference line), so a negative estimate (an amount target can be
   negative) and a supported interval's bottom stay in view, while an insufficient bar's
   interval may run past the axis. A line chart counts its values only up to twice its highest
   supported point (the 1.25 headroom comes on top), so a few grey points cannot flatten the
   lines and one far above runs off the top, its number in the table or pivot; when none is
   supported, every point and interval counts. An estimate's axis and hover take the task's `axis_format` (binary:
   percent); lift and concordance axes stay plain. A statistic around a reference (a
   concordance around 0.5) uses the data's span (`from_zero=False`). A reliability chart takes one
   range on both axes, from zero to 1.25 × its highest predicted or observed value, the diagonal
   clipped to it. Never use a fixed (0, 1) range at low prevalence (T16); the ROC and capture
   charts keep [0, 1] because they are read against the diagonal, not as rates.
2. **Where absolute rates are tiny, show lift vs base rate,** always with counts and intervals:
   Wilson intervals for rates, t-intervals for means.
3. **Grey out, never hide,** bins and cells with too little support, and say so: bins and levels
   below `MIN_BIN_SUPPORT = 20` in the deep dives, periods below `strata.min_events` in
   per-period lines. The interval is still drawn.
4. **Quantile groups** for numeric features, merged from the cells by cumulative row share
   (`merge_bins`: about `strata.max_levels` groups in a deep dive, 10 by default); a bin holding at least
   `1 / groups` of the rows (0 and the dominant value whenever they reach it) stays its own bar,
   never widened into a neighbour, so the count can exceed the target by such interior bars;
   never equal-width bins (T25). A group is labelled by its outer range (`[374, 419)`, `= 0`,
   `≥ 900`; the rules: [EDA](eda.md) "The counts table"); a numeric shown by level reads its
   values (`0`, `1`, `2`), not `= 0`. **Log axes** for heavy
   tails, never with a zero quartile or a zero bar on them (T30): offset, linear axis or a
   separate zero share.
5. **No chart whose bars are all near zero.** Switch to lift, a log axis or a table.
6. **One colour per target class, segment or model** across a whole report; comparisons overlay
   on shared axes. A stratum's lines and pivot columns follow its own level order (its "Target
   by stratum" rows, `null` last), so a level keeps its colour.
7. **The null bin is its own bar, labelled `null`,** in the null colour (a `null` line or box
   too); a level table lists `null` as a level. Nulls
   never vanish from a chart.
8. **Distributions are box plots from quartiles**, never raw points or raw histograms. The
   exceptions are requirement 5's: the beeswarm and the dependence scatter draw capped seeded
   clients. A score distribution is drawn per class as its ratio to chance (the class's share in
   a score bin over the bin's share of all rows) against the score's percentile, so a rare class
   reads on the same scale as a common one; unequal score bins would make raw shares step.
9. **Lines over an ordered category axis** (`grouped_lines`: periods, or a feature's groups)
   mark every category in the data's order, padded half a slot at both ends; the label-free
   periods show no label-based value. A curve over a share of rows (`x_numeric`) uses a linear
   [0, 1] axis shown as percentages, lines without markers; a reference line among the groups
   (the capture curve's `random`) is dashed and muted; a capture axis stops at 100%.
10. **Titles and axes:** a short centred title, every axis titled, the details in the caption,
    nothing clipped (automargin, bar text placed by plotly); two related charts share one figure
    of two panels (`side_by_side`).
11. **Chart first.** A view with a chart and a table puts the chart first and the table under it
    as the detail (the model results report's metrics per period and search, Training's views).
    The baselines and the sign-off keep the table first: there the table is the view.

### The model charts
`reporting/model_charts.py`, each from one of Evaluation's tables; none reads rows. A part keeps one
colour in every chart.
- **Precision–recall:** the y axis runs from zero to 1.25 × the highest precision among lists of at least
  0.5% of a part's rows, so the precision of the first few rows may run off the top.
- **Score distribution:** neighbouring bins are merged from the top until each holds 0.5% of the part's
  rows, when drawn only; the stored table keeps its bins.
- **ROC, capture:** the random order is a dashed diagonal, both axes [0, 1].

### The explanation charts
`reporting/explain_charts.py` draws the familiar SHAP-style charts in plotly from the libraries' own
contributions (D-141 (f)); the package imports no `shap`. They take `shap`'s colours (red raises,
blue lowers; blue to red for a low to a high value). A missing value reads `null`: a grey point in
the beeswarm, a strip of its own on the left of the dependence scatter, and in the waterfall the
label `feature = null` on a bar that keeps its red or blue. A DS who wants `shap`'s own pictures
builds a `shap.Explanation` from the stored contributions.
- **Importance bar:** the 15 largest shares and the rest as one bar, in the parts' colours, so no bar takes
  the red that means "raises the score".
- **Waterfall:** the nine largest contributions and the rest as one bar, on the margin's scale; several
  share one x scale through `waterfall_width`.
- **Effect chart:** two panels, the mean contribution per EDA group and EDA's lift. The numbers on the bars
  are the group's sample rows on the left and EDA's events on the right.
- **Partial dependence and ICE:** the y axis covers the partial dependence line and the 5th to 95th
  percentile of the ICE scores; the most extreme rows run off it.

### Theme
`THEME` (`reporting/theme.py`) is one neutral dict of colours and fonts. In-cell bars and lift colours are
translucent, so tables read on a light and on a dark notebook page; figures keep a white background. A
theme file is not available yet: a value in the environment file's `theme` is refused
([environment](environment.md)).

### Dependencies
plotly 7.1.0, which bundles plotly.js 4.1.1, and jinja2 3.1.6 for pandas Styler (D-012).

### Code map
`src/core_modelling/reporting/`, read in this order: `html.py`, one chart of `charts.py` against the chart
rules, `blocks.py`, `card.py`.
- `html.py`: `render_report`, and the parts of a page (`style_table`, `table_html`, `figure_html`,
  `paragraph`, `preformatted`).
- `blocks.py`: what every report shares: `CHOICES` and `choices_block`, `identity_values`, `headline`,
  `warnings_block`, `not_available`, `appendix`.
- `formats.py`: how a number reads; `theme.py`: `THEME`.
- `card.py`: the one-page card, the card's version and section order. The card's content is
  `evaluation/records/card.py`'s, the report's page `evaluation/views/report.py`'s.

The charts, and who draws them:

| Chart | What it draws | Used by |
|---|---|---|
| **`charts.py`** | the primitives, each with the chart rules applied | |
| `bar_with_intervals` | an estimate per level with its interval | EDA, `effect_chart` |
| `lift_chart` | lift per group with its interval, the reference at 1 | EDA, `effect_chart` |
| `box_from_quartiles` | a box per group from stored quartiles | EDA |
| `grouped_lines` | lines over periods, groups or a share of rows | EDA, Feature Checks, the model charts |
| `heatmap` | a square matrix of associations | EDA |
| `side_by_side` | two charts as one figure of two panels | EDA, `effect_chart` |
| **`model_charts.py`** | | |
| `metric_lines` | one metric per period and part | view 2 |
| `roc_chart`, `pr_chart` | the two curves per part | view 3 |
| `capture_chart` | capture against the list's depth | view 4 |
| `reliability_chart`, `predicted_vs_observed` | observed against predicted per group | view 5, per task |
| `score_distribution` | per class, its ratio to chance | view 6 |
| **`explain_charts.py`** | | |
| `importance_bar` | contribution shares, one or two parts | view 8, Training |
| `importance_losses` | the loss rise when shuffled, dropped and refitted | view 8 |
| `beeswarm` | contributions of sampled clients | view 9, Training |
| `effect_chart` | mean contribution beside EDA's lift | view 10 |
| `dependence` | contribution against the raw value | view 10 |
| `waterfall` | one client, from the base value to its margin | view 11 |
| `pdp_ice_chart` | partial dependence over its ICE lines | view 15 |
| **`training_views.py`** | | |
| `search_progress_chart`, `search_table` | the search over time and per family | view 13, Training |
| `selection_view`, `calibration_view` | the pruning and the calibration | Training |
| `signoff_view` | the final, held and excluded features | view 12, Training |

EDA's own charts, built on the primitives, are `eda/charts.py`.

### Interface
There is no public reporting function: the stages write the reports, notebooks display
`StageResult.views` (D-137), and EDA's exploration functions draw with the primitives
([EDA](eda.md#interface)).

### Lessons from the crunch
- T16: fixed chart ranges at low prevalence showed nothing (chart rules 1, 2 and 5).
- T17: SHAP failed across the estimators, so the explanation charts draw the libraries' own
  contributions.

## Open questions
- **Unverified inside the bank:** whether plotly renders in its JupyterLab, how fast a report opens there,
  and whether an opened report's charts run under "Trust HTML". A report opens in a browser; a
  notebook shows its path.
- **Unverified by a test:** whether the one-page card prints on one A4 sheet.
