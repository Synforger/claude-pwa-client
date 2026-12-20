"""`tabs send` says whether the message hands work, and what a failure without a code means."""
import socket
from pathlib import Path

import pytest

from backend.tests.cli.tabs_harness import backend, family, tabs  # noqa: F401 (= the fixtures)


# --- 仕事を渡さない連絡 ----------------------------------------------------------------

@pytest.mark.parametrize("flags, hands_work, operator_said", [
    ([], None, None),
    (["--no-work"], "false", None),
    (["--operator-said", "--no-work"], "false", "true"),
    (["--no-work", "--operator-said"], "false", "true"),
])
def test_send_says_whether_the_message_hands_work(family, flags, hands_work, operator_said):
    body = family.work / "body.md"
    body.write_text("got it, no reply needed", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), *flags) == 0
    [call] = family.backend.called("POST", "/agent-messages")
    assert call["form"].get("hands_work") == hands_work and call["form"].get("operator_said") == operator_said


@pytest.mark.parametrize("reason, says", [
    ("no_operator_words", "今の作業を始めたのが操作者の発話ではありません"),
    ("other_machine", "相手の機械の backend がまだ操作者の発話を受け取れません (本文は届きました)"),
    ("peer_not_trusted", "相手の機械が、 こちらの機械の操作者の発話を受け取らない設定です (本文は届きました)"),
    ("boundary_not_read", "送ったタブが読んだ境界を宛先が読んでいないため (本文は届きました)"),
    ("refused", "宛先の境界の語か資料の写しに当たったため (本文は届きました)"),
    ("check_failed", "検査が判定できなかったため (本文は届きました)"),
    ("receiver_unknown", "宛先の会話がまだ始まっていないため (本文は届きました)"),
    # a word this command does not know, as a newer backend may answer, is printed as it is
    ("a_newer_reason", "操作者の発話は付きませんでした: a_newer_reason。"),
])
def test_send_says_why_the_operator_s_words_did_not_go(family, reason, says):
    family.backend.answers["send-body"] = {"operator_said": False, "operator_said_left_out": reason}
    body = family.work / "body.md"
    body.write_text("the title wraps", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), "--operator-said") == 0
    assert "操作者の発話は付きませんでした" in family.out and says in family.out


def test_send_says_the_words_go_with_a_message_kept_for_another_machine(family):
    family.backend.answers["send-body"] = {"ok": True, "outbox": True, "to": "home:notes", "message": "home は眠っています",
                                           "operator_said": False, "operator_said_kept": True}
    body = family.work / "body.md"
    body.write_text("the build is out", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), "--operator-said") == 0
    assert "預かりました: home:notes (操作者の発話は相手が受けた時に判定します。 相手の機械が戻ったら届けます" in family.out
    assert "操作者の発話は付きませんでした" not in family.out


@pytest.mark.parametrize("flags", [["--no-work", "--no-work"], ["--quiet"]])
def test_send_refuses_a_flag_it_does_not_know_or_one_given_twice(family, flags):
    body = family.work / "body.md"
    body.write_text("x", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), *flags) == 2
    assert family.backend.called("POST", "/agent-messages") == []


# --- failures that carried no code --------------------------------------------------------------------------------


def send_body(family) -> Path:
    body = family.work / "body.md"
    body.write_text("please look", encoding="utf-8")
    return body


@pytest.mark.parametrize("raw", [(500, {}), (502, {"detail": "bad gateway"}), (200, {"ok": False, "reason": "not_ready"}), None])
def test_a_failure_the_backend_gave_no_code_for_says_the_message_may_have_arrived(family, raw):
    family.backend.answers["send-raw"] = raw
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いたか確かめられていません [agent_message_unconfirmed]" in family.err
    assert "もう一度送る前に" in family.err
    assert "届いていません" not in family.err.replace("届いたか確かめられていません", "")
    assert "Bash の時間切れ" in family.err and "宛先の会話に届いているかを確かめてから" in family.err      # also for a cut-off call


def test_a_request_the_backend_turned_down_with_no_code_says_nothing_was_sent(family):
    family.backend.answers["send-raw"] = (422, {"detail": [{"loc": ["body", "to"], "msg": "field required"}]})
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いていません [agent_message_not_sent]" in family.err and "何も送っていません" in family.err


def test_a_backend_that_is_not_listening_says_nothing_was_sent(family):
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    closed_port = probe.getsockname()[1]
    probe.close()
    assert family.run("send", "ses_a", str(send_body(family)), PWA_PORT=str(closed_port)) == 1
    assert "届いていません [agent_message_not_sent]" in family.err and "何も送っていません" in family.err


def test_the_backend_s_own_code_is_printed_as_it_is(family):
    family.backend.answers["send"] = 409
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いていません [agent_message_refused]: no" in family.err


def test_a_report_the_backend_gave_no_code_for_is_not_a_bare_number(family):
    family.backend.answers["send-raw"] = (500, {})
    family.backend.tabs = [{"id": "ses_parent", "title": "main", "child": True, "parent_id": "ses_up"}]
    report = family.work / "report.md"
    report.write_text("done", encoding="utf-8")
    assert family.run("report", "done", str(report), AGENT_CHILD="1") == 1
    assert "[agent_message_unconfirmed]" in family.err and "[500]" not in family.err
