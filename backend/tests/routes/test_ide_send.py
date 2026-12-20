"""What a message of the operator does to the link to VS Code (`terminal/routes.py`, `ide/`): one sent from the side
panel of a connected window carries that window's line and gives its tab the window; one sent from anywhere else takes
it away; answers, keys, repeats and failures leave it as it was; and another tab's message does not touch it.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

import backend.terminal.routes as routes
from backend.ide import window_table
from backend.ide.window_table import LineRange, NoWindow, Place
from backend.jsonl.jsonl_predicates import operator_words_in

FILE = str(Path.home() / "demo" / "app" / "[id]" / "page.py")
SELECTED = "[VS Code app: ~/demo/app/[id]/page.py:3-5 選択中]"
VISIBLE = "[VS Code app: ~/demo/app/[id]/page.py 見ている行 1-40]"
PREVIEW = "[VS Code app: ~/demo/app/[id]/page.py プレビュー]"
NO_FILE = "[VS Code app]"


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})


class _Typed(list):
    """The payloads handed to be typed; `answer` is what the typing answers."""

    def __init__(self) -> None:
        super().__init__()
        self.answer = {"ok": True}


@pytest.fixture
def typed(monkeypatch) -> _Typed:
    """What the operator's door handed to be typed."""
    got = _Typed()

    async def pty_send(session_id, payload, idempotency_key=None, **_):
        got.append(payload)
        return dict(got.answer)

    async def no_window_answered(_sid, _word):
        return False

    monkeypatch.setattr(routes, "pty_send", pty_send)
    monkeypatch.setattr(routes, "is_voice_open", lambda _sid: False)
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: False)
    monkeypatch.setattr(routes.window_answer, "answer_with_word", no_window_answered)
    return got


def _open_window(window: str, *, file: str | None = FILE, selection=LineRange(3, 5), name: str = "app",
                 preview: bool = False):
    """A connected window of the extension. → the queue its actions go to."""
    window_table.save_place(window, Place(name, str(Path.home() / "demo"), file, selection, LineRange(1, 40),
                                          preview=preview))
    return window_table.connect(window)


def _send(tab: str, text: str = "ここを直して", **payload) -> dict:
    return asyncio.run(routes.pty_send_from_person(tab, {"text": text, "enter": True, **payload}, None))


def _reached(tab: str) -> str:
    """The window the tab reaches, or the code that refuses it."""
    try:
        return window_table.spoken_window(tab).window
    except NoWindow as refused:
        return refused.code


# --- the table of cases ---------------------------------------------------------------------------------------

def test_a_message_from_a_connected_window_carries_its_line_and_gives_the_tab_that_window(typed):
    _open_window("A")
    answer = _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == f"ここを直して {SELECTED}"
    assert answer == {"ok": True, "ide_line": SELECTED}
    assert _reached("ses_x") == "A"


def test_with_nothing_selected_the_line_says_the_lines_on_screen(typed):
    _open_window("A", selection=None)
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == f"ここを直して {VISIBLE}"


def test_a_window_that_closes_after_the_message_keeps_the_line_and_is_gone(typed):
    actions = _open_window("A")
    _send("ses_x", ide_window="A")
    window_table.disconnect("A", actions)
    assert typed[-1]["text"].endswith(SELECTED)
    assert _reached("ses_x") == window_table.WINDOW_GONE
    window_table.remove("A")
    assert _reached("ses_x") == window_table.WINDOW_GONE


def test_a_message_from_a_phone_carries_nothing_and_the_tab_has_no_window(typed):
    _open_window("A")
    assert _send("ses_x") == {"ok": True}
    assert typed[-1]["text"] == "ここを直して"
    assert _reached("ses_x") == window_table.NOT_FROM_VSCODE


