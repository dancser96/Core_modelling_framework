"""Training's calibration: the run's rule applied to the fold models' out-of-fold margins.

The calibration is fitted on the train rows' out-of-fold margins only, never on test or
validation rows (`CLAUDE.md` §4.7). The method is the config's (`training.calibration.method`,
filled at load from the decision or the objective, D-049), never chosen from the evidence;
every method the task allows is fitted anyway (`TASK_SPECS[task]["calibration_fits"]`) and
written to Training's `calibration` table with its evidence, so the cost of the choice is
visible. Any sampling of a binary target gives an offset (`_offset`). The task's calibration
warnings come as codes with their facts (`tasks.py`), each made a warning record here
(`LEVEL_WARNINGS`). The bundle takes the calibration as `{link, method, parameters, offset}`
(`docs/components/model_bundle.md` → "The calibration and the output columns");
`apply_calibration` is the one code that applies it.
"""

import json
import math

import numpy as np
import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.model.calibration import (
    LINK_BY_OBJECTIVE,
    apply_calibration,
    check_order_kept,
    uncalibrated,
)
from core_modelling.run_artifacts import CALIBRATION_COLUMNS
from core_modelling.stage_warnings import build_warning
from core_modelling.statistics.calibration import prior_shift_offset
from core_modelling.statistics.losses import metric_loss
from core_modelling.tasks import TASK_SPECS

SAMPLING_METHODS = (None, "negative_downsampling", "client_sample")


def calibrate(
    margins: np.ndarray, y: np.ndarray, clients: np.ndarray, cfg: UseCaseConfig, sampling: dict
) -> tuple[dict, pd.DataFrame, list[dict]]:
    """The bundle's calibration for the run's method, Training's `calibration` table and the
    warning records (`_level_warning`).

    Receives the train rows' out-of-fold margins as trained (at the sampled rate under
    sampling), their target and their `unit_id`, aligned, and the frames' sampling record.
    Constant margins, or a fit that would reverse or flatten the model's order, fail loud. A
    binary method's out-of-fold log loss is taken on its score without the offset, at the rows'
    own rate.
    """
    if not len(margins) == len(y) == len(clients):
        raise ValueError(
            f"the margins, the target and the clients differ in rows: {len(margins)}, {len(y)}, "
            f"{len(clients)}"
        )
    if np.ptp(margins) == 0:
        raise ValueError("the out-of-fold margins are constant: the fold models learned nothing")
    task, objective, spec = cfg.task, cfg.training.objective, TASK_SPECS[cfg.task]
    chosen = cfg.training.calibration.method
    score_raw, _ = apply_calibration(margins, uncalibrated(objective), task)
    fits, evidence, warnings = spec["calibration_fits"](margins, score_raw, y, clients)
    _check_order(fits, chosen)
    offset = _offset(sampling, LINK_BY_OBJECTIVE[objective])
    calibrations = {
        method: {"link": LINK_BY_OBJECTIVE[objective], "method": method,
                 "parameters": parameters, "offset": offset}
        for method, parameters in fits.items()
    }  # fmt: skip
    losses = {
        method: _oof_loss(spec["calibration_loss"], margins, y, calibration, task)
        for method, calibration in calibrations.items()
    }
    table = _calibration_table(calibrations, losses, evidence, sampling, chosen)
    return calibrations[chosen], table, [_level_warning(code, facts) for code, facts in warnings]


# Regression's level-factor warnings by code (`tasks.py` returns the code with its facts): what
# happened, why it matters and what to do; the text is formatted with the facts
LEVEL_WARNINGS = {
    "level_factor_undefined": (
        "the level factor is not defined for this target: its total, or the predictions' total, "
        "is not positive",
        "with no factor the predictions' level cannot be checked against the target's, and "
        "`mean` cannot be chosen",
        "check the target and the out-of-fold predictions in the train split: a target whose "
        "total is not positive has no level to calibrate to",
    ),
    "level_factor_no_interval": (
        "the level factor {factor:.3f} has no interval: {zero_replicates} of the bootstrap's "
        "replicates drew clients whose predictions total 0",
        "the factor is undefined in those replicates, so the level of this target rests on very "
        "few clients and is uncertain whatever the calibration",
        "read the level factor in the calibration table before relying on the model's level, "
        "and consider a target with more non-zero clients",
    ),
    "level_factor_wide": (
        "the level factor {factor:.3f} has the 95% interval {factor_low:.3f} … "
        "{factor_high:.3f}, wider than ±{limit:.0%} of it",
        "the level of this target is decided by a few rows, so the factor, and any model's "
        "level, is uncertain whatever the calibration",
        "read the level factor and its interval in the calibration table before relying on the "
        "model's level, and consider a capped target built in the Target Factory",
    ),
}


