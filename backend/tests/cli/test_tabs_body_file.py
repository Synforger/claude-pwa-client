"""`tabs send`, `new` and `report` refuse a body file that cannot be read without a traceback and without calling the backend;
a send gives it its own code, `agent_message_body_unreadable`."""
from __future__ import annotations

import pytest

from backend.tests.cli.tabs_harness import Tabs, backend, family, tabs  # noqa: F401

NOT_UTF8 = b"\x80\n"


def test_a_send_of_a_body_that_is_not_utf_8_names_its_code_and_sends_nothing(tabs: Tabs) -> None:
    body = tabs.work / "x.md"
    body.write_bytes(NOT_UTF8)
    assert tabs.run("send", "ses_b", str(body)) == 1
    assert "[agent_message_body_unreadable]" in tabs.err and "届いていません" in tabs.err
    assert "UTF-8 の文字ではありません" in tabs.err and "Traceback" not in tabs.err
    assert tabs.backend.called("POST", "/agent-messages") == []


def test_a_send_of_a_body_that_is_not_there_names_the_same_code(tabs: Tabs) -> None:
    assert tabs.run("send", "ses_b", str(tabs.work / "none.md")) == 1
    assert "[agent_message_body_unreadable]" in tabs.err and "を読めません" in tabs.err
    assert tabs.backend.called("POST", "/agent-messages") == []


def test_new_refuses_a_task_that_is_not_utf_8_and_opens_no_child(tabs: Tabs) -> None:
    task = tabs.work / "task.txt"
    task.write_bytes(NOT_UTF8)
    assert tabs.run("new", "SUB: x", str(task)) == 1
    assert "UTF-8 の文字ではありません" in tabs.err and "Traceback" not in tabs.err
    assert tabs.backend.called("POST", "/sessions/ses_parent/children") == []


def test_report_refuses_a_result_that_is_not_utf_8_and_sends_nothing(family: Tabs) -> None:
    result = family.work / "result.txt"
    result.write_bytes(NOT_UTF8)
    note = family.agent / "pages/ses_a/memo.md"
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert "UTF-8 の文字ではありません" in family.err and "Traceback" not in family.err
    assert family.backend.called("POST", "/agent-messages") == []