def test_the_last_message_decides_so_one_from_a_phone_takes_the_window_away(typed):
    _open_window("A")
    _send("ses_x", ide_window="A")
    _send("ses_x", "外から続き")
    assert typed[-1]["text"] == "外から続き"
    assert _reached("ses_x") == window_table.NOT_FROM_VSCODE


def test_a_message_that_is_not_the_operator_s_neither_carries_a_line_nor_changes_the_window(typed, monkeypatch):
    _open_window("A")
    _send("ses_x", ide_window="A")
    # another tab's message, a rollover and the client's notices come in through `pty_send`, not the operator's door
    asyncio.run(routes.pty_send("ses_x", {"text": "from another tab", "enter": True}, sender="ses_other"))
    assert typed[-1]["text"] == "from another tab"
    assert _reached("ses_x") == "A"


def test_of_two_windows_that_speak_to_a_tab_the_last_one_is_reached(typed):
    _open_window("A")
    _open_window("B", name="other")
    _send("ses_x", ide_window="A")
    _send("ses_x", ide_window="B")
    assert typed[-1]["text"].endswith("[VS Code other: ~/demo/app/[id]/page.py:3-5 選択中]")
    assert _reached("ses_x") == "B"


def test_a_window_that_speaks_to_another_tab_leaves_the_first(typed):
    _open_window("A")
    _send("ses_x", ide_window="A")
    _send("ses_y", ide_window="A")
    assert (_reached("ses_x"), _reached("ses_y")) == (window_table.NOT_FROM_VSCODE, "A")


def test_a_restarted_tab_has_no_window(typed, monkeypatch, isolated_state):
    import backend.jsonl.routes as jsonl_routes  # noqa: PLC0415
    import backend.routes.sessions as sessions_routes  # noqa: PLC0415

    async def stopped(_sid):
        return True

    async def no_spawn(_sid, **_):
        return None

    monkeypatch.setattr(isolated_state, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(sessions_routes, "stop_tab_claude", stopped)
    monkeypatch.setattr(jsonl_routes, "request_sid_tail_reset", lambda _sid: None)
    monkeypatch.setattr(routes, "ensure_pty_session_for", no_spawn)
    tab = isolated_state.register_session(next(iter(isolated_state._agents())), title="Chat")
    _open_window("A")
    _send(tab.id, ide_window="A")
    child = isolated_state.register_session(tab.agent_id, title="Child", parent_id=tab.id)
    assert _reached(child.id) == window_table.NOT_FROM_VSCODE
    assert asyncio.run(sessions_routes.restart_session(tab.id))["ok"] is True
    assert _reached(tab.id) == window_table.NOT_FROM_VSCODE


def test_after_a_restart_of_the_backend_the_next_message_gives_the_window_back(typed, monkeypatch):
    _open_window("A")
    _send("ses_x", ide_window="A")
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})
    assert _reached("ses_x") == window_table.NOT_FROM_VSCODE
    _open_window("A")
    _send("ses_x", ide_window="A")
    assert _reached("ses_x") == "A"


def test_a_window_dropped_after_a_minute_unconnected_is_gone(typed, monkeypatch):
    actions = _open_window("A")
    _send("ses_x", ide_window="A")
    window_table.disconnect("A", actions)
    monkeypatch.setattr(window_table, "KEEP_UNCONNECTED_SEC", -1.0)
    assert _reached("ses_x") == window_table.WINDOW_GONE
    assert window_table._rows == {}


def test_a_window_that_reconnects_in_time_is_reached_again(typed):
    actions = _open_window("A")
    _send("ses_x", ide_window="A")
    window_table.disconnect("A", actions)
    window_table.connect("A")
    assert _reached("ses_x") == "A"


# --- what gets no line, and what changes no window -------------------------------------------------------------

def test_an_answer_to_a_question_gets_no_line_and_leaves_the_window(typed):
    _open_window("A")
    _send("ses_x", ide_window="A")
    _send("ses_x", "2", answers_choice=True)
    assert typed[-1]["text"] == "2"
    assert _reached("ses_x") == "A"


