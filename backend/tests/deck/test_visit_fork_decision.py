"""Whether the operator, pressing "to the conversation" on a question, is sent to a fork of its tab: only a tab at work with a conversation and
a warm cache that is no fork or child."""
from __future__ import annotations

from dataclasses import replace

from backend.deck.rules.visit_fork_decision import VisitFacts, forks_the_visit

AT_WORK = VisitFacts(is_working=True, is_fork_or_child=False, has_conversation=True, cache_is_warm=True)


def test_a_tab_at_work_is_forked() -> None:
    assert forks_the_visit(AT_WORK)


def test_a_tab_at_a_break_is_moved_to_as_it_is() -> None:
    assert not forks_the_visit(replace(AT_WORK, is_working=False))


def test_a_fork_or_a_child_is_never_forked() -> None:
    assert not forks_the_visit(replace(AT_WORK, is_fork_or_child=True))


def test_a_tab_with_no_conversation_or_a_cold_cache_is_moved_to_as_it_is() -> None:
    assert not forks_the_visit(replace(AT_WORK, has_conversation=False))
    assert not forks_the_visit(replace(AT_WORK, cache_is_warm=False))
