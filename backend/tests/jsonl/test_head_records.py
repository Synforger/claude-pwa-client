"""The conversation records of one tab, whole (`jsonl/head_records.py`): the ones noted for it, its ended conversations and the
one it runs, each once and only while the file is there."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.jsonl import head_records, tab_records


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", tmp_path / "tab_records.jsonl")
    monkeypatch.setattr(head_records, "history", SimpleNamespace(ended=lambda tab: [(tmp_path / "ended.jsonl", 0), (None, 5)]))
    monkeypatch.setattr(head_records.jsonl_watcher, "get_jsonl_for", lambda tab: tmp_path / "now.jsonl")
    for name in ("noted", "ended", "now"):
        (tmp_path / f"{name}.jsonl").write_text("")
    return tmp_path


def test_the_noted_the_ended_and_the_running_records_come_in_that_order(folder) -> None:
    tab_records.add("tab", folder / "noted.jsonl")
    assert head_records.head_records("tab") == [folder / "noted.jsonl", folder / "ended.jsonl", folder / "now.jsonl"]


def test_a_record_is_listed_once_however_many_ways_it_is_known_and_a_missing_file_is_left_out(folder) -> None:
    tab_records.add("tab", folder / "now.jsonl")
    tab_records.add("tab", folder / "gone.jsonl")
    assert head_records.head_records("tab") == [folder / "now.jsonl", folder / "ended.jsonl"]


def test_the_notes_a_caller_read_for_many_tabs_are_used_and_the_file_is_not_read_again(folder, monkeypatch) -> None:
    monkeypatch.setattr(tab_records, "of", lambda tab: pytest.fail("the notes were read again"))
    assert head_records.head_records("tab", [folder / "noted.jsonl"]) == [folder / "noted.jsonl", folder / "ended.jsonl",
                                                                           folder / "now.jsonl"]
    assert head_records.head_records("tab", []) == [folder / "ended.jsonl", folder / "now.jsonl"]
