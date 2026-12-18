# M2.4 major steps 3 and 4, inference and the move: review guide
**Status:** both built, uncommitted, for the EDS's joint review (step 3 on 2026-12-16, step 4
on 2026-12-17). `__version__` is 0.7.0. On the EDS's word: the commit, `/bank-zip`, and the
stage's close.
**Related:** [the plan](plan.md) (§5 major steps 3 and 4) · [review 1](review_1.md) ·
[review 2](review_2.md) (taken as reviewed; kept for its "To try" list) ·
[getting started](../../docs/guides/getting_started.md) · [the move into the bank](../../docs/guides/bank_move.md) ·
[bank build FAQ](../../docs/guides/bank_build_faq.md) ·
[inference](../../docs/components/inference.md) ·
[lifecycle](../../docs/components/lifecycle.md) · D-142, D-143, D-144

One guide for the two steps, ordered along the path a use case takes. Every section uses the
same five parts, so a part can be reviewed whole (built, decisions, code, to try) or the guide
read top to bottom:

| Part | What it covers |
|---|---|
| A | Before a run: the environment check, a new use case, its eligibility and model input |
| B | A registered version: what these two steps changed in step 2's `register` and version store |
| C | The scoring call: the period's rows, the plan, the checks, the scores |
| D | The batch: publishing, reading scores back, reinference |
| E | The move: notebook 07, the two guides, the version number, the run-through |

Defaults A237 to A256 and questions Q884 to Q889 were taken in step 3, A257 to A263 and Q890
to Q898 in step 4; below they sit under their part.

## 0. After the review (2026-12-17)
The EDS reviewed this guide in two remark rounds; both are verbatim, with outcomes, at the end
of [answers.md](answers.md). The sections below describe the state that was reviewed. What the
fix round changed, by part (the "To try" walk of §7 holds, with the names below):

| Part | Changed after the review |
|---|---|
| A | `check_environment(env, spark, install=False)`, `check --install`, notebook 00's `INSTALL`: one `pip install` of every pin when a library is off its pin; a library brought to its pin fails its row until the kernel restarts (Q902). `init --entity` (Q896). `training.max_iter` is 60 at both levels (Q890). |
| B | The sign-off gate compares entry numbers only; a held feature's entry is the later of its latest flag and its latest `include` (Q893). A second `exclude` of an excluded feature is refused; `update_reason` / `decide --update-reason N` rewrites a person's reason in place (Q894, Q900). The one-page card has a train (out-of-fold) column, the configured slices and its considerations as sentences; a card written before is refused with "run Evaluation again" (Q903). |
| C | A call names its use cases; `infer` with none is refused before a session starts (Q889, Q901). "The plan" is "choosing the versions": `inference/choice.py`, `choose_versions`, `Chosen`, `print_choice`, printed `To score:` (Q905). The converted-categorical refusal is gone (Q884). |
| D | A batch id is `<call time UTC to the second>-<version>`, e.g. `20261217T010203Z-v001`; no random token, and nothing is built for two calls of one second: the same-second refusal of A253 is dropped (Q899). `from_batch` stays and takes a call's time or a batch id (Q904). A batch folder of the earlier form is refused by `read_scores`: remove a local `07_model_output` from before. |
| E | `bank_setup.md` is two guides, `getting_started.md` and `bank_move.md` (Q906). Notebook 07 displays the outcome and keeps scoring a batch again as an appendix. No local version label; the move is an as-is copy (Q897, Q898). Nothing for entities (Q895). |

After the EDS's third remarks (Q907 to Q910): the audit log can be tidied. `tidy_log(cfg, entity, env)`
(`decide --tidy`) saves the whole log as one file beside the folder and removes the stage-written
entries no longer needed (decisions and reverts always stay), each kept entry keeping its number; a registered version's `decisions.json`
holds the entries in force for its run. To read: `entries_in_force` in `config/replay.py` and
`tidy_log` in `runs.py`. The two guides were reworked too: `getting_started.md` §2 (two ways to
start a use case) and `bank_move.md` (what to change first; what to look at stage by stage).

