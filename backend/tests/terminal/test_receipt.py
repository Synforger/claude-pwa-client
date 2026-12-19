"""Getting a message into a tab and checking once that it was taken (`terminal/receipt.py`): the screen of a started claude
is waited for, the message's own row is looked for in the record after the position of the typing, and the input box
(not the history on the screen) says whether an Enter, a wipe or nothing is typed. The text is never typed twice."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

import backend.terminal.receipt as receipt
from backend.permission_window.window_screen import read_screen
from backend.tests.async_run import run
from backend.tests.permission_window import screens
from backend.terminal.receipt import Stage

CLAUDE_SCREEN = "some history\n╭─────╮\n│ >   │\n╰─────╯\n  5h:12% ctx:3%"
LOADING = "Resuming conversation…"
TEXT = ("Message from another session, relayed by the client (the operator did not type this):\n"
        "<agent-message from=\"ses_a\" session=\"ses_a\">\nPlease look at the parser.\n</agent-message>")
OTHER = TEXT.replace("Please look at the parser.", "Cancel the build.")
FROM_ANOTHER = TEXT.replace("ses_a", "ses_b")


@pytest.fixture
def pane(monkeypatch):
    """What the pane shows: a list of screens, the last one stays. Looks are quick."""
    shown = {"screens": [LOADING], "looks": 0}

    def text(_session_id):
        shown["looks"] += 1
        return shown["screens"][min(shown["looks"], len(shown["screens"])) - 1]
    monkeypatch.setattr(receipt, "pane_text", text)
    monkeypatch.setattr(receipt, "SCREEN_LOOK_SEC", 0.01)
    monkeypatch.setattr(receipt, "SCREEN_WAIT_SEC", 0.3)
    return shown


def test_a_pane_that_becomes_claudes_screen_is_waited_for(pane):
    pane["screens"] = [LOADING, LOADING, CLAUDE_SCREEN]
    assert run(receipt.wait_for_claude_screen("ses_x")) is True
    assert pane["looks"] == 3


def test_a_pane_that_never_does_is_given_up_on(pane):
    assert run(receipt.wait_for_claude_screen("ses_x")) is False


@pytest.mark.parametrize("box, waits", [
    ("Message from another session, relayed by the client (the operator did not type this):", True),   # its beginning
    ("Message from another session,\n  relayed by the client (the operator did not type this):", True),  # wrapped
    ("[Pasted text #1 +4 lines]", True),                                       # a long paste the TUI did not send
    ("", False),                                                               # an empty input
    ("look at this first, then Message from another session, relayed by the client", False),   # words of a person
    (None, False),                                                             # a screen that cannot be read
])
def test_the_input_box_says_whether_the_text_waits_in_it(box, waits):
    assert receipt.input_waits_text(box, TEXT) is waits


@pytest.mark.parametrize("stage, sent", [
    (Stage.DELIVERED, True), (Stage.MAYBE_TYPED, True), (Stage.NOT_TYPED, False), (Stage.GATED, False),
])
def test_a_request_of_the_client_counts_as_sent_unless_nothing_was_typed(stage, sent):
    # The reading of every caller of `send_to_tab`: a request that may be in the tab is not sent again.
    assert stage.counts_as_sent is sent


# --- the check of a typed message ---

class _Desk(SimpleNamespace):
    """The tab as the check sees it: the record, the typing, the input box and the keys typed."""

    def write(self, row: dict) -> None:
        with self.record.open("a") as out:
            out.write(json.dumps(row) + "\n")

    def prompt(self, text: str) -> None:
        self.write({"type": "user", "message": {"role": "user", "content": text}})

    def queued(self, text: str) -> None:
        self.write({"type": "queue-operation", "operation": "enqueue", "content": text})


@pytest.fixture
def desk(monkeypatch, tmp_path, pane):
    """A tab with a record: `boxes` is what the input box shows at each look (the last one stays; a wipe empties it),
    `on_typing` is what the record gets as the text is typed. The waits are short."""
    record = tmp_path / "r.jsonl"
    record.write_text("")
    tab = _Desk(record=record, typed=0, enters=0, wipes=0, looks=0, boxes=[""], box_reads=0, on_typing=lambda: None,
                answer={})

    async def pty_send(session_id, payload, key=None, **_):
        tab.typed += 1
        tab.on_typing()
        return {"ok": True, "confirmed": False, "record": str(record), "pos": tab.pos, **tab.answer}

    def box(_session_id):
        tab.box_reads += 1
        return tab.boxes[min(tab.box_reads, len(tab.boxes)) - 1]

    def keys(session_id, text=None, key=None, enter=False):
        tab.enters += 1 if enter and text is None else 0
        return True

    def wipe(_session_id):
        tab.wipes += 1
        tab.boxes, tab.box_reads = [""], 0
    tab.pos = 0
    monkeypatch.setattr(receipt, "pty_send", pty_send)
    monkeypatch.setattr(receipt, "read_input_box", box)
    monkeypatch.setattr(receipt, "tmux_send_keys", keys)
    monkeypatch.setattr(receipt, "wipe_input_line", wipe)
    monkeypatch.setattr(receipt, "jsonl_path_for_session", lambda _sid: record)
    monkeypatch.setattr(receipt, "CONFIRM_TIMEOUT_SEC", 0.0)
    monkeypatch.setattr(receipt, "TAKEN_WAIT_SEC", 0.1)
    monkeypatch.setattr(receipt, "ENTER_AGAIN_SEC", 0.1)
    monkeypatch.setattr(receipt, "CONFIRM_TOTAL_SEC", 0.6)
    pane["screens"] = [CLAUDE_SCREEN]
    return tab


def _check(**kwargs):
    return run(receipt.type_and_confirm("ses_x", TEXT, **kwargs))


def _later(tab, write, after_sec: float) -> None:
    """The record gets `write()` `after_sec` after the typing."""
    import asyncio  # noqa: PLC0415
    tab.on_typing = lambda: asyncio.get_running_loop().call_later(after_sec, write)


def test_the_confirmation_of_the_typing_is_a_delivery_without_a_look_at_anything_else(desk):
    desk.answer = {"confirmed": True}
    assert _check().stage is Stage.DELIVERED
    assert (desk.typed, desk.box_reads, desk.enters) == (1, 0, 0)


def test_the_total_of_the_check_is_sixty_seconds_and_the_first_wait_is_what_is_left_of_ten():
    assert receipt.CONFIRM_TOTAL_SEC == 60.0
    assert receipt.TAKEN_WAIT_SEC - receipt.CONFIRM_TIMEOUT_SEC == 6.0


def test_a_row_in_the_first_wait_is_a_delivery_and_the_input_is_not_looked_at(desk):
    _later(desk, lambda: desk.prompt(TEXT), 0.02)
    assert _check().stage is Stage.DELIVERED
    assert (desk.typed, desk.box_reads, desk.enters, desk.wipes) == (1, 0, 0, 0)


def test_the_queueing_of_the_message_while_claude_answers_is_a_delivery_with_no_key(desk):
    _later(desk, lambda: desk.queued(TEXT), 0.02)
    desk.boxes = [""]
    assert _check().stage is Stage.DELIVERED
    assert (desk.enters, desk.wipes) == (0, 0)


def test_a_row_that_comes_late_with_an_empty_input_is_a_delivery_and_no_key_is_typed(desk):
    _later(desk, lambda: desk.prompt(TEXT), 0.25)
    assert _check().stage is Stage.DELIVERED
    assert (desk.typed, desk.enters, desk.wipes) == (1, 0, 0)


def test_a_text_that_waits_in_the_input_gets_enter_until_its_row_comes(desk):
    desk.boxes = [TEXT, TEXT, TEXT]
    _later(desk, lambda: desk.prompt(TEXT), 0.3)
    assert _check().stage is Stage.DELIVERED
    assert desk.typed == 1 and desk.enters >= 1 and desk.wipes == 0


def test_a_text_left_in_the_input_for_the_whole_check_is_wiped_and_not_typed_again_when_the_input_is_seen_empty(desk):
    desk.boxes = [TEXT]
    taken = _check()
    assert taken.stage is Stage.NOT_TYPED
    assert (desk.typed, desk.wipes) == (1, 1) and desk.enters >= 1       # how many Enters fit in the wait depends on the load


def test_a_text_the_wipe_did_not_remove_is_a_maybe(desk, monkeypatch):
    desk.boxes = [TEXT]
    monkeypatch.setattr(receipt, "wipe_input_line", lambda _sid: None)
    assert _check().stage is Stage.MAYBE_TYPED
    assert desk.typed == 1


def test_a_history_copy_of_an_earlier_message_on_the_screen_is_not_the_input(desk, pane):
    # The pane shows the same message in its history above the input, and the input is empty.
    pane["screens"] = [TEXT + "\n" + CLAUDE_SCREEN]
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.typed, desk.enters, desk.wipes) == (1, 0, 0)


def test_words_a_person_half_typed_get_no_enter_and_no_wipe(desk):
    desk.boxes = ["look at the pars"]
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.typed, desk.enters, desk.wipes) == (1, 0, 0)


def test_an_input_that_cannot_be_read_gets_no_key(desk):
    desk.boxes = [None]
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.enters, desk.wipes) == (0, 0)


def test_no_row_and_an_empty_input_is_a_maybe_and_nothing_is_typed(desk):
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.typed, desk.enters, desk.wipes) == (1, 0, 0)


def test_the_row_of_a_message_typed_after_this_one_is_not_this_ones(desk):
    # The wait is outside the lock of the typing: a message of another sender, the same words from another sender and a
    # person's words are written meanwhile, none of them is this message.
    def meanwhile() -> None:
        desk.prompt("a person's words")
        desk.queued(OTHER)
        desk.prompt(FROM_ANOTHER)
    _later(desk, meanwhile, 0.02)
    assert _check().stage is Stage.MAYBE_TYPED


def test_a_row_of_the_same_message_written_before_the_typing_is_not_this_typing(desk):
    desk.prompt(TEXT)
    desk.pos = desk.record.stat().st_size
    assert _check().stage is Stage.MAYBE_TYPED


def test_no_key_is_typed_for_a_waiting_text_while_a_window_is_open(desk, monkeypatch):
    # An Enter typed at a window confirms its first choice.
    monkeypatch.setattr(receipt.window_answer, "look", lambda _sid: read_screen(screens.approval()))
    desk.boxes = [TEXT]
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.enters, desk.wipes) == (0, 0)


def test_a_text_kept_by_a_window_and_one_typed_before_are_delivered_at_once(desk):
    desk.answer = {"held": "window"}
    taken = _check()
    assert taken.stage is Stage.DELIVERED and taken.held is True
    desk.answer = {"deduped": True}
    assert _check().stage is Stage.DELIVERED
    assert desk.box_reads == 0


@pytest.mark.parametrize("answer, stage", [
    ({"ok": False, "reason": "not_ready"}, Stage.NOT_TYPED),
    ({"ok": False, "reason": "launch_failed"}, Stage.NOT_TYPED),
    ({"ok": False, "reason": "window_open"}, Stage.NOT_TYPED),
    ({"ok": False}, Stage.MAYBE_TYPED),
])
def test_a_typing_that_failed_is_told_by_what_it_says_and_is_not_waited_on(desk, monkeypatch, answer, stage):
    async def failed(session_id, payload, key=None, **_):
        desk.typed += 1
        return answer
    monkeypatch.setattr(receipt, "pty_send", failed)
    taken = _check()
    assert (taken.stage, desk.typed, desk.box_reads) == (stage, 1, 0)


def test_a_message_that_is_not_confirmed_is_delivered_as_soon_as_it_is_typed(desk):
    # `tabs ask`: the answer of the turn tells it arrived.
    assert _check(confirm=False).stage is Stage.DELIVERED
    assert (desk.typed, desk.box_reads, desk.enters) == (1, 0, 0)


def test_the_screens_send_and_the_sender_go_with_the_typing(desk, monkeypatch):
    seen = []

    async def pty_send(session_id, payload, key=None, **kwargs):
        seen.append(kwargs)
        return {"ok": True, "confirmed": True}
    monkeypatch.setattr(receipt, "pty_send", pty_send)
    _check(sender="ses_s", send_id="send-3", hold=False)
    assert [(kw["sender"], kw["send_id"], kw["hold"]) for kw in seen] == [("ses_s", "send-3", False)]


def test_a_typing_that_did_not_say_where_it_began_is_read_from_where_the_record_stood_before_it(desk, monkeypatch):
    desk.prompt(TEXT)

    async def typed_without_a_position(session_id, payload, key=None, **_):
        desk.typed += 1
        return {"ok": True, "confirmed": False}
    monkeypatch.setattr(receipt, "pty_send", typed_without_a_position)
    assert _check().stage is Stage.MAYBE_TYPED       # the old row is before the typing


# --- a tab whose claude is starting ---

def test_a_launch_in_flight_is_waited_for_before_typing_so_the_text_is_not_held_twice(desk, monkeypatch):
    # Typing while the launch starts hands the text to the launch's held messages, which types it again later.
    calls = {"launching": True, "waited": 0}

    async def launched(_sid):
        calls["waited"] += 1
        calls["launching"] = False
        return True
    monkeypatch.setattr(receipt.input_ready, "launching", lambda _sid: calls["launching"])
    monkeypatch.setattr(receipt.input_ready, "wait_launched", launched)
    desk.answer = {"confirmed": True}
    assert run(receipt.deliver_to_woken("ses_x", TEXT)).stage is Stage.DELIVERED
    assert (calls["waited"], desk.typed) == (1, 1)


def test_a_launch_given_up_is_not_typed_into(desk, monkeypatch):
    async def given_up(_sid):
        return False
    monkeypatch.setattr(receipt.input_ready, "launching", lambda _sid: True)
    monkeypatch.setattr(receipt.input_ready, "wait_launched", given_up)
    assert run(receipt.deliver_to_woken("ses_x", TEXT)).stage is Stage.NOT_TYPED
    assert desk.typed == 0


def test_the_tab_that_was_running_and_the_tab_just_started_take_the_same_check(desk):
    desk.boxes = [TEXT]
    running = run(receipt.type_and_confirm("ses_x", TEXT)).stage
    desk.boxes, desk.box_reads = [TEXT], 0
    assert running is run(receipt.deliver_to_woken("ses_x", TEXT)).stage is Stage.NOT_TYPED


@pytest.fixture
def launched(desk, monkeypatch):
    """The typing started the tab's claude (= `pty_send` answers `launched`): the launch has the text. `seen` is what
    the wait for the text's row answers."""
    log = {"watched": [], "seen": True}

    async def pty_send(session_id, payload, key=None, **_):
        desk.typed += 1
        return {"ok": True, "launched": True, "hold_id": "h1"}

    async def wait_text_row(path, initial_pos, timeout, text, *, follow):
        log["watched"].append((path, initial_pos, timeout))
        return log["seen"]

    async def announced(_sid):
        return True
    monkeypatch.setattr(receipt, "pty_send", pty_send)
    monkeypatch.setattr(receipt, "wait_text_row", wait_text_row)
    monkeypatch.setattr(receipt.input_ready, "wait_launched", announced)
    return log


