"""The model results report: Evaluation's compatibility table and the page its views render to
(evaluation.md → "The compatibility table"; the page shell is `reporting/`'s).

`VIEWS` holds one row per view, keyed by its name (the names `evaluation.skip_views` takes) in
the report's order: its title, its section and the function that builds its blocks from the
tables, the stage's meta (`evaluation.json`) and the resolved config, or, per task, the reason
the task cannot produce it, decided up front and never by catching an error (D-035). A new view
is one row here and one name in the schema's `REPORT_VIEWS`, which the config checks
`evaluation.skip_views` against at load.
`report_views` builds every view, one the config skips as a line saying so, and `render_views`
renders the views not skipped as one page (summary, core, extended, appendix). A view reads
the stored tables (Evaluation's and Training's `run_artifacts.REPORT_TABLES`) and the meta only,
so a page can be rendered again from the run folder without Spark; the appendix opens with how
to read the report and adds the stage's log (`log.json`) and the audit log's entries. The views are
`views/summary.py`'s, `views/core.py`'s, `views/importance.py`'s and `views/explain.py`'s.
"""

import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import short
from core_modelling.config.schema import ALWAYS_VIEW
from core_modelling.evaluation.views.core import (
    capture_view,
    curves_view,
    distribution_view,
    metrics_view,
    reliability_view,
    search_view,
    sign_off_view,
    strata_view,
    thresholds_view,
)
from core_modelling.evaluation.views.explain import (
    beeswarm_view,
    effects_view,
    pdp_ice_view,
    waterfalls_view,
)
from core_modelling.evaluation.views.importance import importance_view
from core_modelling.evaluation.views.summary import how_to_read, summary_view
from core_modelling.reporting.blocks import appendix, not_available
from core_modelling.reporting.formats import COUNT
from core_modelling.reporting.html import paragraph, render_report, style_table

NO_CLASSES = "the target is an amount, without classes"
# One row per view, in the report's order (`REPORT_VIEWS`, the names the config checks
# `evaluation.skip_views` against): its `title`, its `section` (summary, core or extended) and
# its `view`: the function for every task, or per task its function or why it is not available.
VIEWS: dict[str, dict] = {
    "summary": {"title": "Summary", "section": "summary", "view": summary_view},
    "metrics": {"title": "Metrics per period", "section": "core", "view": metrics_view},
    "curves": {"title": "ROC and precision-recall", "section": "core",
               "view": {"binary": curves_view, "regression": NO_CLASSES}},
    "capture": {"title": "Capture", "section": "core", "view": capture_view},
    "reliability": {"title": "Reliability", "section": "core", "view": reliability_view},
    "score_distribution": {"title": "Score distribution", "section": "core",
                           "view": {"binary": distribution_view, "regression": NO_CLASSES}},
    "strata": {"title": "Strata", "section": "core", "view": strata_view},
    "importance": {"title": "Importance, three ways", "section": "core", "view": importance_view},
    "beeswarm": {"title": "Beeswarm", "section": "core", "view": beeswarm_view},
    "effects": {"title": "Effects against EDA", "section": "core", "view": effects_view},
    "waterfalls": {"title": "Waterfalls", "section": "core", "view": waterfalls_view},
    "sign_off": {"title": "Sign-off (train only)", "section": "core", "view": sign_off_view},
    "search": {"title": "Search", "section": "core", "view": search_view},
    "thresholds": {"title": "Thresholds", "section": "extended",
                   "view": {"binary": thresholds_view, "regression": NO_CLASSES}},
    "pdp_ice": {"title": "Partial dependence and ICE", "section": "extended",
                "view": pdp_ice_view},
}  # fmt: skip


def report_views(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> dict:
    """Each view's blocks by name, in `VIEWS` order: a view named in `evaluation.skip_views` is
    one line saying so (`render_views` leaves it off the page), one the task cannot produce is
    its reason as one line. The skipped names are checked when the config is loaded
    (`check_view_names`)."""
    views = {}
    for name, row in VIEWS.items():
        if name in resolved.evaluation.skip_views:
            views[name] = [paragraph("Not shown: evaluation.skip_views names this view.")]
            continue
        entry = row["view"]
        view = entry[resolved.task] if isinstance(entry, dict) else entry
        views[name] = (
            [not_available(view)] if isinstance(view, str) else view(tables, meta, resolved)
        )
    return views


def _appendix(
    meta: dict, resolved: UseCaseConfig, log: list[dict], decisions: pd.DataFrame
) -> list[tuple]:
    """The appendix's subsections: how to read the report (`how_to_read`), the resolved config,
    the audit log's entries (`decisions`, `show_decisions`' table), the frames collected (the
    log's `collect` steps) and the seconds per phase (`meta["timings"]`)."""
    shared = appendix(resolved, decisions, meta["timings"]["seconds"], "Seconds per phase")
    collected = pd.DataFrame([step for step in log if step["step"] == "collect"])
    collect = style_table(collected.drop(columns="step"), {"rows": COUNT, "columns": COUNT},
                          caption="Collected frames (bytes)")  # fmt: skip
    return [
        ("How to read", how_to_read(meta, resolved)),
        ("Resolved config", [shared["resolved_config"]]),
        ("Audit log", [shared["decisions"]]),
        ("Collected frames", [collect]),
        ("Timings", [shared["timings"]]),
    ]


def _titled(views: dict[str, list], section: str) -> list[tuple[str, list]]:
    """The built views of `section` (core or extended), each as a subsection under its title,
    in `VIEWS` order."""
    return [(VIEWS[name]["title"], blocks) for name, blocks in views.items()
            if VIEWS[name]["section"] == section]  # fmt: skip


def render_views(
    views: dict[str, list],
    meta: dict,
    resolved: UseCaseConfig,
    log: list[dict],
    decisions: pd.DataFrame,
) -> str:
    """Views already built (`report_views`) as one self-contained HTML page: the summary, the
    core and the extended views, each a subsection under its title and none that
    `evaluation.skip_views` names, then the appendix from the
    stage's `log` and the audit log's entries (`decisions`). The title names the use case, the
    entity, the model's short hash and the day it was trained, never the run's number: the page
    is copied into a registered version."""
    skipped = resolved.evaluation.skip_views
    views = {name: blocks for name, blocks in views.items() if name not in skipped}
    sections = [(VIEWS[ALWAYS_VIEW]["title"], views[ALWAYS_VIEW]), ("Core", _titled(views, "core")),
                ("Extended", _titled(views, "extended")),
                ("Appendix", _appendix(meta, resolved, log, decisions))]  # fmt: skip
    title = (f"Evaluation: {resolved.use_case} on {meta['entity']}, model "
             f"{short(meta['model_hash'])} trained {meta['trained_at'][:10]}")  # fmt: skip
    return render_report(title, [(heading, blocks) for heading, blocks in sections if blocks])
