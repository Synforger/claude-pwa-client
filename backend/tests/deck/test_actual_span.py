"""The stretches a row's actuals are counted from and the hours of work a conversation shows."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.event import Event
from backend.deck.rules.actual_span import StartPoint, WorkSpan, start_points, work_spans, worked_hours
from backend.deck.vocabulary import EventKind, WriterKind

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


def point(minutes: int, item_id: int, session: str = "s1", tab: str = "tab-a") -> StartPoint:
    return StartPoint(at(minutes), item_id, tab, session)


def spans(starts, item_id: int, done_minutes: int) -> list[tuple[str, int, int]]:
    return [(span.session, int((span.start - T0).total_seconds() // 60), int((span.end - T0).total_seconds() // 60))
            for span in work_spans(starts, item_id, at(done_minutes))]


def test_the_started_lines_with_a_conversation_and_a_time_are_the_start_points_in_time_order() -> None:
    def line(item_id: int, minutes: int, payload: dict, kind=EventKind.STARTED) -> Event:
        return Event(1, item_id, at(minutes).isoformat(), WriterKind.TAB, "tab-a", kind, payload)

    found = start_points([line(2, 30, {"session_id": "s2"}), line(1, 5, {"session_id": "s1"}), line(1, 6, {}),
                          line(1, 7, {"session_id": "  "}), line(1, 8, {"session_id": "s1"}, EventKind.STATE_CHANGED),
                          Event(9, 3, "not a time", WriterKind.TAB, "tab-a", EventKind.STARTED, {"session_id": "s3"})])
    assert found == [StartPoint(at(5), 1, "tab-a", "s1"), StartPoint(at(30), 2, "tab-a", "s2")]


def test_one_row_in_one_conversation_is_counted_from_its_start_to_its_done() -> None:
    assert spans([point(0, 1)], 1, 50) == [("s1", 0, 50)]


def test_a_second_row_taken_up_in_the_same_conversation_cuts_the_first_where_it_started_and_the_stretches_do_not_overlap() -> None:
    starts = [point(0, 1), point(20, 2)]
    assert spans(starts, 1, 50) == [("s1", 0, 20)]
    assert spans(starts, 2, 60) == [("s1", 20, 60)]


def test_a_row_taken_up_in_another_conversation_does_not_cut_a_row_of_this_one_but_a_take_over_of_the_same_row_does() -> None:
    assert spans([point(0, 1, "s1"), point(10, 2, "s2")], 1, 50) == [("s1", 0, 50)]
    taken_over = [point(0, 1, "s1"), point(30, 1, "s2", "tab-b")]
    assert spans(taken_over, 1, 50) == [("s1", 0, 30), ("s2", 30, 50)]


def test_a_row_taken_up_again_in_the_same_conversation_is_counted_in_both_stretches_and_a_start_after_the_done_is_left_out() -> None:
    starts = [point(0, 1), point(10, 2), point(25, 1), point(70, 3)]
    assert spans(starts, 1, 40) == [("s1", 0, 10), ("s1", 25, 40)]
    assert spans([point(60, 1)], 1, 40) == []
    assert spans([point(0, 2)], 1, 40) == []


def test_the_hours_are_the_time_between_the_answers_with_a_long_gap_counted_for_ten_minutes() -> None:
    span = WorkSpan("tab-a", "s1", at(0), at(120))
    assert worked_hours([at(3), at(6), at(9)], span) == 9 / 60
    assert worked_hours([at(3), at(60)], span) == (3 + 10) / 60
    assert worked_hours([at(100)], span) == 10 / 60
    assert worked_hours([], span) == 0.0


def test_only_the_answers_inside_the_stretch_are_counted_and_their_order_does_not_matter() -> None:
    span = WorkSpan("tab-a", "s1", at(10), at(30))
    assert worked_hours([at(-5), at(15), at(12), at(30), at(31)], span) == (2 + 3) / 60
