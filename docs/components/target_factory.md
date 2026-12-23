# Target Factory
**Status:** built (2026-12-22) · **Legacy:** `src/rollups.py`, `notebooks/Data_Creation.ipynb` (crunch name: Data Creation)
**Related:** [config](config.md) (the target spec) · [dataset](dataset.md) (reading sources, the
frames, the model input) · [feature checks](feature_checks.md) (the leakage screen) ·
[monitoring](monitoring.md) (labels) · [run modes](run_modes.md) · D-020, D-021, D-029, D-050, D-054,
D-082, D-091, D-129, D-131, D-133 · OD-26

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Builds the target of every client and period from the client's later periods. It is the one piece of
data work the framework keeps, because target construction is where time leakage starts.

- **In:** the target source (`data.sources.targets`, or the spine when omitted), the target spec
  (`data.target`) and the forward window `w` (`time.target_window`, in periods).
- **Out:** a printed summary per period. The targets themselves go into the dataset, which joins
  them on unit and period, and into the model input when one is saved.
- **Two ways to a target:**
  - *built here:* `data.target.rule` names a rule and `column` the column it reads;
  - *upstream:* `rule` is null and `column` is the finished target.
- **The rules:** `flag_goes_up` and `flag_goes_down` (binary), `forward_sum` (regression).
- **Labels are never guessed:** a target is null unless all `w` later periods are there.

To run it: `run <config> --stages target_factory`, or the notebook `01_target_factory`.

