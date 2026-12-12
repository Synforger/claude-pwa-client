"""Who may put, change or remove a deadline and what a deadline must carry: a tab puts one on a row that has none and names whom
it was promised to, only a human moves or removes one that is there, and a row already holding one with nobody named is left
alone by a write that does not touch it."""
from __future__ import annotations

import pytest

from backend.deck.rules.deadline_rules import deadline_problems
from backend.deck.rules.edit_rules import edit_problems
from backend.tests.deck.builders import HUMAN, project, tab, task

TAB = tab("alpha")
PLACED = task(deadline="2026-12-20", deadline_with="the client", due="2026-12-19")
NONE = task()
LEGACY = task(deadline="2026-12-20", due="2026-12-19")


@pytest.mark.parametrize("writer", [TAB, HUMAN], ids=["tab", "human"])
def test_a_deadline_put_with_its_party_is_allowed_to_a_tab_and_to_a_human(writer) -> None:
    assert deadline_problems(NONE, PLACED, writer) == []
    assert deadline_problems(None, PLACED, writer) == []


@pytest.mark.parametrize("writer", [TAB, HUMAN], ids=["tab", "human"])
def test_a_deadline_put_with_nobody_named_is_refused_whoever_writes(writer) -> None:
    unnamed = PLACED.with_changes(deadline_with=None)
    assert deadline_problems(NONE, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(None, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(NONE, PLACED.with_changes(deadline_with="  "), writer) == ["deadline_with_required"]


def test_a_tab_cannot_change_or_remove_a_deadline_that_is_there() -> None:
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), TAB) == ["deadline_fixed"]
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), TAB) == ["deadline_fixed"]
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25", deadline_with=None), TAB) == [
        "deadline_fixed", "deadline_with_required"]


def test_a_human_changes_or_removes_a_deadline_and_keeps_its_party() -> None:
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), HUMAN) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), HUMAN) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25", deadline_with=None), HUMAN) == [
        "deadline_with_required"]


def test_a_write_that_leaves_the_deadline_alone_is_not_asked_even_on_a_row_with_nobody_named() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(title="new title"), TAB) == []
    assert deadline_problems(LEGACY, LEGACY.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(NONE, NONE.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline_with="someone else"), TAB) == []


def test_a_row_with_nobody_named_is_refused_when_its_deadline_is_touched() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), HUMAN) == ["deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), TAB) == ["deadline_fixed", "deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), TAB) == ["deadline_fixed"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), HUMAN) == []


def test_the_rule_is_part_of_the_judgement_of_a_field_change() -> None:
    parent = project(id=2)
    assert edit_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), parent, TAB) == ["deadline_fixed"]
    assert edit_problems(NONE, PLACED.with_changes(deadline_with=None), parent, TAB) == ["deadline_with_required"]
    assert edit_problems(NONE, PLACED, parent, TAB) == []
    assert edit_problems(LEGACY, LEGACY.with_changes(title="x"), parent, TAB) == []
