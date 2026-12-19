"""The pure rules of the folder a row writes in: the short name of a folder and its path, and the form of an entry of `log.md` (written, cut back into
entries, and kept when it does not fit the form)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.work_folder import row_with_folder, short_name, work_path_of
from backend.deck.rules.work_log import LogEntry, done_what, entries_of, entry_text
from backend.deck.vocabulary import Level

UTC_MOMENT = datetime(2026, 12, 19, 19, 33, tzinfo=timezone.utc)


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_a_short_name_is_the_one_given_or_the_plain_ascii_title_made_into_one() -> None:
    assert short_name("c1-c2", "ignored") == "c1-c2"
    assert short_name(None, "Deck: build the log (v2)!") == "deck-build-the-log-v2"
    assert len(short_name(None, "a" * 90)) == 40
    assert short_name(None, "x" * 39 + " y") == "x" * 39


def test_a_title_with_a_japanese_word_gives_no_name_and_a_bad_name_is_refused() -> None:
    assert codes(lambda: short_name(None, "Deck 単位 45 の行")) == ["work_name_required"]
    assert codes(lambda: short_name(None, "---")) == ["work_name_required"]
    for bad in ("Upper", "two words", "-lead", "trail-", "a--b", "日本", "x" * 41, ""):
        assert codes(lambda bad=bad: short_name(bad, "t")) == ["work_name_invalid"], bad


def test_a_folder_is_under_the_project_s_or_in_the_work_of_the_tier() -> None:
    assert work_path_of(tier_folder="tiers/AP/tiers/Deck", parent_path=None, item_id=245, name="c1-c2") == "tiers/AP/tiers/Deck/work/245-c1-c2/"
    assert work_path_of(tier_folder="", parent_path=None, item_id=7, name="x") == "work/7-x/"
    assert work_path_of(tier_folder="tiers/AP", parent_path="tiers/AP/work/12-p/", item_id=13, name="t") == "tiers/AP/work/12-p/13-t/"


def test_only_a_project_a_task_and_the_subtask_of_a_task_have_a_folder() -> None:
    goal, project, task = Item(id=1, level=Level.GOAL), Item(id=2, level=Level.PROJECT), Item(id=3, level=Level.TASK)
    subtask = Item(id=4, level=Level.SUBTASK, parent_id=3)
    assert row_with_folder(project, None) is project and row_with_folder(task, project) is task
    assert row_with_folder(subtask, task) is task
    assert codes(lambda: row_with_folder(goal, None)) == ["work_not_for_level"]
    assert codes(lambda: row_with_folder(subtask, project)) == ["work_not_for_level"]


def test_an_entry_is_a_heading_in_japan_time_and_a_line_for_each_thing_said() -> None:
    text = entry_text(UTC_MOMENT, what="made the door", decided=None, next_step="test it\nthen ship")
    assert text == "## 2026-12-20 04:33\n- 起きた事: made the door\n- 次の 1 手: test it\n  then ship\n"
    assert entries_of(text) == [LogEntry(at="2026-12-20T04:33:00+09:00", what="made the door", next="test it\nthen ship")]


def test_a_log_is_cut_into_its_entries_in_the_order_of_the_file() -> None:
    first = entry_text(UTC_MOMENT, what="one", decided="a")
    second = entry_text(UTC_MOMENT + timedelta(hours=1), what="two", decided="b", next_step="c")
    assert [(entry.what, entry.decided, entry.next) for entry in entries_of(f"{first}\n{second}")] == [("one", "a", None), ("two", "b", "c")]


def test_what_does_not_fit_the_form_is_kept_and_not_dropped() -> None:
    text = "# Notes\nwritten by hand\n\n## 2026-12-20 04:33\n- 起きた事: one\nan extra line\n\n## not a time\n- 決め: odd\n\n## 2026-12-20 99:99\n"
    entries = entries_of(text)
    assert entries[0] == LogEntry(at=None, body="# Notes\nwritten by hand")
    assert entries[1].at == "2026-12-20T04:33:00+09:00" and entries[1].what == "one"
    assert entries[1].decided == "odd"
    assert entries[1].body == "an extra line\n\n## not a time\n\n## 2026-12-20 99:99"


def test_an_empty_log_has_no_entry_and_a_heading_alone_is_an_entry_with_nothing_said() -> None:
    assert entries_of("") == [] and entries_of("\n\n") == []
    assert entries_of("## 2026-12-20 04:33\n") == [LogEntry(at="2026-12-20T04:33:00+09:00")]


def test_the_closing_entry_says_done_with_the_first_line_of_the_proof() -> None:
    assert done_what("commit 1a2b3c\nmore") == "済: commit 1a2b3c"
    assert done_what("\n  PR #9 \n") == "済: PR #9"
    assert done_what(None) == "済"