def _level_warning(code: str, facts: dict) -> dict:
    """The warning record of one of regression's level-factor codes (`LEVEL_WARNINGS`), its
    facts as the values, a non-finite number as None, which JSON takes."""
    text, why, what_to_do = LEVEL_WARNINGS[code]
    values = {
        name: None if isinstance(v, float) and not math.isfinite(v) else v
        for name, v in facts.items()
    }
    return build_warning(code, text.format(**facts), why, what_to_do, **values)


def _check_order(fits: dict[str, dict], chosen: str) -> None:
    """Fail loud on a fit that would reverse or flatten the model's order: Platt and beta by
    the bundle's rule (`check_order_kept`), whatever the method chosen, since either means the
    model is anti-predictive out of fold; a level factor must be positive and finite when `mean`
    is `chosen`, so the bundle would hold it (under `none` the regression fits warn instead)."""
    for method in ("platt", "beta"):
        if method in fits:
            check_order_kept(method, fits[method])
    mean = fits.get("mean")
    if chosen == "mean" and not (math.isfinite(mean["factor"]) and mean["factor"] > 0):
        raise ValueError(
            f"the level factor (the target's total over the predictions' total, out of fold) is "
            f"{mean['factor']}; it must be positive and finite, so the out-of-fold predictions "
            "miss the target's level entirely"
        )


def _offset(sampling: dict, link: str) -> float:
    """The prior-shift offset of the sampling record: `logit(true) − logit(sampled)` under any
    method on the `logit` link; 0.0 without sampling and on another link, which has no rate.

    `CLAUDE.md` §4.7 applies it whenever sampling happened: a client sample's rate is off by
    chance, the model learns that rate, and the unsampled train rate is the less noisy one."""
    method = sampling["method"]
    if method not in SAMPLING_METHODS:
        raise ValueError(f"the sampling record's method is {method!r}; known: {SAMPLING_METHODS}")
    if method is None or link != "logit":
        return 0.0
    return prior_shift_offset(sampling["true_rate"], sampling["sampled_rate"])


def _oof_loss(
    metric: str | None, margins: np.ndarray, y: np.ndarray, calibration: dict, task: str
) -> float | None:
    """`metric` on the calibrated out-of-fold scores without the offset (the rows are at the
    sampled rate, the offset moves them to the true one), or None when the task shows no loss."""
    if metric is None:
        return None
    _, score = apply_calibration(margins, {**calibration, "offset": 0.0}, task)
    return metric_loss(metric, y, score)


def _calibration_table(
    calibrations: dict[str, dict], losses: dict, evidence: dict, sampling: dict, chosen: str
) -> pd.DataFrame:
    """Training's `calibration` table, one row per fitted method in `CALIBRATION_COLUMNS`: the
    method, whether the bundle holds it, its parameters as JSON text, its out-of-fold loss, the
    sampling record's two rates (its target means before and after sampling: rates for a binary
    target), the offset, and the task's evidence (the level factor with its interval and
    `half_total_rows` for regression); null where a column does not apply."""
    rows = [
        {
            "method": method,
            "chosen": method == chosen,
            "parameters": _parameters_json(calibration["parameters"]),
            "oof_loss": losses[method],
            "true_rate": sampling.get("true_rate"),
            "sampled_rate": sampling.get("sampled_rate"),
            "offset": calibration["offset"],
            **evidence,
        }
        for method, calibration in calibrations.items()
    ]
    return pd.DataFrame(rows, columns=list(CALIBRATION_COLUMNS)).astype(CALIBRATION_COLUMNS)


def _parameters_json(parameters: dict[str, float]) -> str:
    """A method's parameters as JSON text, a non-finite one as null: `NaN` and `Infinity` are no
    JSON, and only a method the run did not choose can hold one (`_check_order`)."""
    return json.dumps(
        {name: value if math.isfinite(value) else None for name, value in parameters.items()},
        sort_keys=True,
    )
