# Stage 3 review of steps 2 and 3: the iterations
_For the EDS · opened 2026-11-24 · one section per iteration of the review: the remarks as
written, the answer in short, the update and its state · the guides:
[`review_guide.md`](review_guide.md), [`review_guide_3.md`](review_guide_3.md) · states:
**proposed** (waits for the EDS's go), **built**, **no change**_

## Iteration 1 (2026-11-24): the questions and the notebooks
**State: built. The EDS answered Q690, Q692 and Q694 to Q700 and approved the batch on
2026-11-24; it is built, reviewed by four review agents and fixed (§1.5, §1.7). Six questions
came out of the reviews (§1.6), each with a default that holds until the EDS says otherwise.**
The facts in §1.1 to §1.3 come from the code as it was and from the EDS's own run of that day
(`cc_acquisition`, `r001`: 38 final features, `xgboost` kept); `r001` cannot be read any more
(§1.5).

### 1.1 The open questions, as answered
| Question | The EDS's answer | Outcome |
|---|---|---|
| Q687 Hashes over set fields only, with frozen defaults | "Default" | Yes, in the 1.0 hardening (`docs/roadmap.md` OD-29) |
| Q688 A version per hash family, with the "recipe changed, not your data" message | "Default" | Yes, in the same change (OD-29) |
| Q689 When the seeded draws are pinned | "Default" | With the test hardening before the December move (OD-29) |
| Q690 Pruning's model sized at about ten offers per column | "What does “offers per column” mean? Explain the question"; then "Agree with 10" | Explained in §1.2; ten stays |
| Q691 A sturdier pruning threshold | "Default" | Not now; revisited if a run inside the bank shows real features among the `prune` rows |
| Q692 The undo check: keep it, or drop it | "Explain the question"; then "Option 2" | Explained in §1.2; the undo check is dropped |
| Q693 A tie-corrected standard error for every concordance | "Default" | Not now; it would change EDA's and Feature Checks' numbers and stage versions |

### 1.2 The two questions explained
**Q690. What "offers per column" means.** Pruning fits one small throwaway LightGBM beside five
noise columns, only to measure how much each column contributes compared with noise.
- Each tree of that model may split on three columns only, drawn at random. Without the draw the
  strongest features would take every split and a weak but real one would never be tried.
- An **offer** is one tree in which a column is among the three drawn: one chance to be used.
  With P columns and T trees a column gets about 3 · T / P offers.
- The tree count is set from the frame so that every column gets about ten offers:
  T = ⌈10 · P / 3⌉ (58 columns: 194 trees of 4 leaves).
- **The question:** the size first agreed was "every column about twice". Measured, two to
  three offers were too few: the noise columns often got no split at all (4 to 9 of 11
  simulated cases), so there was no yardstick and the fallback (prune nothing, warn) took
  over. At ten it happened in none of 31 cases. The price is a larger pruning fit: the whole
  selection took 16 s on the canonical data.
- *Default:* keep ten.

**Q692. What the undo check is.** Pruning first nominates the features that do no better than
the best noise column. The undo check then asks whether dropping them hurts: the fold models
are fitted twice more, with and without the nominated features, and the out-of-fold losses are
compared. Any rise, however small, puts every nominated feature back.
- **Why it is a question.** Two fits differ in the fifth decimal by chance, so "any rise" is
  close to a coin toss. It undid the pruning in four of the five real-shaped runs measured (the
  three `dev` acceptance runs and the canonical data, there on 0.110852 against 0.110901) and
  let it stand in `r001` (15 of 53 dropped). In 31 simulated cases it never fired, and it
  caught nothing real in the cases built to test it.
- **The options:**
  1. keep it as built (the build's default);
  2. drop it: pruning is one fit and one rule, and a person's `keep` protects a feature;
  3. keep it with a tolerance: undo only when the rise is larger than the fold losses' own
     spread, one more rule to explain.
- *Recommendation:* 2. As built, the check mostly decides by chance whether pruning happens.

### 1.3 The remarks
Numbered on from the earlier rounds (R73 was the last).

- **R74.** "In Feature Checks section 9, “stability.concordance_unstable” still has a
  many-digit printed value"
  - *Answer:* the finding's value is a p-value of 4.75e-112. The step tables print it through
    `finding_number` ("< 0.0001"); two views in `feature_checks/report.py` still call
    `plain_number`, which writes it out in 117 characters: the proposed decisions' features
    column (section 9) and the held table's `flag_values` (section 2).
  - *Update:* both, and the threshold beside them, through `finding_number`; a test with a
    tiny p-value. **Built.**
- **R75.** "How will pruning happen with “new” datasets? What are those noise columns exactly?"
  - *Answer:* five columns of uniform random numbers, `__noise_0` to `__noise_4`, drawn with
    `training.seed`, one value per train row. They exist only inside the pruning fit: never
    stored, never a feature. They carry nothing about the target by construction, so the
    contribution share the best of them gets is what a useless column gets by chance at this
    row count and this target. A feature at or below it is nominated. Nothing in it is tied to
    a dataset: the columns are drawn anew for each run's train frame and the model is sized
    from the frame's column count, so another use case, or a retrain on later periods, prunes
    the same way and may keep other features.
  - *Update:* notebook 04 says it in two lines. **Built** (with R78).
- **R76.** "What is Stage 2?"
  - *Answer:* the build plan's name for M2.2 Understanding: EDA and Feature Checks. It is
    plan vocabulary that leaked into the notebooks, the messages and the run folder's `stage2/`
    copy; a user never needs it.
  - *Update:* user-facing text says "EDA and Feature Checks". The folder's name: Q700.
    **Built.**
- **R77.** Q687 to Q693: §1.1 and §1.2.
- **R78.** "Both training and evaluation notebook sections are overexplained again, just as I
  have warned before."
  - *Answer:* agreed. The guide cells of 04 and 05 run 130 to 370 words a step; they define
    metrics, restate what the output states and list what might happen.
  - *Update:* both notebooks' guide cells rewritten to this rule: a step's cell says what it
    shows and what to look for or decide, and nothing that a data scientist knows, that the
    output states itself, or that only applies when something goes wrong. **Built.**
- **R79.** "Any example references like “On the card example…” are non-generalized
  descriptions, should not happen. Same in Evaluation section 7, outright writing what strata
  variables are"
  - *Answer:* agreed; a notebook is per stage, never per use case.
  - *Update:* no use-case name, feature name, variable name or value from the example in any
    guide cell of 01 to 05; the text names the config field. **Built** (with R78).
- **R80.** "Why are all possible warnings are Markdowned, why isn’t it explained (with
  recommendations) when they happen?"
  - *Answer:* because a warning today is one free-text sentence, and only some carry advice;
    notebook 04's step 2 lists eleven of them in advance to make up for it, and step 1 lists
    the refusals. Evaluation's have a code and a sentence, no advice either.
  - *Update:* a warning is built with what happened, why it matters and what to do, and is
    shown where it fires; the lists leave the notebooks; the reference table of all warnings
    lives in `training.md` and `evaluation.md`. The refusals' list goes too: each error
    already names its fix. Q695. **Built.**
- **R81.** "Super trivial (from a DS perspective) explanations like “red on the right means
  higher” should not be there"
  - *Update:* removed with R78; the report's "How to read" block is Q696. **Built.**
- **R82.** "cc_propensity_score_trap_honest stayed in features, how?"
  - *Answer:* by design. It is the synthetic data's control for the leak screens, not a trap:
    a noisy copy of the current month's true score, strong and honest
    (`synthetic/spec/traps.py`, kind `honest`; the trap test requires that it raises nothing).
    In `r001`: window concordance 0.745 against `too_strong`'s 0.80; a per-period range of
    0.07 against the 0.12 that `concordance_unstable` needs; 96% of its signal kept when
    lagged; no finding, no audit-log entry. Selection passed it on all three rules and it is
    the model's first feature (24% of the contribution) and the single-feature baseline (test
    AUC 0.738 against the model's 0.790). Its four siblings (three leaks, one unstable) are
    all held by an open flag.
  - *Update:* none. No check asks whether a strong score from another model belongs in the
    model; that is the sign-off's question. **No change.**
- **R83.** "Why is rerunning evaluation adding entries to the audit log?"
  - *Answer:* every Evaluation appends one `run` entry naming the run and the validation
    period it scored. The validation period is outside the data-definition hash, so one run
    can be scored on several, and the log is the only record of which periods were looked at:
    the summary's "earlier validations" and the card's `validation_period_moved` read it.
    Nothing is deduplicated, so a rerun on the same period adds an entry that says nothing
    new.
  - *Update:* Q694. **Built.**
- **R84.** "What are the How to read and What these numbers cannot say sections for in Section
  3 of Evaluation?"
  - *Answer:* two blocks of the report's summary, written for a reader who gets `report.html`
    without the notebook. "How to read" is five generic notes (concordance, lift, intervals,
    grey, null). "What these numbers cannot say" is the caveats: the out-of-fold metric's
    optimism, the train-to-test gap, that people's EDA and Feature Checks decisions saw test
    labels (D-030 requires the report to state it), validation's role, the validation periods
    scored earlier, a base rate that moved.
  - *Update:* Q696. **Built.**
- **R85.** "There are many sections (Example: Evaluation 4. Metrics per period) where the chart
  is much more useful than the table, please order accordingly"
  - *Update:* in every view of the model results report and of Training's views that has
    both, the chart comes first and the table is the detail under it; a view whose table is
    the message (the baselines, the sign-off) keeps it first. **Built.**
- **R86.** "For Evaluation section 7, how did Top 1% become “decision's slice” when there are
  three slices in parameters?"
  - *Answer:* by a rule (A120): `decision.n` for a `top_n` decision, else the first configured
    `top_pct`, else the first `top_n`. The example's decision is `probability`, which names no
    slice, and `top_pct: [0.01, 0.10]` puts 1% first. So "the decision's slice" is the wrong
    name there: it is the first configured slice.
  - *Update:* Q697. **Built.**
- **R87.** "Is mean contribution the only generalizable feature importance metric?"
  - *Answer:* no. Four kinds work across the families:
    - the mean absolute contribution: what moves the scores; exact for all four families,
      additive per row; it does not say whether the feature helps accuracy;
    - permutation importance: how much the decision's loss rises on unseen rows when the
      feature is shuffled; it measures what accuracy depends on; correlated features hide each
      other, hence per cluster;
    - drop and refit: the true marginal value, at one fit per feature; pruning's comparison is
      its group form;
    - gain and split counts: the library's own, biased towards many-valued features and not
      comparable across families (CatBoost has no split counts); stored in the per-run ledger,
      shown nowhere as importance.
    The report has the first two. They answer different questions, and today they sit in two
    views far apart.
  - *Update:* with R89 (Q699). **Built.**
- **R88.** "Two questions for “The effects, beside EDA’s lift” section: First, is this not
  something that’s generally should be in Appendix, unless there is a mismatch between model
  results and EDA (being measure somehow)? In the report, it actually does seem to make a bit
  more sense in its placement, but I’m still missing the warnings"
  - *Answer:* agreed on both. A measure exists on the Training side only: `direction_agrees`
    in the sign-off table (the sign of the model's out-of-fold effect against EDA's
    direction). In `r001` it is false for 7 of the 38 model features, and neither the effects
    view nor the summary says so.
  - *Update:* Q698. **Built.**
- **R89.** "There is no way anyone understands the permutation importance table at its current
  design"
  - *Answer:* agreed: nine columns (a cluster id, two ranks, a rank gap, a `disagrees` mark), a
    loss change of 0.0067 without a scale and a four-line caption.
  - *Update:* Q699. **Built.**

### 1.4 Questions from this iteration, as answered
| Question | The EDS's answer | What is built |
|---|---|---|
| Q694 A rerun of Evaluation on the same run and validation period writes no second `run` entry? | "If what you mean is that using the same config it doesn't write a second entry, then I agree" | The entry is skipped when the log already holds one for the same run, validation period and resolved config (`resolved_input_hash`, which covers the config and the replayed entries), and the run prints which entry records it. A changed config or decision writes a new entry |
| Q695 Warnings built with their advice? | "Yes, agree with proposal" | A warning is `{code, values, text, why, what_to_do}` for Training and Evaluation (`stage_warnings.py`), printed where it fires, shown in the report's summary, its code and values on the card. Twelve Training codes and six Evaluation codes, each with its table row in `training.md` and `evaluation.md` |
| Q696 The summary's two reading blocks? | "Yes, agree with proposal" | "How to read" opens the report's appendix and holds every definition once; the summary keeps "Limits of these numbers", one line each, only those with this run's numbers or a required disclosure |
| Q697 The slice for a decision that names none? | "Yes, agree with proposal" | The rule stays; every output says "the top 1%, the first configured slice", and "the decision's top N" only for a `top_n` decision; `TEMPLATE.yml` says the order matters |
| Q698 The effects against EDA? | "Yes, agree with proposal" | The core view and notebook 05 show only the effect features against EDA (or one line saying there is none), a warning names them, the full set is the extended view `effects_all`. The measure is not the proposed rank correlation: A168 in §1.6 |
| Q699 Importance in one view? | "I would like a view where all the first three kinds from R87 are present. I'm actually satisfied with how the mean contribution has been presented, just figure out a way on how to do with the other two in a digestible format" | "Importance, three ways": the contribution bars as they were; under them one chart with two markers per cluster for the 20 largest, the loss rise when shuffled and when dropped and refitted, each a percentage of the model's own loss ± one standard deviation; then a table. Training gained drop and refit to measure the third kind (A166, A167) |
| Q700 The name `stage2/`? | "Fix it all now; I'd rather rerun all notebooks than temporary fixes" | Renamed to `analysis` everywhere (the run folder, `_analysis.json`, `run.json`'s key, the code's names), and the plan's stage numbers are out of the code, the configs, the notebooks and the docs. Every earlier run folder is refused with "train a new run" |

### 1.5 The batch as built
1. Feature Checks: `finding_number` in the two views (R74).
2. Notebooks 04 and 05: the guide cells rewritten, 731 and 1,029 words in all (R75, R76, R78,
   R79, R81); 01 to 03 and the helper free of example references and of "Stage 2".
3. Warnings as records with their advice, in both stages (R80, Q695).
4. Evaluation's views: the chart first (R85), the summary's limits and the appendix's how to
   read (R84, Q696), the slice's name (R86, Q697), the effects against EDA with their warning
   (R88, Q698), importance three ways (R87, R89, Q699). Training's views: the chart first.
5. Training: the undo check dropped (Q692); drop and refit after the calibration (Q699).
6. The Evaluation `run` entry (R83, Q694).
7. The rename to `analysis` (R76, Q700).
8. Formats: Training's and Evaluation's stage json 3, the model card 3, `run.json` 2, the
   per-run ledger 3. A run trained before is trained again; EDA's and Feature Checks' artifacts
   stay valid.
9. The owner docs (`training.md`, `evaluation.md`, `reporting.md`, `config.md`,
   `model_bundle.md`, `feature_ledger.md`, `modelling_faq.md`, `notebooks/README.md`), the
   decision log (D-140 (e), D-141 (f), (j), (k)), trap T53 and both review guides.

### 1.6 What the reviews raised: the defaults taken and six questions
Four review agents read the batch (code, silent failures, compatibility, ML correctness). None
found a broken invariant; every finding is fixed or listed here.

**Defaults taken, to veto by number**
- **A165** The copy's name is `analysis` (Q700 left the name open).
- **A166** Drop and refit covers the 20 clusters with the largest contribution share, at the
  kept configuration without a new search, paired by fold, with no config switch.
- **A167** The importance view calls a loss rise measurable when its mean less two standard
  deviations is above zero. It names the clusters the others cannot replace and calls none
  replaceable: the ML audit measured that the refit shows only large rises (a true rise of one
  fold SD shows 14% of the time), and on eight independent features that nothing can replace,
  five would have been listed as replaceable by the first build's sentence.
- **A168** An effect is against EDA by groups, not by rank correlation: a group opposes when
  the mean contribution's interval and EDA's lift interval sit on opposite sides of no effect;
  a feature with more sample rows in opposing than in agreeing groups is against EDA. The rank
  correlation of the proposal is negative half of the time when the two are unrelated
  (measured), and cannot compare a flag's two groups.
- **A169** The `run` entry's key is the run, the validation period and the resolved config. It
  holds no framework version, since an audit-log entry stores none.
- **A170** The formats of §1.5 item 8; the permutation table lost its rank columns; the view
  name `permutation_importance` is refused in `evaluation.skip_views` (`importance` draws it).
- **A171** The wrong-sign warning shows in the run's warnings and again under the sign-off
  view, which is read on its own.

**Questions, each with its default**
- **Q701. Pruning's noise on a panel: per row, or per client?** The five noise columns are
  drawn per row. On a panel a client's label persists across its periods, so a column that is
  constant per client collects more gain than row noise can. The ML audit's simulation (12,000
  clients × 6 periods, 4 seeds, the rule as built, without the floor): a pure-noise column
  constant per client beat the best noise column in 94 of 96 cases, at 5 to 20 times its
  share; against noise drawn per client it was 17 of 96, the expected one in six. So pruning
  holds row-varying features to a fair bar and lets per-client ones through, and the "about
  13% of pure-noise columns survive" was measured on one row per client. A per-client bar
  would be 5 to 20 times higher for a weak row-varying feature.
  - *Default:* the noise stays per row for now; measure both draws on the synthetic marts
    first, then decide (a known limit in guide 2 §5).
  - *Options after the measurement:* per-client noise; both kinds, each feature held to the
    bar of its own kind (one more rule to explain).
