"""Let auto-compaction through only right after a checkpoint, hand the checkpoint back, and show
the main thread its context size.

Claude Code runs this file as three hooks (`.claude/settings.json`):

- `PreCompact`, trigger `auto`: the main thread's context has passed the auto-compact window.
  Compacting loses nothing that matters only when the main thread's last tool-using response
  wrote a handover (`worknotes/handovers/<topic>.md`), because the state of the work is then on
  disk. Anywhere else this blocks (exit code 2) and the context keeps growing until the next
  checkpoint or the ceiling. A manual `/compact` and a subagent's compaction are never blocked.
- `SessionStart`, source `compact`: prints that handover, which Claude Code adds to the compacted
  context.
- `PostToolUse`: the gauge. The model sees no token count of its own, so a missed checkpoint
  used to let the context grow unseen to the ceiling (588k on 2026-11-23). Once the main
  thread's context crosses `NOTICE_AT` the hook adds one line to its context, and above
  `URGENT_AT`, where compaction is being held back, one line per request until a checkpoint
  lets it through. A parallel batch of tool calls gets the line once: the hook runs once per
  call, and the first run that has a line for a request claims it with a stamp file. The
  transcript may not hold the response yet when the first call's hook runs, so that run can
  still see the request before.

The gate holds a compaction back only when it is sure it is safe to: the model has a 1M-token
window and the context is well below it. Whatever it cannot read (an unknown model, an empty
transcript tail, a crash) lets the compaction through, which is what happens without this hook.
The gauge announces two of these once per session, an unknown model and a full transcript tail
with no readable request, because a gate that is off looks the same as a small context.

A session with no topic of its own (a question round, an audit) checkpoints to
`worknotes/handovers/_scratch.md`, which git ignores.

The hook input arrives as JSON on stdin and names the session's transcript (`.jsonl`). One
response is stored as several lines that share `message.id`, one per content block.
"""

# `python3` can be a 3.9, which cannot evaluate `str | None` in a signature.
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

CHECKPOINT_DIR = Path(__file__).resolve().parents[2] / "worknotes" / "handovers"
# Models with a 1M-token window. On any other model the gate stands aside.
LARGE_WINDOW_MODELS = ("claude-fable-5", "claude-opus-5", "claude-sonnet-5", "claude-haiku-5-5")
# Tokens, measured on the last request. Past it a compaction goes through without a checkpoint:
# above it the second half of a build costs most (the EDS, 2026-11-24; it was 600k).
CONTEXT_CEILING = 400_000
NOTICE_AT = 200_000  # the gauge's one early line: checkpoint at the next boundary
URGENT_AT = 300_000  # `autoCompactWindow` in `.claude/settings.json`: compaction is held back
TAIL_BYTES = 4_000_000  # of the transcript: holds the last response and its tool results

SUMMARY_INSTRUCTIONS = """The main thread wrote its checkpoint to {checkpoint} in its last \
tool-using response. That response may lie outside the messages you were given: the file exists \
and is added back in full after this compaction. Do not repeat what it says. Keep in the \
summary only what it cannot hold: instructions and decisions the user gave in this session that \
are not yet in a repo file, every background agent still running (name, id, what it is doing and \
what to do with its result), and what the main thread was about to do next."""

BLIND_SPOT_LINE = (
    "Context gauge: off for this session, because {reason}. Auto-compaction runs without a "
    "checkpoint and no context size is shown. Tell the EDS once; the fix is in "
    ".claude/hooks/compact_gate.py."
)


def read_tail(transcript_path: str) -> list[dict]:
    """Return the main thread's assistant and user records in the transcript's tail, in order."""
    with open(transcript_path, "rb") as f:
        f.seek(0, 2)
        start = max(0, f.tell() - TAIL_BYTES)
        f.seek(start)
        lines = f.read().decode("utf-8", errors="replace").split("\n")
    # The seek may land inside a line, and the last line may still be being written.
    lines = lines[1 if start else 0 : -1]
    records = []
    for line in lines:
        if '"type":"assistant"' not in line and '"tool_result"' not in line:
            continue
        record = json.loads(line)
        if record.get("type") in ("assistant", "user") and not record.get("isSidechain"):
            records.append(record)
    return records


def measure_requests(records: list[dict]) -> list[tuple[int, str, str]]:
    """Return the context size in tokens, the model and the `message.id` of each of the main
    thread's requests, in order."""
    sizes = {}
    for record in records:
        message = record["message"]
        usage = message.get("usage")
        if record["type"] == "assistant" and usage and message.get("model") != "<synthetic>":
            size = (
                usage.get("input_tokens", 0)
                + usage.get("cache_creation_input_tokens", 0)
                + usage.get("cache_read_input_tokens", 0)
            )
            sizes[message["id"]] = (size, message.get("model", ""), message["id"])
    return list(sizes.values())


def measure_context(records: list[dict]) -> tuple[int, str]:
    """Return the context size in tokens and the model of the main thread's last request."""
    requests = measure_requests(records)
    return requests[-1][:2] if requests else (0, "")


def find_failed_calls(records: list[dict]) -> set[str]:
    """Return the ids of the tool calls whose result came back as an error."""
    failed = set()
    for record in records:
        content = record["message"].get("content")
        if record["type"] != "user" or not isinstance(content, list):
            continue
        for block in content:
            if block.get("type") == "tool_result" and block.get("is_error"):
                failed.add(block["tool_use_id"])
    return failed


def find_last_calls(records: list[dict]) -> list[dict]:
    """Return the tool calls of the main thread's last tool-using response, in order."""
    last_id = None
    calls: list[dict] = []
    for record in reversed(records):
        if record["type"] != "assistant":
            continue
        message = record["message"]
        blocks = [b for b in message.get("content", []) if b.get("type") == "tool_use"]
        if last_id is None and blocks:
            last_id = message["id"]
        if last_id is not None and message["id"] != last_id:
            break
        calls = blocks + calls
    return calls