## 1. What was built
**A. Before a run**
- **Notebook `00_environment_check`**, and two more rows in `check` on the root publishing goes
  to: what `register` and a fetch do, and what `infer` does (32 rows with a shared root).
- **Notebooks 01 to 06 run on a use case other than the example.** `init` sets the config, and
  every example value is a named top line marked "the shipped example's; set your own".
- **The eligibility screen** refuses more of what changes between runs, and comments.
- **Saving a shared model input** with one config alone is refused when it would drop another
  use case's target.
- **ANSI mode** is one of the framework's fixed Spark settings, off.

**B. A registered version**
- **Notebook `06_register`:** register, list, fetch, the one-page card.
- **The sign-off gate** no longer lets one order through (exclude, sign off, include, exclude
  again).
- **A version's record is bound to its verified content on open:** six keys, the entity and
  the observation window among them.
- **The scoring reference's matched share** is per period over the window.

**C. The scoring call**
- **One call** (`run_inference`, CLI `infer`): registered versions scored on one period for one
  entity and any number of use cases, one batch per use case under one batch id. A use case
  that fails leaves the others published and the call raising.
- **The period's rows** (`dataset/scoring_rows.py`): the eligible feature rows of one period,
  built by the same join, read-side and eligibility code as the modelling panel.
- **The plan** (`inference/plan.py`): which version of which use case, and every refusal
  before anything is scored.
- **The checks** (`inference/checks.py`): types converted where nothing is lost, the period's
  position against the model's window, the scores described and refused when not numbers or
  out of range, each batch compared with the version's scoring reference.

**D. The batch**
- **`inference/batch.py`:** the scores' twelve columns, `_batch.json`, publishing by one
  rename (each batch whole or not at all), `read_scores` (the newest batch per period) and
  `find_batch`.
- **Reinference** (`from_batch`): the stored batch's use cases and versions scored again, with
  a warning for everything that differs from the stored call.
- **The publish steps** are shared with the version store (`transport.move_into_place`,
  `discard`).

**E. The move**
- **Notebook `07_inference`** (13 cells): the run with its plan, the outcome, the scores read
  back with the score's distribution per use case, what each score row carries, a reinference
  compared row by row.
- **`docs/guides/getting_started.md` and `docs/guides/bank_move.md`:** from the zip to a first run inside, the environment file's
  bank block, `check`, `init`, the table statement over a use case's scores, how a fix comes
  back, and 22 rows of what can only be tested inside, each with what its result decides.
- **`docs/guides/bank_build_faq.md`:** the stage's lasting questions (about forty), your own
  from the remark rounds among them.
- **The close:** version 0.7.0, `/bank-zip` asks for a raised patch number on a later zip, the
  docs brought from "specified" to built.

## 2. The proof
### 2.1 A batch's scores are Evaluation's
On the validation period, for both tasks and three use cases in one call, every eligible
client is scored once, and every client Evaluation scored gets exactly the score and the
margin Evaluation stored (`tests/test_inference.py`, the first test). A batch also holds the
eligible clients without a known label, which Evaluation leaves out: 3,193 published against
3,099 stored on the card's validation period.

### 2.2 The run-through on canonical
Three use cases from their configs to one scoring call, on a root of its own outside the repo
(your `data/` and `conf/local/` were not touched). The card went through notebooks 00 to 07
run headless as `init` copied them; the term deposit and a regression use case (card spend
among holders) through the command line. The person's steps, the feature decisions and the
sign-off, were made by the main thread on synthetic data (A261). The rows are in the order it
ran.

| Step | Result | Own lap |
|---|---|---|
| `check`, both `python_on` files | 32 rows pass | 12 s |
| Card: notebooks 00, 01, 02, 03 | ran as shipped on `conf/base`'s config, the walk-through's keep, exclude and revert included | 14, 105, 166, 32 s |
| Card: Training (50 trials) | 39 features, CatBoost, validation ROC AUC 0.824 | 1,186 s (search 357, drop-and-refit 600, selection 134) |
| Card: Evaluation, sign-off, notebook 06 | `v001` on the shared root | 88 s, 2 s, 7 s |
| Term deposit by the command line | `v001`; 143 features in force, 395,658 train rows | EDA 196 s, Training 616 s, Evaluation 96 s, register 5 s |
| Regression by the command line | `v001`; 22 features in force, the spend leak held | EDA 38 s, Training 138 s, Evaluation 72 s, register 6 s |
| No registered file names a run, except the audit log | the search finds none | |
| One `infer` call, three use cases, the validation period | 63,985, 35,323 and 98,553 rows published under one batch id | 29 s |
| Reinference of that batch | equal: every client in both, no score, margin or model hash differs | 28 s |
| The same call with `python_on: executors` | equal, as above | 32 s |
| Notebook 07 (a later period, then its reinference) | 64,265 rows; "0 rows differ" | 30 s |
| Saving the shared model input with the term deposit's config alone | refused, naming the card; the saved input untouched | |

