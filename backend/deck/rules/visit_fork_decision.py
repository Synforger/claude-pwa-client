"""Whether the operator, pressing "to the conversation" on a question, is sent to a fork of the question's tab. A tab at work (in the middle
of an answer, or of a job it started: not at a break) is not cut across by the operator's talk: they are sent to a fork made from the
tab's latest finished turn, which holds the question, and the tab goes on. A tab at a break is moved to as it is. Left as it was: a fork
or a child (the talk of a fork is the fork's), a tab with no conversation yet, and a tab whose prompt cache has run out (the fork would
write the whole conversation again). Pure over the facts the door reads. Used by `doors/fork_door.py`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VisitFacts:
    """What decides it, of the tab the question is with."""

    is_working: bool
    is_fork_or_child: bool
    has_conversation: bool
    cache_is_warm: bool


def forks_the_visit(facts: VisitFacts) -> bool:
    """Whether the operator is sent to a fork of the tab."""
    return facts.is_working and facts.has_conversation and facts.cache_is_warm and not facts.is_fork_or_child
