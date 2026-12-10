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

## Iteration 2 (2026-12-09): the answers to Q701 to Q706 and a second round of remarks
**State: built on the EDS's go, reviewed and verified; not committed.** §2.1 to §2.4 are the
answers as proposed (their "proposed" marks are of that moment), §2.5 the EDS's go, §2.6 the
batch as built, §2.7 what the reviews raised with the defaults A172 to A179, §2.8 Q717 with
the EDS's answer, §2.9 what was run. The facts of §2.1 to §2.4 come from the code as
committed (`0d58ba3`, which holds iteration 1) and from `r002`.

### 2.1 Q701 to Q706 and the defaults asked about, as answered
| Item | The EDS's answer | Outcome |
|---|---|---|
| Q701 Pruning's noise: per row or per client | "I’m okay with the per row noise, however at least on a measurement level we should be tracking the per-client noise with some warnings with regards to how it works and if it would result in materially different selections" | Per-row noise keeps deciding. The per-client bar is measured beside it and warned on: Q708. **Proposed** |
| Q702 A sturdier pruning rule | "What was the undo check? What would be your recommendation for the pruning rule? Like even in the bank we won’t always “know” what a real feature or noise feature is, especially on margins, so better come up with a transparent well-defined check which at least gives a proper framework with explained choices" | Explained and recommended in §2.2: Q707. **Proposed** |
| Q703 A Training warning on a direction against EDA's | "Even though different directionality could suggest multicollinearity or other problems, I feel single-feature correlation and multi-feature ML is different enough that this does not need a warning if clearly displayed already" | No Training warning. Closed. **No change** |
| Q704 EDA's and Feature Checks' warnings as records | "Not now, but put it in Phase 2 backlog" | A Phase 2 backlog row in `docs/roadmap.md`. **Done** |
| Q705 The package version | "0.X versioning is mainly for your entertainment honestly, so however you see fit" | One bump, to 0.6.0, when the review closes |
| Q706 A column-indexed parameter under drop and refit | "Please explain this question better" | Explained in §2.2; open at its default |
| A166 Drop and refit's coverage | "I don’t understand this, why does this only cover a part of the data?" | Explained in §2.2; stands unless vetoed |
| A167, A168 | "Please explain A167 and A168 better" | Explained in §2.2; both stand unless vetoed |

### 2.2 The explanations
**Q702. The undo check, and the rule recommended.** The undo check refitted the fold models
with and without the features pruning had nominated and put all of them back when the loss
rose at all. Two fits differ in the fifth decimal by chance, so it decided mostly by chance
whether pruning happened; it was dropped in iteration 1.

Today's rule is one seeded fit beside five noise columns: a feature is dropped when its
contribution share is no larger than the best noise column's. Its weakness is the single draw:
a column with no relation to the target beats the best of five noise columns one time in six,
and a weak real feature is kept or dropped by the seed. The rule recommended keeps the idea
and takes the chance out:
1. The pruning fit is repeated on R = 10 draws, each with five new noise columns and a new
   tree seed.
2. A feature scores a **hit** in a draw when its share is above that draw's best noise share.
3. A feature is kept with at least 5 hits of 10, else dropped; a `keep` protects as before.
4. What this guarantees: under "no better than noise" a hit has a probability of 1/6, so such
   a column survives with a probability of 1.5% (today 17%). A feature that beats the noise in
   80% of the draws is kept 99% of the time, at 60% 83%, at 50% 62%, at 40% 37%, at 30% 15%.
   - **Correction (the ML audit, after the build): the 1.5% is wrong.** It assumed ten
     independent draws. The draws share the column and the target, so a noise column that
     happens to fit the target a little wins most of its draws. Measured, a noise column is
     kept about one time in nine (§2.7, S1). The ten draws take the seed out of the verdict;
     they do not make a kept noise column rarer. The second sentence stands: it starts from a
     feature's own rate of hits.
5. What a person sees: each feature's hits of 10 in the selection table. A feature at 3 to 6
   hits is on the margin and shows as such; nobody has to know what is real.
