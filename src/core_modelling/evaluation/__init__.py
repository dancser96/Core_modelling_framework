"""Evaluation: one trained run judged on clients and a period it never saw (evaluation.md).

`metrics/` holds the numbers: `scores.py` scores the evaluation rows inside Spark and writes the
scores table; `cells.py` sums it into score cells with the client-bootstrap weights; `tables.py`
turns one scorer's cells into the metric tables with intervals, and `slices.py` the slices and
the strata's list composition; `baselines.py` chooses and scores the baselines and compares them
with the model. `explanation/` holds `explain.py`, which collects the explanation tables, with
`permutation.py` the permutation importance and `effects.py` the effect features and the effects
table. `views/` holds the report: `core.py`, `summary.py`, `explain.py` and `importance.py` are
its views and `report.py` the page. `records/` holds what later stages read: `card.py` builds the
model card's facts (`reporting/card.py` renders them), `drift_reference.py` builds Monitoring's
yardstick and `meta.py` assembles `evaluation.json` and the stage result. `run.py` is the stage,
which orchestrates only; `compare.py` sets two evaluated runs side by side.
"""

from core_modelling.evaluation.compare import compare_runs
from core_modelling.evaluation.run import run_evaluation

__all__ = ["compare_runs", "run_evaluation"]