def test_a_word_that_answers_a_permission_window_leaves_the_window(typed, monkeypatch):
    async def answered(_sid, _word):
        return True

    _open_window("A")
    _send("ses_x", ide_window="A")
    monkeypatch.setattr(routes.window_answer, "answer_with_word", answered)
    monkeypatch.setattr(routes.answer_words, "answer_of", lambda _text: "allow")
    assert _send("ses_x", "許可")["answered"] == "allow"
    assert _reached("ses_x") == "A"
    assert len(typed) == 1


@pytest.mark.parametrize("command", ["/compact", "!ls", "# remember this"])
def test_a_command_gets_no_line_but_gives_the_tab_the_window(typed, command):
    _open_window("A")
    assert _send("ses_x", command, ide_window="A") == {"ok": True, "ide_line": None}
    assert typed[-1]["text"] == command
    assert _reached("ses_x") == "A"


def test_a_message_that_may_start_the_conversation_gets_no_line(typed, monkeypatch):
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: True)
    monkeypatch.setattr(routes, "claude_in_pane", lambda _sid: False)
    _open_window("A")
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == "ここを直して"
    assert _reached("ses_x") == "A"
    monkeypatch.setattr(routes, "claude_in_pane", lambda _sid: True)
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"].endswith(SELECTED)


@pytest.mark.parametrize("fields", [{"tier_tab": "normal"}, {"child": True}])
def test_a_tab_whose_conversation_starts_without_reading_the_message_gets_the_line(
        typed, monkeypatch, isolated_state, fields):
    monkeypatch.setattr(isolated_state, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: True)
    monkeypatch.setattr(routes, "claude_in_pane", lambda _sid: False)
    tab = isolated_state.register_session(next(iter(isolated_state._agents())), title="Chat")
    for name, value in fields.items():
        setattr(tab, name, value)
    _open_window("A")
    _send(tab.id, ide_window="A")
    assert typed[-1]["text"].endswith(SELECTED)


def test_a_window_that_shows_no_file_gets_its_name_alone_and_is_the_tab_s(typed):
    _open_window("A", file=None, selection=None)
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == f"ここを直して {NO_FILE}"
    assert _reached("ses_x") == "A"


def test_a_window_with_a_markdown_preview_in_front_names_the_file_and_says_preview(typed):
    _open_window("A", preview=True)
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == f"ここを直して {PREVIEW}"


def test_an_extension_that_sends_no_preview_is_a_window_with_none(typed):
    window_table.save_place("A", Place("app", "", FILE, None, LineRange(1, 40)))
    window_table.connect("A")
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == f"ここを直して {VISIBLE}"


def test_a_command_gets_no_line_even_from_a_window_that_shows_no_file(typed):
    _open_window("A", file=None, selection=None)
    _send("ses_x", "/clear", ide_window="A")
    assert typed[-1]["text"] == "/clear"


def test_a_window_that_is_not_connected_gets_no_line(typed):
    window_table.save_place("A", Place("app", "", FILE, LineRange(3, 5), None))
    _send("ses_x", ide_window="A")
    assert typed[-1]["text"] == "ここを直して"
    assert _reached("ses_x") == window_table.WINDOW_GONE


@pytest.mark.parametrize("payload", [{"text": "自由記述", "enter": False}, {"key": "Escape"}])
def test_text_without_enter_and_a_key_get_no_line_and_leave_the_window(typed, payload):
    _open_window("A")
    _send("ses_x", ide_window="A")
    for named in ({}, {"ide_window": "B"}):
        asyncio.run(routes.pty_send_from_person("ses_x", {**payload, **named}, None))
        assert typed[-1].get("text") == payload.get("text")
        assert _reached("ses_x") == "A"


