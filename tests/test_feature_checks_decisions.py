"""Feature Checks' decisions: the features its stored findings hold (`open_flags`), the review view
and its call texts, and the held summary. Pure: entries are built in code, no Spark, no files."""

import ast
import re
from collections.abc import Callable

import pandas as pd
from conftest import build_entry

from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import _keep_findings
from core_modelling.config.replay import open_flags
from core_modelling.feature_checks.decisions import (
    HELD_COLUMNS,
    REVIEW_COLUMNS,
    held_summary,
    proposed_decisions,
)
from core_modelling.feature_checks.findings import FINDING_COLUMNS, FINDINGS, STEP_ORDER
from core_modelling.feature_checks.report import _held_views, _review_views, _values_text
from core_modelling.feature_checks.run import _flags_to_decide, _raised_summary

THRESHOLD = 0.8
LEAK, CONSTANT = "leakage.too_strong", "quality.constant"
STATIC = "time_alignment.client_constant"
DRIFT = "stability.psi_latest"  # a note
FIRST_RUN = [
    ("income", LEAK, 0.91),
    ("age", LEAK, 0.85),
    ("age", STATIC, 0.99),
    ("tenure", CONSTANT, 1.0),
    ("age", DRIFT, 0.2),
]


def _findings(rows: list[tuple[str, str, float]], **overrides: object) -> pd.DataFrame:
    """A findings table, one row per (feature, finding, value), its step, kind and text from the
    finding table; `overrides` set a column on every row afterwards."""
    records = [
        {
            "feature": feature,
            "step": finding.split(".")[0],
            "finding": finding,
            "kind": FINDINGS[finding]["kind"],
            "value": value,
            "threshold": THRESHOLD,
            "text": FINDINGS[finding]["text"],
            "detail": "",
        }
        for feature, finding, value in rows
    ]
    return pd.DataFrame(records, columns=FINDING_COLUMNS).assign(**overrides)


def _first_run() -> tuple[pd.DataFrame, dict[str, dict]]:
    """`FIRST_RUN`'s findings and what a run of every step stores of them (`raised`)."""
    findings = _findings(FIRST_RUN)
    return findings, _raised_summary(findings, STEP_ORDER)


def _call(text: str) -> dict[str, object]:
    """The keywords of a `record_decision(CONFIG, …, env_path=ENVIRONMENT)` call text, each but
    the last read as a literal."""
    call = ast.parse(text, mode="eval").body
    assert isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
    assert call.func.id == "record_decision"
    assert [ast.unparse(arg) for arg in call.args] == ["CONFIG"]
    *literals, env = call.keywords
    assert (env.arg, ast.unparse(env.value)) == ("env_path", "ENVIRONMENT")
    return {keyword.arg: ast.literal_eval(keyword.value) for keyword in literals}


