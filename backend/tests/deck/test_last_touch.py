"""What the operator last said, read from the lines of a record: a line is theirs when a human wrote it or a tab wrote it on their words, its words are the
words a tab carried, else the sentence written with a decision, else their answer; a line with no words is no touch, and the newest of the records given wins."""
from __future__ import annotations

from backend.deck.event import Event
from backend.deck.rules.last_touch import last_touch
from backend.deck.vocabulary import EventKind, WriterKind


def line(at: str, kind: EventKind, writer: WriterKind, **payload) -> Event:
    return Event(1, 1, f"2026-12-{at}:00+09:00", writer, "operator" if writer is WriterKind.HUMAN else "tab-alpha", kind, payload)


def test_a_record_with_no_line_of_the_operators_has_no_touch() -> None:
    assert last_touch() is None
    assert last_touch([]) is None
    assert last_touch([line("10T09:00", EventKind.CREATED, WriterKind.TAB, title="x"), line("11T09:00", EventKind.STATE_CHANGED, WriterKind.HUMAN, to="done")]) is None


def test_the_words_a_tab_carried_a_decision_sentence_and_an_answer_are_each_a_touch() -> None:
    carried = line("10T09:00", EventKind.ASSIGNEE_CHANGED, WriterKind.TAB, assignee={"from": "a", "to": "b"}, operator_said=" put it on beta ")
    assert last_touch([carried]) == {"at": "2026-12-10T09:00:00+09:00", "words": "put it on beta"}
    noted = line("11T09:00", EventKind.NOTED, WriterKind.HUMAN, decision="passed", note="yes, but small")
    assert last_touch([carried, noted])["words"] == "yes, but small"
    answered = line("12T09:00", EventKind.ANSWERED, WriterKind.HUMAN, answer={"from": None, "to": "A, please"})
    assert last_touch([carried, noted, answered]) == {"at": "2026-12-12T09:00:00+09:00", "words": "A, please"}


def test_a_tab_that_wrote_an_answer_on_their_words_is_read_by_the_words_and_not_by_its_own_sentence() -> None:
    answered = line("12T09:00", EventKind.ANSWERED, WriterKind.TAB, answer={"from": None, "to": "tab's paraphrase"}, operator_said="the operator's own words")
    assert last_touch([answered])["words"] == "the operator's own words"
    assert last_touch([line("12T09:00", EventKind.ANSWERED, WriterKind.TAB, answer={"from": None, "to": "tab's paraphrase"})]) is None


def test_the_newest_line_of_all_the_records_wins_and_an_empty_sentence_is_no_touch() -> None:
    mine = [line("10T09:00", EventKind.ANSWERED, WriterKind.HUMAN, answer={"to": "old"}), line("13T09:00", EventKind.NOTED, WriterKind.HUMAN, note="  ")]
    above = [line("11T09:00", EventKind.ANSWERED, WriterKind.HUMAN, answer={"to": "newer"})]
    assert last_touch(mine, above)["words"] == "newer"
