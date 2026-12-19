"""The messages kept for a tab (`hold_mail.keep_and_deliver`, `hold_resume.deliver_kept`): a new message goes after the
ones kept before it whether or not an account is clear, the queue is typed by one hand per tab in the order it came, the
sender's tab and the time it was kept stay with each message, a first message that nothing takes for half an hour is
taken off and its sender told, and a restart reads the queue back. The pieces the hold reads are the fixture's
(`conftest.py`): `env.tab` is on `personal`, whose line is 70 % of the 7 days."""
from __future__ import annotations

import asyncio
import json
import logging

import pytest

from backend._common import state as state_mod
from backend._common.kept_head_mark import KeptHeadMark, text_sha
from backend.account_hold import hold_mail, hold_resume, kept_queue
from backend.account_hold import hold_patrol as patrol
from backend.child_watch.watch_envelope import child_stopped_envelope
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING, agent_envelope
from backend.routes import window_hold_wiring
from backend.terminal.receipt import Stage
from backend.tests.account_hold.conftest import usage_row
from backend.tests.async_run import run, run_and_settle

CLEAR = [usage_row(seven=10)]
AT_LINE = [usage_row(seven=90)]


@pytest.fixture
def kept(env, monkeypatch):
    """`env.tab` asleep-looking for the hold (a tab with no claude), `env.told` the notices to senders."""
    env.unstarted.add(env.tab.id)
    env.told = []
    env.rows = CLEAR
    monkeypatch.setattr(hold_mail, "read_all_rate_limits_tail", lambda: env.rows)
    monkeypatch.setattr(hold_mail, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(hold_resume, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(hold_mail, "tab_kind", lambda _sid: "a tab with no claude")

    async def tell(sender, receiver, text, reason):
        env.told.append((sender, receiver, text, reason))
    monkeypatch.setattr(window_hold_wiring, "tell_sender", tell)
    hold_resume._failures.clear()
    hold_resume._unconfirmed.clear()
    return env


def _keep(env, text, sender=None):
    return run_and_settle(hold_mail.keep_and_deliver(env.tab.id, text, sender))


def test_a_message_kept_while_no_account_is_clear_stays_and_says_kept(kept, caplog):
    kept.rows = AT_LINE
    caplog.set_level(logging.INFO, logger=hold_mail.logger.name)
    assert _keep(kept, "first", "ses_sender") == {"ok": True, "kept": True}
    assert kept.tab.kept_messages == ["first"] and kept.tab.kept_senders == ["ses_sender"] and kept.sent == []
    assert "account hold: kept a message for a tab with no claude session=" in caplog.text


def test_a_message_that_comes_after_kept_ones_goes_behind_them_once_an_account_is_clear_and_says_queued(kept):
    kept.rows = AT_LINE
    _keep(kept, "first")
    kept.rows = CLEAR
    assert _keep(kept, "second") == {"ok": True, "queued": True}
    assert [text for _sid, text in kept.sent] == ["first", "second"] and kept.tab.kept_messages == []


def test_a_message_to_a_tab_with_a_queue_goes_behind_it_though_the_tab_is_awake(kept):
    kept.unstarted.clear()
    kept.tab.kept_messages = ["older"]
    assert hold_mail.must_keep(kept.tab.id) and not hold_mail.no_account_clear(kept.tab.id)
    kept.tab.kept_messages = []
    assert not hold_mail.must_keep(kept.tab.id)


def test_a_kept_message_is_typed_so_that_a_window_keeps_it_and_names_its_sender(kept):
    kept.rows = AT_LINE
    _keep(kept, "first", "ses_sender")
    kept.rows = CLEAR
    run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.sent_how == [{"hold": True, "sender": "ses_sender"}]


def test_the_queue_is_typed_by_one_hand_at_a_time_in_the_order_it_came(kept, monkeypatch):
    kept.rows = AT_LINE
    for text in ("first", "second", "third"):
        _keep(kept, text)
    kept.rows = CLEAR

    async def slow_send(session_id, text, **_kwargs):
        assert hold_resume.lock_of(session_id).locked()
        await asyncio.sleep(0.01)
        kept.sent.append((session_id, text))
        return hold_resume.Stage.DELIVERED
    monkeypatch.setattr(hold_resume, "send_to_tab", slow_send)

    async def two_hands():
        return await asyncio.gather(hold_resume.deliver_kept(kept.tab.id), hold_resume.deliver_kept(kept.tab.id))
    assert sorted(run(two_hands())) == [0, 3]
    assert [text for _sid, text in kept.sent] == ["first", "second", "third"]


def test_the_patrol_leaves_a_tab_whose_queue_is_being_handed_over_and_drops_the_locks_of_tabs_that_are_gone(kept):
    kept.tab.kept_messages = ["first"]
    kept.rows = CLEAR

    async def look():
        async with hold_resume.lock_of(kept.tab.id):
            hold_resume.lock_of("ses_gone")
            return await hold_resume.hand_over_kept()
    assert run(look()) == [] and kept.sent == [] and "ses_gone" not in hold_resume._locks
    assert run(hold_resume.hand_over_kept()) == [kept.tab.id] and kept.sent == [(kept.tab.id, "first")]


def test_a_failure_of_the_hand_over_task_is_logged_not_lost(kept, monkeypatch, caplog):
    async def broken(_sid):
        raise RuntimeError("boom")
    monkeypatch.setattr(hold_resume, "deliver_kept", broken)
    run(hold_resume._deliver_and_log(kept.tab.id))
    assert "account hold: handing over the kept messages failed" in caplog.text and "boom" in caplog.text


def test_a_first_message_nothing_takes_stays_first_and_is_not_given_up_on_before_half_an_hour(kept, monkeypatch):
    kept.tab.kept_messages, kept.tab.kept_senders = ["first", "second"], ["ses_sender", None]
    kept.tab.kept_times = [1000.0, 1000.0]
    kept.deliver = False
    monkeypatch.setattr(hold_resume.time, "time", lambda: 1000.0 + hold_resume.HEAD_KEPT_MAX_SEC - 1)
    for _ in range(5):
        run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.tab.kept_messages == ["first", "second"] and kept.told == []


def test_a_first_message_that_failed_three_times_and_was_kept_half_an_hour_is_taken_off_and_its_sender_told(
        kept, monkeypatch):
    kept.tab.kept_messages, kept.tab.kept_senders = ["first", "second"], ["ses_sender", None]
    kept.tab.kept_times = [1000.0, 1000.0]
    kept.deliver = False
    monkeypatch.setattr(hold_resume.time, "time", lambda: 1000.0 + hold_resume.HEAD_KEPT_MAX_SEC + 1)
    for _ in range(hold_resume.HEAD_FAILURES_MAX - 1):
        run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.tab.kept_messages == ["first", "second"] and kept.told == []        # two failures are not three
    run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.tab.kept_messages == ["second"] and kept.tab.kept_senders == [None]
    assert kept.told == [("ses_sender", kept.tab.id, "first", window_hold_wiring.KEPT_NOT_TAKEN)]
    kept.deliver = True
    run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.tab.kept_messages == [] and kept.sent[-1] == (kept.tab.id, "second")


def test_a_success_between_failures_starts_the_count_again(kept, monkeypatch):
    kept.tab.kept_messages, kept.tab.kept_times = ["first"], [1000.0]
    monkeypatch.setattr(hold_resume.time, "time", lambda: 1000.0 + hold_resume.HEAD_KEPT_MAX_SEC + 1)
    kept.deliver = False
    run(hold_resume.deliver_kept(kept.tab.id))
    run(hold_resume.deliver_kept(kept.tab.id))
    kept.tab.kept_messages, kept.tab.kept_times = ["other"], [1000.0]               # the head changed
    run(hold_resume.deliver_kept(kept.tab.id))
    assert kept.tab.kept_messages == ["other"] and kept.told == []


def test_what_goes_with_a_kept_message_is_stored_and_a_queue_of_an_older_version_is_read_back(kept):
    kept.rows = AT_LINE
    _keep(kept, "first", "ses_sender")
    stored = kept.tab.to_dict()
    assert stored["kept_senders"] == ["ses_sender"] and len(stored["kept_times"]) == 1
    old = {key: value for key, value in stored.items() if key not in ("kept_senders", "kept_times", "kept_head_typed")}
    assert (state_mod._kept_senders(old), len(state_mod._kept_times(old))) == ([None], 1)
    assert json.loads(json.dumps(stored))["kept_messages"] == ["first"]


def test_the_pieces_of_the_queue_stay_in_step_when_a_queue_was_set_without_them(kept):
    kept.tab.kept_messages = ["a", "b"]
    kept_queue.append(kept.tab, "c", "ses_x", 5.0)
    assert kept.tab.kept_senders == [None, None, "ses_x"] and kept.tab.kept_times[2] == 5.0
    kept_queue.pop_head(kept.tab, 6.0)
    assert kept.tab.kept_messages == ["b", "c"] and kept.tab.kept_senders == [None, "ses_x"]


def test_the_patrol_hands_over_a_queue_once_an_account_is_clear(kept):
    kept.rows = AT_LINE
    _keep(kept, "first")
    run(patrol.tick())
    assert kept.sent == []
    kept.rows = CLEAR
    run(patrol.tick())
    assert kept.sent == [(kept.tab.id, "first")] and kept.tab.kept_messages == []


# --- the mark of a typing that may have reached the tab (`kept_head_typed`) ---

HEAD = agent_envelope(AGENT_MESSAGE_OPENING, "tools", "ses_sender", "run the build for the parser")
STAMP_AFTER = "2999-01-01T00:00:00.000Z"


@pytest.fixture
def marked(kept, monkeypatch, tmp_path):
    """One kept message; the tab's record is `marked.record`, `marked.saves` counts the saves, `marked.typings` the calls
    to type with the mark each saw, and `marked.stage` is what the typing answers."""
    record = tmp_path / "conversation.jsonl"
    record.write_text("")
    kept.record, kept.saves, kept.typings, kept.stage = record, [], [], Stage.DELIVERED
    kept.tab.kept_messages, kept.tab.kept_senders, kept.tab.kept_times = [HEAD], ["ses_sender"], [1000.0]
    monkeypatch.setattr(hold_resume, "jsonl_path_for_session", lambda _sid: kept.record)
    monkeypatch.setattr(hold_resume, "save_sessions_meta", lambda: kept.saves.append(kept.tab.kept_head_typed))

    async def typing(session_id, text, **_kwargs):
        kept.typings.append(kept.tab.kept_head_typed)
        if isinstance(kept.stage, BaseException):
            raise kept.stage
        return kept.stage
    monkeypatch.setattr(hold_resume, "send_to_tab", typing)
    return kept


def _typed_row(text: str, stamp: str = STAMP_AFTER) -> str:
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}, "timestamp": stamp}) + "\n"


