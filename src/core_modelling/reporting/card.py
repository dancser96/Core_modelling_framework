"""The model card's page (reporting.md "The model card"): the card's facts as tables only.

`render_card` takes the card dict alone (`evaluation/records/card.py` builds it), so it renders
a card read back from `model_card.json`. Per section a table of its single facts and one table
per list of records, through the shared renderer without plotly.js: a small page with no
script. `render_card_page` is the one-page card (reporting.md "The one-page card"): seven
blocks of tables and text from the same record, in a page of its own sized for one A4 sheet,
so `register` renders both again from a version's copy. This module owns the card's
`schema_version` and section order, which the builder imports (the lower module), and both
renderers refuse a card of another version; the one-page card also refuses a card of this
version written before its slices and its considerations' sentences (`check_page_keys`).
"""

import itertools
import json
import math
from html import escape

import pandas as pd
from pandas.io.formats.style import Styler

from core_modelling.config.identities import short
from core_modelling.reporting.formats import COUNT, SHARE, plain_number
from core_modelling.reporting.html import paragraph, render_report, style_table, table_html
from core_modelling.reporting.theme import THEME
from core_modelling.statistics.score_cells import PARTS
from core_modelling.tasks import TASK_SPECS

# 2: `data.rows_per_period` per period only, beside `data.rows_pooled` and
# `data.rows_validation_test_clients`; `details.framework_versions.card` is the version writing
# the card; `training.calibration_methods` holds the calibration table's `oof_loss`. 3: each
# consideration is `stage, code, values`, Training's warnings among them;
# `details.analysis_runs` (was `stage2_runs`). 4: no `details.run_id`, `parent_run` or
# `parent_metrics`; `details.product` and `activity`; `performance.slices`; each consideration's
# `text`, the warning's first sentence
CARD_SCHEMA_VERSION = 4
# The card's sections in order, after its `schema_version`; `records/card.py` writes them.
CARD_SECTIONS = ("details", "intended_use", "data", "features", "training", "performance",
                 "considerations", "sign_off", "lifecycle")  # fmt: skip
# The one-page card's blocks in order, each with its heading (None: the header and the footer)
PAGE_HEADINGS = {"header": None, "predicts": "What it predicts", "data": "Data",
                 "performance": "Performance", "features": "Features", "to_know": "To know",
                 "footer": None}  # fmt: skip
PAGE_FEATURES = 8  # the final features the page lists, by their share
PAGE_WARNINGS = 5  # the considerations the page lists; the card holds every one
PAGE_SLICES = 4  # the configured slices the page lists; the card holds every one
TRAIN_OUT_OF_FOLD = "train (out-of-fold)"  # the page's train column: Training's out-of-fold value
NOT_AVAILABLE = "not available"
SAMPLED_RATE = "at train's sampled rate, unlike test"  # why a declared metric has no train value
UNDEFINED_OUT_OF_FOLD = "undefined out of fold"  # Training's number is None
NOT_REGISTERED = "not registered"  # the version and registration of a card in a run folder
# A run folder's card: its sign-off and lifecycle are empty by design (D-142 (d))
ON_REGISTERED_COPY = "The sign-off and the lifecycle are filled on the registered copy."
NOT_SET = "not set"  # a product or activity the config leaves empty
# What the audit log does to a signed final feature after the sign-off, by the item's `state`
LATER_DECISION = {"excluded": "excludes {feature}", "held": "holds {feature} on an open flag"}


def render_card(card: dict) -> str:
    """The card as one small self-contained page, tables only: per section in `CARD_SECTIONS`
    order a table of its single facts (a nested key dotted) and one table per list of records;
    the schema version opens the details, and a filled sign-off's `later_decisions` follow it as
    lines (`_later_decision_lines`); an empty sign-off or lifecycle (a run folder's card) reads
    `ON_REGISTERED_COPY`. The title (`_title`) names no run. A card of another `schema_version`
    is refused."""
    _check_version(card)
    sign_off = dict(card["sign_off"])
    later = sign_off.pop("later_decisions") if sign_off else []
    contents = {**card, "details": {"schema_version": card["schema_version"], **card["details"]},
                "sign_off": sign_off}  # fmt: skip
    blocks = {name: _section_blocks(contents[name]) for name in CARD_SECTIONS}
    blocks["sign_off"] += _later_decision_lines(later)
    for name in ("sign_off", "lifecycle"):
        if not card[name]:
            blocks[name] = [paragraph(ON_REGISTERED_COPY)]
    sections = [(name.replace("_", " ").capitalize(), blocks[name]) for name in CARD_SECTIONS]
    return render_report(_title(card["details"]), sections, plotly=False)


