"""The window of messages cut from a tab's chained records (backend/jsonl/message_window.py), and the replay that
reads it.

Held here:
1. A window is the latest messages counted as the screen draws them, whole rows only, across conversations.
2. Reading back window by window reaches the first message of the oldest conversation kept, with no row left out or
   given twice.
3. Where each conversation starts is told without reading it through.
4. A screen that was closed for long is sent the latest window only, with the mark that its position was not reached.
"""
import json

import backend.routes.unified_stream as us
from backend.jsonl import chain, history, message_window

SID = "ses_window"


def _user(uuid: str) -> dict:
    return {"type": "user", "uuid": uuid, "message": {"content": uuid}}


def _reply(name: str) -> list[dict]:
    """One reply as a record holds it: two rows of one message, then the result of its tool."""
    def row(part: str, block: dict) -> dict:
        return {"type": "assistant", "uuid": f"{name}-{part}",
                "message": {"id": name, "content": [block], "stop_reason": "tool_use"}}
    return [
        row("text", {"type": "text", "text": f"doing {name}"}),
        row("tool", {"type": "tool_use", "id": f"{name}-t", "name": "Bash", "input": {"command": "ls"}}),
        {"type": "user", "uuid": f"{name}-result",
         "message": {"content": [{"type": "tool_result", "tool_use_id": f"{name}-t", "content": "ok"}]}},
        {"type": "mode", "mode": "normal"},
    ]


def _write(path, rows) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _conversations(tmp_path, *names: str, messages: int = 4):
    """A tab that went through one conversation per name, each of `messages` user messages `<name>0`…. All but the
    last are ended. Returns the current record."""
    path = None
    for name in names:
        if path is not None:
            history.record_end(SID, path.stem, str(path))
        path = tmp_path / f"{name}.jsonl"
        _write(path, [_user(f"{name}{i}") for i in range(messages)])
    return path


def _window(current, count: int, *, before: int | None = None, max_rows: int = 3000):
    return message_window.read_window(chain.segments(SID, current), message_count=count, max_rows=max_rows,
                                      before=before)


def _drawn(window) -> list[str]:
    """The names of the messages of a window, one per message, oldest first."""
    names = [event["uuid"] for row in window.rows for event in row.events
             if event["type"] in ("user_message", "assistant")]
    return list(dict.fromkeys(names))


def _event_types(window) -> list[str]:
    return [event["type"] for row in window.rows for event in row.events]


# --- the latest window ---

def test_a_reply_of_many_rows_counts_as_one_message(tmp_path):
    current = tmp_path / "c.jsonl"
    _write(current, [row for name in ("m1", "m2", "m3") for row in _reply(name)])
    window = _window(current, 2)
    assert _drawn(window) == ["m2", "m3"]
    assert window.whole is False
    assert window.end == current.stat().st_size


def test_a_window_starts_at_the_first_row_of_its_oldest_message(tmp_path):
    """The result of an older message's tool stays with that message, in the window before."""
    current = tmp_path / "c.jsonl"
    _write(current, [row for name in ("m1", "m2") for row in _reply(name)])
    latest = _window(current, 1)
    first_of_m2 = sum(len(line) + 1 for line in current.read_bytes().split(b"\n")[:4])
    assert latest.start == first_of_m2
    older = _window(current, 1, before=latest.rows[0].end)
    assert _drawn(older) == ["m1"] and "user" in _event_types(older)


def test_the_window_runs_across_conversations(tmp_path):
    current = _conversations(tmp_path, "a", "b", messages=3)
    assert _drawn(_window(current, 4)) == ["a2", "b0", "b1", "b2"]


def test_a_window_that_holds_everything_is_whole(tmp_path):
    current = _conversations(tmp_path, "a", "b", messages=2)
    window = _window(current, 100)
    assert _drawn(window) == ["a0", "a1", "b0", "b1"]
    assert window.whole is True and window.start == 0 and window.reaches(0)


def test_the_row_limit_applies_once_the_window_holds_a_message(tmp_path):
    current = tmp_path / "c.jsonl"
    _write(current, [_user("u1"), _user("u2")] + [{"type": "mode", "mode": "normal"}] * 20)
    window = _window(current, 100, max_rows=5)
    assert _drawn(window) == ["u2"]
    assert window.whole is False


def test_a_row_being_written_is_left_for_later(tmp_path):
    current = tmp_path / "c.jsonl"
    _write(current, [_user("u1")])
    end = current.stat().st_size
    with current.open("a", encoding="utf-8") as record:
        record.write('{"type": "user"')
    assert _window(current, 5).end == end


def test_without_any_record_nothing_is_left_out():
    window = message_window.read_window([], message_count=5, max_rows=5)
    assert (window.rows, window.start, window.end, window.whole) == ([], 0, 0, True)
    assert window.reaches(10)


# --- reading back ---