6. The choices, all explained in the doc: five noise columns (the bar is the best of five,
   about the noise's 83rd percentile), ten draws (the cost), five hits (the error rate above).
- **The cost:** ten pruning fits for one. The whole selection took 6.6 s in `r002`, so under
  a minute more there; it grows with rows and columns.
- **What it does not fix:** a flag set on few rows is under-rated by the measure itself (the
  mean absolute contribution weighs it by how often it is set), and a pair that only works
  together is not seen. Both are a person's `keep` or the proposed `protect` (Q709).
- **The alternatives:** (a) the shares averaged over the draws, the same cost and no error
  rate to state; (b) each feature against its own shuffled copy, clients shuffled as blocks
  (the Boruta idea): fair to flags and to features constant per client at once, at twice the
  columns per fit and a build that needs its own simulation study. Not now; it is the next
  step if the hit counts show flags or per-client features on the margin.

**Q706. A column-indexed parameter.** Most parameters describe the model (depth, learning
rate). A few describe the columns by position or by count: XGBoost's `interaction_constraints`
(which columns may interact, by index) and `feature_weights` (one weight per column),
CatBoost's `ignored_features`, and a few more. `training.search_space` lets a config set any
library parameter as a constant, these included.
- The search and the final fit run on the full frame, where such a value fits.
- Drop and refit then fits a frame without one cluster's columns and passes the value as
  written: a list made for 38 columns meets 37, and the library stops with an error, or an
  index now names another column.
- It happens at the end of Training, after the whole search, so the run is lost. The monotone
  constraints and the categoricals are safe: the framework rebuilds them for the smaller frame.
- Nobody has hit it: no example sets such a parameter.
- *Options:* (1) the default: when a searched family's space sets one of these names, the run
  skips drop and refit and says so up front ("not available", with the reason); (2) refuse
  such a parameter at config load; (3) leave it as a known limit.

**A166. Drop and refit covers every row and only some features.** Each refit uses the whole
train split through the same client folds. The cap is on the features: only the 20 clusters
with the largest contribution share are refitted, since each costs K fold fits (20 × 5 = 100
fits, 41 s in `r002`; all 38 clusters would take about 78 s). At bank size a fold fit takes
minutes, and the clusters beyond the 20th hold little that the measure could see (its own
noise is about 0.2% of the loss). The others show "missing" in the table.

**A167. What the importance view may say.** Each cluster has two loss rises, shuffled and
dropped and refitted, each a mean with a standard deviation. A rise counts as measurable only
when its mean less two standard deviations is above zero. The sentence under the chart names
the clusters whose dropped-and-refitted rise is measurable ("the others cannot replace: …")
and never says the opposite. The reason is measured: the refit sees only large rises (a true
rise of one fold standard deviation shows 14% of the time), and on eight independent features
that nothing can replace, the first build's sentence would have called five replaceable. So
the view states evidence of need and never reads missing evidence as "not needed".

**A168. When an effect is against EDA.** For each group of a feature (a numeric's bin, a
categorical's level) two intervals are compared: the model's mean contribution in the group
(above or below zero) and EDA's lift in the group (above or below 1). A group agrees when both
are surely on the same side, opposes when surely on opposite sides, and counts for neither
otherwise. A feature is against EDA when more sample rows sit in opposing than in agreeing
groups. The first proposal, a rank correlation between the two, was dropped: it is negative
half of the time when the two are unrelated, and a flag's two groups always give +1 or −1.

### 2.3 The remarks
Numbered on from R89.

**The Training notebook**
- **R90.** "In the row contract positive_rate: rate 0.0241, max 0.5000, positive_rows 8476,
  known 352048 what does max mean?"
  - *Answer:* the config's `data.rate_band.max` (default 0.5), a ceiling on the positive rate
    of the eligible window: above it the run stops, since a rate above one half usually means
    a wrongly built target. `known` is the rows with a target, `positive_rows` the positives;
    every client, before the split and any sampling.
  - *Update:* the line prints `rate_band.max` instead of `max`. **Proposed.**
- **R91.** "Please explain again what drop and refit is?"
  - *Answer:* for each of the 20 most important clusters, the model is trained again without
    that cluster's features (same family, same settings, same client folds, no new search),
    and the out-of-fold loss is compared with the full model's. A rise means the other
    features could not make up for the cluster. Shuffling asks something else: how much the
    model as trained leans on the feature. A model can lean on a feature that others could
    replace, so the shuffled rise is usually the larger one. Evidence only; nothing is chosen
    on it. **No change.**
- **R92.** "What happens if an EDA key feature would be dropped by the cluster (or any other)
  pruning rule? It doesn’t get dropped, right? Also, would make sense to create (another)
  parameter for “protected” features, which are not key (because that’s mainly for EDA
  analysis) but preferred by user or business to be in the model (I know it can be saved by
  “include” decisions but that’s always more cumbersome). This was brought to my attention
  because the very first cluster rule is that you drop relationship_days for
  relationship_months_trap_redundant which is a bit tricky, not an issue in itself but brings
  up the question around what happens with very similar concordance features within a cluster
  and especially if the user would have a preference around it."
  - *Answer:* it does get dropped. No rule reads the key features; only an audit-log `keep`
    protects (an `include` only reverses an `exclude`). In `r002` no key feature was dropped:
    all six in force are in the model. Within a cluster the highest train concordance wins,
    however small the gap: `relationship_days` lost by 0.511939 against 0.511964. A kept
    member is never dropped, but it does not represent its cluster either: a better member
    stays beside it. In that cluster the winner then failed the floor (0.511964 against its
    bar of 0.512253), so the cluster has no feature in the model; `relationship_days` would
    have failed it too.
  - *Update:* a config list of protected features (Q709), and the floor before the cluster
    rule (Q710). **Proposed.**
- **R93.** "Remind me, why are floor thresholds take a few different values for different
  features?"
  - *Answer:* the bar is 0.5 + 2 · SE and the standard error is the feature's own: it depends
    on the feature's rows with a value and on its kind. In `r002`: numerics about 0.512 to
    0.513, categoricals about 0.518 to 0.520 (their SE carries a factor of 1.5 for the
    cross-fitted level order), a numeric that is 89% null 0.525, and a feature that passes on
    its nulls 0.51 (the SE floor of 0.005). **No change.**

**The Evaluation notebook and report**
- **R94.** "What is validation ap?"
  - *Answer:* the average precision (the area under the precision-recall curve) on the
    validation period. `r002`: 0.1205 (0.1085 to 0.1373), the single-feature baseline 0.0606,
    a random order the base rate (about 0.024).
  - *Update:* the tables' headers spell the metric out. **Proposed.**
- **R95.** "How is ROC curve and capture curve different?"
  - *Answer:* the same height (the share of positives found), another x axis: the ROC counts
    the share of negatives passed, the capture curve the share of all rows, which is the list
    size. At a low base rate nearly every row is a negative, so the two almost coincide: in
    `r002` the x values differ by at most 0.012 and the areas are 0.790 and 0.783.
  - *Update:* Q712. **Proposed.**
- **R96.** "Declared sizes and whatever you add to them (1% to 50%) in section 5 should be
  different tables as one of them will be much more used than others"
  - *Update:* two tables: the declared sizes first, the grid of other depths under it.
    **Proposed.**
- **R97.** "What is in observed_to_expected and list_share in Section 7?"
  - *Answer:* `observed_to_expected` is the level's positives over the sum of its scores: 1
    when the model is calibrated on that level, above 1 when it predicts too few.
    `list_share` is the level's share of the list (the first configured slice, cut per
    period), to read beside `population_share`: in `r002` one segment is 1.0% of the
    population and 37.8% of the top 1%.
  - *Update:* the view's caption says both in one line each. **Proposed.**
- **R98.** "What does a shuffled cluster mean? You are just changing values randomly? Also, if
  the SD includes zero for either the shuffled or dropped chart, it means the feature is not
  proven to be measurably required? Also, are deviations calculated on folds separately or
  pooled?"
  - *Answer:* yes: on a sample of 50,000 test rows the cluster's columns get the values of
    other rows (one reordering for all its members, so they stay consistent with each other),
    the model scores again and the loss is compared; five times. Its standard deviation is
    over those five reorderings of the same rows. Drop and refit's is over the five folds'
    paired differences, fold by fold, not pooled. And yes on the reading, with one catch: the
    rule is two standard deviations and the chart draws one, so a whisker clear of zero is
    not yet "measurable". Not measurable means not shown, never "not needed" (A167).
  - *Update:* Q713. **Proposed.**
- **R99.** "One question for the waterfall plots: as log odds are not exactly linear, are the
  bar sizes comparable to each other within a plot? How about across plots?"
  - *Answer:* within a plot yes, in log-odds: the bars add up exactly from the base value to
    the row's margin, and a bar of +0.69 doubles the odds wherever it stands. They are not
    comparable in probability points. Across plots the unit is the same, but each plot has
    its own axis range today, so not by eye. The bars are on the model's margin, before the
    calibration (slope 1.026 in `r002`).
  - *Update:* one scale for the three plots, and the caption says how to read a bar.
    **Proposed.**
- **R100.** "In the effect feature plots, it’s really hard to understand what the printed
  numbers on the charts are; after some thinking I know that it’s sample count on the left
  side and positive count on the right side, but especially given that it’s a sample so
  doesn’t represent actual counts, maybe the font size could be smaller for those and some
  explanation should be provided in the intro"
  - *Answer:* right, with one detail: the left number is the group's rows in the explanation
    sample (5,000 test rows), the right one EDA's positives in the group on its snapshot
    period. The font varies because the chart library fits each label to its bar.
  - *Update:* one small fixed font, each panel's title says what its number is, one line in
    the view's intro. **Proposed.**

**From guide 2**
- **R101.** "The in short section actually explains what happens better for some parts than
  the actual docs component; make sure that the level 2 part of docs incorporates what is in
  the review guide’s beginning properly"
  - *Update:* "How one run flows" in level 2 of `training.md` and of `evaluation.md` takes in
    each guide's run in order. **Proposed.**
- **R102.** "Remind me again, what is the exact definition of cells?"
  - *Answer:* EDA's counts table: one row per feature, period, bin (a numeric's quantile bin,
    a categorical's level, or null) and target bin, holding the rows and the target sum. Every
    window statistic is read from it, and a run's `analysis/` keeps the final features' rows.
    Evaluation's score cells are the same idea for scores: sums per part, period, score bin
    and target bin. **No change.**
- **R103.** "For both r001 and r002, bundle/model.json does not render as a proper dictionary
  (unlike bundle.json or manifest.json), are you sure that the format is right and then it’s
  just a UX issue?"
  - *Answer:* yes. It is XGBoost's own model file, written by the library as one line of
    47,095 characters; it parses as JSON (`learner`, `version`). The framework writes the
    other two, indented. It cannot be re-indented: `model_hash` is over its bytes and a
    changed file is refused. The editor's "Format Document" shows it as a tree; do not save.
    **No change.**
- **R104.** "Reading gate.py, was thinking that I understand a main rule is that one function
  does one thing, but wouldn’t it be more readable if both here and in other places, few-line
  checks/functions used at same pipeline points would be merged?"
  - *Answer:* agreed where the checks refuse the same kind of thing at the same point:
    `check_noise_names` and `check_derived_names` are one job (reserved names). Not where the
    merged function's docstring would need an "and" between two different refusals.
  - *Update:* Q715. **Proposed.**
- **R105.** "A140 and search refusals: This feels like an overkill for me to error out, the
  reports should clearly show what happens and user shall be trusted with somewhat informed
  parameter setting. This would also bring code simplification"
  - *Answer:* agreed for the settings that give a weak but valid run. Not for the ones that
    give a wrong model or a crash (class weights, a broken constraint, a metric undefined on
    a fold), nor for a setting that would be ignored without a word. The code gets little
    smaller: a warning record is as long as a refusal; the gain is fewer dead ends.
  - *Update:* Q711. **Proposed.**
- **R106.** "How does apply_cluster_rule differ from what we already established in EDA and
  if it doesn’t, why is a new long function needed? Same for the apply_floor, what of this
  hasn’t been calculated before?"
  - *Answer:* the clusters are not recomputed: they are Feature Checks', read from the
    ledger. What is new is the numbers the rules rank on: the concordance, its SE, the
    best-order concordance and the null indicator's, on train clients only
    (`train_statistics.py`, 238 lines). EDA's and Feature Checks' are over every client, test
    labels included, and an automated rule may not read those (`CLAUDE.md` §4.4); the split
    is not known when EDA runs. Two things have no earlier counterpart at all: the null
    indicator's SE and the null pattern. The rules themselves are 34 and 42 lines.
    **No change.**
- **R107.** "What are the implications of A139? In effect, for me how null matching pattern
  could emerge is a) like your example or b) from a data source unfilled for some clients. For
  the latter, what does “at most one feature cleared per Null pattern” mean and how does the
  one feature gets picked?"
  - *Answer:* in case (b) every column of the source has the same nulls, so "has no data in
    this source" is one piece of information. A column whose values have signal passes as
    always. Of the columns whose values have none, at most one is let in for the nulls' sake,
    and only when the nulls predict and no column of the group passed on its values (one that
    did already carries the same nulls into the model). The one picked is the member with the
    highest train concordance, a tie to the first; the others are dropped naming it. The
    limit: the masks must be equal row for row, so one differing row makes two patterns.
    **No change.**
