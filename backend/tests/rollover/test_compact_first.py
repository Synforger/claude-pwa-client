"""The note of a compaction that ran before the rollover's close: an automatic compaction mark newly in the record of
a tab with a rollover setting gives one log line and one row of the file, once per mark, and `recent` reads the rows
back. The fakes are those of `test_rollover.py`; the marks are the rows Claude Code writes (`compact_boundary`).
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from backend.rollover import compact_first
from backend.tests.rollover.test_rollover import (  # noqa: F401 (`_fresh_memory` is an autouse fixture)
    CLOSE, Tabs, _fresh_memory, _typed, _write)

LOG_PREFIX = "rollover: compacted before the close"


def _mark(uuid: str = "u-1", trigger: str = "auto", pre_tokens: int | None = 367_000, *, nested: bool = False,
          timestamp: str | None = "2026-12-07T01:02:03.000Z") -> dict:
    """A `compact_boundary` row: `trigger` and `preTokens` in the row itself, or in its `compactMetadata`."""
    row: dict = {"type": "system", "subtype": "compact_boundary", "uuid": uuid, "content": "Conversation compacted"}
    metadata = {"trigger": trigger, "preTokens": pre_tokens}
    row.update({"compactMetadata": metadata} if nested else metadata)
    if timestamp is not None:
        row["timestamp"] = timestamp
    return row


@pytest.fixture
def noted(monkeypatch, tmp_path) -> Path:
    """The file the marks are written to, under the test's folder."""
    path = tmp_path / "state" / "rollover" / "compacted-first.jsonl"
    monkeypatch.setattr(compact_first, "COMPACTED_FIRST_PATH", path)
    compact_first._read_to.clear()
    yield path
    compact_first._read_to.clear()


@pytest.fixture
def tabs(monkeypatch, tmp_path, isolated_state, noted) -> Tabs:
    return Tabs(monkeypatch, tmp_path, isolated_state)


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def _lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(LOG_PREFIX)]


@pytest.mark.parametrize("nested", [False, True])
def test_an_automatic_mark_gives_one_log_line_and_one_row(tabs, noted, caplog, nested):
    record = tabs.add("ses_a", pct=10)
    _write(record, _mark(nested=nested))
    with caplog.at_level("WARNING", logger=compact_first.logger.name):
        assert tabs.tick() is None
    assert _lines(caplog) == [f"{LOG_PREFIX} session=ses_a pre_tokens=367000 line_pct=40 asks=0"]
    assert [r.levelname for r in caplog.records if r.getMessage().startswith(LOG_PREFIX)] == ["WARNING"]
    assert _rows(noted) == [{"at": "2026-12-07T01:02:03.000Z", "session": "ses_a", "uuid": "u-1",
                             "pre_tokens": 367_000, "line_pct": 40, "asks": 0}]


def test_a_mark_after_an_ask_counts_the_asks_and_a_mark_without_size_or_time_is_still_noted(tabs, noted):
    record = tabs.add("ses_a", pct=10)
    _write(record, _typed(CLOSE), _mark(pre_tokens=None, timestamp=None))
    before = datetime.now(UTC)
    tabs.tick()
    (row,) = _rows(noted)
    assert row["asks"] == 1 and row["pre_tokens"] is None
    assert before <= datetime.fromisoformat(row["at"]) <= datetime.now(UTC)      # the time it was found


def test_a_manual_compaction_is_not_noted(tabs, noted, caplog):
    _write(tabs.add("ses_a", pct=10), _mark(trigger="manual"), {"type": "system", "subtype": "turn_duration"})
    with caplog.at_level("WARNING", logger=compact_first.logger.name):
        tabs.tick()
    assert _lines(caplog) == [] and _rows(noted) == []


def test_a_tab_without_a_rollover_setting_is_not_noted(tabs, noted):
    tabs.settings["ses_a"] = None
    _write(tabs.add("ses_a", pct=10), _mark())
    tabs.tick()
    assert _rows(noted) == []