def test_the_mark_is_written_and_saved_before_the_typing_and_is_gone_once_the_tab_took_it(marked):
    run(hold_resume.deliver_kept(marked.tab.id))
    [seen] = marked.typings
    assert seen is not None and seen.text_sha == text_sha(HEAD) and seen.path == str(marked.record) and seen.pos == 0
    assert seen.at > 0 and marked.saves[0] is seen                          # saved with the mark in it, before the typing
    assert marked.tab.kept_head_typed is None and marked.tab.kept_messages == []


def test_a_typing_that_typed_nothing_takes_the_mark_off_and_one_that_may_have_stays_marked(marked):
    marked.stage = Stage.NOT_TYPED
    run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.tab.kept_head_typed is None and marked.tab.kept_messages == [HEAD]
    marked.stage = Stage.GATED
    run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.tab.kept_head_typed is None
    marked.stage = Stage.MAYBE_TYPED
    run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.tab.kept_head_typed is not None and marked.tab.kept_messages == [HEAD]


def test_a_stop_or_a_cancel_in_the_middle_of_the_typing_leaves_the_mark(marked):
    marked.stage = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.tab.kept_head_typed is not None and marked.tab.kept_messages == [HEAD]


def test_a_typing_that_may_have_arrived_is_not_counted_with_the_tries_that_typed_nothing(marked, monkeypatch):
    # Two looks are fewer than `HEAD_UNCONFIRMED_MAX`: the head stays, whatever its age.
    monkeypatch.setattr(hold_resume.time, "time", lambda: 1000.0 + hold_resume.HEAD_KEPT_MAX_SEC + 1)
    marked.stage = Stage.MAYBE_TYPED
    for _ in range(hold_resume.HEAD_UNCONFIRMED_MAX - 1):
        run(hold_resume.deliver_kept(marked.tab.id))
        marked.record.write_text("")                                         # the row never shows
    assert marked.tab.kept_messages == [HEAD] and marked.told == []