def test_reading_back_reaches_the_first_message_of_the_oldest_conversation_kept(tmp_path):
    """Four rollovers keep the three latest ended conversations: reading back ends at the first message of the
    oldest of them, every message once."""
    current = _conversations(tmp_path, "a", "b", "c", "d", "e", messages=7)
    window = _window(current, 5)
    seen = _drawn(window)
    positions = [row.end for row in window.rows]
    while window.rows:
        window = _window(current, 5, before=window.rows[0].end)
        seen = _drawn(window) + seen
        positions = [row.end for row in window.rows] + positions
    assert seen == [f"{name}{i}" for name in "bcde" for i in range(7)]
    assert positions == sorted(set(positions)) and len(positions) == 28


# --- where the conversations start ---

def test_each_following_conversation_is_told_by_its_first_message(tmp_path):
    current = _conversations(tmp_path, "a", "b", "c", messages=2)
    segments = chain.segments(SID, current)
    starts = message_window.conversation_starts(segments)
    window = _window(current, 100)
    first_rows = {event["uuid"]: row.end for row in window.rows for event in row.events}
    assert [position for position, _ended in starts] == [first_rows["b0"], first_rows["c0"]]
    assert [ended for _position, ended in starts] == [segments[0].ended_at, segments[1].ended_at]
    assert all(isinstance(ended, int) for _position, ended in starts)
    assert message_window.first_message_position(segments[0]) == first_rows["a0"]


def test_rows_that_draw_nothing_are_passed_over_for_the_first_message(tmp_path):
    previous = _conversations(tmp_path, "a")
    history.record_end(SID, "a", str(previous))
    current = tmp_path / "b.jsonl"
    _write(current, [{"type": "mode", "mode": "normal"}])
    assert message_window.conversation_starts(chain.segments(SID, current)) == []
    _write(current, [{"type": "mode", "mode": "normal"}, _user("b0")])
    assert [position for position, _ended in message_window.conversation_starts(chain.segments(SID, current))] == [
        previous.stat().st_size + current.stat().st_size]


# --- the replay of the stream ---

def _replayed(frames) -> list[str]:
    return [frame["ev"]["text"] for frame in frames if frame["ev"].get("type") == "user_message"]


def _marks(frames) -> list[dict]:
    return [frame for frame in frames if frame["ev"].get("type") == "history_refetch"]


def _replay(monkeypatch, current, start):
    monkeypatch.setattr("backend.jsonl.routes.jsonl_path_for_session", lambda sid: current)
    monkeypatch.setattr(us, "HISTORY_WINDOW_MESSAGES", 4)
    return us._replay_frames(SID, start)


def test_a_replay_from_inside_the_window_sends_what_is_behind_it(isolated_state, tmp_path, monkeypatch):
    current = _conversations(tmp_path, "a", "b", messages=3)
    start = _window(current, 100).rows[3].end  # b0 is drawn
    frames = _replay(monkeypatch, current, start)
    assert _replayed(frames) == ["b1", "b2"] and _marks(frames) == []


def test_a_replay_from_before_the_window_sends_the_window_behind_one_mark(isolated_state, tmp_path, monkeypatch):
    current = _conversations(tmp_path, "a", "b", messages=300)
    frames = _replay(monkeypatch, current, _window(current, 1000).rows[10].end)
    assert frames[0]["ev"] == {"type": "history_refetch", "sid": SID, "corr_id": frames[0]["ev"]["corr_id"]}
    assert frames[0]["ch"] == "jsonl" and frames[0]["pos"] is None
    assert len(_marks(frames)) == 1
    assert _replayed(frames) == ["b296", "b297", "b298", "b299"]


def test_a_replay_without_a_position_carries_no_mark(isolated_state, tmp_path, monkeypatch):
    current = _conversations(tmp_path, "a", "b", messages=300)
    frames = _replay(monkeypatch, current, None)
    assert len(_replayed(frames)) == 4 and _marks(frames) == []


def test_a_replay_from_past_the_end_sends_the_window(isolated_state, tmp_path, monkeypatch):
    current = _conversations(tmp_path, "a", "b", messages=3)
    frames = _replay(monkeypatch, current, 10 ** 9)
    assert len(_replayed(frames)) == 4 and _marks(frames) == []


# --- the history GET across conversations ---

def test_the_history_tells_the_rollovers_of_the_kept_conversations(isolated_state, tmp_path, monkeypatch):
    import backend.jsonl.routes as jr

    current = _conversations(tmp_path, "a", "b", "c", "d", "e", messages=60)
    monkeypatch.setattr(jr, "_latest_jsonl", lambda sid: current)
    data = jr.get_chat_history(SID, None, None, None, None)
    assert len(data["rollovers"]) == 3  # b → c, c → d, d → e; b's own start is out of the chain
    assert [event["text"] for event in data["events"]][0] == "d20"
    assert sum(1 for rollover in data["rollovers"] if rollover["pos"] < data["positions"][0]) == 2
    assert data["oldest"] < data["rollovers"][0]["pos"]
