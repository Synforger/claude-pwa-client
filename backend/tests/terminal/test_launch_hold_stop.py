"""A stop of the backend returns what a launch holds, and says so (`terminal/first_message.py`, `terminal/receipt.py`).

A message that arrives while a tab's claude is starting is kept in memory and typed once the claude is up; it does not
survive the backend. So at a stop each message is given back by the stage it was in (= the table of the design, S0 to
S3'): the screen of a message not yet handed to the typing is told it was not delivered, ahead of the end of its stream,
and the other tab that sent it is told whether anything was typed. A message the typing was handed is not claimed
undelivered. A kept message that a window then kept is answered `held: window`, not `not taken`.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

import backend.main as main
import backend.routes.agent_messages as am
import backend.terminal.first_message as fm
import backend.terminal.receipt as receipt
import backend.terminal.routes as routes
from backend._internal import stop_signal
from backend._internal.stop_signal import BackendStopping
from backend.routes import unified_stream
from backend.terminal import input_ready
from backend.terminal.receipt import StoppedBeforeTyping
from backend.tests.terminal.test_launch_in_flight import SID, clean_state, pane  # noqa: F401  (= fixtures of the same promise)

deliver_to_woken = receipt.deliver_to_woken      # what the senders call; `pane` puts a fake in its place for the typer
END = unified_stream._END


@pytest.fixture(autouse=True)
def running(monkeypatch):
    """The backend runs when a test begins, and again for the tests after it."""
    monkeypatch.setattr(stop_signal, "_stopping", False)
    monkeypatch.setattr(unified_stream, "_streams_ending", False)
    monkeypatch.setattr(fm, "_moved_to_window", type(fm._moved_to_window)(maxlen=fm.MOVED_TO_WINDOW_KEPT))


@pytest.fixture
def launcher(pane, monkeypatch, tmp_path):  # noqa: F811
    """A launcher tab whose claude is not there, and whose new conversation starts by envelope (= the text is held for
    the claude the launch starts). → (keys typed into the pane, texts the typer delivered)."""
    monkeypatch.setattr(fm, "_placed_tier", lambda _sid, _text: "normal")
    monkeypatch.setattr(fm, "_uploads_dir", lambda: tmp_path / "uploads")
    monkeypatch.setattr(fm, "first_message_command", lambda _sid, _file: "launch")
    monkeypatch.setattr(receipt, "wait_text_row", _no_row)
    return pane


@pytest.fixture
def screens(monkeypatch):
    """Two screens (= open streams) that follow the tab."""
    conns = [unified_stream.UnifiedConn(f"conn-{number}", jsonl_sids={SID}) for number in (1, 2)]
    for conn in conns:
        monkeypatch.setitem(unified_stream._conns, conn.conn_id, conn)
    return conns


async def _no_row(*_args, **_options) -> bool:
    await asyncio.sleep(0.05)
    return False


def _stop() -> None:
    """What a stop signal runs, in the order it runs them (= the last one wrapped in `main.py` first)."""
    fm.give_back_held(unified_stream.put_in_streams)
    stop_signal.end_work()
    unified_stream.end_streams()


def _queued(conn: unified_stream.UnifiedConn) -> list:
    items = []
    while not conn.queue.empty():
        items.append(conn.queue.get_nowait())
    return items


def _told(conn: unified_stream.UnifiedConn) -> list:
    """What a screen's stream carries: the send ids of the `send_failed` it got, and `END` where its stream ends."""
    return [END if item is END else item["ev"]["send_id"] for item in _queued(conn)]


