# M2.4 major step 2, the records and register: review guide
**Status:** built 2026-12-15, uncommitted, for the EDS's review. From this review on the
contract of a registered version (C2) is frozen and step 3 builds on it; step 3 starts on the
EDS's word.
**Related:** [the plan](plan.md) (§5 major step 2, §4 C2, §11 the defaults) ·
[review 1](review_1.md) · [lifecycle](../../docs/components/lifecycle.md) ·
[model bundle](../../docs/components/model_bundle.md) ·
[config](../../docs/components/config.md) · [reporting](../../docs/components/reporting.md) ·
[target factory](../../docs/components/target_factory.md) · D-142, D-143, D-125

## 1. What the step delivered
- **What Target Factory to Evaluation write, changed for the last time before the move:**
  1. the target rule `flag_goes_down` beside `flag_goes_up`, with its own occurrences
     (`closures`); a NaN in a target or in a float source column is no label, counted and
     printed, and never stops a run by itself;
  2. the config's labels `product` and `activity`, outside the resolved-input hash;
  3. no file that travels names a run: the manifest, `bundle.json`, the card, the drift
     reference's sidecar, the three reports and their audit-log appendix;
  4. the sign-off's signature covers each final feature's name, kind, declared level order and
     monotone direction, and a `sign_off` entry stores them (`signed_features`);
  5. Training copies the EDA and Feature Checks reports it trained against into the run
     folder, and Evaluation writes a one-page card beside the full one;
  6. the split's and the bootstrap's draws are pinned by test, the level-factor hash is fixed,
     and `definition.json` sits beside every audit-log folder.
- **The version store** (`lifecycle/versions.py`): the next number, publish whole or not at
  all, open with every hash verified, list, fetch.
- **`register`** (`lifecycle/register.py`, `record.py`): the gate, the registration record,
  the refusal of a decision later than the sign-off, the `register` entry; CLI `register` and
  `registered`.