def _later_decision_lines(later: list[dict]) -> list[str]:
    """One line per final feature the audit log excluded or held between training and the
    sign-off (the registered sign-off's `later_decisions`: `feature`, `state`, `entry`); none
    when empty. `register` refuses a decision later than the sign-off, so the signer saw each."""
    return [paragraph(f"At this sign-off the audit log "
                      f"{LATER_DECISION[item['state']].format(feature=item['feature'])} "
                      f"(entry {item['entry']}); the model keeps it as trained.")
            for item in later]  # fmt: skip


def _check_version(card: dict) -> None:
    """Refuse a card of another `schema_version`, naming both and the fix."""
    if card.get("schema_version") != CARD_SCHEMA_VERSION:
        raise ValueError(
            f"the card has schema_version {card.get('schema_version')}; this renderer reads "
            f"version {CARD_SCHEMA_VERSION}: render it with the framework version that wrote it"
        )


def _title(details: dict) -> str:
    """A card's title: the use case, the entity, the model's short hash and the day it was
    trained, never a run."""
    return (f"Model card: {details['use_case']} on {details['entity']}, model "
            f"{short(details['hashes']['model_hash'])} trained "
            f"{details['dates']['trained_at'][:10]}")  # fmt: skip


def _section_blocks(content: dict | list) -> list:
    """One section's tables: a list of records is one table; a dict gives its single facts in
    one table, then each list of records in its own, captioned by its key; empty gives `none`."""
    if not content:
        return ["<p>none</p>"]
    if isinstance(content, list):
        return [_records_table(content, None)]
    facts, lists = _flatten(content, "")
    blocks = [_facts_table(facts)] if facts else []
    return blocks + [_records_table(records, key) for key, records in lists.items()]


def _flatten(content: dict, prefix: str) -> tuple[dict, dict[str, list[dict]]]:
    """A section's single facts by dotted key (a nested dict opened, an empty one kept as a
    value) and its lists of records by key."""
    facts, lists = {}, {}
    for key, value in content.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict) and value:
            inner_facts, inner_lists = _flatten(value, f"{name}.")
            facts |= inner_facts
            lists |= inner_lists
        elif isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
            lists[name] = value
        else:
            facts[name] = value
    return facts, lists


def _cell(value: object) -> str:
    """One value as a table cell reads it: blank for None and NaN (a key a record lacks, a null
    number once in a frame), an integer as it is (a seed is no quantity), a float through
    `plain_number`, a list or mapping as compact JSON."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, bool | int | str):
        return str(value)
    if isinstance(value, float):
        return plain_number(value)
    return json.dumps(value)


def _facts_table(facts: dict) -> Styler:
    """Single facts as a two-column table (fact, value)."""
    frame = pd.DataFrame({"fact": list(facts), "value": [_cell(v) for v in facts.values()]})
    return style_table(frame)


def _records_table(records: list[dict], caption: str | None) -> Styler:
    """A list of records as a table, a column per key in first-seen order."""
    return style_table(pd.DataFrame(records).astype(object).map(_cell), caption=caption)


def render_card_page(card: dict) -> str:
    """The one-page card: the seven blocks of `PAGE_HEADINGS` as tables and text for one A4
    sheet printed from the browser, no chart and no script, from the card's record alone;
    `NOT_REGISTERED` for the version and the registration and `ON_REGISTERED_COPY` for the
    sign-off where the lifecycle and the sign-off are empty. A card of another
    `schema_version`, or one written before the page's keys, is refused."""
    _check_version(card)
    check_page_keys(card)
    details, intended_use, performance = card["details"], card["intended_use"], card["performance"]
    keep_fraction = card["data"]["sampling"].get("keep_fraction")
    train = train_out_of_fold(card["training"]["train_metrics"], details["task"], keep_fraction)
    blocks = {
        "header": [_page_header(details, card["lifecycle"])],
        "predicts": _page_predicts(intended_use),
        "data": _page_data(card["data"]),
        "performance": [
            _page_performance(performance, intended_use["decision"], train),
            *_page_slices(performance["slices"], details["task"]),
        ],
        "features": _page_features(card["features"]),
        "to_know": _page_to_know(card["considerations"], card["sign_off"]),
        "footer": [_page_footer(details)],
    }
    return _page(_title(details), blocks)


