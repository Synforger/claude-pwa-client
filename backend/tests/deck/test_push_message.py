"""The words of the push to the operator's device: a count and the first title for "your turn", the title for what is done, a long title cut,
and the lines that are told only once (the key of each line names it for good)."""
from __future__ import annotations

import pytest

from backend.deck.rules.push_lines import LineKind, PushLine, done_lines, new_lines, turn_lines
from backend.deck.rules.push_message import PUSH_TITLE, SHOWN_TITLE_MAX, push_message
from backend.deck.vocabulary import OPERATOR, State
from backend.tests.deck.builders import subtask


def turn(title: str, key: str = "") -> PushLine:
    return PushLine(key or f"turn:personal:{title}", LineKind.TURN, title)


def done(title: str) -> PushLine:
    return PushLine(f"done:personal:{title}", LineKind.DONE, title)


@pytest.mark.parametrize(("lines", "body"), [
    ([turn("A")], "あなたの番 1 件: A"),
    ([turn("A"), turn("B"), turn("C")], "あなたの番 3 件: Aほか"),
    ([done("A")], "済: A"),
    ([done("A"), done("B")], "済 2 件: Aほか"),
    ([done("D"), turn("A"), turn("B")], "あなたの番 2 件: Aほか / 済: D"),
], ids=["one turn", "turns", "one done", "dones", "both"])
def test_the_body_is_the_count_and_the_first_title_and_nothing_else(lines: list[PushLine], body: str) -> None:
    message = push_message(lines)
    assert message is not None and (message.title, message.body) == (PUSH_TITLE, body)


def test_no_line_makes_no_message() -> None:
    assert push_message([]) is None


def test_a_long_title_is_cut_so_that_a_locked_screen_shows_it_whole() -> None:
    message = push_message([turn("x" * 100)])
    assert message is not None and message.body == "あなたの番 1 件: " + "x" * (SHOWN_TITLE_MAX - 1) + "…"


def test_the_lines_of_your_turn_are_the_open_rows_the_bundles_and_the_sittings_each_with_a_key_that_names_it() -> None:
    your_turn = {"open": [{"item": {"id": 7, "title": "a question"}}],
                 "proposals": [{"id": 3, "summary": "move the rows", "name": "n", "entries": []},
                               {"id": None, "summary": "", "name": "", "entries": [{"item": {"title": "loose row"}}]}]}
    lines = turn_lines("personal", your_turn, {("tab-alpha", "2026-12-20"): "renamed row"})
    assert [(line.key, line.title) for line in lines] == [
        ("turn:personal:7", "a question"), ("proposal:personal:3", "move the rows"), ("proposal:personal:loose", "loose row"),
        ("changed:personal:tab-alpha:2026-12-20", "renamed row")]
    assert {line.kind for line in lines} == {LineKind.TURN}


def test_a_done_row_is_told_only_when_the_operator_asked_for_it_and_it_is_not_the_operators_own() -> None:
    rows = [subtask(id=1, title="asked", state=State.DONE, request_text="please"),
            subtask(id=2, title="a tab's own", state=State.DONE),
            subtask(id=3, title="the operator's answer", state=State.DONE, request_text="please", assignee=OPERATOR),
            subtask(id=4, title="not done yet", state=State.DOING, request_text="please")]
    assert [(line.key, line.kind) for line in done_lines("personal", rows)] == [("done:personal:1", LineKind.DONE)]


def test_a_line_is_new_when_its_key_is_not_marked() -> None:
    lines = [turn("A", "k1"), turn("B", "k2")]
    assert [line.key for line in new_lines(lines, {"k1"})] == ["k2"]
