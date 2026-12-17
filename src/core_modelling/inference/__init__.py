"""Inference: registered versions scored on one named period (inference.md). `run.py` runs a
call: choosing the versions (`choice.py`), then per use case the version, the period's
eligible feature rows (`dataset/scoring_rows.py`), the checks (`checks.py`), the scores and the
published batch (`batch.py`). It reads no use-case config and no run folder: a version carries
its own resolved config, and the environment file names the sources as they are that day.

Public (D-024): `run_inference` and `read_scores`.
"""

from core_modelling.inference.batch import read_scores
from core_modelling.inference.run import run_inference

__all__ = ["read_scores", "run_inference"]
