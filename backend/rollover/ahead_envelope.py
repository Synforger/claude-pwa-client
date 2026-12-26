"""The notice the client sends a conversation that reached its notice line, ahead of the line it is asked to close at.
The first line is the one the client's own notices begin with (not the rollover's, which opens a new conversation);
the block is the rollover's, with `phase="notice"`, the context and the line of the close.

Used by `ahead_notice.py`.
"""
from __future__ import annotations

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING
from backend.routes.rollover import TAG

HEAD = f'{OPENING}\n<{TAG} phase="notice" '


def ahead_envelope(context_pct: int, line_pct: float) -> str:
    """The notice for a conversation at `context_pct` that is asked to close at `line_pct`."""
    words = ("Whether to close now is yours to decide, by one question: could the next session go on from the "
             "handover you write alone, without reading again or redoing anything? If it could, finish the work in "
             "hand and at its stopping point close this session yourself so it hands over (skill `session-end`). Do "
             "what the operator asks of you; new work from another tab goes to the next session. From the time you "
             "hand back something the operator asked to see or judge (a text you read for them, a draft, a screen) "
             "until they answer it, and while a question you asked them is open, it is not a stopping point, even when "
             "you also wait on a child tab. Otherwise, waiting only on a child tab, a check, or another tab's answer "
             "or landing is a stopping point, also right after a progress report that asks the operator nothing: "
             "report, then close in that same turn (write the handover, `tabs rollover continue`) instead of ending "
             "it. If you are already at a stopping point and nothing is asked of you, close now. If the next session "
             "could not go on from the handover alone (you are in a back-and-forth of fixes with the operator, or the work needs "
             "this conversation's context), do not close on this notice: carry on, and close yourself once it could, "
             "without waiting for the operator's word. "
             "When the operator says to close, close; when the operator stops you, carry on. Outside a child tab, "
             "`wait` is for a close after the ask to close comes or when the operator says to close. "
             f"At {line_pct:g}% the ask to close comes: then, unless the operator is talking to you, stop without "
             "waiting for a stopping point, write the handover and close. If the operator talks to you while you are "
             "closing, stop closing, answer in this conversation and end your turn.")
    return f'{HEAD}context_pct="{context_pct}" line="{line_pct:g}">\n{words}\n</{TAG}>'
