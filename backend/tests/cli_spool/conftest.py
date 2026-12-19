"""Fixtures for the tests of `backend/cli_spool/`: the spool folder of the test's own, a parent and its child, what the
tabs were typed, and a helper that keeps a message the way `tabs` does."""
from __future__ import annotations

import time

import pytest

from backend._common.state import SessionDef
from backend.cli_spool import spool_refusal, spool_store
from backend.routes import agent_messages as am
from backend.terminal.receipt import Stage, Taken

CHILD = "ses_child"
PARENT = "ses_parent"


@pytest.fixture(autouse=True)
def spool_folder(monkeypatch, tmp_path):
    """The kept messages go to a folder of the test's own, not the data folder of whoever runs the tests."""
    folder = tmp_path / "cli_spool"
    monkeypatch.setattr(spool_store, "SPOOL_DIR", folder)
    monkeypatch.setattr(spool_store, "BROKEN_DIR", folder / "_broken")
    return folder


@pytest.fixture
def family(isolated_state):
    """A parent tab and its child, both known to the backend."""
    isolated_state.sessions_meta[PARENT] = SessionDef(id=PARENT, agent_id="agent_a", title="main", created_at=0)
    isolated_state.sessions_meta[CHILD] = SessionDef(id=CHILD, agent_id="agent_a", title="worker", created_at=0,
                                                     child=True, parent_id=PARENT)
    return isolated_state.sessions_meta


def _reached_tmux(*_args, **_kwargs):
    raise AssertionError("a test of cli_spool reached a real tmux: the delivery must go through the stand-ins of `typed`")


@pytest.fixture(autouse=True)
def typed(monkeypatch) -> list[tuple[str, str]]:
    """What was typed into a tab, as (tab id, text); every tab has a claude running. Every test has it, so that no test
    wakes a tab through the real tmux: a message to a tab whose claude does not run starts a session in the tmux of
    whoever runs the tests (it did, once: `pwa-ses_child` in the operator's own tmux), and the stand-ins below refuse it."""
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(am, "ensure_pty_session_for", _reached_tmux)
    monkeypatch.setattr(am, "tmux_send_keys", _reached_tmux)

    async def fake_send(session_id, text, **_):
        calls.append((session_id, text))
        return Taken(Stage.DELIVERED, {"ok": True, "delivered": True})

    monkeypatch.setattr(am, "type_and_confirm", fake_send)
    monkeypatch.setattr(am, "deliver_to_woken", fake_send)
    monkeypatch.setattr(am, "claude_in_pane", lambda sid: True)
    monkeypatch.setattr(am, "scan_panes", lambda sids: {
        sid: am.PaneState(has_session=am.has_tmux_session(sid), runs_claude=am.claude_in_pane(sid)) for sid in sids})
    return calls


@pytest.fixture
def memo(monkeypatch, tmp_path):
    """The memo of the child, which says it works; the patrol finds it here."""
    path = tmp_path / "memo.md"
    path.write_text("# worker\n\n- 親のタブ: ses_parent\n- 状態: 作業中\n", encoding="utf-8")
    monkeypatch.setattr(spool_refusal, "memo_of", lambda meta: path)
    return path


def keep_message(kind: str = "send", *, sender: str = CHILD, to: str = PARENT, text: str = "hello", message_id: str = "a" * 32,
                 age_sec: float = 60, **more) -> dict:
    """Keep a message the way `tabs` does, `age_sec` old."""
    message = {"message_id": message_id, "kind": kind, "from": sender, "to": to, "text": text, "hands_work": True,
               "created_at": time.time() - age_sec, **more}
    spool_store.keep(message)
    return message


def report_message(**more) -> dict:
    """A report of the child to its parent, as `tabs report done` keeps it."""
    return keep_message("report", text="子のタブ ses_child の報告 (完了)\n\nall done", parent_state_before="作業中",
                        reported_state="完了", **more)
