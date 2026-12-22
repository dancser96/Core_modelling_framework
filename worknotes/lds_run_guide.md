# Running the framework locally, from the data to the scores (for the LDS)

For version 0.8.0, the tip of `main`. Do everything in a VS Code terminal at the repo root.
New since the last try-out: the config and the environment file name one entity each, a notebook
of its own teaches the audit log, and `06_register` and `07_inference` are there to try.

## Set up

1. **Get the latest code:**
   `git fetch && git checkout main && git pull`
2. **Install:**
   `python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
   This needs Python 3.11 and Java 11 with `JAVA_HOME` set; see `docs/guides/setup_macos.md` or
   `setup_windows_wsl2.md`.
3. **The data** (100k clients, about 6 min). Keep `data/01_raw/synthetic_canonical` if you have
   it from the last try-out: the generator has not changed. Otherwise:
   `python -m synthetic --preset canonical --seed 0 --out data/01_raw/synthetic_canonical`
4. **Create the environment file again:** its shape changed (one `entity`, flat `sources`), and
   an older file is refused with the new shape named.
   `sed -e "s#/ABSOLUTE/PATH#$PWD#g" -e "s#synthetic_dev#synthetic_canonical#g" conf/base/environment.example.yml > conf/local/environment.yml`
5. **Copy the example config:** the notebooks read the local copy, so the example stays as shipped.
   `cp conf/base/cc_acquisition.yml conf/local/cc_acquisition.yml`
6. **Check the set-up:** `python -m core_modelling check --env conf/local/environment.yml`, or
   `notebooks/00_environment_check.ipynb`.

## Run the notebooks

With the `.venv` kernel, Run All, in this order. For `td_acquisition`, change `CONFIG` in each
setup cell.

7. `notebooks/01_target_factory.ipynb`: the targets and the saved model input, for both
   examples.
8. `notebooks/00_audit_log.ipynb`: the decision audit log on its own. It records a few
   entries, shows a mistyped column name refused where it is entered, and undoes each entry;
   the settings end as they were.
9. `notebooks/02_eda.ipynb`, then `notebooks/03_feature_checks.ipynb`. Step 1 of each prints
   the folder in use; the reports are `<that folder>/eda/report.html` and
   `<that folder>/feature_checks/report.html`.
10. `notebooks/04_training.ipynb`. The default search takes a while; the notebook says how to
    record a smaller `training.max_iter` for a quick first run. Each run is written to
    `data/cc_acquisition/06_models/r001/`, `r002/`, ….
11. `notebooks/05_evaluation.ipynb`. It evaluates the latest trained run (set `RUN` in step 1
    for another) and writes `report.html`, `model_card.html` and the tables to
    `<run folder>/evaluation/`. Its section 12 holds the feature sign-off as call text: run it
    yourself once you could defend every feature, since `register` needs it.
12. `notebooks/06_register.ipynb`: set `RUN` to the signed-off run. It publishes the run as a
    version (`v001`, `v002`, …) and shows the one-page card.
13. `notebooks/07_inference.ipynb`: scores the registered version on one period (`PERIOD`) and
    reads the scores back.

The same from the terminal, after step 7 and up to Evaluation:
`python -m core_modelling run conf/local/cc_acquisition.yml --stages eda feature_checks training evaluation --env conf/local/environment.yml`
(`python -m core_modelling --help` lists `decide`, `runs`, `show-run`, `register`, `registered`
and `infer`).

Optional, for reading the code: `notebooks/review/00_eda_fc_helper.ipynb` (where each EDA and
Feature Checks number comes from) and `notebooks/review/00_modelling_helper.ipynb` (the
modelling artifacts beside the code that writes them).

## What to look out for

- **Results of an older version.** EDA and Feature Checks folders and audit logs from 0.7.0
  stay valid. Rerun Feature Checks once (its proposed calls change), then train again: a run
  trained by an older version is passed over, and refused when named.
- **A decision is checked when you record it.** A column name that does not exist is refused
  with the closest names, and every recorded decision prints its number and the call that
  undoes it. Tell us where an error still leaves you without the way back.
- **A flag acts.** Every feature Feature Checks flags is held out of training until a person
  keeps or excludes it (notebook 03, step 9). Judge whether the held list is right: the planted
  traps (`trap` in the name) should be there, and few honest features.
- **The baselines table shows train beside test.** Notebook 05, section 3: the model's train
  (out-of-fold) numbers sit in the first columns, and "Limits of these numbers" says why they
  are optimistic.
- **The sign-off is a person's.** Nothing registers without it, and the run's own card says its
  sign-off and lifecycle are filled on the registered copy.
- **Nulls are never filled, and nothing is sampled.** A null is a bin of its own in every
  statistic, and every EDA and Feature Checks number comes from counts over every row of the
  observation window. The validation period is never read before Evaluation.

Where things are explained: `README.md` (the whole in one page), `docs/guides/getting_started.md`
(a new use case), `docs/guides/identities.md` (the hashes and what a change reruns), and the
questions that came up before in `docs/guides/eda_fc_faq.md` and `docs/guides/modelling_faq.md`.
