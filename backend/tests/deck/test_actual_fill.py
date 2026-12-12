"""Filling the actuals of a done from the cost records: the head's dollars, the children's dollars and the hours counted from the
conversation that took the row up, a value that was given winning, two rows of one conversation sharing it, and the reasons when
a value cannot be counted (nothing is made up)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.deck.doors import actual_fill
from backend.deck.refused import Refused
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.jsonl import tab_records
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, operator_subtask, subtask, tab, task

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
PRICES = '[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n'
DOLLAR = 100_000  # output tokens that cost 1 dollar at model-x
ALPHA = tab("alpha", "tab-alpha")


def iso(minutes: int) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat()


class Records:
    """The conversation records and the notes of which tab had them, in a folder of the test."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def write(self, name: str, answers: list[tuple[int, int]], *, model: str = "model-x", first: int | None = None) -> Path:
        """A record `<name>.jsonl` with an answer of `tokens` output tokens at each `(minute, tokens)`; `first` is the minute of a
        first line that is no answer (when the conversation began)."""
        lines = [] if first is None else [{"type": "user", "timestamp": iso(first), "message": {"role": "user"}}]
        lines += [{"type": "assistant", "timestamp": iso(minute), "message": {"id": f"{name}-{minute}", "model": model,
                                                                              "usage": {"output_tokens": tokens}}}
                  for minute, tokens in answers]
        path = self.folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(line) + "\n" for line in lines))
        written = (T0 + timedelta(days=1)).timestamp()
        os.utime(path, (written, written))  # a record was last written after the work it holds
        return path


@pytest.fixture
def records(tmp_path, monkeypatch) -> Records:
    (tmp_path / "prices.toml").write_text(PRICES)
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=str(tmp_path / "prices.toml")))
    monkeypatch.setattr(actual_fill, "history", SimpleNamespace(ended=lambda tab_id: []))
    monkeypatch.setattr(actual_fill, "jsonl_watcher", SimpleNamespace(get_jsonl_for=lambda tab_id: None))
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", tmp_path / "tab_records.jsonl")
    folder = tmp_path / "records"
    folder.mkdir()
    return Records(folder)


def started(database: DeckDatabase, parent_id: int, title: str = "work", minute: int = 0, session: str = "sess-a") -> int:
    row = item_service.create_item(database, ALPHA, task(parent_id=parent_id, title=title, **ESTIMATES)).id
    item_service.start_item(database, ALPHA, row, session, at=iso(minute))
    return row


def actuals(database: DeckDatabase, row: int) -> tuple:
    item = read_service.get_item(database, row)
    return item.actual_head_usd, item.actual_children_usd, item.actual_hours


