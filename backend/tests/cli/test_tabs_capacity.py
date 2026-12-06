"""`tabs capacity`: what it asks the backend and how it prints the answer."""
from __future__ import annotations

import json

import pytest

from backend.cli import capacity

VIEW = {"machine": "company", "child_sessions_max": None, "children_of_caller": 1,
        "tabs": {"total": 4, "with_claude": 2, "asleep": 1, "without_claude": 1, "children": 1},
        "claude_mb": {"count": 2, "median": 250.0, "min": 240.0, "max": 260.0, "total": 500.0},
        "memory": {"total_mb": 32768.0, "available_mb": 5120.0, "pressure_level": 1, "swap_used_mb": 1024.0},
        "claudes_fitting_available": 20,
        "accounts": [{"id": "work", "usage": {"five_hour_pct": 11, "five_hour_resets_at": None, "seven_day_pct": 87,
                                             "seven_day_resets_at": None}, "tabs_with_claude": 2},
                     {"id": "personal", "usage": None, "tabs_with_claude": 0}]}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, VIEW if body is None else body, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append(path)
        return self.status, self.body


def test_the_asking_tab_is_named_so_its_children_are_counted(monkeypatch, capsys):
    monkeypatch.setenv("PWA_SID", "ses_a")
    calls = _Calls()
    assert capacity.run([], calls) == 0
    assert calls.made == ["/capacity?session=ses_a"]
    printed = capsys.readouterr().out
    assert "machine company: child tabs no limit (this tab has 1)" in printed
    assert "tabs 4: claude running 2, asleep 1, no claude 1 (children 1)" in printed
    assert "memory: 5.0 GB available of 32.0 GB, pressure 1 (normal), swap 1.0 GB used" in printed
    assert "a running claude takes 250 MB (median of 2; 240-260 MB), so the available memory holds about 20 more" in printed
    assert "account work: 5h 11% (resets ?), 7d 87% (resets ?); claude running 2" in printed
    assert "account personal: no usage yet; claude running 0" in printed


def test_json_prints_the_backends_answer(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID", raising=False)
    calls = _Calls()
    assert capacity.run(["--json"], calls) == 0
    assert calls.made == ["/capacity"] and json.loads(capsys.readouterr().out) == VIEW


def test_a_refusal_is_printed_and_ends_with_1(capsys):
    calls = _Calls(403, {"detail": {"code": "capacity_local_only", "message": "this machine only"}})
    assert capacity.run([], calls) == 1
    assert "this machine only" in capsys.readouterr().err


def test_other_words_print_the_usage():
    assert capacity.run(["--all"], _Calls()) == 2


@pytest.mark.parametrize(("usage", "expected"), [
    ({"five_hour_pct": None, "seven_day_pct": 11}, "7d 11% (resets ?)"),
    ({"five_hour_pct": 99, "five_hour_resets_at": 1, "seven_day_pct": 11}, "7d 11% (resets ?)"),
    ({"five_hour_pct": 11, "seven_day_pct": None}, "5h 11% (resets ?)"),
    ({"five_hour_pct": None, "seven_day_pct": None}, "no usage yet"),
])
def test_a_window_the_account_does_not_have_now_is_not_named(usage, expected, capsys):
    calls = _Calls(body={**VIEW, "accounts": [{"id": "work", "usage": usage, "tabs_with_claude": 1}]})
    assert capacity.run([], calls) == 0
    assert f"account work: {expected}; claude running 1" in capsys.readouterr().out


def test_accounts_logged_in_to_one_login_get_a_warning_line_each_and_none_otherwise():
    quiet = capacity.lines_of(VIEW)
    assert not any(line.startswith("warning:") for line in quiet)
    warned = capacity.lines_of({**VIEW, "same_login": [["personal", "work"], ["a", "b", "c"]]})
    assert warned[-2].startswith("warning: accounts personal and work are logged in to the same account (")
    assert warned[-1].startswith("warning: accounts a, b and c are logged in to the same account (")


def test_the_compactions_before_the_close_get_one_warning_line_naming_the_latest_and_none_otherwise():
    assert not any("compaction" in line for line in capacity.lines_of(VIEW))
    rows = [{"at": "2026-12-06T10:00:00+00:00", "session": "ses_a", "uuid": "u-1", "pre_tokens": 367000, "line_pct": 50, "asks": 0},
            {"at": "2026-12-05T10:00:00+00:00", "session": "ses_b", "uuid": "u-2", "pre_tokens": None, "line_pct": None,
             "asks": 1}]
    warned = [line for line in capacity.lines_of({**VIEW, "compacted_first": rows}) if "compaction" in line]
    assert warned == ["warning: 2 compaction(s) ran before the rollover's close in 7 days (latest "
                      "2026-12-06T10:00:00+00:00 session=ses_a pre_tokens=367000 line_pct=50)"]