Two settings had to change against the shipped examples, and both are findings:
1. **The examples' training budget.** With no `max_iter` the `assisted` level runs 200 trials
   with no time cap; the card's Training did not finish in 90 minutes on the laptop (the Mac
   did not sleep). The run-through used `max_iter: 50`, as your local config does (Q890).
2. **The collect budget against the driver's memory.** The term deposit's train frame (396k
   rows × 148 columns, estimated 1.49 GB) passed the 1.5 GB collect budget and then ran out of
   Java heap at `driver_memory: 2g`, as a raw Java error with no hint. With 3g it ran (Q891).

Smaller things it showed: `check`'s printed table is over 300 characters wide (the Python
workers' row; `to_string` truncates nothing on purpose); a Training that is interrupted leaves
a run folder with `run.json` only, listed as untrained; Spark prints `WARN DataSource: All
paths were ignored: …/_staging-<id>` at every publish (the staged folder's name starts with
`_`; the count reads it all the same).

### 2.3 Tests
The full suite ran once on the final state, after the last code edit: **1,596 passed, none
failed** (26 minutes; the 15 slow tests deselected as always); `ruff check .` is clean. The
slow tests ran afterwards with no agent running: **15 passed, none failed** (22 minutes; the
four model families through the search and the canonical-size checks).

## 3. Decisions: defaults to veto, questions to answer
Per part, first the defaults (veto by number), then the questions (each with its default; a
skipped one takes it). A row that opens with **Changes the spec** or **Changes step 2**
departs from what you approved; the others fill a gap.

### 3.A Before a run
| No. | Default |
|---|---|
| A257 | `check` has two more rows on the root publishing goes to: a small tree copied from the machine's temporary folder to the root and back (what `register` and a fetch do), and a three-row parquet written and read by Spark (what `infer` does). A refusal PySpark raises as its own class is a failed row; a Java message is cut to its first line. |
| A258 | `spark.sql.ansi.enabled` is one of the framework's fixed settings, false: the type conversion before scoring and the eligibility casts rely on a value that does not parse becoming null. |
| A244 | The eligibility screen for non-deterministic functions also refuses the bare `current_date` and `current_timestamp`, `curdate()`, `random()`, `shuffle()` and `unix_timestamp()` without an argument: a gap in the built eligibility module (`CLAUDE.md` §4.9). |
| A263 | The screen, further: a condition is refused when it holds an SQL comment, a quoted `now`, `today`, `yesterday` or `tomorrow` opening a literal, or one of ten more functions that change between runs (`current_user`, `current_database`, `input_file_block_start`, `reflect`…); a bare `user` or `current_user` only when no column has that name. A string value such as `'user'` or `'--'` is refused with them: the screen does not parse strings. |
| A262 | `save_model_input` refuses a save that would drop the target of a use case the saved input already holds, before anything is written; the message says to save with every sharing config or to remove the folder first. So `run <one config>` on a shared model input is refused at Target Factory until both configs are named or `--stages` leaves it out. |

