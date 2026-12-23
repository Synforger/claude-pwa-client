"""The words of one push to the operator's device, put together from the lines to tell: the count of what is "your
turn" and the first title, nothing else. A push is shown on a locked screen, so no body, answer or recommendation is ever put in it.
Pure. Used by `doors/push_look.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.rules.push_lines import PushLine

PUSH_TITLE = "Deck"
# How much of a title is shown (a locked screen cuts a long line).
SHOWN_TITLE_MAX = 30
TURN_WORD = "あなたの番"
MORE_WORD = "ほか"
YOUR_TURN_URL = "/?deck=your-turn"


@dataclass(frozen=True, slots=True)
class PushMessage:
    title: str
    body: str
    # The same-origin path opened when the push is pressed.
    url: str = YOUR_TURN_URL


def _shown(title: str) -> str:
    return title if len(title) <= SHOWN_TITLE_MAX else title[: SHOWN_TITLE_MAX - 1] + "…"


def push_message(lines: Sequence[PushLine]) -> PushMessage | None:
    """One message for all the lines: `あなたの番 N 件: <first title>`, with a mark that there are more; None for no line."""
    if not lines:
        return None
    more = MORE_WORD if len(lines) > 1 else ""
    return PushMessage(PUSH_TITLE, f"{TURN_WORD} {len(lines)} 件: {_shown(lines[0].title)}{more}")
