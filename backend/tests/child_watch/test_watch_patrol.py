"""The child watch patrol tells a parent tab once when a child stopped without reporting (`child_watch/watch_patrol.py`).
The memo, the conversation record and the stop's samples are real files; what is read of the process table, and the
message sent, are replaced."""
from __future__ import annotations

import json
import logging
import time
from types import SimpleNamespace

import pytest

import backend.account_hold.hold_mail as hold_mail
import backend.child_watch.watch_patrol as patrol
import backend.child_watch.child_work as child_work
import backend.child_watch.watch_sensors as sensors
from backend._common import state as state_mod
from backend._common.state import SleepMark, register_session
from backend.account_fallback.fallback_sensors import TabBreak
from backend.child_watch.watch_envelope import child_stopped_envelope
from backend.child_watch.watch_judgement import IDLE, LIMIT
from backend.sleep.sleep_sensors import record_facts_of
from backend.tests.async_run import run, run_and_settle
from backend.tests.child_watch.samples import answer_row
from backend.tests.limit_samples import iso, limit_notice_row, limit_reset_rows, message_row, stopped_mid_turn

REAL_KEEP_AND_DELIVER = hold_mail.keep_and_deliver


def _last_row_time(env) -> float:
    return record_facts_of(env.record).last_row_at


def _append(env, *rows: dict) -> None:
    with env.record.open("a") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def test_a_child_at_a_break_is_not_told_about_on_the_first_look_but_on_the_second(env):
    assert run(patrol.tick()) == [] and env.sent == []
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_stopped_envelope(env.child.id, "Build the parser", IDLE))]


def test_a_child_that_was_not_at_a_break_between_two_looks_starts_counting_again(env):
    run(patrol.tick())
    env.blocked_by = ("turn_open",)                                      # it is answering at the second look
    assert run(patrol.tick()) == []
    env.blocked_by = ()
    assert run(patrol.tick()) == [] and env.sent == []                   # first look of a new run
    assert run(patrol.tick()) == [env.child.id]


@pytest.mark.parametrize("reason", ["processes_running", "awaiting_tool_result", "wakeup_scheduled", "cron_scheduled",
                                    "turn_open", "voice_call", "rolling_over", "claude_not_running"])
def test_a_child_with_something_going_on_is_never_told_about(env, reason):
    env.blocked_by = (reason,)
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_stop_is_told_once_however_often_the_patrol_looks(env):
    for _ in range(5):
        run(patrol.tick())
    assert len(env.sent) == 1 and env.child.stop_told_at == _last_row_time(env)


def test_a_stop_is_told_once_across_a_restart_of_the_backend(env, monkeypatch):
    run(patrol.tick())
    run(patrol.tick())
    assert state_mod.SESSION_META_PATH.is_file()
    state_mod.sessions_meta.clear()
    state_mod.sessions_meta.update(state_mod._load_sessions_meta())           # what a restart reads back
    monkeypatch.setattr(patrol, "_seen_at_break", {})
    assert state_mod.sessions_meta[env.child.id].stop_told_at == _last_row_time(env)
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and len(env.sent) == 1


def test_a_child_that_works_on_and_stops_again_is_told_about_again(env):
    run(patrol.tick())
    run(patrol.tick())
    _append(env, message_row("u2", "a1", "user", "go on", iso(env.now - 300)), answer_row("a2", "u2", env.now - 200))
    assert run(patrol.tick()) == [] and run(patrol.tick()) == [env.child.id]
    assert len(env.sent) == 2 and env.child.stop_told_at == _last_row_time(env)


def test_a_usage_limit_stop_is_told_with_the_reason_limit(env):
    _append(env, *stopped_mid_turn(iso(env.now - 300))[1:])
    run(patrol.tick())
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_stopped_envelope(env.child.id, "Build the parser", LIMIT))]


def test_a_limit_notice_alone_is_told_with_the_reason_limit(env):
    _append(env, limit_notice_row("n1", "a1", iso(env.now - 300)))
    run(patrol.tick())
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent[0][1] == child_stopped_envelope(env.child.id, "Build the parser", LIMIT)


