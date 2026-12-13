"""Whether a question of the operator's goes to a fork of its tab's conversation, or stays with the tab. The tab is forked when
it has something else on hand that the operator's talk would cut across: child tabs at work (parallel work), another row its
conversation took up and has not finished (another errand), or another question of the operator's it already holds (another
talk with the operator). With none of these the tab only waits, and no fork is made. A tab whose prompt cache has run out is not
forked either: the fork's first turn would write the whole conversation again (measured: 210 thousand new tokens for a
conversation quiet for two days), and the tab itself has to write it again when it goes on, so the question stays with the tab
and the operator's press wakes it. Pure: the caller counts the three and reads the age of the cache. Used by `doors/fork_door.py`.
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
    # Not decided when the question is asked: the operator came to talk (`rules/visit_fork_decision.py`), which forks whatever the tab is doing.
    AT_WORK = "at_work"


@dataclass(frozen=True, slots=True)
class TabHands:
    """What a tab has on hand besides the question: the child tabs at work, the other rows its conversation took up and
    has not finished, the other open questions of the operator's it holds, and whether the prompt cache of its conversation is
    still there (`cache_is_warm`)."""

    working_children: int = 0
    open_errands: int = 0
    open_questions: int = 0
    cache_is_warm: bool = True


def fork_reason(hands: TabHands) -> Optional[ForkReason]:
    """Why the question is forked, or None when the tab has nothing else on hand and only waits, or when its cache has run out."""
    if not hands.cache_is_warm:
        return None
    if hands.working_children > 0:
        return ForkReason.PARALLEL_WORK
    if hands.open_errands > 0:
        return ForkReason.OTHER_ERRAND
    if hands.open_questions > 0:
        return ForkReason.OTHER_TALK
    return None


def cache_is_warm(minutes_since_answer: Optional[float], lifetime_minutes: float) -> bool:
    """Whether the prompt cache of a conversation is still there: its last answer is younger than the lifetime of the cache. A
    conversation with no answer on record (None) counts as warm, since there is nothing to measure."""
    return minutes_since_answer is None or minutes_since_answer < lifetime_minutes