- **R108.** "Can you remind me, when are fold_repeats above 1?"
  - *Answer:* only when the config sets `training.fold_repeats`; the default is 1 and no code
    raises it. The template advises 3 below 100 converting clients or 200 positive rows, and
    the `few_events_in_train` warning says so when it fires. **No change.**
- **R109.** "I think displaying feature importance as a percentage is a good idea, but how
  does it translate to regression? Also, for regression, as betas are effectively SHAP values,
  should that not be displayed also?"
  - *Answer:* unchanged: the share is a ratio within one model (a feature's mean absolute
    contribution over the sum), so the unit cancels; under a log-link objective it is a share
    of effects on the log scale. There are no betas: regression here is a continuous target
    fitted by the same four tree families, and no linear family exists. The effects view (the
    mean contribution per bin) is the trees' counterpart of beta times x.
  - *Update:* one line in `training.md` → "The predefined path (Phase 3)": a linear family
    shows its coefficients. **Proposed.**

**From guide 3**
- **R110.** "Do A96-A97 defaults matter in the sense that something else would be a reasonable
  choice?"
  - *Answer:* A97 no: it is plumbing, and no number depends on it. A96 at the margin: counting
    only rows with a known target would also be reasonable, and would change what share of a
    period a `top_n` list is wherever targets are still unknown. Both stand. **No change.**
- **R111.** "Why is evaluation/* such a big folder with so many python files? Feels a lot or
  me given we are just evaluating a model which has already been selected by training and we
  don’t do any registry here"
  - *Answer:* 4,937 lines in 18 modules (Training 3,214, EDA 2,584, Feature Checks 2,253),
    because it owns more than the metrics: scoring, cells, metric tables and slices 1,106
    lines; the report's views 1,112; the explanation tables 696; the model card, the drift
    reference and `evaluation.json` 708; `compare_runs` 480; the baselines 393; the
    orchestrator 424. The metrics part is long because every metric is computed from
    aggregates in Spark with a client bootstrap, never from rows on the driver. Nothing is
    unused. The 18 files side by side do break the repo's own layout rule.
  - *Update:* Q716. **Proposed.**
- **R112.** "Is there any statistical reasoning you can provide for your exact A93, A103, A152
  choices?"
  - *Answer:* a principle and a measurement, no formula. The principle: each tenfold deeper
    part of the top gets bins ten times narrower (0.9% up to 0.9, then 0.1%, 0.01%, 0.001%),
    so a list of any size down to 0.1% of the rows is cut inside a bin of 1% to 10% of its
    own size. The measurement: a grid with 0.1% bins at the top read average precision 4.7%
    low at a 1% rate and 61% low at 0.05%; this grid is within 0.0015. The counts (100, 90,
    90, 100) follow from the steps; three tiers would do for rates above 1%. **No change.**
- **R113.** "A94: Please explain, I don’t know what this is for"
  - *Answer:* it is how the intervals are made. A bootstrap redraws the clients with
    replacement many times and recomputes the metric. In Spark a redraw is done without
    moving rows: each client gets a random weight per replicate (0, 1, 2, …, drawn as Poisson
    with mean 1, which is what "how often was this client drawn" follows), computed from a
    hash of the client id, so a client's periods move together and two runs share the draws.
    `client_weights` is that weight column; the 2.5% to 97.5% range of the metric over the
    200 replicates is the interval. **No change.**

### 2.4 Questions from this iteration
Each with its default; a skipped one takes it.

- **Q707. The pruning rule: ten draws and a hit count (§2.2)?** *Default:* yes: R = 10, kept
  with at least 5 hits, the hits in the selection table. *Cheaper:* 5 draws, kept at 3 (a
  noise column survives 3.5% of the time).
