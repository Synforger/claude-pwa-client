"""Filling the actuals of a done from the cost records: the head's %, the children's % and the hours counted from the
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
from backend.deck.store.scale import RowScales, Scale
from backend.deck.vocabulary import EventKind, State
from backend.jsonl import head_records, tab_records
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, operator_subtask, subtask, tab, task

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
PRICES = '[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n'
DOLLAR = 100_000  # output tokens that cost 1 dollar at model-x
ALPHA = tab("alpha", "tab-alpha")


def iso(minutes: int) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat()


class FixedYardstick:
    """A yardstick that gives every holder the same scale: `dollars_per_pct` dollars make 1% of the window (`None`: no yardstick)."""

    def __init__(self, dollars_per_pct: float | None) -> None:
        self.scale = Scale("personal", dollars_per_pct)

    def scales_of(self, holder: str | None) -> RowScales:
        return RowScales(self.scale, self.scale)


def use_yardstick(monkeypatch, dollars_per_pct: float | None) -> None:
    monkeypatch.setattr(actual_fill, "Yardstick", SimpleNamespace(read=lambda: FixedYardstick(dollars_per_pct)))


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
    monkeypatch.setattr(head_records, "history", SimpleNamespace(ended=lambda tab_id: []))
    monkeypatch.setattr(head_records, "jsonl_watcher", SimpleNamespace(get_jsonl_for=lambda tab_id: None))
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", tmp_path / "tab_records.jsonl")
    use_yardstick(monkeypatch, 1.0)  # one dollar makes 1%, so what the records cost in dollars is the same number in %
    folder = tmp_path / "records"
    folder.mkdir()
    return Records(folder)


def started(database: DeckDatabase, parent_id: int, title: str = "work", minute: int = 0, session: str = "sess-a") -> int:
    row = item_service.create_item(database, ALPHA, task(parent_id=parent_id, title=title, **ESTIMATES)).id
    item_service.start_item(database, ALPHA, row, session, at=iso(minute))
    return row


def counted(database: DeckDatabase, row: int, minute: int = 50) -> actual_fill.Fill:
    """What the records give for the row done at `minute` (nothing is written)."""
    return actual_fill.fill_values(database, row, at=iso(minute))


def done(database: DeckDatabase, row: int, minute: int = 50, writer=ALPHA):
    """The row moved to done at `minute` the way the doors do it: the actuals left out counted and written with the move."""
    return actual_fill.done_with_fill(database, writer, row, evidence="commit abc https://example.test/proof", at=iso(minute)).item


def actuals(database: DeckDatabase, row: int) -> tuple:
    item = read_service.get_item(database, row)
    return item.actual_head_pct, item.actual_children_pct, item.actual_hours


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
    assert counted(database, row).reasons == []
    done(database, row)
    # the head's two answers inside the stretch; the child and the grandchild opened inside it (the one from before and the answers after
    # the done are not counted); the minutes of work: 5 + 10 between the start and the answers
    assert actuals(database, row) == (2.0, 0.75, 0.25)


def test_a_record_with_a_byte_that_is_not_text_costs_only_its_own_line(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    with (records.folder / "sess-a.jsonl").open("ab") as handle:
        handle.write(b'{"type": "user", "message": "\xff\xfe\x80"}\n')
    with (records.folder / "child.jsonl").open("ab") as handle:
        handle.write(b"\xff\xfe\n")
    done(database, row)
    assert actuals(database, row) == (2.0, 0.75, 0.25)


def test_each_value_filled_in_is_a_line_of_the_record_that_says_the_client_counted_it(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    done(database, row)
    lines = [event for event in read_service.events_of(database, row) if event.kind is EventKind.ACTUAL_CHANGED]
    assert sorted(next(iter(set(event.payload) - {"auto"})) for event in lines) == ["actual_children_pct", "actual_head_pct", "actual_hours"]
    assert all(event.payload["auto"] == "cost_record" and event.writer_id == "tab-alpha" for event in lines)
    changed = item_service.update_item(database, HUMAN, row, {"actual_head_pct": 3.5})
    assert changed.item.actual_head_pct == 3.5
    assert "auto" not in read_service.events_of(database, row)[-1].payload


def test_a_value_that_was_given_stays_as_it_was_and_the_others_are_filled(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    item_service.record_actual(database, ALPHA, row, head_pct=9.0)
    assert counted(database, row).reasons == [] and set(counted(database, row).values) == {"actual_children_pct", "actual_hours"}
    done(database, row)
    assert actuals(database, row) == (9.0, 0.75, 0.25)
    assert len([event for event in read_service.events_of(database, row) if event.kind is EventKind.ACTUAL_CHANGED]) == 3


def test_a_zero_that_was_given_is_a_value_and_stays(database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    item_service.record_actual(database, ALPHA, row, head_pct=0.0, children_pct=0.0, hours=0.0)
    assert counted(database, row) == actual_fill.Fill({}, [])
    done(database, row)
    assert actuals(database, row) == (0.0, 0.0, 0.0)


def test_two_rows_taken_up_by_one_tab_share_its_cost_by_their_stretches(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    first = started(database, ids["project"], "first", 0)
    second = started(database, ids["project"], "second", 20)
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (25, DOLLAR), (35, DOLLAR)]))
    done(database, first)
    done(database, second)
    assert actuals(database, first)[0] == 1.0 and actuals(database, second)[0] == 2.0
    assert actuals(database, first)[2] == pytest.approx(5 / 60, abs=1e-4)
    assert actuals(database, second)[2] == pytest.approx((5 + 10) / 60, abs=1e-4)


def test_a_row_taken_up_in_one_conversation_and_done_in_the_next_of_the_same_tab_is_counted_through_both(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"], "through a rollover", 0, "sess-a")
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (20, DOLLAR)]))
    tab_records.add("tab-alpha", records.write("sess-b", [(30, DOLLAR), (45, DOLLAR), (80, DOLLAR)]))
    done(database, row)
    assert actuals(database, row)[0] == 4.0
    assert actuals(database, row)[2] == pytest.approx((5 + 10 + 10 + 10) / 60, abs=1e-4)


def test_two_rows_of_one_tab_are_cut_where_the_second_was_taken_up_even_when_that_was_after_a_rollover(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    first = started(database, ids["project"], "first", 0, "sess-a")
    second = started(database, ids["project"], "second", 40, "sess-b")
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (35, DOLLAR)]))
    tab_records.add("tab-alpha", records.write("sess-b", [(45, DOLLAR), (55, DOLLAR)]))
    done(database, first, 60)
    done(database, second, 60)
    assert actuals(database, first)[0] == 2.0 and actuals(database, second)[0] == 2.0


def test_a_row_taken_over_by_another_tab_is_counted_for_each_tab_up_to_the_take_over(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"], "handed on", 0, "sess-a")
    item_service.start_item(database, tab("beta", "tab-beta"), row, "sess-b", at=iso(30))
    tab_records.add("tab-alpha", records.write("sess-a", [(10, DOLLAR), (40, DOLLAR)]))
    tab_records.add("tab-beta", records.write("sess-b", [(35, DOLLAR), (45, DOLLAR)]))
    done(database, row)
    assert actuals(database, row)[0] == 3.0


def test_without_a_price_table_nothing_is_counted_and_the_reason_is_said(database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    assert counted(database, row) == actual_fill.Fill({}, ["actuals_not_filled:no_price_table"])
    assert actuals(database, row) == (None, None, None)


def test_a_row_taken_up_without_a_started_line_has_nothing_to_count_from(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="no session", **ESTIMATES)).id
    item_service.move_state(database, ALPHA, row, State.DOING)
    assert counted(database, row) == actual_fill.Fill({}, ["actuals_not_filled:no_stretch"])


def test_when_the_tab_has_no_record_at_all_nothing_is_made_up_not_even_the_children(
        database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("ses_child", records.write("child", [(12, DOLLAR // 2)], first=10), "tab-alpha")
    assert counted(database, row) == actual_fill.Fill({}, ["actuals_not_filled:no_record"] * 3)
    assert actuals(database, row) == (None, None, None)


def test_an_answer_with_no_price_leaves_the_dollars_it_would_be_part_of_unfilled_and_the_hours_are_still_counted(
        database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR), (10, DOLLAR)], model="model-unknown"))
    fill = counted(database, row)
    assert fill.reasons == ["actuals_not_filled:unpriced_answers:2:model-unknown"]
    assert fill.values == {"actual_children_pct": 0.0, "actual_hours": pytest.approx(10 / 60, abs=1e-4)}


FAMILY_PRICES = PRICES + ('[models.claude-opus-5-6]\ninput = 2.0\noutput = 20.0\ncache_read = 0.1\n'
                          '[models.claude-opus-5-5]\ninput = 2.0\noutput = 40.0\ncache_read = 0.1\n')


def test_a_model_the_table_does_not_hold_is_counted_at_the_newest_price_of_its_family_and_the_record_says_so(
        database: DeckDatabase, records: Records) -> None:
    (records.folder.parent / "prices.toml").write_text(FAMILY_PRICES)
    ids = build_tree(database)
    row = started(database, ids["project"])
    tab_records.add("tab-alpha", records.write("sess-a", [(5, DOLLAR)], model="claude-opus-5-9"))
    done(database, row)
    assert actuals(database, row)[0] == 2.0  # 100k output tokens at the 20 dollars of claude-opus-5-6, not the 40 of 5-5
    lines = {next(name for name in event.payload if name.startswith("actual_")): event.payload
             for event in read_service.events_of(database, row) if event.kind is EventKind.ACTUAL_CHANGED}
    assert lines["actual_head_pct"]["substitute_prices"] == {"claude-opus-5-9": "claude-opus-5-6"}
    assert "substitute_prices" not in lines["actual_hours"] and "substitute_prices" not in lines["actual_children_pct"]


def test_a_record_of_unknown_parent_opened_in_the_stretch_stops_the_children_but_not_the_head_and_the_hours(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    old = records.write("old", [(20, DOLLAR)], first=18)
    (tab_records.TAB_RECORDS_PATH).write_text((tab_records.TAB_RECORDS_PATH).read_text()
                                              + json.dumps({"tab": "ses_old", "path": str(old)}) + "\n")
    assert counted(database, row) == actual_fill.Fill({"actual_head_pct": 2.0, "actual_hours": 0.25}, ["actuals_not_filled:unplaced_records:1"])


def test_a_record_of_unknown_parent_opened_before_the_stretch_or_a_known_childs_older_line_does_not_stop_the_children(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    before = records.write("before", [(5, DOLLAR)], first=-20)
    older_child = records.write("child-older", [(14, DOLLAR // 2)], first=11)
    with tab_records.TAB_RECORDS_PATH.open("a") as handle:
        handle.write(json.dumps({"tab": "ses_old", "path": str(before)}) + "\n")
        handle.write(json.dumps({"tab": "ses_child", "path": str(older_child)}) + "\n")
    done(database, row)
    assert actuals(database, row)[1] == 1.25  # the child 0.50 and its other record 0.50, the grandchild 0.25; the old record from before counts for nothing


def test_rows_that_are_not_asked_for_actuals_are_not_filled(database: DeckDatabase, records: Records) -> None:
    ids = build_tree(database)
    question = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id
    assert counted(database, question) == actual_fill.Fill({}, [])
    assert counted(database, 9999) == actual_fill.Fill({}, [])
    assert actuals(database, question) == (None, None, None)
    assert counted(database, item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"])).id) == actual_fill.Fill(
        {}, ["actuals_not_filled:no_stretch"])


def test_a_done_refused_for_a_missing_actual_names_why_it_could_not_be_filled_and_one_that_was_counted_goes_through(
        database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)
    good = actual_fill._config
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    with pytest.raises(Refused) as refused:
        done(database, row)
    assert refused.value.codes == ["missing_field:actual_head_pct", "missing_field:actual_children_pct", "missing_field:actual_hours",
                                   "actuals_not_filled:no_price_table"]
    assert read_service.get_item(database, row).state is State.DOING
    monkeypatch.setattr(actual_fill, "_config", good)
    moved = done(database, row)
    assert moved.state is State.DONE and (moved.actual_head_pct, moved.actual_children_pct, moved.actual_hours) == (2.0, 0.75, 0.25)


def test_a_done_that_is_refused_for_another_reason_leaves_no_value_and_no_line_of_the_record_behind(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    before = read_service.events_of(database, row)
    with pytest.raises(Refused) as refused:
        actual_fill.done_with_fill(database, ALPHA, row, evidence=None, at=iso(50))
    assert refused.value.codes == ["evidence_required"]
    assert actuals(database, row) == (None, None, None) and read_service.get_item(database, row).state is State.DOING
    assert read_service.events_of(database, row) == before
    assert not [event for event in read_service.events_of(database, row) if event.payload.get("auto")]


def test_a_done_tried_again_later_counts_up_to_the_later_time_because_the_refused_one_fixed_nothing(
        database: DeckDatabase, records: Records) -> None:
    row = work_in_one_tree(database, records)
    assert counted(database, row, 50).values["actual_head_pct"] == 2.0  # the answers at 5 and 15
    with pytest.raises(Refused):
        actual_fill.done_with_fill(database, ALPHA, row, evidence=None, at=iso(50))
    tab_records.add("tab-alpha", records.write("sess-b", [(70, DOLLAR), (75, DOLLAR)]))
    moved = done(database, row, 80)
    # the answers at 5, 15 and 55 of the first record and at 70 and 75 of the second, to the done at 80: not fixed at the first try's 2.0
    assert moved.actual_head_pct == 5.0
    assert moved.actual_hours == pytest.approx((5 + 10 + 10 + 10 + 5) / 60, abs=1e-4)


def test_a_done_that_was_given_every_value_asks_nothing_of_the_records(database: DeckDatabase, records: Records, monkeypatch) -> None:
    row = work_in_one_tree(database, records)
    item_service.update_item(database, ALPHA, row, dict(ACTUALS))
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=""))
    moved = done(database, row)
    assert moved.state is State.DONE and actuals(database, row) == (1.5, 2.5, 3.5)


def test_the_cost_is_divided_by_the_yardstick_of_the_account_so_that_a_percent_is_written(database: DeckDatabase, records: Records, monkeypatch) -> None:
    use_yardstick(monkeypatch, 4.0)
    row = work_in_one_tree(database, records)
    done(database, row)
    # the head's 2 dollars and the children's 0.75 dollars over 4 dollars for 1%
    assert actuals(database, row) == (0.5, 0.1875, 0.25)


def test_a_cost_with_no_yardstick_for_its_account_is_not_filled_and_says_so(database: DeckDatabase, records: Records, monkeypatch) -> None:
    use_yardstick(monkeypatch, None)
    row = work_in_one_tree(database, records)
    fill = counted(database, row)
    assert fill.values == {"actual_hours": 0.25}
    assert fill.reasons == ["actuals_not_filled:no_yardstick", "actuals_not_filled:no_yardstick"]