async def _until(condition, seconds: float = 2.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    while not condition():
        assert loop.time() < deadline, "the state the test waits for did not come"
        await asyncio.sleep(0.005)


def _run(coroutine):
    return asyncio.run(coroutine)


# --- S0: the stop comes before the launch is typed ---------------------------------------------------------------------

def test_s0_a_stop_before_the_launch_is_typed_fails_the_launch_of_the_screen(launcher, screens, monkeypatch):
    async def never_typeable(_sid, _timeout):
        await asyncio.sleep(30)
    monkeypatch.setattr(fm, "wait_until_typeable", never_typeable)

    async def scenario():
        sending = asyncio.create_task(routes.pty_send(SID, {"text": "hello", "enter": True}, "s0-screen"))
        await asyncio.sleep(0.05)
        _stop()
        return await sending
    assert _run(scenario()) == {"ok": False, "reason": "launch_failed"}
    assert launcher[0] == []        # nothing was typed into the pane
    assert not input_ready.launching(SID)


def test_s0_a_stop_before_the_launch_is_typed_tells_the_other_tab_nothing_was_typed(launcher, monkeypatch):
    async def never_typeable(_sid, _timeout):
        await asyncio.sleep(30)
    monkeypatch.setattr(fm, "wait_until_typeable", never_typeable)

    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await asyncio.sleep(0.05)
        _stop()
        await sending
    with pytest.raises(StoppedBeforeTyping):
        _run(scenario())


def test_s0_a_launch_that_failed_with_no_stop_is_still_not_taken(launcher, monkeypatch):
    async def never_typeable(_sid, _timeout):
        return False
    monkeypatch.setattr(fm, "wait_until_typeable", never_typeable)
    assert _run(deliver_to_woken(SID, "hello", sender="ses_b")).stage is receipt.Stage.NOT_TYPED


# --- S0': the stop comes as the launch has just been typed ---------------------------------------------------------------

@pytest.fixture(params=["first message", "reopen"])
def stopping_at_the_typing(request, launcher, monkeypatch):
    """A launch (a new conversation by envelope, or the reopening of a sleeping tab's) whose typing is where the backend is
    asked to stop: the keys go in, and the stop is there when they are done."""
    def keys(_sid, text=None, key=None, enter=False):
        if enter:
            monkeypatch.setattr(stop_signal, "_stopping", True)
        return True
    monkeypatch.setattr(fm, "tmux_send_keys", keys)
    if request.param == "reopen":
        class Sleeping:
            child = False
            tier_tab = None
            tier = None
            parent_id = None

            def sleeping_claude_sid(self):
                return "claude-a"
        monkeypatch.setitem(fm.sessions_meta, SID, Sleeping())
    return request.param


def test_s0_prime_a_stop_as_the_launch_is_typed_answers_the_screen_stopped_and_keeps_nothing(stopping_at_the_typing):
    answer = _run(routes.pty_send(SID, {"text": "hello", "enter": True}, "s0p-screen"))
    assert answer == {"ok": False, "reason": "stopped"}
    assert SID not in fm._held and not fm.holds_messages(SID)


def test_s0_prime_a_stop_as_the_launch_is_typed_tells_the_other_tab_the_text_may_have_arrived(stopping_at_the_typing):
    with pytest.raises(BackendStopping) as stopped:
        _run(deliver_to_woken(SID, "hello", sender="ses_b"))
    assert not isinstance(stopped.value, StoppedBeforeTyping)


def test_s0_prime_the_launch_typed_before_the_stop_leaves_its_mark(stopping_at_the_typing, isolated_launch_marks):
    _run(routes.pty_send(SID, {"text": "hello", "enter": True}, "s0p-mark"))
    assert SID in input_ready._marks and SID in isolated_launch_marks.read_text()


# --- S1: kept for the launch, not yet handed to the typing ---------------------------------------------------------------

def test_s1_every_message_kept_for_the_launch_is_told_back_to_every_screen_before_its_stream_ends(launcher, screens):
    async def scenario():
        launched = await routes.pty_send(SID, {"text": "hello", "enter": True}, "s1-first")   # the launch's own text
        assert launched["launched"] and fm.still_held(launched["hold_id"])
        assert (await routes.pty_send(SID, {"text": "again", "enter": True}, "s1-second"))["launched"]
        assert fm.hold_while_launching(SID, "from another tab") is not None                   # has no screen
        _stop()
    _run(scenario())
    for conn in screens:
        assert _told(conn) == ["s1-first", "s1-second", END]


def test_s1_a_message_is_told_to_the_screen_once_however_often_the_stop_is_signalled(launcher, screens):
    async def scenario():
        await routes.pty_send(SID, {"text": "hello", "enter": True}, "s1-once")
        _stop()
        _stop()
    _run(scenario())
    assert _told(screens[0]) == ["s1-once", END, END]


def test_s1_the_other_tab_that_sent_the_launchs_text_is_told_nothing_was_typed(launcher):
    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        assert fm.still_held(fm._held[SID][0].hold_id)
        _stop()
        await sending
    with pytest.raises(StoppedBeforeTyping):
        _run(scenario())


def test_s1_a_message_the_other_tab_sent_is_given_its_id_and_its_sender(launcher):
    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        _stop()
        with pytest.raises(StoppedBeforeTyping):
            await sending
        return fm._held[SID][0]
    kept = _run(scenario())
    assert kept.sender_tab == "ses_b" and kept.send_id is None and kept.text == "hello"


# --- S2, S3: the typing was handed the message ----------------------------------------------------------------------------

def test_s2_a_message_handed_to_the_typing_is_not_told_back_and_its_sender_may_find_it_arrived(launcher, screens,
                                                                                               monkeypatch):
    handed: list[str] = []

    async def typing_that_the_stop_ends(_sid, text, **_):
        handed.append(text)
        await asyncio.sleep(30)

    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        hold_id = fm._held[SID][0].hold_id
        await routes.pty_send(SID, {"text": "from the screen", "enter": True}, "s2-screen")
        monkeypatch.setattr(receipt, "deliver_to_woken", typing_that_the_stop_ends)
        input_ready.mark_ready(SID)                    # the claude is up: the typer hands the first message to the typing
        await _until(lambda: handed)
        assert not fm.still_held(hold_id)
        _stop()
        await sending
    with pytest.raises(BackendStopping) as stopped:
        _run(scenario())
    assert not isinstance(stopped.value, StoppedBeforeTyping)
    assert handed == ["hello"]
    assert _told(screens[0]) == ["s2-screen", END]   # the one that was not handed to the typing is the one told


def test_s3_a_stop_in_the_wait_for_the_row_ends_the_typer_and_tells_no_screen(launcher, screens, monkeypatch):
    async def typed_and_waiting_for_the_row(_sid, _text, **_):
        raise BackendStopping
    monkeypatch.setattr(receipt, "deliver_to_woken", typed_and_waiting_for_the_row)

    async def scenario():
        await routes.pty_send(SID, {"text": "hello", "enter": True}, "s3-screen")
        stop_signal.end_work()
        input_ready.mark_ready(SID)
        await asyncio.gather(*fm._typers.values())
    _run(scenario())
    assert _queued(screens[0]) == []


def test_s3_prime_a_launch_that_carries_the_text_in_its_file_tells_the_other_tab_it_may_have_arrived(pane, monkeypatch,
                                                                                                    tmp_path):
    monkeypatch.setattr(fm, "_uploads_dir", lambda: tmp_path / "uploads")
    monkeypatch.setattr(fm, "first_message_command", lambda _sid, _file: "launch")
    monkeypatch.setattr(receipt, "wait_text_row", _no_row)

    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: input_ready.launching(SID))
        assert fm.still_held(None) is False and SID not in fm._held     # nothing is held: the file has the text
        _stop()
        await sending
    with pytest.raises(BackendStopping) as stopped:
        _run(scenario())
    assert not isinstance(stopped.value, StoppedBeforeTyping)