- **Q890, the examples' training budget.** Set `max_iter: 50` in `conf/base`'s two examples,
  with a comment that `assisted`'s own default is 200 trials? Default: yes, in the review's
  fix round (200 trials stay the level's default for a real use case inside).
- **Q891, the collect budget and the driver's memory.** Should the session refuse or warn when
  `collect_budget_gb` is more than some share of `spark.driver_memory`? Default: not now. The
  setup guide's full-size row and `environment.md` say that the driver must hold the collect;
  the share is measured inside first, then a warning is built.
- **Q896, `init` and the lines set by hand.** `init` sets the config's path; the entity, the
  run to register, the period and the use cases to score are set by hand (the setup guide
  lists them). Should `init` take `--entity` and set them? Default: no.

### 3.B A registered version
| No. | Default |
|---|---|
| A247 | **Changes step 2.** A version's record is bound to its verified content on open (`open_version`): the resolved config's use case equals the record's; the data-definition hash recomputed for the record's entity equals the bundle's and the record's; the record's task equals the bundle's. Before, a record rewritten by hand (another use case, another entity) opened with every hash green and would have scored another entity's clients. |
| A259 | Three more keys are bound the same way: `recipe_hash`, `feature_signature` and `observation_window` (the window decides the period's position, so a hand-edited one silenced the in-sample warning). Still unbound: the labels (`product`, `activity`), `framework_version`, `config_hash`, `validation_period`, the scoring reference (Q885). |
| A249 | **Changes step 2.** `scoring_reference.matched_share` in `registration.json` is per period over the window, `{source: {period: share}}`, and a batch's share is compared with the window's range, like the eligible rows. It replaces A230 (flat, pooled over every period the panel held, the validation period and later ones included), which compared one period with a pooled figure. Versions registered locally before 2026-12-16 are registered again. |
| A245 | Notebook 06 fetches a version's copy to `<roots.data>/<use_case>/08_reporting/<version>`. |

Also fixed here by the stage reviews, with no new rule: the registered card names the
framework version that wrote it (it named Evaluation's).

- **Q893, a flag the sign-off saw that closed and came back.** The same finding on the same
  final feature, open at the sign-off, closed by a rerun and open again afterwards, registers
  (it is the state the person signed). Keep? Default: yes.
- **Q894, an `exclude` written again after the sign-off.** A feature excluded before the
  sign-off and excluded again after it (a new entry, say with another reason) is refused until
  the run is signed off again: any `exclude` later than the sign-off is new. Keep? Default: yes.
- **Q885, a hash of the record itself.** A247 and A259 bind six keys; the labels and
  `framework_version` in `registration.json` are still as written. Should the record carry a
  hash of itself, repeated in `_batch.json`? Default: no (a hand edit that recomputes hashes
  defeats any of these; the checks are there for copies and accidents).
- **Q895, one shared root per entity.** Versions are numbered per use case and a score row
  carries no entity, so the rule is stated in the setup guide, the example file and
  `inference.md`. Should `register` also refuse when the shared root already holds another
  entity's version of the use case? Default: no for 0.7; with OD-06 (the shared area's
  layout and permissions).

### 3.C The scoring call
| No. | Default |
|---|---|
| A238 | **Changes the spec.** What the plan can refuse stops the whole call before anything is scored, every refusal named in one error: a missing or unreadable chosen version, a run number where a version is expected, another entity's version, one registered by another major or minor framework number, a reinference whose model is gone, an override naming a source no planned version was trained on. Consequence: with no use case named, one use case whose latest version cannot be scored refuses the call until the use cases are named (Q889). |
| A250 | **Changes the spec.** The plan reads only the chosen version's record; the latest is the highest version number whatever its record holds. Another version's record, damaged or of a newer format, blocks nothing; an unreadable chosen one is refused by name. (`register` still reads every record strictly, A226.) |
| A251 | Use-case names are read ignoring case, as their folders are: lower-cased in the plan and the outcome table; a name given twice is refused, also in `--version` and `--source`. |
| A237 | The period's position has a fifth value, `after_window` (after the observation window, before the validation period). Only `after_validation` prints no warning. |
| A255 | The period's last-day check runs per use case when its rows are read (the period kind is the version's), so a mid-month date fails each use case in the call's `ExceptionGroup`, after the plan is printed. |
| A241 | "Source X is not where it was trained" is a warning per use case, printed when its rows are read. The plan prints the call's overrides; an override of a source scoring does not read is a recorded warning. |
| A242 | Nothing is published when the rows scored differ from the eligible rows counted when the sources were read (a source changed during the call). |
| A254 | Warnings are printed when found, so a use case that fails later still shows them. The failure line is `<use_case>: failed: <detail>` with the error's notes, since a failure after the rename may have published the batch. |
| A240 | The failed call raises an `ExceptionGroup` (Python 3.11) holding every failed use case's error; the outcome table is printed first. |
| A243 | The outcome table carries `scoring_batch_id` as a sixth column. |
| A256 | The plan lives in its own module, `inference/plan.py` (225 lines); `run.py` is 401. |

- **Q889, the default call when one use case cannot be scored.** With no use case named, a use
  case whose latest version is of another framework number or unreadable refuses the whole
  call (A238). Keep it? Default: yes (a production call never skips a use case silently;
  naming the use cases scores the rest).
- **Q884, a categorical whose every value is an unseen level.** Today it is refused only when
  the feature's type was converted before scoring; otherwise its unseen share (1.0) is recorded
  and ranked first in the comparisons, and the batch is published. Refuse it always? Default:
  no (D-143 (c): what makes a score questionable is recorded, and judging it is Monitoring's;
  a small batch can hold three values, all new).
- **Q887, keyword-only optional arguments.** `run_inference(env, spark, period, entity,
  use_cases, versions, sources, from_batch)` takes its optionals by position, like every public
  function; their order freezes at 1.0. Make optionals keyword-only across the Public API
  before 1.0? Default: yes, as one 1.0 hardening item for every public function, not now.

### 3.D The batch
| No. | Default |
|---|---|
| A248 | **Changes the spec.** `_batch.json` also holds `scores_schema_version`, `model_library` (the installed model library; a warning when it differs from the one the bundle was saved with), `hash_version` and `domain`. `finished_at` is stamped when the record is written; the publish order is write, count, record (with `rows_read_back`), rename, where the spec had the record before the count. |
| A246 | **Changes the spec.** Reinference takes the stored batch's use cases and versions and nothing else: refused when the version under a stored name is another model than the stored batch's; no source override of the stored batch is reused (Q888); a warning for every source read from elsewhere than the stored batch read it and, on the same period, when the rows scored differ. "Reproduces the batch" holds when no such warning prints. |
| A252 | `read_scores` counts each batch it reads against the record's `rows_read_back` and refuses a mismatch (one count per batch, from the parquet footers). `find_batch` skips stray names; `read_scores` refuses them. |
| A253 | Two newest batches of one period in the same second are refused; the fix by hand is to rename one folder to a name starting with `_` and holding no `=` (Spark reads `_name=value` as data). |

Also fixed here by the stage reviews, with no new rule: `read_scores` checks a batch's record
against the folder it sits in (use case, period, id column); a reinference warns when the
model library or the framework differ from the stored batch's.

- **Q886, the id column's name within one use case's folder.** It comes from the environment
  file at each publish; two names in one folder break "one folder is one table" for an engine
  reading it directly. Should `publish_batch` refuse a name other than the newest batch's?
  Default: no, the rule is stated in the contract (a rename means a new folder), revisited
  with Monitoring.
- **Q888, a reinference of a batch that was scored with a source override.** Reuse the stored
  override automatically? Default: no (A246: the correction table may be gone; the warning
  names where the stored batch read the source, and the call can name it again).
- **Q892, a public reader of a batch's record, and a chart of the scores.** `_batch.json`
  (warnings, comparisons, shares) is readable only by opening the file. Add
  `read_batch_record` to the Public API and a score chart for notebook 07? Default: with
  Monitoring (M3), which needs both; nothing in 0.7.

### 3.E The move
| No. | Default |
|---|---|
| A260 | Notebook 07 shows the score's distribution as a table, with no chart, and the batch through the columns its score rows carry: no public function draws the chart or reads `_batch.json` (Q892). |
| A239 | The tests score three use cases in one call from the session's two registered versions, each copied under another use-case name as a consistent version (record, resolved config and its hashes renamed). Two real use cases on one model input are proven by the run-through (§2.2). |
| A261 | The run-through's feature decisions and sign-offs were made by the main thread, on synthetic data under a scratch root, as the test fixtures do. Nothing of it is in the repo. |

- **Q897, a fix made inside.** The setup guide's rule: the EDS sets `__version__` to a local
  label (`0.7.0+inside.1`), which `register` and inference accept, and the next zip takes the
  next patch number. Default: yes, as written.
- **Q898, where the use cases' files live inside.** The guide says only that a use case's
  folder sits outside every folder the zip holds, so a later zip writes none of its files; how
  the use cases' branch takes the next zip is not written. Default: you settle it inside, and
  the guide takes one line afterwards.

## 4. What to read, in order
About two hours. The tests are not on the list except one.

**A. Before a run** (15 minutes)
1. **`src/core_modelling/environment_check.py`** → `PUBLISH_OPERATIONS`, `_disk_round_trip`,
   `_spark_parquet`. Right: each does what `register`, a fetch or `infer` does, on the root
   they write to; the check's last row removes its folder.
2. **`src/core_modelling/dataset/eligibility.py`** → `NON_DETERMINISTIC`, `UNSAFE_SQL`,
   `_check_plain_sql`; **`dataset/model_input.py`** → `_check_no_use_case_dropped`.
3. The setup cell and the example lines of one notebook (`03_feature_checks`, its
   walk-through cell).

**B. A registered version** (15 minutes)

4. **`src/core_modelling/lifecycle/register.py`** → `_check_signed_after`. Right: an exclude
   counts as seen only when it is the entry the sign-off saw.
5. **`src/core_modelling/lifecycle/versions.py`** → `read_record`, then `_read_version` with
   `_check_record_bound`, `_owner_mismatch`, `_identity_mismatch`. Right: each bound key is
   compared with a value recomputed from the version's verified files, never with the record.

**C. The scoring call** (55 minutes)

6. **`docs/components/inference.md`**: Level 1 and 2, then "The period", "The sources", "The
   checks", "The folders, and why" and the `_batch.json` table. Right: nothing says
   "specified"; every key of the record is in the table once.
7. **`src/core_modelling/dataset/scoring_rows.py`** (whole) with `panel.py`'s
   `join_feature_sources` and `apply_read_side`. Right: no line of it is a second copy of the
   panel's logic; no target, split or tag reaches the rows.
8. **`src/core_modelling/inference/plan.py`** (225 lines, whole). Order: `plan_call`,
   `_wanted_versions`, `_chosen_version`, `_refusals`. Right: nothing is scored here; every
   refusal per use case lands in one list; only `read_record` of the chosen version can fail a
   use case.
9. **`src/core_modelling/inference/run.py`** (401 lines). Order: `run_inference`,
   `_score_use_case`, `_read_rows`, `_add_scores`, `_batch_record`. Right: the one `except
   Exception` is the per-use-case one of D-143 (d); everything between the rows and the publish
   raises before `publish_batch`; the frame is scored once (persisted).
10. **`src/core_modelling/inference/checks.py`**: `convert_types` and `compare_with_training`.

**D. The batch** (15 minutes)

11. **`src/core_modelling/inference/batch.py`**: `publish_batch`, `scores_table`,
    `read_scores`, `_read_batch_record` with `_check_record_folder`, `_matching`. Right:
    nothing appears under `period=…` before the rename.
12. **The one test to read:** `tests/test_inference.py` →
    `test_validation_period_scores_equal_those_evaluation_stored`.

**E. The move** (30 minutes)

13. **`notebooks/07_inference.ipynb`**.
14. **`docs/guides/getting_started.md` and `docs/guides/bank_move.md`**, whole, as someone on the first day inside. Right: every
    command runs as written; section 7's rows each say how to test and what the result decides.
15. `docs/guides/bank_build_faq.md`: skim the headings; read "Framework versions and upgrades".

## 5. What the reviews found
Every minor step had a `code-reviewer`. Step 3's close ran five audits (37 findings, 36
confirmed by a second agent); the stage's close ran four reviews of the whole stage, again each
finding checked by a second agent, then one fix round with a reviewer per builder. No blocker,
and no audit found a wrong score, a leak or an untraceable batch.