def test_a_record_read_again_from_its_start_adds_no_row(tabs, noted, caplog):
    record = tabs.add("ses_a", pct=10)
    _write(record, _mark("u-1"), _mark("u-2"))
    tabs.tick()
    compact_first._read_to.clear()                         # a restart of the backend forgets how far it read
    caplog.clear()
    with caplog.at_level("WARNING", logger=compact_first.logger.name):
        tabs.tick()
    assert [row["uuid"] for row in _rows(noted)] == ["u-1", "u-2"] and _lines(caplog) == []


def test_a_record_that_grows_after_the_mark_does_not_note_it_twice(tabs, noted):
    record = tabs.add("ses_a", pct=10)
    _write(record, _mark("u-1"))
    tabs.tick()
    _write(record, _typed("go on"), _mark("u-2"))
    tabs.tick()
    tabs.tick()
    assert [row["uuid"] for row in _rows(noted)] == ["u-1", "u-2"]


def test_a_mark_from_while_the_backend_was_down_is_found_at_the_first_look(tabs, noted):
    """The first look reads the window at the end of the record, so an older mark in it is noted unless the file has it."""
    record = tabs.add("ses_a", pct=10)
    _write(record, _mark("u-old"), *[_typed(f"turn {n}") for n in range(20)])
    noted.parent.mkdir(parents=True)
    noted.write_text(json.dumps({"at": "2026-12-06T00:00:00Z", "uuid": "u-before"}) + "\n", encoding="utf-8")
    tabs.tick()
    assert [row.get("uuid") for row in _rows(noted)] == ["u-before", "u-old"]


def test_a_row_still_being_written_is_read_once_it_is_complete(tabs, noted):
    record = tabs.add("ses_a", pct=10)
    whole = json.dumps(_mark("u-1")) + "\n"
    with record.open("a", encoding="utf-8") as fh:
        fh.write(whole[:60])
    tabs.tick()
    assert _rows(noted) == []
    with record.open("a", encoding="utf-8") as fh:
        fh.write(whole[60:])
    tabs.tick()
    assert [row["uuid"] for row in _rows(noted)] == ["u-1"]


def test_the_first_window_starts_at_a_whole_row(tabs, noted, monkeypatch):
    record = tabs.add("ses_a", pct=10)
    _write(record, _mark("u-cut"), _mark("u-kept"))
    monkeypatch.setattr(compact_first, "FIRST_WINDOW_BYTES", len(json.dumps(_mark("u-kept"))) + 20)
    tabs.tick()
    assert [row["uuid"] for row in _rows(noted)] == ["u-kept"]


def test_the_position_of_a_record_that_left_the_look_is_dropped(tabs, noted):
    tabs.tick()
    tabs.records.clear()
    tabs.tick()
    assert compact_first._read_to == {}


def _row(uuid: str, at: datetime | str) -> str:
    return json.dumps({"at": at if isinstance(at, str) else at.isoformat(), "session": "ses_a", "uuid": uuid})


def test_recent_returns_the_last_days_newest_first_and_skips_broken_lines(noted):
    now = datetime.now(UTC)
    noted.parent.mkdir(parents=True)
    noted.write_text("\n".join([
        _row("u-two-days", now - timedelta(days=2)),
        "{not json",
        _row("u-ten-days", now - timedelta(days=10)),
        "[1, 2]",
        _row("u-one-hour", now - timedelta(hours=1)),
        json.dumps({"uuid": "u-no-time"}),
        _row("u-bad-time", "yesterday"),
        _row("u-naive", (now - timedelta(days=3)).replace(tzinfo=None)),
        "",
    ]) + "\n", encoding="utf-8")
    assert [row["uuid"] for row in compact_first.recent()] == ["u-one-hour", "u-two-days", "u-naive"]
    assert [row["uuid"] for row in compact_first.recent(days=30)][-1] == "u-ten-days"
    assert [row["uuid"] for row in compact_first.recent(days=1)] == ["u-one-hour"]


def test_recent_without_the_file_is_empty(noted):
    assert compact_first.recent() == []
