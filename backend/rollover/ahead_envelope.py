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
    words = (f"This is not the ask to close: that comes when the context reaches {line_pct:g}%. Until then, carry on "
             "to a good stopping point, and do first what can only be done with the context this conversation holds "
             "now. If you are not at work and there is nothing of that kind, a one-word reply is enough.")
    return f'{HEAD}context_pct="{context_pct}" line="{line_pct:g}">\n{words}\n</{TAG}>'