def test_a_text_handed_to_a_launch_is_watched_for_and_never_typed_again(desk, launched):
    # The record of a conversation that has not begun shows nothing yet: that is not a text that is gone.
    assert _check().stage is Stage.DELIVERED
    assert (desk.typed, desk.enters, desk.wipes, desk.box_reads) == (1, 0, 0, 0)
    assert len(launched["watched"]) == 1


def test_a_text_handed_to_a_launch_that_does_not_show_is_a_maybe_without_a_second_typing(desk, launched):
    launched["seen"] = False
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.typed, desk.enters, desk.wipes) == (1, 0, 0)


def test_a_text_handed_to_a_launch_that_is_given_up_is_a_maybe(desk, launched, monkeypatch):
    async def given_up(_sid):
        return False
    monkeypatch.setattr(receipt.input_ready, "wait_launched", given_up)
    assert _check().stage is Stage.MAYBE_TYPED
    assert (desk.typed, launched["watched"]) == (1, [])


def test_the_watch_for_a_launched_text_is_the_screen_wait_and_the_check(desk, launched):
    _check()
    assert launched["watched"][0][2] == receipt.SCREEN_WAIT_SEC + receipt.CONFIRM_TOTAL_SEC


def test_a_launched_text_that_a_window_kept_is_delivered_as_held(desk, launched, monkeypatch):
    launched["seen"] = False
    monkeypatch.setattr(receipt, "moved_to_window", lambda hold_id: hold_id == "h1")
    taken = _check()
    assert taken.stage is Stage.DELIVERED and taken.held is True
