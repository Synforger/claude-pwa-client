"""The records each tab has had, kept after it closes, with the tab that opened it: who a record's tab is a child of, the records
of the children and grandchildren of a tab, and the records noted before the parent was kept."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import backend.jsonl.jsonl_watcher as jw
from backend._common.state import SessionDef, sessions_meta
from backend.jsonl import tab_records
from backend.jsonl.tab_records import Held


@pytest.fixture(autouse=True)
def noted(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "tab_records.jsonl"
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", path)
    return path


def rec(name: str) -> Path:
    return Path(f"/records/{name}.jsonl")


def test_a_record_is_noted_with_its_parent_and_a_tab_that_is_no_childs_has_the_empty_text() -> None:
    tab_records.add("ses_a", rec("a"))
    tab_records.add("ses_b", rec("b"), "ses_a")
    assert tab_records.of("ses_b") == [rec("b")]
    assert tab_records.descendants_of("ses_a") == [Held("ses_b", rec("b"), "ses_a")]
    assert tab_records.unplaced() == []


def test_the_children_and_the_children_of_the_children_are_followed_and_the_others_are_not(noted) -> None:
    tab_records.add("ses_a", rec("a"))
    tab_records.add("ses_b", rec("b1"), "ses_a")
    tab_records.add("ses_b", rec("b2"), "ses_a")
    tab_records.add("ses_c", rec("c"), "ses_b")
    tab_records.add("ses_d", rec("d"), "ses_other")
    tab_records.add("ses_e", rec("e"))
    found = tab_records.descendants_of("ses_a")
    assert [(row.tab, row.path) for row in found] == [("ses_b", rec("b1")), ("ses_b", rec("b2")), ("ses_c", rec("c"))]
    assert [row.tab for row in tab_records.descendants_of("ses_other")] == ["ses_d"]
    assert tab_records.descendants_of("ses_e") == [] and tab_records.descendants_of("nobody") == []


def test_a_line_written_before_the_parent_was_kept_has_no_parent_and_is_not_followed_but_is_listed_as_unplaced(noted) -> None:
    noted.write_text(json.dumps({"tab": "ses_old", "path": str(rec("old"))}) + "\n")
    tab_records.add("ses_a", rec("a"))
    assert tab_records.unplaced() == [Held("ses_old", rec("old"), None)]
    assert tab_records.of("ses_old") == [rec("old")]
    assert tab_records.descendants_of("ses_a") == []


def test_the_same_tab_and_record_noted_again_with_its_parent_is_placed_and_a_broken_line_is_skipped(noted) -> None:
    noted.write_text("not json\n" + json.dumps({"tab": "ses_b", "path": str(rec("b"))}) + "\n" + json.dumps({"tab": 3}) + "\n")
    tab_records.add("ses_b", rec("b"), "ses_a")
    assert tab_records.unplaced() == []
    assert tab_records.descendants_of("ses_a") == [Held("ses_b", rec("b"), "ses_a")]


def test_a_tab_whose_older_line_has_no_parent_still_has_that_record_among_the_children_of_its_parent(noted) -> None:
    noted.write_text(json.dumps({"tab": "ses_b", "path": str(rec("b_old"))}) + "\n")
    tab_records.add("ses_b", rec("b_new"), "ses_a")
    assert [row.path for row in tab_records.descendants_of("ses_a")] == [rec("b_old"), rec("b_new")]


def test_binding_a_child_tab_notes_its_record_with_its_parent_and_another_tab_with_none(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(jw, "_PERSIST_PATH", tmp_path / "bindings.json")
    jw._bindings.clear()
    jw._confirmed_paths.clear()
    monkeypatch.setitem(sessions_meta, "ses_parent", SessionDef(id="ses_parent", agent_id="a", title="p", created_at=0))
    monkeypatch.setitem(sessions_meta, "ses_child", SessionDef(id="ses_child", agent_id="a", title="c", created_at=0,
                                                              parent_id="ses_parent", child=True))
    monkeypatch.setitem(sessions_meta, "ses_fork", SessionDef(id="ses_fork", agent_id="a", title="f", created_at=0, parent_id="ses_parent"))
    for tab in ("ses_parent", "ses_child", "ses_fork", "ses_unknown"):
        (tmp_path / f"{tab}.jsonl").write_text("{}\n")
        jw.confirm_bind(tab, f"claude-{tab}", str(tmp_path / f"{tab}.jsonl"))
    rows = {row["tab"]: row["parent"] for row in map(json.loads, tab_records.TAB_RECORDS_PATH.read_text().splitlines())}
    assert rows == {"ses_parent": "", "ses_child": "ses_parent", "ses_fork": "", "ses_unknown": ""}
    jw._bindings.clear()
    jw._confirmed_paths.clear()


def test_the_records_of_every_tab_at_once_are_what_each_tab_gives_alone(noted) -> None:
    tab_records.add("ses_a", rec("a1"))
    tab_records.add("ses_b", rec("b"), "ses_a")
    tab_records.add("ses_a", rec("a2"))
    tab_records.add("ses_a", rec("a1"))                                   # noted twice
    with noted.open("a") as handle:
        handle.write("not json\n" + json.dumps({"tab": 7, "path": "x"}) + "\n" + json.dumps(["tab"]) + "\n")
    assert tab_records.of_every_tab() == {"ses_a": [rec("a1"), rec("a2")], "ses_b": [rec("b")]}
    assert all(tab_records.of(tab) == paths for tab, paths in tab_records.of_every_tab().items())


def test_there_are_no_records_of_any_tab_when_the_file_is_not_there(noted) -> None:
    assert tab_records.of_every_tab() == {}
