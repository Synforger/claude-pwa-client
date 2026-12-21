"""The timeline of a page: what was done, decided and answered, newest first."""
from __future__ import annotations

from backend.deck.event import Event
from backend.deck.rules.timeline_entries import TimelineKind, proof_parts, timeline_of
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import project, task


def line(event_id: int, item_id: int, at: str, kind: EventKind, **payload) -> Event:
    return Event(event_id, item_id, at, WriterKind.TAB, "tab-alpha", kind, payload)


def test_the_first_paragraph_of_a_proof_is_the_line_and_the_lines_after_the_blank_one_are_the_references() -> None:
    assert proof_parts("It is live.\nOn the screen.\n\nPR #518\n  d5cb6281 \n\n") == ("It is live.\nOn the screen.", ("PR #518", "d5cb6281"))
    assert proof_parts("\n\nOnly one paragraph PR #5") == ("Only one paragraph PR #5", ())
    assert proof_parts(None) == ("", ()) and proof_parts("  \n ") == ("", ())


def test_a_done_row_is_put_at_the_time_the_record_moved_it_into_done_and_newest_first() -> None:
    rows = [task(id=3, state=State.DONE, done_evidence="Shipped.\n\nPR #1", updated_at="2026-12-21T09:00:00+00:00"),
            task(id=4, state=State.DONE, done_evidence="Fixed.", updated_at="2026-12-21T09:30:00+00:00"), task(id=5, state=State.TODO)]
    found = timeline_of(rows, [], {3: "2026-12-20T12:00:00+00:00", 4: "2026-12-21T09:10:00+00:00"})
    assert [(entry.item_id, entry.kind, entry.line, entry.refs) for entry in found] == [
        (4, TimelineKind.DONE, "Fixed.", ()), (3, TimelineKind.DONE, "Shipped.", ("PR #1",))]


def test_a_done_row_the_record_never_moved_is_put_at_the_time_it_was_last_written() -> None:
    found = timeline_of([task(id=3, state=State.DONE, updated_at="2026-12-19T01:00:00+00:00")], [], {})
    assert [(entry.at.isoformat(), entry.line) for entry in found] == [("2026-12-19T01:00:00+00:00", "")]


def test_a_decision_in_the_work_done_is_an_entry_and_a_note_with_none_is_not() -> None:
    rows = [project(id=2), task(id=3)]
    events = [line(1, 3, "2026-12-20T01:00:00+00:00", EventKind.LOGGED, what="Tried", decided="Use the table"),
              line(2, 3, "2026-12-20T02:00:00+00:00", EventKind.LOGGED, what="Only a note"),
              line(3, 9, "2026-12-20T03:00:00+00:00", EventKind.LOGGED, what="Not in the scope", decided="Ignored")]
    found = timeline_of(rows, events, {})
    assert [(entry.kind, entry.item_id, entry.title, entry.line) for entry in found] == [(TimelineKind.DECIDED, 3, "task", "Use the table")]


def test_an_answer_of_the_operator_is_an_entry_and_an_answer_taken_back_is_not() -> None:
    rows = [task(id=3)]
    events = [line(1, 3, "2026-12-20T01:00:00+00:00", EventKind.ANSWERED, answer={"from": None, "to": "Go with A\n\nbecause it is smaller"}),
              line(2, 3, "2026-12-20T02:00:00+00:00", EventKind.ANSWERED, answer={"from": "Go with A", "to": None}),
              line(3, 3, "2026-12-20T03:00:00+00:00", EventKind.STATE_CHANGED, to="doing")]
    found = timeline_of(rows, events, {})
    assert [(entry.kind, entry.line, entry.refs) for entry in found] == [(TimelineKind.ANSWERED, "Go with A", ())]