- **Q708. The per-client measurement (Q701).** The same draws run a second time with the noise
  drawn per client; nothing is decided on them. The selection table shows each feature's hits
  under both, and a warning fires when the model's features that fall under the per-client
  bar hold at least 5% of the contribution share, naming them and saying how to read it (the
  per-client bar is the fair one for a feature constant per client and too strict for one
  that changes by period). *Default:* as described; it doubles the pruning seconds.
- **Q709. `training.selection.protect`: a config list of protected features?** A protected
  feature is measured by every rule and dropped by none, and it represents its cluster (the
  other members are dropped for it). A `keep` gets the same cluster behaviour. An open flag
  still holds a protected feature until a person decides, with a warning. *Default:* yes,
  under that name; a schema change (a new optional field).
- **Q710. The floor before the cluster rule?** Today a cluster's winner can fail the floor
  while another member would have passed (another SE, or its nulls), and the cluster is lost;
  in `r002` 2 of 20 winners failed the floor. With the floor first the winner is picked among
  the members that passed. *Default:* yes; it can change a run's selection.
- **Q711. Which search refusals become warnings?** *Default:* a family's share of one trial
  is raised to two with a warning (FLAML logs nothing on one trial); "the search tried one
  configuration only" and "trial 1 is not at the starts" become warnings. Everything that
  gives a wrong model or a crash stays a refusal, and so do the config-load checks of a
  setting that would be ignored.
- **Q712. The ROC and precision-recall view to the extended part?** *Default:* yes; Capture
  stays in the core.
- **Q713. The importance chart's whiskers at two standard deviations?** So that a whisker
  clear of zero is the rule. *Default:* yes.
- **Q714. Drop and refit's cap (A166).** *Default:* 20 stays.
- **Q715. Small checks merged.** *Default:* `check_noise_names` and `check_derived_names`
  become `check_reserved_names`; one sweep over `training/` and `evaluation/` merges the pairs
  that refuse the same kind of thing at the same point on the same inputs, and reports them.
- **Q716. Role subfolders for `evaluation/` and `training/`?** A move without a logic change
  (tables, explanation, views, records). *Default:* yes, when the review closes, since both
  guides cite the paths.
- Still open from iteration 1: Q706 (its default: skip drop and refit up front).

### 2.5 The EDS's answers and the go (2026-12-09)
"Proceed with changes according to my answers. Make sure you utilize reasonable model choices
for the different tasks"

| Item | The EDS's answer | Outcome |
|---|---|---|
| Q706 | "Default" | Drop and refit is skipped up front when a searched family's space sets a column-indexed parameter; built in the leftovers batch, a known limit until then |
| R90, R94, R96, R97, R99, R100, R101, R109 | "Change as proposed" | In the batch |
| R102 Cells | "This is very important for understanding, make sure it’s in the FAQ and in the EDA notebook at a prominent place" | An entry in `docs/guides/eda_fc_faq.md` and the opening guide cell of notebook 02 |
| R107 The null pattern | "Clear answer, but record this in the documentation as it wasn’t obvious" | `training.md` → Selection states the case of a source unfilled for some clients |
| Q707 Ten draws, kept at five hits | "Default" | In the batch |
| Q708 The per-client measurement | "Default, but mark it as a future potential simplification point" | In the batch; a backlog row in `docs/roadmap.md` and a line in `training.md` mark it |
| Q709 `training.selection.protect` | "Default" | In the batch |
| Q710 The floor before the cluster rule | "Default" | In the batch |
| Q711 Three search refusals as warnings | "Default" | In the batch |
| Q712 The curves view to the extended part | "No, keep them as-is, add a one-liner explanation for ROC vs capture" | Both views stay in the core; the curves view gains the line |
| Q713 The whiskers at two standard deviations | "No, keep them as one SD for now" | No change |
| Q714 Drop and refit's cap | "Default" | 20 stays |
| Q715 Small checks merged | "Default, make sure you do the sweep properly" | The reserved-name checks merged; a read-only sweep of both packages lists the candidates first, then the merges are applied |
| Q716 Role subfolders | "Default" | When the review closes |

### 2.6 The batch as built
1. **Selection** (`training/selection.py`, Q707 to Q710):
   - pruning runs ten draws, each with five new noise columns and its own tree seed; a feature
     is kept with at least 5 hits (`PRUNE_DRAWS`, `PRUNE_HITS`);
   - the same draws run again with the noise drawn once per client: `client_hits`, which
     decide nothing (a backlog row in `docs/roadmap.md` marks it as a simplification point);
   - `training.selection.protect`, a config list: measured by every rule, dropped by none;
   - the floor runs before the cluster rule, so a cluster's winner is picked among the members
     that passed the floor;
   - the selection table gained `hits` and `client_hits`; the selection view shows the hits of
     the dropped features, the features kept on the margin (hits below 7, or `client_hits`
     below 5) and the rule in one paragraph;
   - new warnings: `pruning_differs_per_client` (the model's features under the per-client bar
     hold at least 5% of the contribution share) and `protected_feature_not_in_force`;
     `pruning_without_yardstick` counts the empty draws per row and per client.
2. **The search** (Q711): a family's share of one trial is raised to two
   (`trials_raised_to_two`); "trial 1 is not at the starts" and "one configuration tried" are
   warnings (`search_not_at_starts`, `search_tried_one_configuration`). Every refusal that
   guards a wrong model or a crash stays.
3. **Checks merged** (Q715): `check_reserved_names` (the noise and the derived names). The
   sweep read about 355 functions of `training/` and `evaluation/` and found 12 groups of
   adjacent calls. Merged: `check_counts` and `check_kinds` into `check_panel` (one error that
   names the first six differences and counts the rest); `_check_resolved_config` and
   `_check_training_tables` into `_check_training_files`. Three one-line helpers with one
   caller were inlined. Left apart, each because the two refuse different things or at
   different points: `card.py`'s `_require` and `_check_evaluation`, `run_artifacts.py`'s
   `_check_training` and `_check_run_pieces`, the two warning builders in `_open_run`,
   `fit_train_encoder` and `encode_and_screen`.
4. **Evaluation's views:** the capture view as two tables, the declared slices and the fixed
   depths (R96); the strata caption (R97); one line on the ROC curve against capture (Q712);
   the waterfalls on one scale with its caption (R99); the effect charts' labels (R100); the
   metric names spelled out (R94); the row contract prints `rate_band_max` (R90).
5. **Notebooks:** "What is a cell?" in `docs/guides/eda_fc_faq.md` and in the opening guide
   cell of notebook 02 (R102); the guide cells of 04 (selection), 05 (curves, waterfalls) and
   the helper (the training tables).
6. **Docs:** level 2 of `training.md` and `evaluation.md` ("How one run flows", R101);
   `training.md` → Selection with the new rules, the case of a source unfilled for some
   clients (R107) and "What the rule guarantees, and what it does not"; `config.md`,
   `reporting.md`, `feature_ledger.md`, `model_bundle.md`, `modelling_faq.md`, the glossary,
   T54; D-140 (c) and (e), with the source of the noise-column idea checked (Kursa and
   Rudnicki 2010).