def test_a_continuation_still_owed_after_the_stop_was_answered_is_told_with_the_reason_limit(env):
    """An answer to a background notification ends the stop, but the continuation Claude Code booked stays owed."""
    notification = {"type": "user", "uuid": "t1", "parentUuid": "n1", "timestamp": iso(env.now - 200),
                    "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>x</task-notification>"}}
    _append(env, limit_notice_row("n1", "a1", iso(env.now - 300)), notification, answer_row("a2", "t1", env.now - 100))
    assert record_facts_of(env.record).limit_stop is None
    run(patrol.tick())
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent[0][1] == child_stopped_envelope(env.child.id, "Build the parser", LIMIT)


def test_a_continuation_settled_by_the_reset_leaves_a_plain_idle_stop(env):
    _append(env, limit_notice_row("n1", "a1", iso(env.now - 300)), *limit_reset_rows("n1", iso(env.now - 200)),
            answer_row("a2", "reset-prompt", env.now - 100))
    run(patrol.tick())
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent[0][1] == child_stopped_envelope(env.child.id, "Build the parser", IDLE)


@pytest.mark.parametrize("memo_state", ["完了", "詰まり"])
def test_a_child_that_reported_is_not_told_about(env, memo_state):
    env.memo.write_text(f"# T\n\n- 状態: {memo_state}\n", encoding="utf-8")
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_child_without_a_memo_is_not_told_about(env):
    env.memo.unlink()
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_memo_in_the_parents_tier_folder_counts_like_one_in_the_childs(env, monkeypatch):
    """`tabs new` writes the memo where the parent's tier is, and the child may have started in another."""
    seen = []

    def _tier_folder(tab_id):
        seen.append(tab_id)
        return env.memo.parents[2] if tab_id == env.parent.id else env.memo.parents[2] / "elsewhere"
    monkeypatch.setattr(child_work, "tier_folder", _tier_folder)
    run(patrol.tick())
    assert run(patrol.tick()) == [env.child.id] and seen[:2] == [env.child.id, env.parent.id]


def test_a_sleeping_child_is_not_told_about(env):
    env.child.sleep = SleepMark(claude_sid="child", record=str(env.record), slept_at=int(env.now - 300))
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_tab_that_is_not_a_child_is_not_told_about(env):
    env.child.child = False
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_child_whose_parent_is_gone_is_not_told_about(env):
    state_mod.sessions_meta.pop(env.parent.id)
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_child_without_a_row_time_is_not_told_about(env):
    env.record.write_text(json.dumps({"type": "user", "uuid": "u1", "message": {"content": "go"}}) + "\n")
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_a_message_that_did_not_arrive_is_tried_again_at_the_next_look(env):
    env.deliver = False
    run(patrol.tick())
    assert run(patrol.tick()) == [] and env.child.stop_told_at is None
    env.deliver = True
    assert run(patrol.tick()) == [env.child.id] and env.child.stop_told_at == _last_row_time(env)


def test_a_parent_the_other_features_are_working_on_is_left_for_the_next_look(env):
    from backend.accounts.tab_claim import claimed  # noqa: PLC0415
    run(patrol.tick())
    with claimed(env.parent.id):
        assert run(patrol.tick()) == [] and env.sent == [] and env.child.stop_told_at is None
    assert run(patrol.tick()) == [env.child.id]


def test_a_message_is_logged_with_the_child_the_parent_and_the_reason(env, caplog):
    run(patrol.tick())
    with caplog.at_level(logging.INFO):
        run(patrol.tick())
    assert any(r.getMessage() == f"child watch: session={env.child.id} parent={env.parent.id} reason=idle sent=True"
               for r in caplog.records)


def test_a_child_that_left_the_list_is_forgotten(env):
    run(patrol.tick())
    assert env.child.id in patrol._seen_at_break
    state_mod.sessions_meta.pop(env.child.id)
    run(patrol.tick())
    assert patrol._seen_at_break == {}