def test_a_head_typed_three_times_with_no_row_is_taken_off_and_its_sender_told_to_check(marked):
    marked.stage = Stage.MAYBE_TYPED
    for _ in range(hold_resume.HEAD_UNCONFIRMED_MAX):
        run(hold_resume.deliver_kept(marked.tab.id))
        marked.record.write_text("")
    assert len(marked.typings) == hold_resume.HEAD_UNCONFIRMED_MAX            # it was never typed a fourth time
    assert marked.tab.kept_messages == [] and marked.tab.kept_head_typed is None
    [(sender, receiver, text, reason)] = marked.told
    assert (sender, receiver, reason) == ("ses_sender", marked.tab.id, window_hold_wiring.KEPT_UNCONFIRMED)
    assert text == HEAD
    notice = window_hold_wiring.not_delivered_envelope("Tab", HEAD, reason)
    assert "may have arrived" in notice and "before sending it again" in notice and "did not arrive" not in notice


def test_a_delivery_in_between_starts_the_count_of_the_next_head_again(marked):
    marked.stage = Stage.MAYBE_TYPED
    run(hold_resume.deliver_kept(marked.tab.id))
    run(hold_resume.deliver_kept(marked.tab.id))
    marked.stage = Stage.DELIVERED
    run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.tab.kept_messages == [] and marked.told == [] and marked.tab.id not in hold_resume._unconfirmed


