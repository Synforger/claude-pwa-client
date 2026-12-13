"""Whether a question of the operator's goes to a fork of its tab's conversation, or stays with the tab. The tab is forked when
it has something else on hand that the operator's talk would cut across: child tabs at work (parallel work), another row its
conversation took up and has not finished (another errand), or another question of the operator's it already holds (another
talk with the operator). With none of these the tab only waits, and no fork is made. Pure: the caller counts the three.
Used by `doors/fork_door.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Optional


class ForkReason(StrEnum):
    """What the tab has on hand that makes its question go to a fork (the first that holds, in this order)."""

    PARALLEL_WORK = "parallel_work"
    OTHER_ERRAND = "other_errand"
    OTHER_TALK = "other_talk"


@dataclass(frozen=True, slots=True)
class TabHands:
    """What a tab has on hand besides the question: the child tabs at work, the other rows its conversation took up and
    has not finished, the other open questions of the operator's it holds."""

    working_children: int = 0
    open_errands: int = 0
    open_questions: int = 0


def fork_reason(hands: TabHands) -> Optional[ForkReason]:
    """Why the question is forked, or None when the tab has nothing else on hand and only waits."""
    if hands.working_children > 0:
        return ForkReason.PARALLEL_WORK
    if hands.open_errands > 0:
        return ForkReason.OTHER_ERRAND
    if hands.open_questions > 0:
        return ForkReason.OTHER_TALK
    return None