7. **Formats:** Training's stage json 4 and the per-run ledger 4; Evaluation's stage json
   stays 3. A run trained before is trained again; EDA's and Feature Checks' artifacts stay
   valid.
- **Not built, as answered:** the curves view stays in the core (Q712), the whiskers stay at
  one standard deviation (Q713), Q706 waits for the leftovers batch, the subfolders (Q716)
  and the version bump (Q705) for the review's close.

### 2.7 What the reviews raised
Four review agents read the batch (code, silent failures, compatibility, ML correctness). No
invariant is broken. Two findings of the ML audit changed what the EDS was told or what was
built; every other finding is fixed or listed with its reason.

- **S1. The "1.5%" of Q707 was wrong (my error, not the builder's).** Measured by the auditor
  on 20 simulated panels with the rule as built:

  | A column with no relation to the target | Kept by pruning |
  |---|---|
  | numeric, drawn per row | 66 of 600 (11%) |
  | numeric, constant per client | 56 of 200 (28%) |
  | a flag set on 5% of rows | 0 of 120 |
  | numeric, and it cleared a 2 SE floor on the same rows | 7 of 8 |

  The last row matters most: the floor and pruning read the same train rows, so a noise
  column that passed the floor by chance also passes pruning. *Default taken:* the rule the
  EDS approved stays (10 draws, 5 hits); every statement of 1.5% is corrected to the
  measurement (`training.md`, D-140 (e), the FAQ, the selection view's paragraph, the
  correction note in §2.2). The follow-up is Q717 (§2.8).
- **S2. The floor first could lose a null pattern the floor had cleared.** The floor drops the
  members of a null pattern for one carrier; the cluster rule could then drop the carrier for
  a cluster mate with other nulls, and the pattern was gone from the model. *Fixed:* the
  cluster rule keeps a member of each cleared pattern the floor acted on (`cleared_by`
  `null_pattern`). A first, wider fix kept a member of every cleared pattern and weakened the
  cluster rule for twins with their own null masks; it was narrowed before the reviews closed.

**Defaults taken, to veto by number**
- **A172** A `keep`, like a `protect`, represents its cluster: a stronger cluster mate is
  dropped for it (Q709's default, stated here because the audit pointed at it: before, the
  kept member competed and the stronger one won). **Vetoed by the EDS on 2026-12-10 (§2.10):**
  the strongest member represents again and a protected member stays beside it.
- **A173** The features kept by pruning on the margin are listed at hits below 7 of 10 or
  `client_hits` below 5 (the audit's note: only the dropped rows showed their hits).
- **A174** The per-run ledger holds no hits columns; the selection table holds them.
- **A175** `check_search` stays one function: its checks refuse at the same point on the same
  inputs (the rule of Q715 read the other way).
- **A176** The waterfall chart gets no finite check of its own on the base value. The check
  sits where the contributions are computed: a row whose contributions and base value do not
  sum to its stored margin fails loud, and that check now refuses a value that is not finite
  too (one line in `evaluation/explain.py`, after the reviews).
- **A177** A run of an earlier format is passed over as "other training settings" where the
  format is the real difference (compatibility review). The outcome is right (train again),
  and nothing of 0.x has left this machine.
- **A178** The effect charts say what their printed numbers are twice, in each panel's title
  and in the view's intro, as R100 asked.
- **A179** The baselines table's header "area under the ROC curve" is wide and stays spelled
  out (R94).

**Fixed without a question:** the per-client draws have their own seed; the per-client pass
reports its empty draws; a contribution share that is not finite fails loud; a family without
a ranged parameter gets no `search_tried_one_configuration`; `training.selection.protect` is
among the settings the audit log may record; the per-run ledger's version moved with its
columns; ten naming, docstring and comment points of the code review.

### 2.8 Q717: the pruning rule's constants
**Q717. Three draws of 45 noise columns, kept at 2 hits, in place of ten draws of 5, kept at
5?** *Recommended:* yes. *Until answered:* the rule stays as approved in Q707 (10, 5, 5).
- **The EDS's answer (2026-12-09):** "Keep it as built, but be transparent about metrics and
  add to phase 3 wishlist for this to be parametrized"
- **Outcome:** the rule stays (5 noise columns, 10 draws, 5 hits). The measured rates of both
  kinds of error and the variants' table are in `training.md` → Selection ("What the rule
  guarantees, and what it does not", "The constants are a trade-off"), D-140 (e) records the
  decision, the selection view's paragraph states both rates, and the Phase 3 wishlist in
  `docs/roadmap.md` holds the constants as config fields.

**Why the question.** Q707 was approved on my figure of 1.5% kept noise, which was wrong
(§2.7, S1). The lever for that rate is the number of noise columns: in one draw a column
unrelated to the target beats the best of m noise columns one time in m + 1, by construction.
More draws only take the seed out.

**Measured** (a researcher on Opus, a replica of the rule as built: 30 simulated panels of
1,600 to 4,000 clients × 6 periods, 460 to 1,130 events, 9 real features and 46 unrelated
columns each; scripts and draws in the session's scratchpad). A variant is noise columns ×
draws, kept at h hits. "Kept" columns are shares of the columns of that kind.

| Variant | Unrelated, per row | Unrelated, constant per client | Unrelated, cleared the floor | Real, AUC 0.54 | Real, AUC 0.52 | Time |
|---|---|---|---|---|---|---|
| 5 × 1, 1 hit (iteration 1) | 14.9% | 38% | 61 of 68 | 55 of 60 | 36 of 60 | 0.10 |
| **5 × 10, 5 hits (built)** | 11.3% | 29% | 68 of 68 | 55 of 60 | 33 of 60 | 1.00 |
| 5 × 10, 8 hits | 4.3% | 15% | 52 of 68 | 48 of 60 | 22 of 60 | 1.00 |
| 15 × 5, 3 hits | 3.3% | 15% | 54 of 68 | 48 of 60 | 24 of 60 | 0.59 |
| 25 × 4, 3 hits | 1.0% | 6% | 21 of 68 | 28 of 60 | 14 of 60 | 0.54 |
| 25 × 4, 2 hits | 3.0% | 12% | 46 of 68 | 41 of 60 | 20 of 60 | 0.54 |
| **45 × 3, 2 hits (recommended)** | 1.1% | 6% | 37 of 68 | 40 of 60 | 20 of 60 | 0.51 |
| 45 × 1, 1 hit | 2.1% | 7% | 45 of 68 | 41 of 60 | 17 of 60 | 0.17 |
| as many as features × 3, 2 hits | 1.3% | 5% | 43 of 68 | 32 of 60 | 9 of 60 | 0.57 |

- The per-row columns are 839 and the per-client ones 300 in all. A flag set on 5% of rows
  was kept by no variant (0 of 180): it gets too few splits to show anything.
- Every variant keeps the real features with an AUC of 0.57 and above (at least 58 of 60).
- A verdict that flips under another seed (12 panels, 660 columns): 99 for the single draw of
  5, 33 for the rule as built, 24 for 45 × 3, 31 for 45 × 1.
- The built rule's figures repeat the audit's (11% and 28%).

**What it shows**
1. Ten draws bought stability, not a lower rate: 14.9% became 11.3% at ten times the cost.
2. 45 × 3 at 2 hits gives the rate I promised (about 1%), also cuts the per-client columns
   from 29% to 6%, is about as stable under the seed (24 flips against 33; among the real
   features 10 against 6), and takes half the time.
3. Its price is weak real features: at an AUC of 0.54 it keeps 40 of 60 where the built rule
   keeps 55, and at 0.52 20 against 33. Such a feature shows in the dropped table with its
   hits, and a `keep` or `protect` holds it.
4. **No variant stops a column that cleared the floor by chance** (31% at best, 100% as
   built). The floor and pruning read the same train rows, so what fooled one fools the
   other. Only rows the selection never saw can tell: Evaluation's importance on test rows
   (no measurable loss when shuffled) is where such a feature shows. Running the floor and
   pruning on different clients would fix it at half the data for each; not proposed now.

**Why I recommend the change.** Pruning's use here is a shorter list to sign off, source
and monitor; a kept noise column costs that for the model's whole life, a dropped feature at
an AUC of 0.52 to 0.54 costs little accuracy and a person can put it back. The rule's error
rate would be stated by construction (one in 46 per draw) instead of measured after the fact.

**Options**
- **(a) 45 × 3, 2 hits** (recommended): constants, texts and tests change; the per-client
  measurement stays.
- **(b) as built:** when keeping weak real features matters more than a short list. Then the
  ten draws are hard to justify against (c).
- **(c) 45 × 1:** a sixth of the time, 2% kept noise, as seed-stable as the built rule; the
  hit count leaves the tables.
- With (a) or (c) the per-client measurement has less to show (6% against 29%), which is the
  simplification marked in Q708; it was not measured in this study, so it stays for now.

**Limits of the measurement.** The replica prunes all 55 columns, where a run prunes only
what the floor left; 61 of the 68 floor-clearing columns were picked from a larger pool to
reach that count; real features are 60 per strength level; the panels are smaller than a
bank's (with more events a real feature should be kept more often; not measured); the
per-client pass was not run.

### 2.9 What was run, and what to review first
**Checks**
- **The full suite with the slow tests: 1,382 passed, none failed,** in 46 min 43 s by
  pytest's clock, after the fix round. Edited after it started: docs, and one sentence of the
  selection view's paragraph (`PRUNING_RULE`), whose module's non-Spark tests pass (34).
- `ruff check` and the format check on `src` and `tests`: pass.
- A Spark batch over nine test files before the fix round: 146 passed.

**The fresh run, `r003`** (notebooks 04 and 05 executed in place on
`conf/local/cc_acquisition.yml`: the canonical data, 50 trials; 9 of 9 and 17 of 17 code
cells, no error):
- **Selection:** 124 features in force. The floor dropped 17 (of the 107 that passed, 96 on
  the value, 6 on the best order, 5 on their nulls); the cluster rule dropped 53; pruning
  dropped 14 of 54, each with 0 to 4 hits. 40 final features: `r002`'s 38 and two more
  (`cc_bal_0_5_months_avg`, `outflow_casa_cnt_0_2_months_avg`). No null pattern needed the
  cluster rule's exception in this run.
- **Kept on the margin:** 13 of the 40, listed under the dropped features. Three passed with
  5 hits and one with 6; all 13 are under the per-client bar (`client_hits` 0 to 4), some
  with 10 hits per row. Together they hold 3.6% of the contribution share, under the
  warning's 5%, so `pruning_differs_per_client` did not fire.
- **The model:** XGBoost again, out-of-fold log loss 0.098350 (`r002`: 0.098288); test AUC
  0.7902 and validation 0.7955 (`r002`: 0.7899 and 0.7945); test log loss 0.09642 (0.09640).
  The same model to the third decimal, with two more features.
- **Seconds:** Training 575 by its laps (frames 31, selection 140, search 346, fold models 4,
  drop and refit 52, final fit 1); Evaluation 107 (scoring 18, tables 54, explanation 35).
  **Selection took 140 s where it took 7:** twenty pruning fits for one.
- **Warnings:** Training one (`feature_without_split`, 6 features, four of them among the
  13 on the margin); Evaluation none.
- **Evaluation:** the others cannot replace four clusters (`onboarding_channel`, `income`,
  `subsegment`, `preferred_channel`); none of the 6 effect features compared runs against
  EDA's lift.
- **Notebooks 04 and 05 hold their outputs now.** `test_notebooks_are_committed_without_outputs`
  fails until they are cleared, which has to happen before a commit (the suite ran before
  them).

**What to review first**
1. A172: a `keep` now represents its cluster, so a stronger cluster mate is dropped for it
   (vetoed and changed on 2026-12-10, §2.10).
2. Notebook 04's selection view on `r003`: the dropped features with their hits, the 13 kept
   on the margin, the rule's paragraph with both measured rates.
3. `training.md` → Selection: "What the rule guarantees, and what it does not" and "The
   constants are a trade-off".
4. Notebook 05: the capture view's two tables, the waterfalls on one scale, the effect
   charts' labels, the line on the ROC curve against capture.
5. Pruning's cost: 140 s here, about half of it the per-client measurement by construction
   (the same fits a second time; the simplification point of Q708).

### 2.10 The EDS's remarks of 2026-12-10, the answers and Q718

**The EDS's words**
1. "I have answered 'Still waiting by your earlier answers: Q706 (leftovers batch), the role
   subfolders and the bump to 0.6.0 (at the review's close)' all, all of them yes/default"
2. "A172. How hard would it be to have the strongest cluster mate also being kept besides a
   keep/protect feature? I feel this current implementation way would actually result in
   performance loss, and where this clustering would really be important (loads of similar
   features), it doesn't weaken selection strictness by a lot. This could put 'Loss when a
   cluster is shuffled or dropped' chart a bit in question, which it already is, because I
   feel that while I think this would be an immensely important chart, due to
   multicollinearity, I'm not sure it accurately represents loss properly right now, what do
   you think? (My example is that outflow_casa_bills_vol_0_5_months_avg
   inflow_casa_salary_vol_0_5_months_avg outflow_casa_cnt_0_5_months_avg are all top 10
   features currently but shown to be very replaceable, because the top 20 has six of these
   kinds of features which are probably pretty correlated with each other."
3. "One thing you haven't reported on recently is how the current 'final' feature set of 40
   features overlap with 'ground truth', so whether the final feature set correctly
   represents the actual data, which is measurable now."
4. "The the effect charts' labels are overlapping each other (left and right side), make it
   work and also make it smaller from than the title"

**Outcomes**
1. **Nothing waits for an answer.** Q706, Q716 and the bump to 0.6.0 are settled at their
   defaults; they are built at the times those defaults name (the leftovers batch, the
   review's close), on the EDS's word that the review closes.
2. **A172 is changed** (one line in `apply_cluster_rule`): the member with the highest train
   value represents its cluster, protected or not, and a weaker protected member stays beside
   it as `protected`. `r003` has no protected feature, so its selection is the same. Test,
   `training.md` → Selection, `config.md` and D-140 (e) follow.
3. **The loss chart: right per feature, blind to families.** Its units are the ledger's
   redundancy clusters (|correlation| from 0.9), and the cluster rule leaves one member of
   each, so in `r003` all 40 units are single features. Measured against the truth (below), a
   feature alone is often replaceable where its family is not. Q718 proposes the fix.
4. **The effect chart's x titles** are two lines (the name, then the note) at 10 pt against
   the panel titles' 14 (`EFFECT_AXIS_TITLE_SIZE`); seen in a browser render of `r003`'s
   longest name, no overlap. Notebook 05 was run again on `r003`.

**The final 40 against the generator's truth** (62,677 labelled test rows of 12,000 clients,
joined to the oracle's hidden traits and true probability; scripts and tables in the session
scratchpad, nothing in the repo)
- **The truth's named drivers are all in the model:** `onboarding_channel`, `income` (the
  minimum-income rule), `subsegment` (the segment shares) and `salary_transfer_flag`, with
  51% of the contribution share. The onboarding wave does not apply: no eligible row is in
  its first 90 days, and `relationship_days` has no signal there, so the floor dropped it
  rightly.
- **No planted bad column reached the model.** Of the 30 trap columns, 21 are held out by
  their flags, 8 unflagged controls fell at the floor, and the honest score is in, as
  designed (23% of the contribution share).
- **The selection lost almost none of the true signal.** A boosted model predicts the true
  log-odds with an out-of-fold R² of 0.886 from the final 40 and 0.888 from all 124 features
  in force.

| Hidden trait (its weight in the card's truth) | R² from the 40 | R² from the 124 |
|---|---|---|
| credit (0.6) | 0.39 | 0.39 |
| activity (0.3) | 0.47 | 0.49 |
| digital (0.3) | 0.68 | 0.72 |
| wealth (through income and segment) | 0.52 | 0.53 |
| cross-border (none) | 0.14 | 0.34 |

- **The model against the ceiling:** test AUC 0.783 on these rows against 0.799 for the
  truth's own three-month probability (gap 0.016, 95% interval 0.010 to 0.024, by client
  bootstrap); the margin's rank correlation with the true probability is 0.91. The largest
  trait, credit, is barely visible in the data (`bureau_score` alone, rank correlation 0.5):
  that, not the selection, is most of the gap.
- **13 of the 40 carry the truth; 27 add nothing of their own.** Dropping one feature at a
  time, 13 lose true signal (the honest score, `onboarding_channel`, `income`,
  `bureau_score`, `subsegment`, three casa flow features, `salary_regularity_score`,
  `app_sessions_30d`, `salary_transfer_flag`, `login_digital_mobile_cnt`,
  `preferred_channel`); those 13 alone reach an R² of 0.883 against 0.884 for the 40 (three
  folds). The other 27 are mostly second proxies of a trait the 13 already carry. Four are
  unrelated to the card's truth (`months_since_last_fx`, `fx_vol_0_5_months_max`,
  `residence_days`, `loan_personal_maturity_months`; 3% of the contribution share), and the
  first passed pruning with 10 hits.
- **The 13 kept on the margin are none of the 13 carriers.** Every carrier has `client_hits`
  of 5 or more; every feature on the margin has fewer and adds nothing against the truth
  (together 0.001 of R²). One run on one dataset, so a pointer for Q708 and the wishlist
  item on pruning's constants, not a finding to act on.
- **Families against single features** (the loss of true R² when dropped):

| Family (|rank correlation| from 0.7) | One at a time, summed | Together |
|---|---|---|
| `outflow_casa_cnt` over 3 and 6 months | 0.0010 | 0.0034 |
| `salary_transfer_flag`, `inflow_casa_salary_vol_0_5_months_avg` | 0.0009 | 0.0021 |
| four casa flow features (inflow, cash, bills, inflow's spread) | 0.0059 | 0.0047 |
| five login features | 0.0004 | 0.0004 |

**Q718. The loss chart by correlated family?** Today a unit of the two loss tables is a
redundancy cluster of the ledger, which after the cluster rule is one feature. Options:
(a) for these two tables only, group the final features into families on train rows
(average-linkage clusters on the absolute rank correlation, from 0.7, a constant in code),
shuffle and drop a family together, and list its members; a feature without a family stays a
unit; the tables keep their columns (`members` is a list already) and the refits become
fewer; (b) keep the chart per feature and add one sentence on how to read "replaceable";
(c) both levels in one table. *Default:* (a), built with the leftovers batch. At 0.7 `r003`
has 7 families over 19 features and 21 single features; at 0.5 `income` and
`onboarding_channel` merge into wide families and the top drivers blur.
- **The EDS (2026-12-10):** "I want both tables, so keep the current one as-is but give a
  better title (cluster is confusing), then do the family version where a table underneath
  explains what is represented by what"
- **Outcome:** option (c), built now, not with the leftovers batch. The chart per redundancy
  cluster stays and is titled by feature; under it a second chart per family (final features
  whose association on the train rows reaches 0.7, average linkage), with a table that lists
  each family's members. Training refits the largest 20 units of each level and Evaluation
  shuffles them; a unit both levels share is measured once.

**Q719. Prune a little further?** Asked by the EDS on 2026-12-10: "As '13 of the 40 carry the
truth' means we are still somewhat conservative with feature pruning, what would be some small
tweaks that would get us a bit further without significant risk increase to drop an important
feature?" Measured on `r003` against the truth (R² of the true log-odds, 0.8841 for the 40;
a carrier is one of the 13 features with true signal of their own):

| Tweak | Features left | Carriers lost | R² |
|---|---|---|---|
| (a) drop the features the final model never splits on | 34 | 0 | 0.8843 |
| (b) 8 hits of 10 instead of 5 | 34 | 0 | 0.8839 |
| 9 hits of 10 | 31 | 0 (the weakest carrier has 9) | 0.8836 |
| 10 hits of 10 | 26 | 1 | 0.8832 |
| `client_hits` of 5 as a second bar | 27 | 0 (the weakest carrier has 5) | 0.8831 |
| a contribution share of 0.5% at least | 17 | 1 | 0.8825 |
| the redundancy threshold at 0.85 instead of 0.9 | 35 | 1 | not run |

On the simulated panels 8 hits keep 4% of the per-row unrelated columns (11% at 5 hits) and
15% of those constant per client (29%), every real feature from an AUC of 0.57 (150 of 150),
48 of 60 at 0.54 (55) and 22 of 60 at 0.52 (33), at no extra time. *Default:* (a) and (b)
together, about 31 features on `r003`; the other rows are not proposed (the per-client bar
is unmeasured on real features, a share cut depends on the feature count, a lower redundancy
threshold merges two carriers). (b) changes Q717's answer (the constants stay).
- **The EDS (2026-12-10):** "Do a) and raise the bar to 7 hits for b)". Then: "Start the
  build. After the build, only run narrow tests to check if the changes work, no need for a
  full suite. Do rerun the notebooks though."
- **Outcome:** (a) a fourth selection rule, `unused`: after the search the final model is
  fitted, the features it never splits on are dropped (a protected one stays) and it is fitted
  again until every feature left has a split; the out-of-fold numbers are then the final
  list's. (b) `PRUNE_HITS` is 7 (measured on `r003`: 36 features left at 7 hits, no carrier
  lost, R² 0.8841; on the simulated panels 5.7% of the per-row unrelated columns pass at 7
  against 11% at 5, and 20% of those constant per client against 29%). This replaces Q717's
  answer for that one constant.
- **A180 (confirmed).** The `unused` rule has no switch of its own: it runs
  when `training.selection.prune` is on, as the second half of importance pruning, so no
  config field is added.
- **A181 (confirmed).** The margin list shows hits below 9 (was 7, now the bar itself); its
  per-client bar and the `pruning_differs_per_client` warning follow `PRUNE_HITS` to 7.
- **The EDS (2026-12-10):** "A180 and A181 are fine, continue"

**Q718 and Q719 as built (2026-12-10; run `r004`, nothing committed)**
- **Selection on `r004`:** 124 in force; the floor drops 17, the cluster rule 53, pruning at 7
  hits 18 (36 left), the `unused` rule 7 in four fits of the final model: **29 final
  features** (40 in `r003`). All 13 features with true signal of their own are in; the
  weakest, `login_digital_mobile_cnt`, has 9 hits. The four unrelated to the card's truth are
  still in (they pass the noise bar and the model splits on them).
- **Nothing lost:** test AUC 0.7904 (0.7902 in `r003`), test log loss 0.09637 (0.09642); the
  R² of the true log-odds from the final list 0.8837 (0.8841 from `r003`'s 40). Fold loss,
  first dealing: 0.098337 on the searched 36, 0.098286 on the final 29. No warning in
  Training or Evaluation.
- **The family chart shows what the remark suspected.** Three families of two or more on the
  29: `salary_transfer_flag` with `inflow_casa_salary_vol_0_5_months_avg` (each alone +0.05%
  of the loss when dropped, not measurable; together +0.25% ± 0.11%, measurable); three casa
  flow features (together +0.13% ± 0.07%); the two `casa_bal` features (+0.06% ± 0.17%).
  Fewer families than the 7 counted on `r003`'s 40: the login features and the second
  `outflow_casa_cnt` window are no longer in the list.
- **What the reviews changed** (code-reviewer, compat-guardian, the ML audit; no blocking
  issue): the stage formats go to Training 5 and Evaluation 4; `judged_model` in
  `training.json` gains `searched_features`, `final_features` and `final_list_loss`, and
  `training.json` gains `pruning: {draws, hits}`; the margin list leaves out what the
  `unused` rule dropped; the line shown without a family of two says "none of the families
  Training refitted"; "such a feature costs the model nothing" is qualified (with column
  sampling below 1 the refit is a new draw).
- **Tests:** narrow only, on the EDS's word: 193 without Spark and 58 with it (Training, the
  run contract, Evaluation) on the final code; a wider Spark pass of 117 before the review
  fixes. Notebooks 04 and 05 ran in place on `r004` (9 of 9 and 17 of 17 code cells, no
  error). The full suite was not run.

**Q720. Refuse a column-indexed constant in the search space while a rule narrows the
frame?** A constant in `training.search_space` that names columns by position (XGBoost's
`interaction_constraints`, CatBoost's `ignored_features`) is passed as written; since the
`unused` rule narrows the frame after the search, its positions would name other columns in
the kept model, silently. No config sets one. *Default:* refuse it at config load while any
selection rule is on, in the leftovers batch. **Open.** It widens Q706 (the same
parameters under drop and refit; answered "Default": skip drop and refit up front): one
refusal at config load would settle both, so Q706's skip would not be built.

**A182 (default).** "Family" now names two things: a model family (`lgbm`, …) and a family of
associated features. The reports and the docs say "family of features" where the second is
meant; the glossary has no entry of its own for it. The EDS may ask for another word.

**The EDS (2026-12-10):** "Q720 default, A182 is fine, all A173-A179 also fine. What else
you'd build and test before we close this review?"
- **Outcome:** Q720 is settled at its default (refuse a column-indexed search-space constant
  at config load while any selection rule is on; it replaces Q706's skip). A182 and A173 to
  A179 are confirmed. No default of iteration 2 is open. The closing list was answered in
  chat and waits for the EDS's go.


**The EDS (2026-12-10):** "Okay, do everything except for Build 4. (worknotes handled after
this). Make sure you update local cc_acquisition as well with the changes, add the protected
feature there as well (feel free to pick one which makes sense). Try to finish it in maximum
of three hours and be reasonable at model picks and token usage."
- **Built:**
  - Q720 as an unconditional refusal: a `training.search_space` parameter that names columns
    by position (`COLUMN_INDEXED_PARAMETERS`) fails at config load. **A183 (default, stricter
    than the answer):** not only while a selection rule is on, because drop and refit narrows
    the frame with every rule off too; the conditional form would have needed Q706's skip as
    well. The EDS may ask for the conditional form.
  - Q716: `training/` into `features/`, `fitting/`, `records/`; `evaluation/` into `metrics/`,
    `explanation/`, `views/` (`core.py`, `summary.py`, `explain.py`, `importance.py`,
    `report.py`), `records/`; `run.py` and `compare.py` stay on top. A move, no logic change;
    `check_card_inputs`' public path is now `core_modelling.evaluation.records.card`.
  - 0.6.0; `docs/UPDATES.md` and `docs/roadmap.md` synced; the doc-writer's Evaluation,
    reporting and ledger text read in full, nothing to fix.
  - `conf/local/cc_acquisition.yml` protects `casa_bal` (loses its redundancy cluster) and
    `product_cnt` (no split in `r004`).
- **Tested:**
  - Determinism: `r005` (command line) and `r006` (notebook 04) on the same config have the
    same model hash, feature signature, recipe hash and per-run ledger.
  - Protected features: `casa_bal` shows `cluster_outcome: protected` and stays in the model
    (5 splits). `product_cnt` got one split in this model, so the `unused` rule passed it; the
    rule's `protected` outcome has still run in unit tests only. 33 final features (37
    searched, 4 dropped by `unused` in 2 fits); test AUC 0.7907, log loss 0.09643 (`r004`:
    0.7904, 0.09637); no Evaluation warning.
  - Regression end to end (card spend of holders, the tests' variant on the canonical data, 50
    trials, EDA to Evaluation through the CLI, in the scratchpad): no warning in Training or
    Evaluation; 128 candidates, floor −24, cluster −48, prune −3, `unused` −12, 41 final; the
    fold RMSE is 16,569 on the searched list and 16,610 on the final one (+0.25%, inside one
    fold standard deviation of a drop-and-refit row); test R² 0.767, validation 0.740.
  - The importance view in headless Chrome (`r004`): both loss charts and the family table
    render; the family table's "shuffled" column wraps because the members column takes the
    width (cosmetic, not changed).
  - The full suite, once, on the final code: 1,376 passed in 29 minutes, 16 deselected (15
    by the repo's own marker, plus `test_notebooks_are_committed_without_outputs`, which fails
    until the outputs of notebooks 04 and 05 are cleared before a commit); `ruff check .`
    clean.