def work_in_one_tree(database: DeckDatabase, records: Records) -> int:
    """A task taken up at minute 0 by `tab-alpha`, with a child and a grandchild opened in its stretch and a child
    opened before it."""
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (15, DOLLAR), (55, DOLLAR)]))
    tab_records.add("ses_child", records.write("child", [(12, DOLLAR // 2), (60, DOLLAR)], first=10), "tab-alpha")
    tab_records.add("ses_grand", records.write("grand", [(25, DOLLAR // 4)], first=20), "ses_child")
    tab_records.add("ses_early", records.write("early", [(5, DOLLAR)], first=-30), "tab-alpha")
    return row


def test_the_values_the_done_was_given_none_for_are_counted_from_the_records_of_the_stretch(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    # the head's two answers inside the stretch; the child and the grandchild opened inside it (the one from before and the answers after
    # the done are not counted); the minutes of work: 5 + 10 between the start and the answers
    assert actuals(database, row) == (2.0, 0.75, 0.25)


def test_each_value_filled_in_is_a_line_of_the_record_that_says_the_client_counted_it(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    actual_fill.fill_before_done(database, ALPHA, row, at=iso(50))
    lines = [event for event in read_service.events_of(database, row) if event.kind is EventKind.ACTUAL_CHANGED]
    assert sorted(next(iter(set(event.payload) - {"auto"})) for event in lines) == ["actual_children_usd", "actual_head_usd", "actual_hours"]
    assert all(event.payload["auto"] == "cost_record" and event.writer_id == "tab-alpha" for event in lines)
    changed = item_service.update_item(database, HUMAN, row, {"actual_head_usd": 3.5})
    assert changed.item.actual_head_usd == 3.5
    assert "auto" not in read_service.events_of(database, row)[-1].payload


def test_a_value_that_was_given_stays_as_it_was_and_the_others_are_filled(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    item_service.record_actual(database, ALPHA, row, head_usd=9.0)
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert actuals(database, row) == (9.0, 0.75, 0.25)
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert len([event for event in read_service.events_of(database, row) if event.kind is EventKind.ACTUAL_CHANGED]) == 3


def test_a_zero_that_was_given_is_a_value_and_stays(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    item_service.record_actual(database, ALPHA, row, head_usd=0.0, children_usd=0.0, hours=0.0)
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert actuals(database, row) == (0.0, 0.0, 0.0)


def test_two_rows_taken_up_by_one_tab_share_its_cost_by_their_stretches(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    first = started(database, ids["project"], "first", 0)
    second = started(database, ids["project"], "second", 20)
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (25, DOLLAR), (35, DOLLAR)]))
    assert actual_fill.fill_before_done(database, ALPHA, first, at=iso(50)) == []
    assert actual_fill.fill_before_done(database, ALPHA, second, at=iso(50)) == []
    assert actuals(database, first)[0] == 1.0 and actuals(database, second)[0] == 2.0
    assert actuals(database, first)[2] == pytest.approx(5 / 60, abs=1e-4)
    assert actuals(database, second)[2] == pytest.approx((5 + 10) / 60, abs=1e-4)


def test_a_row_taken_up_in_one_conversation_and_done_in_the_next_of_the_same_tab_is_counted_through_both(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"], "through a rollover", 0, "sess-a")
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (20, DOLLAR)]))
    tab_records.add("tab-alpha", records.write("sess-b", [(30, DOLLAR), (45, DOLLAR), (80, DOLLAR)]))
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert actuals(database, row)[0] == 4.0
    assert actuals(database, row)[2] == pytest.approx((5 + 10 + 10 + 10) / 60, abs=1e-4)


def test_two_rows_of_one_tab_are_cut_where_the_second_was_taken_up_even_when_that_was_after_a_rollover(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    first = started(database, ids["project"], "first", 0, "sess-a")
    second = started(database, ids["project"], "second", 40, "sess-b")
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (35, DOLLAR)]))
    tab_records.add("tab-alpha", records.write("sess-b", [(45, DOLLAR), (55, DOLLAR)]))
    assert actual_fill.fill_before_done(database, ALPHA, first, at=iso(60)) == []
    assert actual_fill.fill_before_done(database, ALPHA, second, at=iso(60)) == []
    assert actuals(database, first)[0] == 2.0 and actuals(database, second)[0] == 2.0


def test_a_row_taken_over_by_another_tab_is_counted_for_each_tab_up_to_the_take_over(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"], "handed on", 0, "sess-a")
    item_service.start_item(database, tab("beta", "tab-beta"), row, "sess-b", at=iso(30))
    tab_records.add("tab-alpha", records.write("sess-a", [(10, DOLLAR), (40, DOLLAR)]))
    tab_records.add("tab-beta", records.write("sess-b", [(35, DOLLAR), (45, DOLLAR)]))
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert actuals(database, row)[0] == 3.0


def test_without_a_price_table_nothing_is_counted_and_the_reason_is_said(database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == ["actuals_not_filled:no_price_table"]
    assert actuals(database, row) == (None, None, None)


def test_a_row_taken_up_without_a_started_line_has_nothing_to_count_from(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="no session", **ESTIMATES)).id
    item_service.move_state(database, ALPHA, row, State.DOING)
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == ["actuals_not_filled:no_stretch"]


def test_when_the_tab_has_no_record_at_all_the_head_and_the_hours_are_not_made_up_but_the_children_are_counted(
        database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("ses_child", records.write("child", [(12, DOLLAR // 2)], first=10), "tab-alpha")
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == [
        "actuals_not_filled:no_record", "actuals_not_filled:no_record"]
    assert actuals(database, row) == (None, 0.5, None)


def test_an_answer_with_no_price_leaves_the_dollars_it_would_be_part_of_unfilled_and_the_hours_are_still_counted(
        database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (10, DOLLAR)], model="model-unknown"))
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == ["actuals_not_filled:unpriced_answers:2"]
    assert actuals(database, row) == (None, 0.0, pytest.approx(10 / 60, abs=1e-4))


def test_a_record_of_unknown_parent_opened_in_the_stretch_stops_the_children_but_not_the_head_and_the_hours(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    old = records.write("old", [(20, DOLLAR)], first=18)
    (tab_records.TAB_RECORDS_PATH).write_text((tab_records.TAB_RECORDS_PATH).read_text()
                                              + json.dumps({"tab": "ses_old", "path": str(old)}) + "\n")
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == ["actuals_not_filled:unplaced_records:1"]
    assert actuals(database, row) == (2.0, None, 0.25)


def test_a_record_of_unknown_parent_opened_before_the_stretch_or_a_known_childs_older_line_does_not_stop_the_children(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    before = records.write("before", [(5, DOLLAR)], first=-20)
    older_child = records.write("child-older", [(14, DOLLAR // 2)], first=11)
    with tab_records.TAB_RECORDS_PATH.open("a") as handle:
        handle.write(json.dumps({"tab": "ses_old", "path": str(before)}) + "\n")
        handle.write(json.dumps({"tab": "ses_child", "path": str(older_child)}) + "\n")
    assert actual_fill.fill_before_done(database, ALPHA, row, at=iso(50)) == []
    assert actuals(database, row)[1] == 1.25  # the child 0.50 and its other record 0.50, the grandchild 0.25; the old record from before counts for nothing


def test_rows_that_are_not_asked_for_actuals_are_not_filled(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    question = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id
    assert actual_fill.fill_before_done(database, ALPHA, question, at=iso(50)) == []
    assert actual_fill.fill_before_done(database, ALPHA, 9999, at=iso(50)) == []
    assert actuals(database, question) == (None, None, None)
    assert actual_fill.fill_before_done(database, ALPHA, item_service.create_item(
        database, ALPHA, subtask(parent_id=ids["task"])).id, at=iso(50)) == ["actuals_not_filled:no_stretch"]


def test_the_done_goes_through_with_the_filled_values_and_a_refusal_names_why_they_could_not_be_filled(
        database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)

    def done() -> object:
        return item_service.move_state(database, ALPHA, row, State.DONE, evidence="commit abc", at=iso(50))

    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    with pytest.raises(Refused) as refused:
        actual_fill.done_with_fill(database, ALPHA, row, done, at=iso(50))
    assert refused.value.codes == ["missing_field:actual_head_usd", "missing_field:actual_children_usd", "missing_field:actual_hours",
                                   "actuals_not_filled:no_price_table"]
    assert read_service.get_item(database, row).state is State.DOING
    monkeypatch.undo()
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=str(records.folder.parent / "prices.toml")))
    monkeypatch.setattr(actual_fill, "history", SimpleNamespace(ended=lambda tab_id: []))
    monkeypatch.setattr(actual_fill, "jsonl_watcher", SimpleNamespace(get_jsonl_for=lambda tab_id: None))
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", records.folder.parent / "tab_records.jsonl")
    done_row = actual_fill.done_with_fill(database, ALPHA, row, done, at=iso(50)).item
    assert done_row.state is State.DONE and (done_row.actual_head_usd, done_row.actual_children_usd, done_row.actual_hours) == (2.0, 0.75, 0.25)


def test_a_done_that_was_given_every_value_asks_nothing_of_the_records(database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)
    item_service.update_item(database, ALPHA, row, dict(ACTUALS))
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    moved = actual_fill.done_with_fill(database, ALPHA, row, lambda: item_service.move_state(
        database, ALPHA, row, State.DONE, evidence="x", at=iso(50)), at=iso(50))
    assert moved.item.state is State.DONE and actuals(database, row) == (1.5, 2.5, 3.5)
