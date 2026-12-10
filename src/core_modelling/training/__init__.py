"""Training: one model fitted on the train split of the observation window, written as a
numbered run (D-139, D-140; docs/components/training.md).

`features/` holds what a fit may see: `gate.py` is the gate (no model without data knowledge),
`train_statistics.py` computes the train-split statistics the selection rules read,
`selection.py` applies the four rules and `train_data.py` gives the train rows after them.
`fitting/` holds the fits: `search_space.py` the bounded ranges, the starts and FLAML's fixed
switches as plain data, `automl.py` FLAML's side and `search.py` one search per family on the
dataset's client folds; `fold_models.py` gives every out-of-fold number and `calibrate.py` the
calibration fitted on them; `drop_refit.py` refits the fold models without each of the largest
redundancy clusters and feature families, as evidence only. `records/` holds what Training
writes: `ledger_run.py` builds the per-run ledger, `run_bundle.py` the bundle, `signoff.py` the
sign-off table and `tables.py` Training's other tables; their report blocks are
`reporting/training_views.py`'s and their readers `run_artifacts.py`'s. `run.py` is the stage,
which orchestrates only. FLAML only searches: every model that is kept is fitted through
`model.FAMILIES`.
"""

from core_modelling.training.run import run_training

__all__ = ["run_training"]