## Level 2: How it fits together
**One run,** per config:
1. The target source is read with its keys and periods ([dataset](dataset.md#sources-and-joins-d-129)).
2. The target column is checked and read: it exists, a NaN becomes a null, its values suit the
   task, and it is cast to the task's type.
3. The periods are checked: every one the labels need is there.
4. The rule is built, lazily in Spark, or the upstream column is taken.
5. The summary is printed and returned. Nothing is written: `save_model_input` is a separate call,
   which `run` makes after the summaries ([run modes](run_modes.md)).

**What it hands on.** The targets cover every row of the target source, since the forward window
reads a client's later periods whatever their eligibility; the [dataset](dataset.md) selects the
eligible rows. The columns the target is built from (the *lineage*) are excluded from the candidates
(T12).

**Function structure in brief.** `target_factory.py` reads, checks and builds; the rules, the column
checks and the summaries per task are in `TASK_SPECS` (`tasks.py`, D-050); the period index is in
`periods.py`.

**How it is checked.** Against the synthetic oracle, and on hand-made sources for the window bounds,
gaps, leavers, nulls, NaN and the refusals: `tests/test_target_factory.py`, `test_sources.py`,
`test_traps.py`.

## Level 3: Details

### Requirements and design constraints
1. **One declarative spec** (D-129), for a saved and an in-memory target alike; its hash is recorded.
2. **Time separation (§4.1):** the window is `t+1 … t+w`, never `t` (T8). `w` comes from the config
   only (T13), and the steps are taken on the period index (T19), so one rule serves month, week
   and day data. An upstream target cannot be checked for this, only its tail (below).
3. **The target is null where the window is incomplete:** at the panel edge, where the client left
   inside it, and across a gap.
4. **Null values follow SQL semantics** (D-029): a null never counts as an event, and the target is
   null only when nothing can be compared. A source that codes a value as null (0 for a
   non-holder) fills it upstream.
5. **Who is in the population is eligibility's,** never the rule's: a holder at `t` gets a 0 from
   `flag_goes_up`, and a non-holders-only model filters them.
6. **The periods a source must hold:** under a rule, every period from the window's first to the
   last labelled period + `w`; for an upstream target, to the last labelled period only
   ([the time model](dataset.md#time-model)).
7. **Spark only.** `run` reads the target source twice, so a refused target is reported before
   anything is written.
8. **Custom targets are the sanctioned extension point** for a use case's own code.

By release 1.0 (M4, D-091): the count rule `count_goes_up`, the amount rules and the thresholds on
sums; builds per source and per period, which must keep today's guarantee that no period of an
earlier definition stays behind; and labels for scored periods, built from the model's frozen target
spec once their window has matured (D-054; with an upstream target, monitoring reads its column).

### The rules
| Rule | Task | Target |
|---|---|---|
| `flag_goes_up` | binary | 1 if some flag in the window exceeds the flag at `t`, else 0 |
| `flag_goes_down` | binary | 1 if some flag in the window is below the flag at `t`, else 0; a non-holder gets 0 |
| `forward_sum` | regression | the sum of the window's known values; null when none is known |

- A flag rule looks at every period of the window, not only its end, which would miss an event that
  reverses inside it. It is null when the flag at `t` or every forward flag is null.
- **Acquisition** is one target whether the client never held the product or churned. Build it from
  the flag, not a status column, so the lineage exclusion keeps the status's churned signal.
- **`flag_goes_down` counts 1 → 0 only.** Where closing a product removes the client's row, there is
  no label, so the source has to code the closed state as 0 upstream. The null share in the summary
  shows how often that happens.
- **A target already decided at `t`** (a loan closing, set by its maturity) is useless. Target
  Factory never looks at the candidates, so the leakage screen of Feature Checks flags the column
  that decides it, and a person decides (D-133, §4.6).

### Reading the target column
In this order, for a built and an upstream target alike:
1. The column exists. A key name in `data.target` is refused, naming the `source_<name>` to write.
2. **A NaN in a float column is no label, like a null.** The count is printed with a pointer
   upstream and kept as `nan_as_null` in the source's log.
3. The task's check: a flag is boolean or holds only 0, 1 and nulls; an amount is numeric.
4. The cast to the task's `target_type`: `int` for binary, `double` for regression.

A column with no known value at all fails: the dataset refuses a window period without a known
target, and an upstream target is refused without a known label in the last labelled period.

**An upstream target's tail.** A label over `t+1 … t+w` can be known up to `w` periods before the
source's end. What does not fit never stops the run. Each case is printed with the prefix
`warning:` and kept as `upstream_tail` in the join log; EDA's and Evaluation's warnings carry it,
and with Evaluation's the report and the model card:
- the last known label is later: immature labels were filled, or upstream's window is shorter
  (§4.1);
- it is earlier: the labels lag, or upstream's window is longer and training labels would reach
  into the validation period's (§4.2);
- the source ends before the last labelled period + `w`: a warning says that whether its labels had
  matured cannot be checked.

**Lineage** is `column` plus the config's optional `lineage` list. The list is not required for an
upstream target: a data scientist knows the data (D-029). An entry is matched ignoring case, and one
that names no column of the sources is refused, since it would exclude nothing.

### The summary
`TargetSummary(per_period, occurrences)`, before eligibility:
- **`per_period`:** one row per period and an `all` row. `rows`, `null_share` and
  `null_value_share` (the share of complete windows that held a null, unknown for an upstream
  target) cover every period of the source, in the `all` row too. `mean_target` and, for binary,
  `positive_rows` and `positive_events` (distinct units, D-082) stop at the window's last period,
  since a later label reaches into the validation period's outcomes; in the `all` row they are over
  the window's periods.
- **`occurrences`:** when the events happen, which shows a campaign or a data change that the target
  rate blurs over `w` periods.
  - Binary: `conversions` (0 → 1 against the unit's previous consecutive period) or `closures`
    (1 → 0), with `flag_rows`. The source's first period is null.
  - Regression: `total_amount` and `nonzero_rows`.
  - Null after the window's last period + `w`; `None` for an upstream target, whose column is the
    label and not the event.

### Code map
In reading order:
- `tasks.py`: `TASK_SPECS`, per task the rules, the column check, the type and the summaries.
- `target_factory.py`: `run_target_factory` prints the summary; `load_targets` gives the dataset the
  targets, both through one read of the source; `build_targets` applies the rule; `target_lineage`
  and `last_labelled_period` serve the dataset.
- `periods.py`: `PERIODS`, the index and the labels per `time.period`.
- `sources.py`: the keyed read and the period coverage ([dataset](dataset.md#code-map)).

### Interface
Public (D-024): `run_target_factory(cfg, env, spark) -> TargetSummary`. CLI: `run … --stages
target_factory`. Config: `data.target`, `data.sources.targets`, `time.target_window`
([config](config.md)).

### Lessons from the crunch
T8, T11, T12, T13, T19, T22 ([lessons](../context/lessons.md)).

## Open questions
- How a use case reads from the feature store, and how that work splits with its team (OD-26).
- A target source from another system may tag its periods differently (a load date, a first day
  meaning the previous period's end), which places the target a period late (§4.1). When the lineage
  column also exists in the spine, should Target Factory compare the two at lag 0 and ±1, and fail
  when a shifted lag agrees better?