- **Q702. A sturdier pruning rule, now that nothing checks a drop?** With the undo check gone,
  a drop rests on one seeded draw. Simulated (60,000 rows, about 3,100 events, 8 seeds): a
  flag on 0.5% of rows with an odds ratio of 5 was dropped in 6 of 8 seeds, one on 1% with 3
  in 4 of 8, one on 3% with 2 in 1 of 8; a weak continuous feature (AUC about 0.512) 38 to 47%
  of the time. The mean absolute contribution weighs a flag by how often it is set.
  - *Default:* no change (Q691's answer stands: revisit when a run inside the bank shows real
    features among the `prune` rows). The selection view now says under its table that a drop
    is not checked and a `keep` holds a feature.
  - *Options:* the noise share averaged over several draws; a flag judged on the rows where it
    is set.
- **Q703. Should Training warn when the model's direction differs from EDA's?**
  `direction_agrees` in the sign-off table was false for 7 of the 38 model features in `r001`.
  - *Default:* no. Evaluation's "Effects against EDA" measures it on unseen rows with
    intervals and warns; a second warning on a cruder measure would repeat it.
- **Q704. EDA's and Feature Checks' warnings as records with advice too?** They are sentences;
  the shape now differs by stage.
  - *Default:* not now; before 1.0 freezes the formats (it changes both stage versions).