def name_checkpoint(tool_name: str, tool_input: dict) -> str | None:
    """Return the handover that a Write or Edit call names, else None."""
    path = Path(tool_input.get("file_path", ""))
    if tool_name in ("Write", "Edit") and path.parent == CHECKPOINT_DIR and path.suffix == ".md":
        return str(path)
    return None


def find_checkpoint(records: list[dict]) -> str | None:
    """Return the last handover that the main thread's last tool-using response wrote, else
    None."""
    failed = find_failed_calls(records)
    for call in reversed(find_last_calls(records)):
        checkpoint = name_checkpoint(call["name"], call["input"])
        if checkpoint and call["id"] not in failed:
            return checkpoint
    return None


def gate_compaction(hook_input: dict) -> int:
    """Decide one compaction: 0 lets it through, 2 blocks it."""
    if hook_input.get("trigger") != "auto" or hook_input.get("agent_id"):
        return 0
    records = read_tail(hook_input["transcript_path"])
    checkpoint = find_checkpoint(records)
    if checkpoint:
        print(SUMMARY_INSTRUCTIONS.format(checkpoint=checkpoint))
        return 0
    context, model = measure_context(records)
    if not model.startswith(LARGE_WINDOW_MODELS) or context >= CONTEXT_CEILING:
        return 0
    print(
        f"Auto-compaction held back at {context:,} tokens: the main thread's last tool calls "
        f"wrote no checkpoint. It goes through right after a handover is written to "
        f"{CHECKPOINT_DIR.name}/, or at {CONTEXT_CEILING:,} tokens.",
        file=sys.stderr,
    )
    return 2


def print_checkpoint(hook_input: dict) -> int:
    """Print the handover written right before a compaction, for the compacted context."""
    checkpoint = find_checkpoint(read_tail(hook_input["transcript_path"]))
    if checkpoint and Path(checkpoint).exists():
        print(
            f"Checkpoint written right before this compaction ({checkpoint}). It is the state "
            "of the work; the repo files it names are the source of truth.\n"
        )
        print(Path(checkpoint).read_text(encoding="utf-8"))
    return 0


def gauge_line(requests: list[tuple[int, str, str]]) -> str | None:
    """The gauge's line for the main thread's last request, or None: once on crossing
    `NOTICE_AT`, then for every request from `URGENT_AT` on. The caller has checked that
    there is a request and that its model has the large window."""
    size = requests[-1][0]
    before = requests[-2][0] if len(requests) > 1 else 0
    if size >= URGENT_AT:
        return (
            f"Context gauge: {size:,} tokens. Auto-compaction is held back until a checkpoint: "
            f"write worknotes/handovers/<topic>.md now (_scratch.md in a session with no topic "
            f"of its own); the compaction runs right after it (at {CONTEXT_CEILING:,} it runs "
            f"without one)."
        )
    if before < NOTICE_AT <= size:
        return (
            f"Context gauge: {size:,} tokens. Write the checkpoint "
            f"(worknotes/handovers/<topic>.md) at the next step boundary: a wave, a fix round, "
            f"a Spark batch or an agent's report all count."
        )
    return None


def name_blind_spot(requests: list[tuple[int, str, str]], transcript_path: str) -> str | None:
    """Say why the gate and the gauge are off for this session, or None when they are on."""
    if not requests:
        # A full tail in which no request can be read means the transcript's format has
        # changed. A shorter one is a session that has not stored its first response yet.
        full_tail = Path(transcript_path).stat().st_size >= TAIL_BYTES
        return "no request can be read from the transcript" if full_tail else None
    model = requests[-1][1]
    if not model.startswith(LARGE_WINDOW_MODELS):
        return f"the model {model} is not in LARGE_WINDOW_MODELS"
    return None


def claim_line(transcript_path: str, key: str) -> bool:
    """Return True for the first hook run of the session that claims this key, else False."""
    # The transcript's file name is the session id.
    session = Path(transcript_path).stem
    stamp = Path(tempfile.gettempdir()) / f"claude_compact_gate_{session}_{key}"
    try:
        stamp.touch(exist_ok=False)
    except FileExistsError:
        return False
    return True


def show_gauge(hook_input: dict) -> int:
    """Add the gauge's line, if any, to the main thread's context."""
    # The call that writes the checkpoint needs no line: the compaction goes through after it.
    own_call = hook_input.get("tool_name", ""), hook_input.get("tool_input", {})
    if hook_input.get("agent_id") or name_checkpoint(*own_call):
        return 0
    transcript_path = hook_input["transcript_path"]
    records = read_tail(transcript_path)
    requests = measure_requests(records)
    reason = name_blind_spot(requests, transcript_path)
    line, key = None, ""
    if reason:
        line, key = BLIND_SPOT_LINE.format(reason=reason), "off"
    elif requests and not find_checkpoint(records):
        line, key = gauge_line(requests), requests[-1][2]
    # One line per request, and one for a session whose gate is off, whichever call claims it.
    if line and claim_line(transcript_path, key):
        output = {"hookEventName": "PostToolUse", "additionalContext": line}
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


def main() -> int:
    """Run the hook that the input names."""
    hook_input = json.load(sys.stdin)
    if hook_input["hook_event_name"] == "PreCompact":
        return gate_compaction(hook_input)
    if hook_input["hook_event_name"] == "PostToolUse":
        return show_gauge(hook_input)
    return print_checkpoint(hook_input)


if __name__ == "__main__":
    sys.exit(main())
