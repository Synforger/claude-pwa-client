"""`tabs peer-update`: the one request it sends, the exit code (0 when the other machine started its update, 1 when not) and the line
on stderr. The backend's answers are scripted."""
from __future__ import annotations

import pytest

from backend.cli import peer_update, tabs

STARTED = (200, {"ok": True, "kicked": True})


class _Backend:
    def __init__(self, answer=STARTED) -> None:
        self.answer, self.made, self.timeouts = answer, [], []

    def __call__(self, path, form=None, method=None, timeout=None, body=None):
        self.made.append((path, method, body))
        self.timeouts.append(timeout)
        return self.answer


def test_it_asks_its_own_backend_once_with_no_words_and_ends_with_0_when_the_update_was_started(capsys):
    backend = _Backend()
    assert peer_update.run(["home"], backend) == 0
    assert backend.made == [("/peer-update/home", "POST", {})]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("answer, said", [
    ((0, {"detail": {"message": "backend に繋がりません"}}), "backend に繋がりません"),
    ((400, {"detail": {"code": "peer_update_unknown_machine", "message": "その名前の機械は設定にありません: nowhere"}}),
     "peer_update_unknown_machine"),
    ((503, {"detail": {"code": "peer_update_peer_down", "message": "home の機械に繋がりませんでした"}}), "peer_update_peer_down"),
    ((403, {"detail": {"code": "agent_message_unknown_peer", "message": "設定された相手の機械からだけ使えます"}}),
     "agent_message_unknown_peer"),
    ((404, {"detail": {"code": "peer_update_no_label", "message": "更新の service がありません"}}), "peer_update_no_label"),
    ((504, {"detail": {"code": "peer_update_unconfirmed", "message": "home の機械から答えが届きませんでした"}}), "peer_update_unconfirmed"),
    ((502, {}), "the backend answered 502"),
    ((200, {"ok": True}), "the backend answered 200"),
])
def test_a_machine_that_was_not_started_ends_with_1_and_one_line_with_the_reason_on_stderr(answer, said, capsys):
    assert peer_update.run(["home"], _Backend(answer)) == 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("peer-update: ") and said in lines[0]


def test_the_backend_that_does_not_answer_is_one_line_and_exit_1(capsys):
    assert peer_update.run(["home"], _Backend((0, {}))) == 1
    assert capsys.readouterr().err == "peer-update: the backend did not answer\n"


def test_the_wait_for_its_backend_is_under_10_seconds_so_a_machine_that_does_not_answer_ends_it_within_them(capsys):
    backend = _Backend((0, {"detail": {"message": "backend に繋がりません (timed out)"}}))
    assert peer_update.run(["home"], backend) == 1
    assert backend.timeouts == [peer_update.CALL_TIMEOUT_SEC] and 0 < peer_update.CALL_TIMEOUT_SEC < 10
    assert capsys.readouterr().err.startswith("peer-update: ")


@pytest.mark.parametrize("argv", [[], ["home", "extra"], ["--machine"], ["-k"]])
def test_words_not_of_the_form_print_the_usage_and_send_nothing(argv, capsys):
    backend = _Backend()
    assert peer_update.run(argv, backend) == 2 and backend.made == []
    assert capsys.readouterr().err.startswith("usage: tabs peer-update <machine>")


def test_the_command_word_is_read_by_tabs(monkeypatch):
    backend = _Backend((404, {"detail": {"code": "peer_update_no_label", "message": "x"}}))
    monkeypatch.setattr(tabs, "call", backend)
    assert tabs.main(["peer-update", "home"]) == 1
    assert backend.made == [("/peer-update/home", "POST", {})]