**A. Before a run**
- **ML audit:** the eligibility screen let special date strings, ten functions and a call
  hidden in backticks or a comment through (fixed, A263).
- **Bank parity:** `check` did not try what `register` and `infer` do (fixed, A257); ANSI mode
  (fixed, A258); `init` took a URI as a folder name (fixed). Nothing new is imported.
- **Holistic:** a second use case on one model input could drop the first one's target (A262,
  and a paragraph in the setup guide).

**B. A registered version**
- **ML audit:** one order passed the sign-off gate: exclude, sign off, include, exclude again
  (fixed). A record was not bound to its content (fixed, A247), and three more of its keys were
  copied into every batch unverified (fixed, A259). The matched share was compared unlike with
  like (fixed, A249).
- **Compatibility:** `registration.json` matches its table key for key, both ways. The
  registered card named Evaluation's framework version as its writer (fixed).
- **Holistic:** one shared root per entity was only implied (now stated; Q895).
- **Not changed, on purpose:** `register`'s recovery of a lost log entry (about 45 lines; the
  review called it heavier than its risk, the verifier found the window real: any failure
  between the rename on HDFS and the log's write); `_check_entry_shape`.

**C. The scoring call**
- **The ML chain audit** confirmed: the scoring rows are the panel's eligible rows of the
  period by the same code; the score is Evaluation's (same encoder, calibration, offset and
  margin, on the driver and on the executors); no reference used in the comparisons comes from
  the validation period; a record cannot be made to score another population. It found: the
  model library that scored was recorded nowhere (fixed, A248); the all-unseen categorical
  (Q884).
