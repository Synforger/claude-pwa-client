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
             "hand, take no new work, and at its stopping point close this session yourself so it hands over (skill "
             "`session-end`); waiting on something is a stopping point too. If you are not at work, close now. If it "
             "could not (you are in a back-and-forth of fixes with the operator, or the work needs this conversation's "
             "context), do not close on this notice: carry on, and close yourself once it could, without waiting for "
             "the operator's word. When the operator says to close, close; when the operator stops you, carry on. "
             f"At {line_pct:g}% the ask to close comes: then, unless the operator is talking to you, stop without "
             "waiting for a stopping point, write the handover and close. If the operator talks to you while you are "
             "closing, stop closing, answer in this conversation and end your turn.")
    return f'{HEAD}context_pct="{context_pct}" line="{line_pct:g}">\n{words}\n</{TAG}>'