def check_page_keys(card: dict) -> None:
    """Refuse a card written before `performance.slices` and the considerations' `text`, which
    the page reads, naming the fix."""
    missing = [] if "slices" in card["performance"] else ["performance.slices"]
    if not all("text" in item for item in card["considerations"]):
        missing.append("considerations' text")
    if missing:
        raise ValueError(f"the model card lacks {' and '.join(missing)}: it was written by an "
                         "older framework version; run Evaluation again")  # fmt: skip


def _page(title: str, blocks: dict[str, list]) -> str:
    """The blocks as one self-contained page: the title, then a `<section>` per block in
    `PAGE_HEADINGS` order with its heading; a block is a Styler or an HTML fragment. The table
    ids are counted up, so the page is reproducible byte for byte."""
    counter = itertools.count(1)
    sections = []
    for name, heading in PAGE_HEADINGS.items():
        parts = blocks[name]
        body = [f"<h2>{escape(heading)}</h2>"] if heading else []
        body += [p if isinstance(p, str) else table_html(p, f"p{next(counter)}") for p in parts]
        sections.append(f'<section id="{name}">{"".join(body)}</section>')
    return (
        f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title><style>{_page_css()}</style></head><body>\n"
        f"<h1>{escape(title)}</h1>\n" + "\n".join(sections) + "\n</body></html>\n"
    )


def _page_css() -> str:
    """The page's CSS from the theme: an A4 sheet with narrow margins, small type and compact
    tables."""
    t = THEME
    return f"""
@page {{ size: A4; margin: 12mm; }}
body {{ font-family: {t["font"]}; color: {t["text"]}; background: {t["background"]};
  margin: 0 auto; max-width: 186mm; font-size: 8.5pt; line-height: 1.3; }}
h1 {{ font-size: 13pt; margin: 0 0 4px; }}
h2 {{ font-size: 10pt; margin: 8px 0 2px; border-bottom: 1px solid {t["accent"]}; }}
p {{ margin: 2px 0; }}
table {{ border-collapse: collapse; margin: 2px 0; }}
th, td {{ border-bottom: 1px solid {t["border"]}; padding: 1px 6px; text-align: left;
  vertical-align: top; }}
th {{ background: {t["surface"]}; }}
#footer {{ color: {t["muted"]}; font-size: 7pt; word-break: break-all; margin-top: 8px; }}
"""


def _page_header(details: dict, lifecycle: dict) -> Styler:
    """One row: the use case, product, activity and entity, the version, the family, the day
    trained and the day registered, `NOT_REGISTERED` while the lifecycle is empty."""
    registered = (f"{lifecycle['registered_at'][:10]} by {lifecycle['registered_by']}"
                  if lifecycle else NOT_REGISTERED)  # fmt: skip
    row = {
        "use case": details["use_case"],
        "product": details["product"] or NOT_SET,
        "activity": details["activity"] or NOT_SET,
        "entity": details["entity"],
        "version": lifecycle["model_version"] if lifecycle else NOT_REGISTERED,
        "family": details["family"],
        "trained": details["dates"]["trained_at"][:10],
        "registered": registered,
    }
    return style_table(pd.DataFrame([row]))


def _page_predicts(intended_use: dict) -> list:
    """The target's rule, column and window, what the score estimates, and who is scored: the
    eligibility steps in order, a row each."""
    target, score = intended_use["target"], intended_use["score"]
    built = f"{target['rule']} of {target['column']}" if target["rule"] else target["column"]
    periods = target["window_periods"]
    unit = target["period"] if periods == 1 else f"{target['period']}s"
    conditional_on = score["conditional_on"].replace("_", " ")
    blocks = [
        paragraph(f"Target: {built}, over the {periods} {unit} after the observation period."),
    ]
    blocks.append(paragraph(f"Score: the {score['column']} column estimates the target's "
                            f"{score['estimate']}, conditional on {conditional_on}."))  # fmt: skip
    steps = intended_use["population"]
    if not steps:
        return [*blocks, paragraph("Who is scored: every client; no eligibility step.")]
    columns = ["list", "name", "define", "filter", "reason"]
    return [*blocks, style_table(pd.DataFrame(steps, columns=columns), caption="Who is scored")]