- **Silent failures:** one damaged record of any version stopped the plan (fixed, A250); the
  failure line claimed "nothing published" where a failure after the rename may have published
  (fixed, A254).
- **The first test run** showed the labelled and unlabelled difference of §2.1; the test had
  expected equal row counts, which was wrong.
- **Not changed, on purpose:** the unpersist stays in a `finally` (a failed unpersist after a
  publish marks the use case failed; rare, and the note says the batch may be published).

**D. The batch**
- **ML audit:** reinference did not check the model under a stored name (fixed, A246), and did
  not warn when the model library or the framework differed from the stored batch's (fixed).
  `read_scores` trusted the folder names over the record (fixed).
- **Compatibility:** the scores and `_batch.json` are task- and entity-agnostic, carry their
  versions and match their table key for key; a reader refuses a batch of another scores
  version (fixed); the inventory rows were missing (added to `docs/architecture.md`).
- **Silent failures:** a batch that lost files read back short without a word (fixed, A252).
- **Bank parity:** every shared path goes through the transport; what Spark 3.5.8 skips in a
  scores folder was checked in its bytecode.
- **The build against the spec:** two differences kept as defaults (the publish order, the
  same-second refusal: A248, A253); one gap closed (`from_batch` and stored overrides, A246).

**E. The move**
- **Holistic:** the version number had to be raised before the run-through, or every version
  it made would have been refused afterwards (done). A patch inside kept its number (Q897). A
  later zip copied over the branch keeps the files the zip dropped (a step in the guide). "The
  newest batch wins" also serves a reinference or a call with an override (one line in the
  guide and in `inference.md`). Four rows were added to the guide's list of tests inside.
