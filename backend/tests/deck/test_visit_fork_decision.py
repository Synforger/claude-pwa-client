"""Whether the operator, pressing "to the conversation", is sent to a fork: always, but for a tab with no conversation to cut a fork from."""
from __future__ import annotations

from backend.deck.rules.visit_fork_decision import VisitFacts, forks_the_visit


def test_a_tab_with_a_conversation_is_forked_whatever_it_is_doing_and_however_long_it_stood_still() -> None:
    assert forks_the_visit(VisitFacts(has_conversation=True))


def test_a_tab_with_no_conversation_is_moved_to_as_it_is() -> None:
    assert not forks_the_visit(VisitFacts(has_conversation=False))