def test_a_failing_look_does_not_stop_the_loop_after_it(env, monkeypatch, caplog):
    import asyncio  # noqa: PLC0415

    def _boom(_sid):
        raise RuntimeError("boom")
    monkeypatch.setattr(sensors, "read_tab_break", _boom)

    async def _loop():
        task = asyncio.create_task(patrol.watch_loop(0.01))
        await asyncio.sleep(0.1)
        alive = not task.done()
        task.cancel()
        return alive
    with caplog.at_level(logging.ERROR):
        assert run(_loop()) is True
    assert any("watch_loop iteration failed" in r.getMessage() for r in caplog.records)


def _open_window(env, opened_at: float):
    """The child waits at a permission window opened at `opened_at` (= its turn is open, so it is not at a break): the
    record has the call, the hook gave its input and the screen shows the window."""
    from backend.permission_window import window_state
    from backend.permission_window.window_screen import read_screen
    from backend.tests.permission_window import screens
    window_state.fold_row(env.child.id, {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": f"toolu_{opened_at}", "name": "Bash", "input": {"command": "ls"}}]}})
    window_state.open_window(env.child.id, "Bash", {"command": "ls"}, "p1", now=opened_at)
    window_state.note_screen(env.child.id, read_screen(screens.approval("ls")))
    env.blocked_by = ("turn_open", "permission_open")


@pytest.fixture
def window_tabs(monkeypatch):
    from backend.permission_window import window_state
    monkeypatch.setattr(window_state, "_tabs", {})
    monkeypatch.setattr(window_state.jsonl_watcher, "get_jsonl_for", lambda _sid: None)


def test_a_child_at_a_window_for_five_minutes_is_told_about_once(env, window_tabs):
    _open_window(env, env.now - 301)
    assert run(patrol.tick()) == [env.child.id]
    (parent_id, text), = env.sent
    assert parent_id == env.parent.id and 'reason="permission"' in text
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and len(env.sent) == 1


def test_a_child_at_a_window_for_less_than_five_minutes_is_not_told_about(env, window_tabs):
    _open_window(env, env.now - 299)
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and env.sent == []


def test_the_next_window_of_the_same_child_is_a_new_one_to_tell_about(env, window_tabs):
    from backend.permission_window import window_state
    _open_window(env, env.now - 400)
    run(patrol.tick())
    window_state.close_all(env.child.id, "test")
    _open_window(env, env.now - 350)
    assert run(patrol.tick()) == [env.child.id] and len(env.sent) == 2


def test_a_child_that_reported_is_not_watched_at_its_window(env, window_tabs):
    env.memo.write_text(f"# t\n\n- 親のタブ: {env.parent.id}\n- 状態: 完了\n", encoding="utf-8")
    _open_window(env, env.now - 900)
    assert run(patrol.tick()) == [] and env.sent == []


def test_the_notice_for_a_parent_that_sleeps_with_no_account_clear_is_kept_in_its_queue_and_the_stop_is_told_once(
        env, monkeypatch):
    from backend.account_hold import hold_resume
    monkeypatch.setattr(hold_mail, "keep_and_deliver", REAL_KEEP_AND_DELIVER)       # the real queue, not the fixture's
    monkeypatch.setattr(hold_mail, "no_account_clear", lambda sid: sid == env.parent.id)
    monkeypatch.setattr(hold_mail, "tab_kind", lambda sid: "a sleeping tab")
    monkeypatch.setattr(hold_mail, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(hold_resume, "no_account_clear", lambda sid: sid == env.parent.id)
    assert run_and_settle(patrol.tell_parent(env.child, 123.0, IDLE)) is True      # the hand-over it starts ends with it
    assert len(env.parent.kept_messages) == 1 and "<child-stopped" in env.parent.kept_messages[0]
    assert env.child.stop_told_at == 123.0 and env.sent == []
    assert run(patrol.tell_parent(env.child, 123.0, IDLE)) is False