- **For 1.0** (in the roadmap's 1.0 hardening): the readers accept exactly one format, which
  is right for 0.x and must become "known or older, migrated on read". The real obstacle to
  scoring a version an earlier framework registered is that `open_version` recomputes the
  resolved config's hash with the reader's code, so one added config field with a default
  refuses every earlier version. Two candidates: verify an older version by its files and
  stored scheme numbers; a scoring fixture in each version that a later framework rescores
  before it publishes.
- **For M3:** input drift has only null and unseen shares to read in a batch's record (an open
  question in `monitoring.md`).

## 6. Open risks
**The stage**
- **Nothing ran on HDFS** (§8).
- **Run times inside are unknown.** On the laptop a 50-trial Training took 10 to 20 minutes
  for 400k rows, of which CatBoost's drop-and-refit took 600 s for the card; 200 trials did
  not finish in 90 minutes.

**A. Before a run**
- **The driver's memory has no check** (Q891): a collect within the budget can still exhaust
  the Java heap.
- **`run <config>` with no `--stages` on a use case that shares a model input** is now refused
  at Target Factory unless every sharing config is named (A262). It is loud and names the fix,
  and it is new behaviour for the two examples.

**B. A registered version**
- **The examples sign no run off**, so notebook 06 is refused on them until a run is signed
  off (§7, line 4).

