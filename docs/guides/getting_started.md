# Getting started inside the bank

**Verdict:** you work from the framework's branch of the internal repo, with
`conf/local/environment.yml` in place; what a first day takes before that is the list in
[the move into the bank](bank_move.md#the-first-day-in-order). Check the
environment, start a use case (in a folder of its own with `init`, or where you are), fill in
its config, then run the notebooks in order or the same steps from the command line.

**Related:** [`notebooks/README.md`](../../notebooks/README.md) ·
[environment adapter](../components/environment.md) · [config](../components/config.md) ·
[audit log](../components/audit_log.md) · [inference](../components/inference.md) (the scores) ·
[the move into the bank](bank_move.md) · [bank build FAQ](bank_build_faq.md)

## 1. Check the environment
The commands need the environment file's path, once per terminal or in its start-up file:
```bash
export CORE_MODELLING_ENVIRONMENT=<branch>/conf/local/environment.yml   # or --env <path> per command
```
The notebooks find it by themselves. Then run `python -m core_modelling check`, or notebook
`00_environment_check`. On a first day one row is red until the model input exists: its `source` row
passes once `01_target_factory` has saved it. Every other row should pass; a failed row's
`decides` column says what it means for the day
([each row](../components/environment.md#the-environment-check)). A library off its pin is installed
at it by `check --install` (notebook 00: `INSTALL = True`); then restart the kernel and check again.

## 2. A use case
Two ways, both optional: pick the one that suits.

- **A folder of its own (optional):** outside the framework's folders,
  ```bash
  python -m core_modelling init <folder> --config <use_case> --entity <entity>
  ```
  copies the guided notebooks and writes `<use_case>.yml`, the config template with `use_case`
  set; it never overwrites a file. Each notebook names the config by its path, `--entity` sets
  the config's `entity:` line, and `USE_CASES` in `07_inference` is set from the config's name.
- **Where you are (optional):** stay in the branch and use its `notebooks/`. Copy
  `conf/base/TEMPLATE.yml` to `<use_case>.yml` anywhere in the branch, set its `use_case` and
  `entity`, and in each notebook's setup cell set `CONFIG` (`CONFIGS` in `01_target_factory`)
  and, in `07_inference`, `USE_CASES`. A later zip copied over the branch replaces
  these notebooks, so the lines are set again after it.

Set by hand, either way:
- **the config's content:** each line of the template says what it holds,
  `conf/base/TEMPLATE_reference.yml` explains every field and option, and `conf/base/` has
  two worked examples. A `<…>` value left in is refused at load, each named by its path. The logical
  names under `data.sources` must match the environment file's `sources`, and its `entity` the
  config's;
- **the lines marked "the shipped example's":** `FEATURE` in `00_audit_log`; in `02_eda`
  `ROWS, COLUMNS` and `WHERE`, `FEATURE, BY`, `FEATURE, TAG` and `FEATURE`; `FEATURE` in the three
  data-check cells of `03_feature_checks`;
- **your decisions in `03_feature_checks`:** `KEEP`, `EXCLUDE` and their reasons ship empty, and an
  empty list records nothing;
- **`RUN` in `06_register`** (the run to register) and **`PERIOD` in `07_inference`** (the
  period's last day).

## 3. The notebooks, in order
1. `00_environment_check`: section 1's table.
2. `01_target_factory`: the targets and, when the config names one, the saved model input.
3. `02_eda`: the data-analysis report.
4. `03_feature_checks`: the checks and the decisions they lead to.
5. `04_training`: a trained run.
6. `05_evaluation`: the model results report and card; it ends with the feature sign-off.
7. `06_register`: the signed-off run published as a version.
8. `07_inference`: the versions scored on one period, after `To score:` lists them. Its
   appendix holds, as text to copy into a new cell, the lines that score a batch again after a
   source was corrected upstream.

`00_audit_log` introduces the decision audit log (record, undo, read) on a throwaway copy, so your
log gets no entry. Run it once: after `01_target_factory` when the config names a model input, else
after `02_eda`. The clone's `notebooks/review/` holds the notebooks for reading the
framework's code and the synthetic data; they are no stage and `init` does not copy them.

## 4. The same work from the command line
```bash
python -m core_modelling run <folder>/<use_case>.yml        # Target Factory to Evaluation
python -m core_modelling runs <config>                      # the runs, with their numbers
python -m core_modelling decide <config> --sign-off --run <run> --reason "<reason>"
python -m core_modelling register <config> --run <run>
python -m core_modelling infer <use_case>… --period <last day>
```
- `infer` scores the use cases it names; `--period` is the period's last day (`2026-11-30`).
- After the sign-off, an `exclude` or a flag on a final feature refuses `register` until the run
  is signed off again or the decision is settled; so does a missing Feature Checks result (an EDA
  rerun removes it). An excluded feature is not excluded twice: correct the reason with
  `decide <config> --update-reason <entry> --reason "<text>"`.
- A changed window, eligibility step or candidate list starts an empty audit log. After EDA and
  Feature Checks have run on it, `decide <config> --copy-from <data definition>` copies the keeps and
  excludes over, each with its own reason; the data definition is its folder's name under
  `04_feature/` ([copying decisions](../components/audit_log.md)).
- `register` takes runs trained under the running framework's major and minor number, and inference
  scores the versions registered under it. `--help` lists each command's options.

## 5. Two notes
- **A second use case on one model input:** its own config, and its own folder when made with
  `init`. The shared model input is
  saved with every config that shares it (all in notebook `01`'s `CONFIGS`, or all given to
  `run … --stages target_factory`); a save that would drop another use case's target is refused
  ([the model input](../components/dataset.md#model-input-d-131)).
- **The scores:** under the use case's shared folder, a batch sits in
  `07_model_output/period=<yyyy-MM-dd>/scoring_batch_id=<call time>-<version>/`
  (`scoring_batch_id=20261217T010203Z-v001`). `read_scores(env, spark, ["<use_case>"])` returns
  the newest batch per period
  (columns and record: [inference](../components/inference.md)).

A framework problem goes to the EDS with the error verbatim, never patched in the branch: the fix
is made in the repo outside and comes with the next zip.