def _page_data(data: dict) -> list:
    """The observation window and the validation period, then the rows and events of train
    (its first dealing's folds, as fitted after any sampling; no events in regression), test
    and validation."""
    window = data["observation_window"]
    folds = [fold for fold in data["train_folds"] if fold["dealing"] == 1]
    positives = [fold["positive_rows"] for fold in folds]
    train = {"part": "train", "rows": sum(fold["rows"] for fold in folds),
             "events": None if None in positives else sum(positives)}  # fmt: skip
    rows = pd.DataFrame([train, *data["rows_pooled"]], columns=["part", "rows", "events"])
    text = (f"Observation window {window['first']} to {window['last']}; validation period "
            f"{data['validation_period']}.")  # fmt: skip
    caption = "Rows and events (train as fitted, after any sampling)"
    return [paragraph(text), style_table(rows, {"rows": COUNT, "events": COUNT}, caption=caption)]


def _page_performance(performance: dict, decision: dict, train: dict[str, float | str]) -> Styler:
    """The headline metrics (the declared metric, then the task's first order metric) on train
    out of fold (the model's row only, from `train_out_of_fold`'s `train`), then on each part
    with their intervals, a row per scorer: the model and each declared baseline."""
    headline = performance["headline"]
    cells = {"model": _train_cells(headline, train)}
    for row in performance["baselines"]:
        if row["metric"] in headline:
            column = f"{row['metric']} on {row['part']}"
            cells.setdefault(row["scorer"], {})[column] = _estimate(row)
    parts = (TRAIN_OUT_OF_FOLD, *PARTS)
    columns = [f"{metric} on {part}" for metric in headline for part in parts]
    table = pd.DataFrame.from_dict(cells, orient="index").reindex(columns=columns)
    caption = (f"Declared metric {decision['metric']}; "
               f"{performance['intervals']['level'] * 100:g}% intervals; train out of fold and "
               "optimistic: the search and the calibration were fitted on those rows")  # fmt: skip
    return style_table(table.rename_axis("scorer").reset_index(), caption=caption)


def train_out_of_fold(
    train: dict, task: str, keep_fraction: float | None
) -> dict[str, float | str]:
    """Training's out-of-fold number per metric it holds, by the metric's name, from its
    `train_metrics` (the card's `training.train_metrics`): the task's first order metric's
    out-of-fold concordance (the same measure: the AUC for a binary target, the concordance for
    an amount) and the declared metric's out-of-fold value. In place of a number, the reason
    there is none like test's: `SAMPLED_RATE` for the declared metric when the train split was
    sampled (`keep_fraction` below 1), `UNDEFINED_OUT_OF_FOLD` where Training's number is None.
    Never an in-sample number. The one-page card and the report's baselines table both read it.
    """
    order = TASK_SPECS[task]["order_metrics"][0]
    sampled = keep_fraction is not None and keep_fraction < 1
    values = {order: train["out_of_fold_concordance"]}
    values[train["metric"]] = (SAMPLED_RATE if sampled and train["metric"] != order
                               else train["out_of_fold"])  # fmt: skip
    return {metric: UNDEFINED_OUT_OF_FOLD if value is None else value
            for metric, value in values.items()}  # fmt: skip


def _train_cells(headline: list[str], train: dict[str, float | str]) -> dict[str, str]:
    """The model's train cell per headline metric, from `train_out_of_fold`'s `train`: its
    number, or `not available` for a headline metric with a reason in its place or none."""
    cells = {}
    for metric in headline:
        value = train.get(metric)
        shown = NOT_AVAILABLE if value is None or isinstance(value, str) else plain_number(value)
        cells[f"{metric} on {TRAIN_OUT_OF_FOLD}"] = shown
    return cells


