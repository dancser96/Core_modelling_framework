"""A stage's warnings as records: what happened, why it matters and what to do.

Training and Evaluation build every warning here, so the advice travels with the warning: it is
printed where the warning fires, stored in the stage's meta (`training.json`,
`evaluation.json`) and rendered by `reporting.blocks.warnings_block`. No notebook or doc has to
list the warnings in advance. A warning never changes what a run does. The `code` is stable and
the model card copies it with the `values`; the three sentences may be reworded freely.
"""

WARNING_KEYS = ("code", "values", "text", "why", "what_to_do")


def build_warning(code: str, text: str, why: str, what_to_do: str, **values: object) -> dict:
    """One warning record (`WARNING_KEYS`): `text` says what happened with this run's own
    numbers and names, `why` why it matters, `what_to_do` the next step, each one sentence
    without a closing full stop; `values` are the numbers and names behind the text, as JSON
    takes them."""
    return {"code": code, "values": values, "text": text, "why": why, "what_to_do": what_to_do}


def print_warnings(warnings: list[dict]) -> None:
    """Print each warning where it fires: its text, then why it matters and what to do."""
    for warning in warnings:
        print(f"warning: {warning['text']}")
        print(f"  why it matters: {warning['why']}")
        print(f"  what to do: {warning['what_to_do']}")
