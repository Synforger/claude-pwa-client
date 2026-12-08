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
    words = ("Finish the work in hand, take no new work, and at its stopping point close this session yourself so it "
             "hands over (skill `session-end`); waiting on something is a stopping point too. If you are not at work, "
             "close now. Two cases do not close on this notice: the operator is working with you in this tab now, or "
             "the work in hand needs this conversation's context to go on. Then carry on, and close yourself once that "
             "work is done. Work that the next session can go on with from the handover you write is not such work. "
             f"At {line_pct:g}% the ask to close comes: then stop without waiting for a stopping point, "
             "write the handover and close.")
    return f'{HEAD}context_pct="{context_pct}" line="{line_pct:g}">\n{words}\n</{TAG}>'