- **Q705. The package version after the format changes?** The formats changed and
  `__version__` is still 0.5.0, so two incompatible run formats both say 0.5.0 in their
  refusals.
  - *Default:* no bump inside the review: nothing of 0.5.0 has left this machine, and the
    version moves once when the review closes.
- **Q706. A column-indexed parameter in `training.search_space` and drop and refit.** XGBoost's
  `interaction_constraints` and `feature_weights`, CatBoost's `ignored_features` and a few more
  can be set through the config and name the full frame. Drop and refit fits a smaller frame
  with them as written, so the library fails there, after the whole search.
  - *Default:* drop and refit is declared "not available" up front when the kept family's
    space sets such a name, built in the leftovers batch after the review; until then it is a
    known limit.

### 1.7 What was run, and what to review first
**Checks**
- `ruff check` and the format check on `src` and `tests`: pass.
- The non-Spark tests of every touched module: 371 passed.
- A Spark batch over Training, the run contract, the metric tables, Evaluation, the card,
  `compare_runs`, the traps, the config schema and the acceptance runs, before the fix
  rounds: 325 passed in two parts (59 and 266), after one test was told about the new table.
- The full suite with the slow tests (1,363 tests), after the fix rounds: not one clean run.
  946 passed, then the run stood still: the laptop changed network and Spark's driver was
  bound to the old address (`docs/context/lessons.md`, T55). The other 417 were rerun with
  the driver on loopback: 416 passed and 1 failed in 31 min 52 s. The failure was a stale
  assertion: `tests/test_run.py` expected notebook 01 to name `conf/base/cc_acquisition.yml`,
  which its guide cell stopped doing in this iteration (the setup cell names the local copy).
  The assertion now checks the two file names and passes. No file under `src/` changed after
  the suite started.

