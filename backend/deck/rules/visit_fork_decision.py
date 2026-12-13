"""Whether the operator, pressing "to the conversation" on a question, is sent to a fork. They always are: the conversation they
arrive in is of that question or that bundle only, and never the middle of another job of the tab, so the answer does not depend on whether the tab
is at work, at a break or has stood still for hours (the first turn of a fork of a cold conversation writes it all again, which is paid for
that). The one thing that cannot be forked is a tab with no conversation yet: there is nothing to cut a fork from, and nothing of another job
to mix in, so the operator is sent to the tab itself. Pure over the fact the door reads. Used by `doors/fork_door.py`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VisitFacts:
    """What decides it, of the tab the question is with."""

    has_conversation: bool


def forks_the_visit(facts: VisitFacts) -> bool:
    """Whether the operator is sent to a fork of the tab."""
    return facts.has_conversation
