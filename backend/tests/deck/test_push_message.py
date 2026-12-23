"""The words of the push to the operator's device: a count and the first title, a long title cut, and the lines that are told only once (the key of each line names it for good)."""
from __future__ import annotations

import pytest

from backend.deck.rules.push_lines import PushLine, new_lines, turn_lines
from backend.deck.rules.push_message import PUSH_TITLE, SHOWN_TITLE_MAX, push_message


def turn(title: str, key: str = "") -> PushLine:
    return PushLine(key or f"turn:personal:{title}", title)


@pytest.mark.parametrize(("lines", "body"), [
    ([turn("A")], "あなたの番 1 件: A"),
    ([turn("A"), turn("B"), turn("C")], "あなたの番 3 件: Aほか"),
], ids=["one", "several"])
def test_the_body_is_the_count_and_the_first_title_and_nothing_else(lines: list[PushLine], body: str) -> None:
    message = push_message(lines)
    assert message is not None and (message.title, message.body) == (PUSH_TITLE, body)


def test_no_line_makes_no_message() -> None:
    assert push_message([]) is None


def test_a_long_title_is_cut_so_that_a_locked_screen_shows_it_whole() -> None:
    message = push_message([turn("x" * 100)])
    assert message is not None and message.body == "あなたの番 1 件: " + "x" * (SHOWN_TITLE_MAX - 1) + "…"


def test_the_lines_of_your_turn_are_the_open_rows_and_the_bundles_each_with_a_key_that_names_it() -> None:
    your_turn = {"open": [{"item": {"id": 7, "title": "a question"}}],
                 "proposals": [{"id": 3, "summary": "move the rows", "name": "n", "entries": []},
                               {"id": None, "summary": "", "name": "", "entries": [{"item": {"title": "loose row"}}]}]}
    lines = turn_lines("personal", your_turn)
    assert [(line.key, line.title) for line in lines] == [
        ("turn:personal:7", "a question"), ("proposal:personal:3", "move the rows"), ("proposal:personal:loose", "loose row")]


def test_a_line_is_new_when_its_key_is_not_marked() -> None:
    lines = [turn("A", "k1"), turn("B", "k2")]
    assert [line.key for line in new_lines(lines, {"k1"})] == ["k2"]