def test_nobody_is_asked_to_decide_on_a_declared_baseline(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """A flagged column that `decision.baselines` declares is left out of the flags a person has
    to settle; the other flagged features stay."""
    _, raised = _first_run()
    cfg = variant(decision={"baselines": [{"previous_model": "age"}]})
    assert set(open_flags([], raised)) == {"age", "income", "tenure"}
    assert set(_flags_to_decide(cfg, [], raised)) == {"income", "tenure"}


def test_the_stored_findings_hold_exactly_the_flagged_features() -> None:
    """`open_flags` over what the run stores holds each feature with this run's flags on it, a
    note none."""
    _, raised = _first_run()
    assert raised[DRIFT]["features"] == ["age"]
    assert open_flags([], raised) == {
        "age": [LEAK, STATIC],
        "income": [LEAK],
        "tenure": [CONSTANT],
    }


def test_proposed_decisions_list_a_two_flag_feature_in_both_rows() -> None:
    """One row per open flag finding in table order, each feature's value aligned; a keep of
    the two-flag feature for one finding removes only that row."""
    findings, raised = _first_run()
    review = proposed_decisions(findings, open_flags([], raised))
    assert list(review.columns) == REVIEW_COLUMNS
    assert review[["finding", "step", "features", "values"]].values.tolist() == [
        [CONSTANT, "quality", ["tenure"], [1.0]],
        [LEAK, "leakage", ["age", "income"], [0.85, 0.91]],
        [STATIC, "time_alignment", ["age"], [0.99]],
    ]
    assert review["threshold"].tolist() == [THRESHOLD] * 3
    assert review["text"].tolist() == [FINDINGS[name]["text"] for name in review["finding"]]
    kept = [build_entry(1, "keep", features=["age"], findings=[STATIC])]
    review = proposed_decisions(findings, open_flags(kept, raised))
    assert review["finding"].tolist() == [CONSTANT, LEAK]
    assert review["features"].tolist() == [["tenure"], ["age", "income"]]


def test_a_tiny_p_value_prints_as_less_than_not_as_a_hundred_digits() -> None:
    """A finding's value and threshold of 4.75e-112 read "< 0.0001" in the proposed decisions and
    in the held table's `flag_values`, never as a run of zeros."""
    tiny = 4.75e-112
    findings = _findings([("income", LEAK, tiny)], threshold=tiny)
    review = proposed_decisions(findings, {"income": [LEAK]})
    texts = [_values_text({"concordance_window": tiny})]
    texts.append(_review_views(review)[0].to_html())
    for text in texts:
        assert "< 0.0001" in text
        assert not re.search(r"\d{13,}", text)


def test_call_texts_are_python_calls_whose_keep_the_writer_accepts() -> None:
    """Both texts parse as `record_decision(CONFIG, …)` with literal keywords and no suggested
    verb, the exclude's evidence naming the finding; each keep passes the writer's rule (its
    finding open on every listed feature)."""
    findings, raised = _first_run()
    review = proposed_decisions(findings, open_flags([], raised))
    for row in review.itertuples():
        keep, exclude = _call(row.keep_call), _call(row.exclude_call)
        assert keep == {
            "keep": row.features,
            "findings": [row.finding],
            "reason": "<why>",
        }
        assert exclude == {
            "exclude": row.features,
            "reason": "<why>",
            "evidence": [f"feature_checks: {row.finding}"],
        }
        assert _keep_findings([], raised, keep["keep"], keep["findings"]) == [row.finding]


def test_held_summary_has_one_row_per_held_feature() -> None:
    """Sorted by feature, with its open flags, each flag's measure and value, and the ledger's
    window numbers; an excluded feature is not held."""
    ledger = pd.DataFrame(
        {
            "feature": ["tenure", "income", "age", "segment"],
            "kind": ["numeric", "numeric", "numeric", "categorical"],
            "concordance_window": [0.55, 0.91, 0.85, 0.6],
            "missing_share_window": [0.0, 0.1, 0.0, 0.0],
            "rank": [4, 1, 2, 3],
        }
    )
    findings, raised = _first_run()
    excluded = [build_entry(1, "exclude", features=["tenure"])]
    summary = held_summary(ledger, open_flags(excluded, raised), findings)
    assert list(summary.columns) == HELD_COLUMNS
    assert summary.values.tolist() == [
        ["age", "numeric", [LEAK, STATIC],
         {"concordance_window_or_best_order": 0.85, "constant_share": 0.99}, 0.85, 0.0],
        ["income", "numeric", [LEAK], {"concordance_window_or_best_order": 0.91}, 0.91, 0.1],
    ]  # fmt: skip
    assert held_summary(ledger, {}, findings).empty


def test_the_views_split_the_held_list_and_mark_a_feature_in_two_rows() -> None:
    """The features whose only flags are plain column facts are a table of their own, after the
    ones to look at; the proposed decisions mark the feature two rows name, since the second
    row's calls are refused once it is excluded."""
    findings, raised = _first_run()
    flags = open_flags([], raised)
    ledger = pd.DataFrame({"feature": ["tenure", "income", "age"], "kind": "numeric",
                           "concordance_window": 0.9, "missing_share_window": 0.0})  # fmt: skip
    _, look, facts = _held_views(held_summary(ledger, flags, findings), "binary")
    assert look.data["feature"].tolist() == ["age", "income"]
    assert facts.data["feature"].tolist() == ["tenure"]
    review = _review_views(proposed_decisions(findings, flags))[0].data
    assert review["features"].tolist() == [
        "tenure: 1", "age: 0.85 (in another row too)\nincome: 0.91",
        "age: 0.99 (in another row too)",
    ]  # fmt: skip
