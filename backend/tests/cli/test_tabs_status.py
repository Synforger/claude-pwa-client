"""`tabs status`: what it asks the backend, the three lines it prints, and how it says it could not read them."""
from __future__ import annotations

import pytest

from backend.cli import tab_status, tabs

ANSWER = {"tickets": {"held": 5, "waiting": 1, "waiting_operator": 2,
                      "marks": {"overdue": 0, "due_soon": 1, "waiting_stale": 0, "idle": 3}, "age_unread": 0,
                      "unanswered": []},
          "operator_tickets": {"waiting": 3, "outside": 1, "unread": 0,
                               "oldest": {"id": "home-300120-07", "holder": "client work", "waited_sec": 25_500},
                               "unanswered": []},
          "children": {"count": 3, "oldest_activity_sec": 7500, "tokens": 12_345_678, "without_record": 0}}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, ANSWER if body is None else body, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, timeout))
        return self.status, self.body


@pytest.fixture(autouse=True)
def _tab(monkeypatch):
    monkeypatch.setenv("PWA_SID", "ses_a")


def test_one_call_prints_three_lines(capsys):
    calls = _Calls()
    assert tab_status.run([], calls) == 0
    assert calls.made == [("/tab-status?tab=ses_a", tab_status.TIMEOUT_SEC)]
    assert capsys.readouterr().out.splitlines() == [
        "tickets: 5, waiting 1, waiting-operator 2, marks: overdue 0, due_soon 1, waiting_stale 0, idle 3",
        "operator_tickets: 3 (一番古い home-300120-07・client work・7 時間 5 分・境界の外 1 枚)",
        "children: 3, oldest activity 2h05m ago, all-tokens 12.3M"]


def test_what_could_not_be_counted_is_said_on_the_line_it_is_missing_from():
    tickets = {**ANSWER["tickets"], "unanswered": ["company"], "age_unread": 2}
    assert tab_status.tickets_line(tickets).endswith("idle 3 (not counted, no answer from: company) (age not read: 2)")
    children = {"count": 2, "oldest_activity_sec": None, "tokens": None, "without_record": 2}
    assert tab_status.children_line(children) == "children: 2, oldest activity none, all-tokens none (no record: 2)"


def _operator(**changes) -> str:
    return tab_status.operator_line({"waiting": 0, "outside": 0, "unread": 0, "oldest": None, "unanswered": [], **changes})


def _oldest(seconds: int, holder: str = "client work") -> dict:
    return {"id": "home-1", "holder": holder, "waited_sec": seconds}


def test_the_line_of_the_tickets_that_wait_for_the_operator():
    assert _operator() == "operator_tickets: 0"
    assert _operator(waiting=1, oldest=_oldest(59)) == "operator_tickets: 1 (一番古い home-1・client work・0 時間 0 分)"
    assert _operator(waiting=2, oldest=_oldest(90_120, "a\n  b")) == "operator_tickets: 2 (一番古い home-1・a b・25 時間 2 分)"
    assert _operator(waiting=3, outside=3) == "operator_tickets: 3 (境界の外 3 枚)"


def test_the_operator_line_never_says_zero_for_what_it_could_not_read():
    assert _operator(unanswered=["company"]) == "operator_tickets: UNKNOWN (not counted, no answer from: company)"
    assert _operator(waiting=1, unread=1, unanswered=["company"]) == (
        "operator_tickets: 1 (not counted, no answer from: company) (not read: 1)")
    assert _operator(waiting=3, outside=1, unread=1, oldest=_oldest(60)) == (
        "operator_tickets: 3 (一番古い home-1・client work・0 時間 1 分・境界の外 1 枚) (not read: 1)")


def test_a_backend_that_does_not_count_them_yet_leaves_only_that_line_unknown(capsys):
    old = {key: value for key, value in ANSWER.items() if key != "operator_tickets"}
    assert tab_status.run([], _Calls(200, old)) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "operator_tickets: UNKNOWN (the backend does not count them)"
    assert lines[0].startswith("tickets: 5, ") and lines[2].startswith("children: 3, ")


@pytest.mark.parametrize(("seconds", "tokens", "still", "taken"), [
    (0, 0, "0s ago", "0"), (59, 999, "59s ago", "999"), (60, 1000, "1m ago", "1.0k"),
    (3599, 999_949, "59m ago", "999.9k"), (3600, 999_950, "1h00m ago", "1.0M"), (90_000, 2_000_000, "1d01h ago", "2.0M")])
def test_an_age_and_an_amount_are_short(seconds, tokens, still, taken):
    line = tab_status.children_line({"count": 1, "oldest_activity_sec": seconds, "tokens": tokens, "without_record": 0})
    assert line == f"children: 1, oldest activity {still}, all-tokens {taken}"


@pytest.mark.parametrize("calls", [
    _Calls(0, {"detail": {"message": "cannot reach\nthe backend"}}),
    _Calls(404, {"detail": "Not Found"}),           # a backend from before the door existed
    _Calls(200, {"ok": True}),
])
def test_an_answer_that_cannot_be_read_still_prints_every_line_and_ends_with_1(calls, capsys):
    assert tab_status.run([], calls) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(" (")[0] for line in lines] == ["tickets: UNKNOWN", "operator_tickets: UNKNOWN", "children: UNKNOWN"]


def test_outside_a_tab_nothing_is_asked(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID")
    calls = _Calls()
    assert tab_status.run([], calls) == 1 and calls.made == []
    assert capsys.readouterr().out.count("UNKNOWN") == 3


def test_tabs_hands_the_word_to_the_command(monkeypatch, capsys):
    monkeypatch.setattr(tabs, "call", _Calls())
    assert tabs.main(["status"]) == 0 and capsys.readouterr().out.startswith("tickets: 5, ")
    assert tabs.main(["status", "--json"]) == 2