@pytest.mark.parametrize("answer", [{"ok": True, "deduped": True}, {"ok": False, "reason": "not_ready"}])
@pytest.mark.parametrize("named", [{}, {"ide_window": "B"}])
def test_a_repeat_or_a_failed_send_leaves_the_window(typed, answer, named):
    _open_window("A")
    _open_window("B")
    _send("ses_x", ide_window="A")
    typed.answer.clear()
    typed.answer.update(answer)
    result = _send("ses_x", **named)
    assert result.get("ide_line") is None
    assert _reached("ses_x") == "A"


def test_a_kept_message_gives_the_tab_the_window(typed):
    _open_window("A")
    typed.answer["held"] = "window"
    assert _send("ses_x", ide_window="A")["ide_line"] == SELECTED
    assert _reached("ses_x") == "A"


def test_a_name_that_is_no_window_is_as_none(typed):
    _open_window("A")
    _send("ses_x", ide_window="A")
    assert _send("ses_x", ide_window="../nope") == {"ok": True}
    assert _reached("ses_x") == window_table.NOT_FROM_VSCODE


# --- with attachments ------------------------------------------------------------------------------------------

@pytest.fixture
def attached(monkeypatch) -> list[str]:
    """The bodies the door with attachments typed."""
    bodies: list[str] = []

    async def send_body(session_id, text, key=None, **_):
        bodies.append(text)
        return {"ok": True}

    async def ready(_sid):
        return True

    async def saved(_files, _sid):
        return [{"name": "photo.jpg", "path": "/tmp/uploads/photo.jpg"}]

    async def not_launched(_sid, _text, _send_id=None, **_):
        return None

    monkeypatch.setattr(routes, "_require_session", lambda _sid: None)
    monkeypatch.setattr(routes, "wait_ready", ready)
    monkeypatch.setattr(routes, "save_to_tmp", saved)
    monkeypatch.setattr(routes, "launch_with_first_message", not_launched)
    monkeypatch.setattr(routes, "_send_body", send_body)
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: False)
    monkeypatch.setattr(routes, "is_voice_open", lambda _sid: True)
    return bodies


def _send_files(tab: str, **fields) -> dict:
    return asyncio.run(routes.pty_send_with_files(tab, text="これ見て", files=[], idempotency_key=None, **fields))


def test_a_message_with_attachments_puts_the_line_after_them_and_the_voice_mark_first(attached):
    _open_window("A")
    answer = _send_files("ses_x", ide_window="A")
    assert attached == [f"[voice] これ見て [添付ファイル: /tmp/uploads/photo.jpg] {SELECTED}"]
    assert answer["ide_line"] == SELECTED
    assert answer["saved_files"] == [{"name": "photo.jpg", "path": "/tmp/uploads/photo.jpg"}]
    assert _reached("ses_x") == "A"


def test_a_message_with_attachments_from_elsewhere_takes_the_window_away(attached):
    _open_window("A")
    _send_files("ses_x", ide_window="A")
    assert "ide_line" not in _send_files("ses_x")
    assert attached[-1] == "[voice] これ見て [添付ファイル: /tmp/uploads/photo.jpg]"
    assert _reached("ses_x") == window_table.NOT_FROM_VSCODE


# --- the operator's words --------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", [SELECTED, VISIBLE, PREVIEW, NO_FILE])
def test_the_operator_s_words_are_read_without_the_line(line):
    assert operator_words_in(f"ここを直して {line}") == "ここを直して"
    pasted = f'<pasted_content id="1">\n一行目\n二行目 {line}\n</pasted_content id="1">'
    assert operator_words_in(pasted) == "一行目\n二行目"


@pytest.mark.parametrize("words", [
    "[VS Code の設定を見て]",
    "[VS Code app: x.py:1-2 選択中] と出るのはなぜ",
    "手順は [VS Code docs: setup]",
    "見出しは [VS Code proj: メモ]",
    "[VS Code] を直して",
])
def test_words_that_only_look_like_the_line_are_kept(words):
    assert operator_words_in(words) == words