# --- a message kept for the launch that a window then kept ------------------------------------------------------------------

def test_a_message_kept_for_the_launch_that_a_window_then_kept_is_answered_held_to_its_sender(launcher, monkeypatch):
    async def kept_by_a_window(_sid, _text, **_):
        return receipt.Taken(receipt.Stage.DELIVERED, {"ok": True, "held": "window"})
    monkeypatch.setattr(receipt, "deliver_to_woken", kept_by_a_window)

    async def scenario():
        sending = asyncio.create_task(am.deliver_message(SID, "hello", True, hold=True, sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        input_ready.mark_ready(SID)
        return await sending
    assert _run(scenario()) == {"ok": True, "held": "window"}


def test_a_message_the_typing_did_not_take_is_still_not_taken_to_its_sender(launcher, monkeypatch):
    async def not_taken(_sid, _text, **_):
        return receipt.Taken(receipt.Stage.MAYBE_TYPED, {"ok": True})
    monkeypatch.setattr(receipt, "deliver_to_woken", not_taken)

    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        input_ready.mark_ready(SID)
        return await sending
    assert _run(scenario()).stage is receipt.Stage.MAYBE_TYPED


def test_the_typer_gives_the_sender_to_the_typing_so_that_a_window_can_tell_it(launcher, monkeypatch):
    seen: list[dict] = []

    async def deliver(_sid, text, **kwargs):
        seen.append({"text": text, **kwargs})
        return receipt.Taken(receipt.Stage.DELIVERED, {"ok": True})
    monkeypatch.setattr(receipt, "deliver_to_woken", deliver)

    async def scenario():
        sending = asyncio.create_task(deliver_to_woken(SID, "hello", sender="ses_b"))
        await _until(lambda: fm._held.get(SID))
        input_ready.mark_ready(SID)
        await sending
    _run(scenario())
    assert seen == [{"text": "hello", "send_id": None, "sender": "ses_b"}]


# --- the typer ends at a stop, and the launch given up is sent again one by one ---------------------------------------------

def test_the_typer_types_nothing_once_the_backend_stops(launcher, monkeypatch):
    delivered: list[str] = []

    async def deliver(_sid, text, **_):
        delivered.append(text)
        return receipt.Taken(receipt.Stage.DELIVERED, {"ok": True})
    monkeypatch.setattr(receipt, "deliver_to_woken", deliver)

    async def scenario():
        await routes.pty_send(SID, {"text": "hello", "enter": True}, "stopped-typer")
        stop_signal.end_work()
        input_ready.mark_ready(SID)
        await asyncio.gather(*fm._typers.values())
    _run(scenario())
    assert delivered == [] and fm.still_held(fm._held[SID][0].hold_id)


def test_a_launch_given_up_keeps_each_message_held_until_it_is_sent_and_gives_the_rest_back_at_a_stop(launcher, screens,
                                                                                                    monkeypatch):
    resent: list[str] = []
    still_held_while_sent: list[bool] = []
    published: list[str] = []
    monkeypatch.setattr(fm.jsonl_event_broadcaster, "publish", lambda _sid, event, pos=None: published.append(event["send_id"]))

    async def fake_send(_sid, payload, _key=None, **kwargs):
        resent.append(payload["text"])
        still_held_while_sent.append(fm.still_held(kwargs["hold_id"]))
        if len(resent) == 2:
            _stop()                         # the stop comes while the second message is being sent again
            return {"ok": False, "reason": "launch_failed"}      # and the pane is not typed into
        return {"ok": True}
    monkeypatch.setattr(routes, "pty_send", fake_send)
    input_ready.mark_starting(SID)

    async def scenario():
        ids = [fm.hold_while_launching(SID, text, send_id)["hold_id"]
               for text, send_id in (("one", "g-1"), ("two", "g-2"), ("three", "g-3"))]
        monkeypatch.setattr(input_ready, "LAUNCH_GIVE_UP_SEC", 0.0)
        await asyncio.gather(*fm._typers.values())
        return ids
    ids = _run(scenario())
    assert resent == ["one", "two"] and still_held_while_sent == [False, False]   # handed to the typing while it is sent
    # the one typed is gone; the one the stop kept from being typed and the one after it are given back, and told once
    assert [fm.still_held(hold_id) for hold_id in ids] == [False, True, True]
    assert _told(screens[0]) == ["g-3", END] and published == ["g-2"]


def test_s2_a_message_handed_to_the_typing_by_a_launch_given_up_is_not_called_undelivered_at_a_stop(launcher, screens,
                                                                                                    monkeypatch):
    handed: list[str] = []

    async def typing_the_stop_comes_in(_sid, payload, _key=None, **kwargs):
        handed.append(kwargs["hold_id"])
        _stop()                             # the keys went in, and the stop is signalled before the answer comes back
        return {"ok": True}
    monkeypatch.setattr(routes, "pty_send", typing_the_stop_comes_in)
    input_ready.mark_starting(SID)

    async def scenario():
        sent = fm.hold_while_launching(SID, "one", "s2-given-up")["hold_id"]
        monkeypatch.setattr(input_ready, "LAUNCH_GIVE_UP_SEC", 0.0)
        await asyncio.gather(*fm._typers.values())
        return sent
    sent = _run(scenario())
    assert handed == [sent]
    assert _told(screens[0]) == [END]        # no `send_failed`: the text may have arrived, and a second send would be two
    assert not fm.still_held(sent)           # its sender is told it may have arrived


def test_s2_a_message_the_launch_given_up_is_sending_is_not_still_held_for_its_sender(launcher, monkeypatch):
    seen: list[bool] = []

    async def in_flight(_sid, payload, _key=None, **kwargs):
        seen.append(fm.still_held(kwargs["hold_id"]))
        return {"ok": True}
    monkeypatch.setattr(routes, "pty_send", in_flight)
    input_ready.mark_starting(SID)

    async def scenario():
        fm.hold_while_launching(SID, "one", "s2-flag")
        monkeypatch.setattr(input_ready, "LAUNCH_GIVE_UP_SEC", 0.0)
        await asyncio.gather(*fm._typers.values())
    _run(scenario())
    assert seen == [False]


def test_a_message_sent_again_after_a_launch_given_up_keeps_its_place_and_is_not_held_twice(launcher):
    input_ready.mark_starting(SID)

    async def scenario():
        first = fm.hold_while_launching(SID, "one", "again-1")["hold_id"]
        fm.hold_while_launching(SID, "two", "again-2")
        # the first message is sent again after the launch was given up: it launches anew and is held under its id
        assert fm._hold(SID, fm._Held("one", "again-1", None, first)) == first
        assert fm.hold_while_launching(SID, "one", "again-1", hold_id=first)["hold_id"] == first
        queue = [(item.text, item.hold_id) for item in fm._held[SID]]
        input_ready.mark_ready(SID)
        await asyncio.gather(*fm._typers.values())
        return first, queue
    first, queue = _run(scenario())
    assert [text for text, _ in queue] == ["one", "two"] and queue[0][1] == first


# --- main.py gives the held messages back before the streams end ----------------------------------------------------------------

def test_the_stop_signal_of_the_app_gives_back_the_held_messages_before_the_streams_end():
    """The last one wrapped runs first (`stop_signal.on_stop_signal`), so `give_back_held` is wrapped after `end_streams`."""
    text = Path(main.__file__).read_text(encoding="utf-8")
    wrapped = [text.index(f"on_stop_signal({name})") for name in ("unified_stream_routes.end_streams", "give_back_held")]
    assert wrapped == sorted(wrapped)
