# tests

**A normal suite** (D-014, `CLAUDE.md` §7): every component has tests of its behaviour, on small real
data and **real local PySpark**, no stubs. First come the correctness invariants, the pinned hashes
and stored formats, and the end-to-end runs on synthetic data.

## Running it

| Command | What it runs | On the 8 GB Mac |
|---|---|---|
| `pytest` | Everything but the slow tests | about 26 minutes |
| `pytest -m slow` | The 15 slow tests: **run before each zip** into the bank | about 22 minutes |
| `pytest -m "not slow and not traps and not acceptance"` | The quick loop, without the acceptance tests on `dev` | shorter |

- **The clean-folder run** (`python tests/clean_folder_run.py [folder]`, about eight minutes, not
  collected by pytest) is the close check of a major step: a use case made by `init`, the example
  config and its own data root, every guided notebook up to a scored batch, then `run` again with
  a second use case that joins the saved model input. It reads the `dev` dataset in
  `data/01_raw/`.
- Only this folder is collected; `legacy/` is excluded. A `-m` on the command line replaces the default
  `not slow`, so a quick loop names `not slow` too.
- **The slow tests:** the ten check families on a freshly generated 100k dataset and its time and
  memory budget (`test_synthetic_families.py`, `test_synthetic_output.py`), and the four model families
  through the search, each with its round trip, on the `dev` preset (`test_training.py`).

## What is tested first
- **Correctness invariants** (`CLAUDE.md` §4):
  - time separation; the validation period's target window not overlapping training's;
  - the client-grouped train/test split, made after Feature Checks; label-using views in EDA and
    Feature Checks never after the window, fitting and choices from Training on train-split clients
    only, and label-free checks never on the validation period;
  - train-only sampling after the split, only when the config declares it; the prior-shift offset from
    the effective training rate, zero when the class balance is unchanged; calibration fitted
    out-of-fold inside train;
  - lineage exclusion; unseen categorical levels handled;
  - the due-diligence gate and the feature sign-off before register; batch-write completeness;
  - a registered version holds the run's bundle byte for byte, and the promoted bundle round-trips
    without pickle (identical predictions, D-051).
- **The two pin files** guard what a version promises (`CLAUDE.md` §2). A failure means a hash or a
  format moved: change the pin only when that is intended.
  - `test_identities.py` (`EXAMPLE_PINS`): every hash and each stage's settings digest of the two
    example configs.
  - `test_stored_formats.py` (`STORED_FORMATS`): the version, keys and columns of every stored format,
    in one literal table.
- **Migrations:** an old config and an old environment file load through their migration and warn
  (`test_config_schema.py`, `test_environment.py`).
- **The run folder's contract** (`test_run_contract.py`): the run the suite writes opens as one run,
  and damaged copies are refused by name
  ([test harness](../docs/components/test_harness.md#the-run-folders-contract)).
- **End to end** (`test_run.py::test_run_two_configs_runs_every_stage`): every stage through `run` on
  the two example configs at once, on the `unit` preset. The first config's run is then signed off,
  registered and scored by Inference on the validation period: the same rows and scores as
  Evaluation's, although Inference reads the sources and Evaluation the saved model input.
- **The trap acceptance test** (`test_traps.py`, marker `traps`, D-064, D-137): EDA and Feature Checks
  on the `dev` preset catch every planted trap and leave every control alone. Its rules:
  [test harness](../docs/components/test_harness.md#framework-tests-assert-against-the-ground-truth).
- **The modelling acceptance tests** (`test_modelling_acceptance.py`, marker `acceptance`):
  - on the `dev` preset, the model beats the single-feature baseline and stays within two standard
    errors of the oracle's AUC, a run with a kept leak beats the oracle, and observed to expected is
    within 10%, with and without `negative_downsampling`
    ([evaluation](../docs/components/evaluation.md#how-it-is-checked));
  - on the `unit` preset, the regression variant's predicted to observed is within 15% of 1 on test,
    and its r2 is above 0 on test and validation.
- **The synthetic data itself** (`test_synthetic_*.py`):
  [test harness](../docs/components/test_harness.md#how-it-is-checked).
- **Code rules a linter can't check** (`test_code_rules.py`): every function has a docstring, framework
  code never names a trap column, and every notebook but `review/00_synthetic_data.ipynb` is committed
  without outputs (`notebooks/README.md`), among others.

## Data and shared fixtures
- **No test reads a stored dataset.** Tests import the dev-only `synthetic` package and generate what
  they need from its seed, so they run inside the bank as code (D-041). The datasets in `data/01_raw/`
  are for daily work, notebooks and demos. After a numpy or scipy pin change, regenerate both (`dev`
  about 72 s, `canonical` about 400 s, plus the checks;
  [test harness](../docs/components/test_harness.md#interface)).
- **Configs are frozen copies** of the examples, in `tests/conf/`, so a try-out in `conf/base/` changes
  no test; `test_config_schema.py::test_the_shipped_examples_load` checks that the shipped ones load.
- **A stage runs once per session** where several modules read it: `conftest.py` holds the EDA,
  Training, Evaluation and register runs of the card config and the regression variant, the scored
  batch, the `dev` analysis, the config variants and the audit-log entry builder.
- **A shared value is read-only:** a test that changes one, or a file under its data root, works on its
  own copy.

**By release 1.0:** every function tested, internal CI/CD and Sonar checks passing (D-014). Tests are a
milestone criterion, not part of a depth level.