- **`init`** (step 4's free piece, built here): a new use case's folder from the clone.

Every stage format moved, so each EDA, Feature Checks, Training and Evaluation folder is run
again once, and every earlier sign-off is given again.

Tests: every test of the suite has passed on this step's code, in two runs: 1,417 of 1,496 in
the full run stopped at the EDS's word (2026-12-16), then the 79 it had not reached with the
`register` and card tests changed after the EDS's remarks (143 passed), and `test_register`,
`test_versions` and `test_code_rules` once more after the last edit (35 passed). `ruff check .`
is clean. Not run in this step: the four families' slow test, and the suite in one piece on
the final state; both run at the stage's close (m4.6).

## 2. Defaults taken while building: veto by number
Each is in the plan's §11. The two that change the frozen contract come first.

| No. | Default |
|---|---|
| A224 | The record's per-feature `null_share` and `unseen_share` (what a scoring batch is compared with) are the **test split's**, from Evaluation's features table. C2 said "in train": the train frame is counted after sampling, so its null share depends on outcomes under negative downsampling, and a categorical's unseen share in train is zero by construction. The per-run ledger therefore gains no `unseen_share` column. |
| A225 | The registered card's `sign_off` block also holds `later_decisions` (a final feature the log excluded or held between training and the sign-off), and both card pages print one line per item below the sign-off. Before, only the printout and the record named them. A decision later than the sign-off refuses the run (Q878, settled 2026-12-16). |
| A220 | `product` and `activity` stay out of the resolved-input hash, so a label set after training reruns nothing. `register` takes both from the config passed in, into the record and the registered card, and compares that config with the run on the entity and the data-definition hash only. |
| A222 | `register` run again writes the missing log entry for a version already published with this run's own model (same entity, data definition, resolved input and training time) and publishes nothing. A model another run or workspace registered is refused: the model hash covers the model alone. |
| A226 | `register` reads every record of the use case strictly, so a version whose record is missing or of another format blocks later registrations of that use case until its folder is removed by hand or the pin is raised. The listing shows such a version as a row with the reason. |
| A227 | A damaged version is never scored and never repaired: the advice is to train the run again and register the new run, since a run the log names as registered is refused whatever happened to its folder. |
| A228 | A `sign_off` entry whose `by.kind` is not `person` is refused by the log's reader (`CLAUDE.md` §4.13). Only `record_sign_off` writes one, always as the current user. |
| A229 | Every stage json takes its next format number: EDA 6, Feature Checks 5, Training 6, Evaluation 5. A report written before names runs in its audit-log appendix and would be copied into a version, so an older folder is refused and its stage rerun. |
| A230 | `matched_share` in the record is flat, `{source: share}`, for the joined feature sources only: a scoring call joins no target. |
| A231 | The encoder's `raw_type` is null when train held no value of the feature; a categorical whose train values are of mixed types is refused at fit, since no raw type can be named. |
| A232 | The one-page card ranks features by their out-of-fold contribution share in train and prints every eligibility step; nothing is cut to fit. |
| A233 | `init <folder> --config <name>` copies the guided notebooks and the template, names the config in both, leaves an existing file alone and leaves the dev-only notebooks behind. |
| A234 | An existing `definition.json` is read at every write: one that does not parse or names another data definition stops the write, naming the file. |
| A235 | A note on `register` is one line; a line break is refused. |
| A236 | The passed-over warning (a later run exists) gives a count, since a report names no run. The 1→0 occurrences column is `closures` (extends A210). |
| A223 | `open_version` is a `with` block that keeps the verified local copy while it runs. It is not in the Public API table: Inference imports it from `lifecycle/versions.py`. |
| A221 | The retired `inference:` section is removed from your untracked `conf/local/cc_acquisition.yml`, which the loader would otherwise refuse. |

Built as one piece where the plan had two: the JSON removals (m2.7) went in with the documents
(m2.2) and the card (m2.4). `publish_version` takes the version as an argument.

Three questions, all answered on 2026-12-16 (verbatim: [answers](answers.md) → Review 2).
Q878: yes, `register` refuses a run with a decision later than its sign-off; signing off again
registers it as trained (built). Q879: the default. Q880: the refusal stays.

- **Q878, a decision made after the sign-off.** A person can exclude a final feature, or a
  screen can flag it, after the run was signed off; today `register` names it (printout,
  record, card) and registers the run as trained. Should `register` refuse until a new
  sign-off is given after that decision? Default: no, as D-142 (a) has it (a run is registered
  as it was trained; the decision is applied by training again).
- **Q879, what the sign-off covers for an unordered categorical.** The signature covers a
  feature's name, kind, declared level order and direction. It leaves out how unordered
  categoricals are coded (`native` or `codes`) and which of their levels the encoder kept or
  pooled, so a retrain that changes those stays signed off. Should they be covered? Default:
  no (they follow from the data and a training setting, like hyperparameters; a person defends
  which features enter and in which direction).
- **Q880, a categorical with values of mixed types in train.** `fit_encoder` now refuses it
  (A231), where before it was encoded as text. Keep the refusal? Default: yes (scoring compares
  the arriving type with the stored one, D-143 (c), and a mixed column has none).

## 3. What to read, in order
About an hour and a half. The tests are not on the list except one.

1. **`docs/components/lifecycle.md`**: Level 1 and 2, then "The gate", "Registered once",
   "Publishing", "Limits" and the contract's two tables. Right: every key of
   `registration.json` is in the table once, with where it comes from; nothing says
   "specified" except M3's part.
2. **`src/core_modelling/lifecycle/register.py`** (452 lines, whole; it is past the module
   guideline and stays whole until M2.4's last step, as settled in review 1). Order:
   `register`, `_gate`, `_evaluation_files`, `_check_not_registered`, `_published_with` and
   `_is_this_run`, `_later_decisions`, `_check_signed_after`, `_stage_version`, `_record_entry`.
   Right: the gate reads each file once into `Gated`; nothing is written to the shared root
   before `publish_version`; the log entry is written inside the staging block, right after
   the publish; the run folder is never written.
3. **`src/core_modelling/lifecycle/record.py`** (194 lines): `build_record` against the
   contract's table. Right: every value comes from a file the gate read or from the log; no
   run number; `_test_shares` and `_matched_shares` fail loud on a missing piece.
4. **`src/core_modelling/lifecycle/versions.py`** (459 lines): `publish_version`,
   `_check_copy`, `_move_into_place`, `open_version`, `_verify_folder`, `_listing_row`.
   Right: the only way into a version's name is one rename that refuses an existing name; an
   open checks every file's hash, the model hash and the resolved config's hash before it
   yields.
5. **`src/core_modelling/config/identities.py`** → `SIGNED_KEYS`, `signed_features`,
   `feature_signature`; **`config/replay.py`** → `Entry._check_sign_off`, `signed_off`.
   Right: the log's reader recomputes the signature from the entry alone; an entry without
   `signed_features` loads and covers nothing.
6. **`src/core_modelling/target_factory.py`** → `_read_target_source`, `_read_nan_as_null`,
   and **`tasks.py`** → the `flag_goes_down` rule. Right: time separation is the same as
   `flag_goes_up` (the flag at the observation period against the forward window after it); a
   NaN becomes a null in float columns only and is counted.
7. **`src/core_modelling/reporting/card.py`** → `PAGE_HEADINGS`, `render_card_page`,
   `_page_to_know`. Right: the page is built from the card's record alone; an unset label
   reads "not set".
8. **`src/core_modelling/use_case_init.py`** (122 lines, whole).
9. One test worth reading:
   `tests/test_register.py::test_version_holds_the_contract_files_and_names_no_run`.

To try (kept here for the EDS's trials after the last stage, with review 1's list), on a run that is trained with this build (`conf/local/cc_acquisition.yml` loads again,
A221; EDA, Feature Checks, Training and Evaluation run again first, A229):
- `python -m core_modelling register <config> --entity <E> --run r001 --env conf/local/environment.yml`
  before signing off: refused, naming the sign-off. Sign off
  (`decide --sign-off --run r001 --reason …`), register again: `v001`, with where it is.
  Register once more: refused as registered already.
- `python -m core_modelling registered --env conf/local/environment.yml`: one row per version.
- Open `model_card_page.html` in the version's folder: one page, the labels, the sign-off and
  the registration filled; the run folder's own page shows them empty.
- On a second run: sign it off, then exclude one of its final features (`decide --exclude`),
  then register it: refused, naming the feature and the entry. Sign it off again and register:
  it registers as trained, and the printout, the record and both card pages name the decision.
- Change one byte of any file in a version, then fetch the version in notebook code
  (`fetch_registered`): refused, naming the file.
- `python -m core_modelling init <new folder> --config my_use_case`: the notebooks and
  `my_use_case.yml`, each notebook naming the config by its path.

## 4. What the reviews found
Each code piece had the `code-reviewer`, which read its whole diff (D-072 (x)); `register` was
also read in full on the main thread, twice. The whole diff then had the ML-correctness
auditor and `compat-guardian`, each finding checked by a second agent, and the
`silent-failure-hunter`; the fix round after them had the `code-reviewer` again.

Fixed:
- **An old `sign_off` entry could still cover a run** (it matched on its stored signature
  alone). `signed_off` now matches only entries that carry `signed_features`.
- **`register`'s recovery of a lost entry matched on the model hash alone**, so a model
  another run had registered would have been claimed by this run. It matches the record's
  entity, data definition, resolved input and training time (A222).
- **The staged copy was not checked against what the gate read**, so a run folder changed
  between the gate and the copy could be published. A check was built and then dropped on the
  EDS's word (2026-12-16): the case needs an Evaluation of the same run finishing in the seconds
  `register` runs. `lifecycle.md` → Limits names it.
- **The scoring reference's shares were train's after sampling** (ML audit): A224.
- **Later decisions were absent from the card** (ML audit): A225.
- **A published version could end without its log entry and without a word** (silent-failure
  audit): the staging folder's cleanup could raise after the publish, and a rename can be
  applied and still raise. The entry is now written inside the staging block, and an error out
  of the rename carries a note when the version is there.
- **Older EDA and Feature Checks reports would have carried run numbers into a version**
  (compatibility audit): A229.
- From the silent-failure audit, smaller: the advice for a damaged version led nowhere (A227);
  cleanup after a failed publish could replace the original error; a hand-copied version
  folder was listed as registered; a bundle entry without `kind` crashed `list_runs` with a
  bare `KeyError`, and a missing manifest was reported as an older format; a truncated
  `definition.json` was accepted for good (A234); `init` wrote a folder without notebooks when
  the clone had none.
- From the pieces' reviews, smaller: the block order of the one-page card has one owner
  (`PAGE_HEADINGS`); `matched_share` counted the target source's join (A230); A-numbers
  removed from code comments.
- From the review of the fix round (no blocker): the record's reading of Evaluation's
  features table names a missing column, a missing final feature and a feature held twice; a
  missing card or drift sidecar is named with its fix; the printout of a registration is inside
  the staging block too; `list_runs` shows a bundle whose `recipe` or `encoder` is no mapping
  as an unreadable row.

The `code-reviewer` on the sign-off rule (2026-12-16; no blocker, one fix, small wording):
- **A false refusal, fixed.** The rule compared entry numbers with the sign-off's. A Feature
  Checks rerun writes a finding's flag again whenever another feature joins or leaves it, so
  a feature the signer had seen held got a newer entry and the run was refused with nothing
  new. `_check_signed_after` now compares states: a feature is new when the log did not
  exclude it at the sign-off, or holds it for a finding that did not hold it then. The test
  writes the seen finding's flag again after the new sign-off and registers.
- **Checked and sound:** the sign-off the gate takes is the latest one in force, and a
  `revert` cannot make the comparison wrong in either direction; the three ways out the
  message names all work; nothing of the dropped staged check is left.
- The message's "train again" now says it is a new run with its own sign-off.

Justified, no change:
- **The CLI hint in the refusal** (`decide --sign-off --run <run>`) leaves out the config,
  the entity and the reason, like the gate's own message: the command's help names them.
- **The per-run ledger and the `analysis/` copy are not tied to the run by a check.** Mixing
  them needs a hand copy between run folders.
- **`sources_digest` in the record hashes the source entries with their defaults**, so a new
  default field would move it. Nothing reads it yet; the hardening of the hashes before 1.0
  (OD-29) owns it.
- **An old `sign_off` without `signed_features` loads and covers nothing**, and the refusal
  says "signed off by no entry" without naming the old entry. No log inside the bank holds one.
- **Odd names under a use case's `06_models/`** on the shared root are not listed: the names
  are the format, and a folder renamed by hand is outside it.
- **`__version__` stays 0.6.0** until step 4's close, as the plan has it; the Public API rows
  say 0.7.0.
- **`MODEL_INPUT_SCHEMA_VERSION` stays 4** although the join log gained an optional key
  (`nan_as_null`): a table without it means what every older table holds. The comment and
  `dataset.md` now say when the number moves.
- **`hash_version` stays 1** for the wider signature: the manifest's format 2 and a sign-off's
  `signed_features` tell the two forms apart (`model_bundle.md` → the hashes).

## 5. Open risks
1. **A version number is unique only where the folders are.** A number whose folder was
   removed by hand is not given again by the workspace whose log names it; another workspace
   may give it again.
2. **Two people registering one use case in the same seconds:** the second fails naming the
   number and registers again (A207). On a disk the refusing rename checks first and acts
   second, so only HDFS makes it certain.
3. **A hard kill between the rename and the log entry** leaves a version without its entry.
   Registering the run again writes it (A222); nothing tells the person to, except that the
   run still lists as not registered while `registered` shows the version.
4. **Every open and every registration holds a whole version in the operating system's
   temporary folder**, reports and drift reference included (each run folder is also about
   11 MB larger, from the two copied reports with plotly.js).
5. **The one-page card on one A4 sheet is not verified**, and it does not cut the eligibility
   steps or the feature list to fit.
6. **`flag_goes_down`:** a holder whose row disappears at closing has no label, and clients
   who never held the product are structural zeros unless eligibility keeps holders only. Both
   are documented; no share of the at-risk rows is shown.
7. **Reading a version does not yet compare the record's other identities with the
   manifest's, nor recompute the recipe hash.** Step 3's reader owns it.
8. **`register.py` at 452 lines and `versions.py` at 459:** left whole until M2.4's last step.
9. Found, not this step's: +inf and −inf in one forward sum at the validation period give a
   NaN target that nothing refuses before Evaluation's metrics.

## 6. To verify inside the bank
For the setup guide's test list (step 4):
- `register` to an `hdfs://` shared root, then `hdfs dfs -ls -R` of the version: exactly the
  files `registration.json` lists;
- `registered` lists that version; `fetch_registered` brings it to the workspace's disk and
  its reports open;
- a second user registers into a `06_models/` folder the first one made (the folder's
  permissions);
- free space in the operating system's temporary folder for a whole version, twice;
- `registered_by` is the Hadoop short user name (`transport.current_user`);
- the pinned draws on the workspace's Spark (`pytest -k pinned`);
- `init` from the unzipped clone.

## 7. Carried into step 3
- The reader's checks of risk 7, and the type comparison against the encoder's `raw_type`
  (stored here, compared there).
- A version holds the labels twice: the record's, as they stood at registration, and the
  resolved config's, as trained. Scoring reads the record's.
- **A version scored by a later framework version** (the EDS, 2026-12-16): in 0.x a version is
  scored by the framework version that registered it; from 1.0 every later version scores it,
  since a use case that stalled after its first models must be picked up again without
  training anew (D-047; the roadmap's 1.0 hardening). Step 3's reader is written so that this
  is a migration of three files later, not a redesign: it reads the record, the bundle and the
  resolved config through their format numbers and nothing else of the version.
- The scoring reference's `features` are the test split's shares (A224): step 3 compares a
  batch against them and words its printout accordingly.
- `eligible_rows` leaves out the validation period; `target_mean` is the unsampled train
  split's.
