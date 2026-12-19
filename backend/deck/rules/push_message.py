"""The words of one push to the operator's device, put together from the lines to tell: a count and the first title for what is "your
turn", and for what is done, nothing else. A push is shown on a locked screen, so no body, answer or recommendation is ever put in it.
Pure. Used by `doors/push_look.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.rules.push_lines import LineKind, PushLine

PUSH_TITLE = "Deck"
# How much of a title is shown (a locked screen cuts a long line).
SHOWN_TITLE_MAX = 30
TURN_WORD = "あなたの番"
DONE_WORD = "済"
MORE_WORD = "ほか"
PARTS_JOINT = " / "


@dataclass(frozen=True, slots=True)
class PushMessage:
    title: str
    body: str


def _shown(title: str) -> str:
    return title if len(title) <= SHOWN_TITLE_MAX else title[: SHOWN_TITLE_MAX - 1] + "…"


def _part(word: str, lines: Sequence[PushLine], *, counts_one: bool) -> str:
    """`<word> N 件: <first title>ほか`; for one line `<word>: <title>`, with its count (`<word> 1 件: <title>`) where `counts_one`."""
    more = MORE_WORD if len(lines) > 1 else ""
    count = f" {len(lines)} 件" if len(lines) > 1 or counts_one else ""
    return f"{word}{count}: {_shown(lines[0].title)}{more}"


def push_message(lines: Sequence[PushLine]) -> PushMessage | None:
    """One message for all the lines (the your-turn part first, then the done part), or None for no line."""
    parts = [_part(word, group, counts_one=counts_one)
             for word, kind, counts_one in ((TURN_WORD, LineKind.TURN, True), (DONE_WORD, LineKind.DONE, False))
             if (group := [line for line in lines if line.kind is kind])]
    return PushMessage(PUSH_TITLE, PARTS_JOINT.join(parts)) if parts else None