**The fresh run, `r002`** (notebooks 04 and 05 executed in place on
`conf/local/cc_acquisition.yml`: the canonical data, 50 trials; 9 of 9 and 17 of 17 code
cells, no error):
- **The model is `r001`'s to the hash** (`ed18a40cbae3`, 38 features, XGBoost, out-of-fold log
  loss 0.098288): the batch changed no fit.
- **Selection:** 124 features in force; the cluster rule dropped 57, the floor 14, pruning 15
  at a threshold of 0.0043, with no undo check.
- **Seconds:** Training 384 by its laps (frames 29, selection 7, search 303, fold models 3,
  drop and refit 41, final fit 1); Evaluation 113 (scoring 18, tables 54, explanation 40).
  Notebook 05's wall-clock is no measurement: the machine slept during it.
- **Warnings:** Training one (`feature_without_split`, 9 features), Evaluation none. In the
  sign-off table 7 of the 28 model features with both directions disagree with EDA's, each
  with a contribution share below 0.8% (Training does not warn on this).
- **Importance three ways** (step 8 of notebook 05): the others cannot replace four clusters,
  `cc_propensity_score_trap_honest`, `onboarding_channel`, `income` and `subsegment`: 0.6%,
  1.3%, 0.9% and 1.2% of the out-of-fold loss when dropped and refitted, against 7.0%, 4.8%,
  4.0% and 4.4% when shuffled. Nine clusters have no measurable loss when shuffled.
- **Read with care:** each of the other 16 refitted clusters shows a rise of 0.1% to 0.2% of
  the loss with a standard deviation of about 0.2%, `product_cnt` included, which the final
  model never splits on. All 16 are positive, so the measure seems to have a floor of its
  own of about that size (not investigated; T53 describes the likely cause, a refit on a
  frame without one column draws other columns per tree). The two-standard-deviation rule
  keeps them out of the sentence; the table shows them.
- **Effects against EDA** (A168): of the 12 effect features, 6 are compared with EDA's lift
  and none runs against it; the other 6 are not among EDA's key features.
- **The notebooks hold their outputs now.** `test_notebooks_are_committed_without_outputs`
  fails until they are cleared, which has to happen before a commit.

**What to review first**
1. The six questions above, Q701 and Q702 first: they are about what pruning can be trusted
   with.
2. A167 and A168: both replace a rule the first build had and the ML audit measured as wrong.
3. Notebook 04 then 05 on a fresh run: the guide cells, the warnings where they fire, step 8
   of 05 (importance three ways, the effects against EDA).
4. `training/drop_refit.py` (123 lines) and `evaluation/views_importance.py` (184 lines).
