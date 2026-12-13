"""Tests of `tabs rollover` against the door's refusals while the operator talks to the tab and of a `wait` nobody asked
for: the command sends its own conversation's id and prints the refusal's words as they are. Uses the fake backend and
tabs of `tabs_harness.py`."""
from __future__ import annotations

from backend.cli import tabs as tabs_cli
from backend.rollover import operator_waiting, wait_asked
from backend.tests.cli.tabs_harness import SESSION, backend, family, tabs  # noqa: F401 (= fixtures)

REFUSAL = "操作者の発話にまだ答えていません (1 件、最後は 23:41)。締めを止めて、この会話で答えて turn を返してください。"


def _roll(family, mode: str = "continue") -> int:
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- 試験を 3 本足した所まで\n")
    family.record.write_text("", encoding="utf-8")
    family.used("Edit", note)
    return family.run("rollover", mode, PWA_SID="ses_c", AGENT_CHILD="1", PWA_NOTE=str(note))


def test_the_command_sends_its_own_conversation_s_id(family):
    family.backend.answers["rollover"] = (202, {"rolling": True})
    assert _roll(family) == 0
    [call] = family.backend.called("POST", "/sessions/ses_c/rollover")
    assert call["form"]["conversation"] == SESSION


def test_a_refusal_while_the_operator_waits_is_printed_as_it_is_and_ends_not_at_zero(family):
    family.backend.answers["rollover"] = (409, {"detail": {"code": "rollover_operator_waiting", "message": REFUSAL}})
    assert _roll(family) == 1
    assert family.err.strip() == f"tabs: {REFUSAL}"
    assert "受け付けました" not in family.out


def test_a_refused_wait_nobody_asked_for_is_printed_as_it_is_and_ends_not_at_zero(family):
    family.backend.answers["rollover"] = (409, {"detail": {"code": "rollover_wait_not_asked",
                                                           "message": wait_asked.REFUSAL}})
    assert _roll(family, "wait") == 1
    assert family.err.strip() == f"tabs: {wait_asked.REFUSAL}"
    assert "受け付けました" not in family.out
    [call] = family.backend.called("POST", "/sessions/ses_c/rollover")
    assert call["form"]["text"].splitlines()[-1] == "mode=wait"


def test_the_command_knows_the_door_s_codes_of_refusal():
    assert tabs_cli.OPERATOR_WAITING == operator_waiting.REFUSED
    assert tabs_cli.WAIT_NOT_ASKED == wait_asked.REFUSED
