"""`tabs status`: what it asks the backend, the two lines it prints, and how it says it could not read them."""
from __future__ import annotations

import pytest

from backend.cli import tab_status, tabs

ANSWER = {"tickets": {"held": 5, "waiting": 1, "waiting_operator": 2,
                      "marks": {"overdue": 0, "due_soon": 1, "waiting_stale": 0, "idle": 3}, "age_unread": 0,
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


def test_one_call_prints_two_lines(capsys):
    calls = _Calls()
    assert tab_status.run([], calls) == 0
    assert calls.made == [("/tab-status?tab=ses_a", tab_status.TIMEOUT_SEC)]
    assert capsys.readouterr().out.splitlines() == [
        "tickets: 5, waiting 1, waiting-operator 2, marks: overdue 0, due_soon 1, waiting_stale 0, idle 3",
        "children: 3, oldest activity 2h05m ago, all-tokens 12.3M"]


def test_what_could_not_be_counted_is_said_on_the_line_it_is_missing_from():
    tickets = {**ANSWER["tickets"], "unanswered": ["company"], "age_unread": 2}
    assert tab_status.tickets_line(tickets).endswith("idle 3 (not counted, no answer from: company) (age not read: 2)")
    children = {"count": 2, "oldest_activity_sec": None, "tokens": None, "without_record": 2}
    assert tab_status.children_line(children) == "children: 2, oldest activity none, all-tokens none (no record: 2)"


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
def test_an_answer_that_cannot_be_read_still_prints_two_lines_and_ends_with_1(calls, capsys):
    assert tab_status.run([], calls) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(" (")[0] for line in lines] == ["tickets: UNKNOWN", "children: UNKNOWN"]


def test_outside_a_tab_nothing_is_asked(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID")
    calls = _Calls()
    assert tab_status.run([], calls) == 1 and calls.made == []
    assert capsys.readouterr().out.count("UNKNOWN") == 2


def test_tabs_hands_the_word_to_the_command(monkeypatch, capsys):
    monkeypatch.setattr(tabs, "call", _Calls())
    assert tabs.main(["status"]) == 0 and capsys.readouterr().out.startswith("tickets: 5, ")
    assert tabs.main(["status", "--json"]) == 2
