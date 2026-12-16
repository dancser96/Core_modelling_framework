"""The model card's page (reporting.md "The model card"): the card's facts as tables only.

`render_card` takes the card dict alone (`evaluation/records/card.py` builds it), so it renders
a card read back from `model_card.json`. Per section a table of its single facts and one table
per list of records, through the shared renderer without plotly.js: a small page with no
script. `render_card_page` is the one-page card (reporting.md "The one-page card"): seven
blocks of tables and text from the same record, in a page of its own sized for one A4 sheet,
so `register` renders both again from a version's copy. This module owns the card's
`schema_version` and section order, which the builder imports (the lower module), and both
renderers refuse a card of another version.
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

# 2: `data.rows_per_period` per period only, beside `data.rows_pooled` and
# `data.rows_validation_test_clients`; `details.framework_versions.card` is the version writing
# the card; `training.calibration_methods` holds the calibration table's `oof_loss`. 3: each
# consideration is `stage, code, values`, Training's warnings among them;
# `details.analysis_runs` (was `stage2_runs`). 4: no `details.run_id`, `parent_run` or
# `parent_metrics`; `details.product` and `activity`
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
PAGE_VALUES = 120  # the characters of a consideration's values the page prints
NOT_REGISTERED = "not registered"  # a registered field of a card in a run folder
NOT_SET = "not set"  # a product or activity the config leaves empty
# What the audit log does to a signed final feature after the sign-off, by the item's `state`
LATER_DECISION = {"excluded": "excludes {feature}", "held": "holds {feature} on an open flag"}


def render_card(card: dict) -> str:
    """The card as one small self-contained page, tables only: per section in `CARD_SECTIONS`
    order a table of its single facts (a nested key dotted) and one table per list of records;
    the schema version opens the details, and a filled sign-off's `later_decisions` follow it as
    lines (`_later_decision_lines`). The title (`_title`) names no run. A card of another
    `schema_version` is refused."""
    _check_version(card)
    sign_off = dict(card["sign_off"])
    later = sign_off.pop("later_decisions") if sign_off else []
    contents = {**card, "details": {"schema_version": card["schema_version"], **card["details"]},
                "sign_off": sign_off}  # fmt: skip
    blocks = {name: _section_blocks(contents[name]) for name in CARD_SECTIONS}
    blocks["sign_off"] += _later_decision_lines(later)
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
    "not registered" where the sign-off and the lifecycle are empty. A card of another
    `schema_version` is refused."""
    _check_version(card)
    details, intended_use = card["details"], card["intended_use"]
    blocks = {
        "header": [_page_header(details, card["lifecycle"])],
        "predicts": _page_predicts(intended_use),
        "data": _page_data(card["data"]),
        "performance": [_page_performance(card["performance"], intended_use["decision"])],
        "features": _page_features(card["features"]),
        "to_know": _page_to_know(card["considerations"], card["sign_off"]),
        "footer": [_page_footer(details)],
    }
    return _page(_title(details), blocks)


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


def _page_performance(performance: dict, decision: dict) -> Styler:
    """The headline metrics (the declared metric, then the task's first order metric) on each
    part with their intervals, a row per scorer: the model and each declared baseline."""
    headline = performance["headline"]
    cells = {}
    for row in performance["baselines"]:
        if row["metric"] in headline:
            column = f"{row['metric']} on {row['part']}"
            cells.setdefault(row["scorer"], {})[column] = _estimate(row)
    columns = [f"{metric} on {part}" for metric in headline for part in PARTS]
    table = pd.DataFrame.from_dict(cells, orient="index").reindex(columns=columns)
    caption = (f"Declared metric {decision['metric']}; "
               f"{performance['intervals']['level'] * 100:g}% intervals")  # fmt: skip
    return style_table(table.rename_axis("scorer").reset_index(), caption=caption)


def _estimate(row: dict) -> str:
    """A baselines record as one cell: its value with its interval, or `not available`."""
    if not row["available"]:
        return "not available"
    if row["low"] is None:
        return plain_number(row["value"])
    return f"{plain_number(row['value'])} [{plain_number(row['low'])}, {plain_number(row['high'])}]"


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
    """The first `PAGE_WARNINGS` considerations by stage and code with their values cut short,
    how many more the card holds, who signed off and when (`NOT_REGISTERED` while the sign-off
    is empty) and what the audit log decided on the signed features after it."""
    shown = [{"stage": item["stage"], "code": item["code"], "values": _short_values(item["values"])}
             for item in considerations[:PAGE_WARNINGS]]  # fmt: skip
    blocks = [style_table(pd.DataFrame(shown), caption="Warnings") if shown
              else paragraph("No warnings.")]  # fmt: skip
    if len(considerations) > PAGE_WARNINGS:
        blocks.append(paragraph(f"{len(considerations) - PAGE_WARNINGS} more in the model card."))
    if not sign_off:
        return [*blocks, paragraph(f"Signed off: {NOT_REGISTERED}.")]
    signed = (f"Signed off by {sign_off['signed_by']} on {sign_off['signed_at'][:10]} "
              f"(audit-log entry {sign_off['entry']}): {sign_off['reason']}")  # fmt: skip
    return [*blocks, paragraph(signed), *_later_decision_lines(sign_off["later_decisions"])]


def _short_values(values: dict) -> str:
    """A consideration's values as JSON, cut at `PAGE_VALUES` characters."""
    text = json.dumps(values)
    return text if len(text) <= PAGE_VALUES else f"{text[: PAGE_VALUES - 1]}…"


def _page_footer(details: dict) -> str:
    """The model, config and data-definition hashes in full and the framework versions that
    trained the model and wrote the card."""
    hashes, versions = details["hashes"], details["framework_versions"]
    return paragraph(
        f"Model {hashes['model_hash']}; config {hashes['config_hash']}; data definition "
        f"{hashes['data_definition_hash']}; trained with framework {versions['training']}, card "
        f"written by {versions['card']}."
    )
