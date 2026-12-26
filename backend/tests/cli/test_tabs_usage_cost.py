"""`tabs usage-cost`: what it asks the backend, the line of JSON it prints, and the exit code of each way it fails."""
from __future__ import annotations

import json

import pytest

from backend.cli import tabs
from backend.usage import cost_command

ANSWER = {"account": "personal", "since": 1796000000, "until": 1796890000, "usd": 123.45, "sessions": 40,
          "answers": 812, "unpriced_tokens": 0, "usd_by_model": {"model-a": 123.45}, "shared_with": [], "substituted_models": {"model-b": "model-a"}}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, ANSWER if body is None else body, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, timeout))
        return self.status, self.body


def test_the_answer_is_one_line_of_json(monkeypatch, capsys):
    calls = _Calls()
    monkeypatch.setattr(tabs, "call", calls)
    assert tabs.main(["usage-cost", "--account", "personal", "--since", "1796000000"]) == 0
    assert calls.made == [("/usage-cost?account=personal&since=1796000000", cost_command.TIMEOUT_SEC)]
    out = capsys.readouterr().out
    assert out.count("\n") == 1 and json.loads(out) == ANSWER


def test_the_peer_and_the_end_of_the_span_are_asked_in_whole_seconds():
    calls = _Calls()
    argv = ["--peer", "home", "--account", "personal", "--since", "1796000000.7", "--until", "1796890000"]
    assert cost_command.run(argv, calls) == 0
    assert calls.made[0][0] == "/usage-cost?peer=home&account=personal&since=1796000000&until=1796890000"


@pytest.mark.parametrize("code", ["agent_message_peer_offline", "agent_message_peer_unreachable"])
def test_a_machine_that_does_not_answer_has_an_exit_code_of_its_own(code, capsys):
    calls = _Calls(503, {"detail": {"code": code, "message": "home の機械に\n繋がりませんでした"}})
    assert cost_command.run(["--peer", "home", "--account", "personal", "--since", "1"], calls) == 3
    printed = capsys.readouterr()
    assert printed.out == "" and printed.err == f"tabs: usage-cost [{code}]: home の機械に 繋がりませんでした\n"


@pytest.mark.parametrize("status, body", [
    (404, {"detail": {"code": "usage_account_unknown", "message": "m"}}),
    (404, {"detail": {"code": "agent_message_unknown_peer", "message": "m"}}),
    (409, {"detail": {"code": "usage_prices_unset", "message": "m"}}),
    (404, {"detail": "Not Found"}),
    (0, {"detail": {"message": "backend に繋がりません"}}),
])
def test_every_other_failure_is_one_line_and_exit_1(status, body, capsys):
    assert cost_command.run(["--account", "personal", "--since", "1"], _Calls(status, body)) == 1
    printed = capsys.readouterr()
    assert printed.out == "" and printed.err.count("\n") == 1


@pytest.mark.parametrize("argv", [
    [], ["--account", "personal"], ["--since", "1"], ["--account", "personal", "--since", "yesterday"],
    ["--account", "personal", "--since", "nan"], ["--account", "personal", "--since", "5", "--until", "5"],
])
def test_arguments_that_cannot_be_read_exit_2_without_asking(argv):
    calls = _Calls()
    with pytest.raises(SystemExit) as stopped:
        cost_command.run(argv, calls)
    assert stopped.value.code == 2 and calls.made == []