def test_a_head_marked_by_an_earlier_look_is_not_typed_again_when_the_record_holds_its_words(marked):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(marked.record), pos=0, at=1.0)
    marked.record.write_text(_typed_row(HEAD))
    assert run(hold_resume.deliver_kept(marked.tab.id)) == 1
    assert marked.typings == [] and marked.tab.kept_messages == [] and marked.tab.kept_head_typed is None


def test_a_head_marked_by_an_earlier_look_is_typed_once_more_when_the_record_does_not_hold_it(marked):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(marked.record), pos=0, at=1.0)
    marked.record.write_text(_typed_row(agent_envelope(AGENT_MESSAGE_OPENING, "tools", "ses_sender", "cancel the build")))
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1 and marked.tab.kept_messages == []


def test_a_row_before_the_position_of_the_mark_is_not_the_typing(marked):
    old = _typed_row(HEAD)
    marked.record.write_text(old)
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(marked.record), pos=len(old.encode()),
                                              at=1.0)
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1


def test_a_mark_of_another_message_than_the_head_is_dropped(marked):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha("an older head"), path=str(marked.record), pos=0, at=1.0)
    marked.record.write_text(_typed_row(HEAD))
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1                                          # the row of the head was not taken for it


def test_while_the_record_of_the_tab_is_not_bound_the_check_is_left_and_nothing_is_typed(marked, monkeypatch):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(marked.record), pos=0, at=1.0)
    monkeypatch.setattr(hold_resume, "jsonl_path_for_session", lambda _sid: None)
    assert run(hold_resume.deliver_kept(marked.tab.id)) == 0
    assert marked.typings == [] and marked.tab.kept_messages == [HEAD] and marked.tab.kept_head_typed is not None


