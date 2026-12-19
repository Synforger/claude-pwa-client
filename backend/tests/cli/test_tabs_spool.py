"""`tabs report` and `tabs send` keep what a backend that does not answer did not take, and say so (the table of the
design: what is kept, what is refused, and what an answer of the backend leaves alone)."""
import json
import socket
from pathlib import Path

import pytest

from backend.cli_spool.spool_keep import ALREADY_KEPT_SENTENCE, KEPT_SENTENCE
from backend.tests.cli.tabs_harness import backend, family, tabs  # noqa: F401 (= the fixtures)

RECEIVER = "ses_0123456789ab"
PARENT = "ses_aaaaaaaaaaaa"


def closed_port() -> str:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return str(port)


def kept(family) -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((family.data / "cli_spool").glob("*.json"))]


def body(family, text: str = "please look") -> Path:
    path = family.work / "body.md"
    path.write_text(text, encoding="utf-8")
    return path


def child_memo(family, parent_line: bool = True) -> Path:
    return family.note("ses_a", "# A\n\n" + (f"- 親のタブ: {PARENT}\n" if parent_line else "") + "- 状態: 作業中\n")


def report(family, **env: str) -> int:
    return family.run("report", "done", str(body(family, "all done")), PWA_SID="ses_a", AGENT_CHILD="1", **env)


@pytest.mark.parametrize("how", ["refused", "dropped"])
def test_a_send_the_backend_gave_no_answer_to_is_kept_with_its_id(family, how):
    if how == "dropped":
        family.backend.answers["send-raw"] = None
        env = {}
    else:
        env = {"PWA_PORT": closed_port()}
    assert family.run("send", RECEIVER, str(body(family)), "--no-work", **env) == 0
    assert KEPT_SENTENCE in family.out
    [message] = kept(family)
    assert (message["kind"], message["from"], message["to"], message["text"], message["hands_work"]) == (
        "send", "ses_parent", RECEIVER, "please look", False)
    if how == "dropped":
        [call] = family.backend.called("POST", "/agent-messages")
        assert call["form"]["message_id"] == message["message_id"]


def test_the_same_message_typed_again_is_not_kept_twice(family):
    env = {"PWA_PORT": closed_port()}
    assert family.run("send", RECEIVER, str(body(family)), **env) == 0
    assert family.run("send", RECEIVER, str(body(family)), **env) == 0
    assert ALREADY_KEPT_SENTENCE in family.out
    assert len(kept(family)) == 1
    assert family.run("send", RECEIVER, str(body(family, "another text")), **env) == 0 and len(kept(family)) == 2


def test_a_send_to_a_name_is_refused_while_the_backend_does_not_answer(family):
    assert family.run("send", "main", str(body(family)), PWA_PORT=closed_port()) == 1
    assert "backend が止まっている間は id で送ってください" in family.err and kept(family) == []


def test_a_send_to_a_machine_s_tab_is_kept(family):
    assert family.run("send", "home:ses_0123456789ab", str(body(family)), PWA_PORT=closed_port()) == 0
    assert [message["to"] for message in kept(family)] == ["home:ses_0123456789ab"]


def test_a_send_with_the_operator_s_words_is_refused_not_kept(family):
    assert family.run("send", RECEIVER, str(body(family)), "--operator-said", PWA_PORT=closed_port()) == 1
    assert "操作者の発話はその時の物なので預けません" in family.err and kept(family) == []


@pytest.mark.parametrize("answer", [(200, None), (409, None), (500, {})])
def test_a_send_the_backend_answered_is_not_kept(family, answer):
    if answer[0] != 200:
        family.backend.answers["send-raw"] = answer
    family.run("send", RECEIVER, str(body(family)))
    assert kept(family) == []


def test_a_report_with_no_answer_from_the_backend_is_kept_for_the_parent_named_in_the_environment(family):
    memo = child_memo(family, parent_line=False)
    assert report(family, PWA_PORT=closed_port(), PWA_PARENT_SID=PARENT) == 0
    assert KEPT_SENTENCE in family.out
    [message] = kept(family)
    assert (message["kind"], message["from"], message["to"]) == ("report", "ses_a", PARENT)
    assert message["text"].startswith("子のタブ ses_a の報告 (完了)") and message["hands_work"] is True
    # the memo says what the report says; the state it had is kept for the backend, which puts it back if the parent never gets it
    assert "- 状態: 完了" in memo.read_text(encoding="utf-8")
    assert (message["parent_state_before"], message["reported_state"]) == ("作業中", "完了")


def test_a_report_finds_its_parent_in_the_memo_when_the_environment_does_not_name_it(family):
    child_memo(family)
    assert report(family, PWA_PORT=closed_port(), PWA_PARENT_SID="") == 0
    assert [message["to"] for message in kept(family)] == [PARENT]


def test_a_report_with_no_parent_to_be_found_is_refused(family):
    child_memo(family, parent_line=False)
    assert report(family, PWA_PORT=closed_port(), PWA_PARENT_SID="") == 1
    assert "親のタブが分かりません" in family.err and kept(family) == []


def test_a_report_the_backend_answers_is_not_kept_and_its_state_goes_back_when_refused(family):
    memo = child_memo(family)
    family.backend.tabs = [{"id": "ses_a", "title": "A", "child": True, "parent_id": PARENT}]
    family.backend.answers["send"] = 403
    assert report(family) == 1
    assert kept(family) == [] and "- 状態: 作業中" in memo.read_text(encoding="utf-8")
    [call] = family.backend.called("POST", "/agent-messages")
    assert call["form"]["to"] == PARENT and len(call["form"]["message_id"]) == 32


def test_a_report_that_is_typed_again_is_kept_once(family):
    child_memo(family)
    assert report(family, PWA_PORT=closed_port()) == 0 and report(family, PWA_PORT=closed_port()) == 0
    assert ALREADY_KEPT_SENTENCE in family.out and len(kept(family)) == 1