def _estimate(row: dict) -> str:
    """A baselines record as one cell: its value with its interval, or `not available`."""
    if not row["available"]:
        return NOT_AVAILABLE
    if row["low"] is None:
        return plain_number(row["value"])
    return f"{plain_number(row['value'])} [{plain_number(row['low'])}, {plain_number(row['high'])}]"


def _page_slices(slices: list[dict], task: str) -> list:
    """The configured slices (the card's `performance.slices`, pooled per part) as one small
    table, a row per slice for the first `PAGE_SLICES` and per part its capture, rate (the
    task's `estimate_noun`) and lift, values only, `not available` for a slice declared so;
    nothing without a configured slice."""
    if not slices:
        return []
    spec = TASK_SPECS[task]  # each measure (a slices column) in the report's capture view format
    formats = {"capture": SHARE, "rate": spec["estimate_format"], "lift": "{:.2f}"}
    names = {"capture": "capture", "rate": spec["estimate_noun"], "lift": "lift"}
    cells = {}
    for row in slices:
        for measure, number_format in formats.items():
            value = row[measure]
            cell = (NOT_AVAILABLE if row["unavailable"] else
                    "undefined" if value is None else number_format.format(value))  # fmt: skip
            cells.setdefault(row["slice"], {})[f"{names[measure]} on {row['part']}"] = cell
    columns = [f"{names[measure]} on {part}" for measure in formats for part in PARTS]
    table = pd.DataFrame.from_dict(cells, orient="index").reindex(columns=columns)
    caption = "Configured slices, pooled over each part's periods; intervals in the model card"
    shown = style_table(table.head(PAGE_SLICES).rename_axis("slice").reset_index(), caption=caption)
    if len(table) <= PAGE_SLICES:
        return [shown]
    return [shown, paragraph(f"{len(table) - PAGE_SLICES} more in the model card.")]


def _page_features(features: dict) -> list:
    """How many features are final, held and excluded, and the `PAGE_FEATURES` final ones with
    the largest share of the out-of-fold contributions on train, with the model's direction."""
    final = sorted(features["final"], key=lambda row: row["share_train_oof"], reverse=True)
    top = pd.DataFrame(final[:PAGE_FEATURES], columns=["feature", "share_train_oof",
                                                       "direction_model"])  # fmt: skip
    top.columns = ["feature", "share", "direction"]
    text = (f"{len(final)} final features; {len(features['held'])} held and "
            f"{len(features['excluded'])} excluded.")  # fmt: skip
    caption = f"The {len(top)} with the largest share of the contributions (out of fold, train)"
    return [paragraph(text), style_table(top, {"share": SHARE}, caption=caption)]


def _page_to_know(considerations: list[dict], sign_off: dict) -> list:
    """The first `PAGE_WARNINGS` considerations by stage and sentence (`text`, as a sentence),
    how many more the card holds, who signed off and when (`ON_REGISTERED_COPY` while the
    sign-off is empty) and what the audit log decided on the signed features after it."""
    shown = [{"stage": item["stage"], "warning": f"{item['text'][:1].upper()}{item['text'][1:]}."}
             for item in considerations[:PAGE_WARNINGS]]  # fmt: skip
    blocks = [style_table(pd.DataFrame(shown), caption="Warnings") if shown
              else paragraph("No warnings.")]  # fmt: skip
    if len(considerations) > PAGE_WARNINGS:
        blocks.append(paragraph(f"{len(considerations) - PAGE_WARNINGS} more in the model card."))
    if not sign_off:
        return [*blocks, paragraph(ON_REGISTERED_COPY)]
    signed = (f"Signed off by {sign_off['signed_by']} on {sign_off['signed_at'][:10]} "
              f"(audit-log entry {sign_off['entry']}): {sign_off['reason']}")  # fmt: skip
    return [*blocks, paragraph(signed), *_later_decision_lines(sign_off["later_decisions"])]


def _page_footer(details: dict) -> str:
    """The model, config and data-definition hashes in full and the framework versions that
    trained the model and wrote the card."""
    hashes, versions = details["hashes"], details["framework_versions"]
    return paragraph(
        f"Model {hashes['model_hash']}; config {hashes['config_hash']}; data definition "
        f"{hashes['data_definition_hash']}; trained with framework {versions['training']}, card "
        f"written by {versions['card']}."
    )