**C. The scoring call**
- **Cost per call, to watch on real volumes:** `build_scoring_rows` scans each feature source's
  key columns whole (duplicate keys, the periods held) once per use case; with no use case
  named the shared root's records are listed twice; `find_batch` lists every use case's scores
  folder. None matters on the laptop.
- **Comparisons mix scales in one ranking:** shares by absolute difference, the rows and the
  mean relatively. Monitoring will want thresholds per measure.

**D. The batch**
- **A failure after the publish returned** (the cleanup, the printing) leaves a published
  batch whose outcome reads `failed`, without a note; `read_scores` serves the batch.
- **A stray folder under any use case's scores** refuses `read_scores` for that use case; the
  message names it and the fix.

## 7. To try: one walk for the whole stage
Gathered from reviews 1, 2 and 3 and step 4, in the order of a first week. Each line says what
right looks like.

**A. Before a run**
1. **The environment.** `python -m core_modelling check --env conf/local/environment.yml`:
   every row passes. Point `roots.shared` below a regular file: its seven rows fail with the
   Java message on one line. With `PYSPARK_SUBMIT_ARGS="--driver-memory 1g pyspark-shell"` set
   and another driver memory in the file: the session is refused, naming both values.
2. **A new use case.** `python -m core_modelling init <new folder> --config my_use_case`: the
   notebooks and `my_use_case.yml`, each notebook naming the config by its path.
3. **Two use cases on one model input.** Notebook 01 with both configs in `CONFIGS`; then
   `run <the second config> --stages target_factory` alone: refused, naming the first.
4. **A trained run** with this build (`conf/local/cc_acquisition.yml`; EDA, Feature Checks,
   Training and Evaluation run again first). Set `spark.python_on: executors`, reload the file
   and run `05_evaluation` again: the same scores, and `evaluation.json` records the mode.

**B. A registered version**

5. **Register.** `register <config> --entity <E> --run <run>` before signing off: refused,
   naming the sign-off. `decide --sign-off --run <run> --reason …`, register again: `v001`.
   Once more: refused as registered. `registered`: one row per version. Open
   `model_card_page.html` in the version's folder: one page, the sign-off and the registration
   filled.
6. **The gate.** On a second run: sign off, then `decide --exclude` one of its final features,
   then register: refused, naming the feature and the entry. Sign off again: it registers as
   trained, and the record and both card pages name the decision.
7. **A version changed by hand.** Change one byte of any file in a version, then
   `fetch_registered`: refused, naming the file. Change `observation_window` in
   `registration.json`: refused at open, naming the key.
8. **Notebook `06_register`** on a signed-off run: register, list, fetch, the one-page card.

**C. The scoring call**

9. **Inference.** `infer <use_case> --period <the validation period's last day> --entity <E>`:
   the plan, the position warning, the outcome table; the batch folder and `_batch.json` under
   `<shared>/<use_case>/07_model_output/`. `--source <name>=<table>` with a copy of a source:
   the "not where it was trained" warning. Refusals: a run number as `--version`, a mid-month
   date, a use case with nothing registered.

**D. The batch**

10. **Reinference.** `infer --period <the same day> --entity <E> --from-batch <id>` with the
    batch id of line 9 and no use case named: no warning, equal scores.
11. **`read_scores(env, spark, [<use_case>])`** in a notebook: the newest batch per period.

**E. The move**

12. **Notebook `07_inference`**: `PERIOD` and `USE_CASES` set; the last cell prints "0 rows
    differ".

## 8. Only inside the bank
Nothing ran on HDFS. The list to work through is the setup guide's section 7 (22 rows, each
with how to test and what the result decides). Its first rows (`check` twice, a version and a
batch published, a second user) decide whether `register` and `infer` work inside as built.
Three of its rows come from the batch:
- the exclusive rename of a batch folder on HDFS (the version store's is on step 1's list);
- a Hive or Impala table over one use case's scores folder reads both partition columns;
- `read_scores`' count per batch on HDFS is answered from the parquet footers.
