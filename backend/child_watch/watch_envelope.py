"""The messages the client sends a parent tab about a child: that it stopped without reporting (`child-stopped`: the child, its
title and why it stopped) and that it has used up a step of its consumption line (`child-usage`: the child, its title and
how much it has used). The first line is the one the client's own notices begin with, so a reader can tell the operator did
not type it.

Used by `watch_patrol.py`.
"""
from __future__ import annotations

from backend.child_watch.watch_judgement import API_ERROR, LIMIT, PERMISSION
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING

TAG = "child-stopped"

_BODY = {
    LIMIT: ("A usage limit stopped this child before it reported. Once the limit is over it is told to carry on "
            "(by Claude Code itself, or by the client when the child's claude was started again since), so it needs "
            "nothing from you unless it stays stopped."),
    API_ERROR: ("An API error ended this child's turn, and the client's messages to carry on did not get it going again "
                "(see the end of its conversation). Send it a message to carry on once the API answers again, or "
                "close it."),
    PERMISSION: ("This child has waited for five minutes at a permission window that nobody answered. Its turn is open, so "
                 "it is not stopped and will not report: the window is on its screen in the client (answer it there), "
                 "or read the end of its conversation for the call it asks about."),
}
_IDLE_BODY = ("This child is waiting for input and has not reported. It stopped without running `tabs report`: "
              "read the end of its conversation, then send it a message or close it.")


def _attr(value: str) -> str:
    return value.replace('"', "'").replace("\n", " ")


def child_stopped_envelope(child_id: str, title: str, reason: str) -> str:
    """The message that tells a parent tab its child `child_id` (named `title`) stopped for `reason` (`LIMIT` or
    `IDLE`, `API_ERROR` or `PERMISSION` of `watch_judgement.py`)."""
    return (f'{OPENING}\n<{TAG} child="{_attr(child_id)}" title="{_attr(title)}" reason="{_attr(reason)}">\n'
            f"{_BODY.get(reason, _IDLE_BODY)}\n"
            f"</{TAG}>")


USAGE_TAG = "child-usage"


def child_usage_envelope(child_id: str, title: str, used_pct: float, line_pct: float, step: int,
                         substituted: dict[str, str] | None = None) -> str:
    """The message that tells a parent tab its child `child_id` (named `title`) has used `used_pct`% of one 7-day window of
    its account, past `step` of the line `line_pct` (`usage_judgement.step_to_tell`: the line times 2^(step-1)).
    `substituted` names the models of the count that have no price of their own, and whose price they were counted at."""
    next_pct = line_pct * 2 ** step
    stood_in = ", ".join(f"{model} at the price of {other}" for model, other in sorted((substituted or {}).items()))
    note = f"The table has no price for some models of this count, which counts {_attr(stood_in)}.\n" if stood_in else ""
    return (f'{OPENING}\n<{USAGE_TAG} child="{_attr(child_id)}" title="{_attr(title)}" used_pct="{used_pct:.2f}" '
            f'line_pct="{line_pct:g}" step="{step}">\n'
            f"This child has used as much as {used_pct:.2f}% of one 7-day window of its account, past the line of "
            f"{line_pct * 2 ** (step - 1):g}% (step {step}; the next notice is at {next_pct:g}%). Read the end of its "
            f"conversation, then let it go on, narrow its work, or stop it.\n"
            f"{note}</{USAGE_TAG}>")