def test_a_record_that_stays_unbound_does_not_hold_the_queue_past_the_way_out(marked, monkeypatch):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(marked.record), pos=0, at=1.0)
    monkeypatch.setattr(hold_resume, "jsonl_path_for_session", lambda _sid: None)
    monkeypatch.setattr(hold_resume.time, "time", lambda: 1000.0 + hold_resume.HEAD_KEPT_MAX_SEC + 1)
    for _ in range(hold_resume.HEAD_FAILURES_MAX):
        run(hold_resume.deliver_kept(marked.tab.id))
    assert marked.typings == [] and marked.tab.kept_messages == []
    assert marked.told == [("ses_sender", marked.tab.id, HEAD, window_hold_wiring.KEPT_NOT_TAKEN)]


def test_a_notice_about_another_child_in_the_same_words_is_not_taken_for_the_head(marked):
    mine, other = child_stopped_envelope("ses_a", "A", "idle"), child_stopped_envelope("ses_b", "B", "idle")
    marked.tab.kept_messages, marked.tab.kept_senders, marked.tab.kept_times = [mine], [None], [1000.0]
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(mine), path=str(marked.record), pos=0, at=1.0)
    marked.record.write_text(_typed_row(other))
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1                                          # the other child's notice is not this one
    marked.tab.kept_messages, marked.tab.kept_senders, marked.tab.kept_times = [mine], [None], [1000.0]
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(mine), path=str(marked.record), pos=0, at=1.0)
    marked.record.write_text(_typed_row(mine))
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1 and marked.tab.kept_messages == []


def test_when_the_conversation_was_replaced_only_the_new_record_from_the_time_of_the_mark_counts(marked, tmp_path):
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(tmp_path / "old.jsonl"), pos=999, at=1.0)
    marked.record.write_text(_typed_row(HEAD, "1970-01-01T00:00:00.000Z"))   # before the mark's time
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1                                          # the new conversation is told again
    marked.tab.kept_messages, marked.tab.kept_senders, marked.tab.kept_times = [HEAD], [None], [1000.0]
    marked.tab.kept_head_typed = KeptHeadMark(text_sha=text_sha(HEAD), path=str(tmp_path / "old.jsonl"), pos=999, at=1.0)
    marked.record.write_text(_typed_row(HEAD))
    run(hold_resume.deliver_kept(marked.tab.id))
    assert len(marked.typings) == 1 and marked.tab.kept_messages == []


def test_the_mark_is_stored_and_a_malformed_one_is_read_as_none():
    mark = KeptHeadMark(text_sha="abc", path="/r.jsonl", pos=12, at=5.5)
    assert KeptHeadMark.from_dict(mark.to_dict()) == mark
    assert KeptHeadMark.from_dict({**mark.to_dict(), "path": None}).path is None
    for broken in (None, "x", {}, {**mark.to_dict(), "pos": -1}, {**mark.to_dict(), "at": "now"},
                   {**mark.to_dict(), "text_sha": ""}, {**mark.to_dict(), "pos": True}):
        assert KeptHeadMark.from_dict(broken) is None


# --- the gate: whose account is clear ---

def test_a_pinned_tab_on_its_own_account_has_an_account_clear_whatever_the_line(kept):
    kept.rows = AT_LINE
    kept.tab.account_pinned = True
    assert hold_mail.no_account_clear(kept.tab.id) is False


def test_a_usage_that_is_not_known_leaves_no_account_clear_for_a_tab_with_no_claude(kept):
    kept.rows = []
    assert hold_mail.no_account_clear(kept.tab.id) is True
    kept.rows = CLEAR
    assert hold_mail.no_account_clear(kept.tab.id) is False
