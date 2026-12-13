"""The name of a fork Deck makes: the task, then what it talks about, each part cut to a length, with nothing in front of them."""
from __future__ import annotations

from backend.deck.rules.fork_title import JOINER, PART_CHARS, fork_title


def test_the_name_is_the_task_then_the_subject() -> None:
    assert fork_title("Ship the calendar", "Which database?", "x") == f"Ship the calendar{JOINER}Which database?"


def test_no_word_stands_in_front_of_it() -> None:
    assert not fork_title("Ship the calendar", "Which database?", "x").lower().startswith("fork")


def test_a_part_that_is_missing_or_blank_is_left_out() -> None:
    assert fork_title(None, "Which database?", "x") == "Which database?"
    assert fork_title("Ship the calendar", None, "x") == "Ship the calendar"
    assert fork_title("  ", "", "the words the operator said") == "the words the operator said"


def test_each_part_is_cut_to_its_own_length_and_the_lines_of_a_part_are_joined() -> None:
    long = "a" * (PART_CHARS + 20)
    assert fork_title(long, long, "x") == f"{'a' * PART_CHARS}{JOINER}{'a' * PART_CHARS}"
    assert fork_title("one\ntwo", None, "x") == "one two"
    assert fork_title(None, None, long) == "a" * PART_CHARS
