"""Notices when Claude Code compacted a conversation before the rollover's close: an automatic compaction mark
(`compact_boundary` with `trigger` `auto`) that newly appears in the record of a tab that has a rollover setting. The
close is then written from the thin context after the compaction. It only observes: it asks, types and sleeps nothing.

Each mark gives one WARNING line (`rollover: compacted before the close …`) and one row of `COMPACTED_FIRST_PATH`
(jsonl, kept across restarts of the backend); `recent` reads the rows back. A mark is written once, by its `uuid`.
This one file holds the read of the record, the judgement of a row and the file because they are three short steps of
one observation that only `rollover.py` calls.

The record is read the way `rollover.close_requests` reads it: the first time it is seen from the window at its end
(so a compaction while the backend was down is found), after that from where the last look stopped.

Used by `rollover.py` (`watch` from a look over each tab, `forget`) and by the doors that show `recent`.
"""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend._common.paths import DATA_DIR

logger = logging.getLogger(__name__)

COMPACTED_FIRST_PATH = DATA_DIR / "rollover" / "compacted-first.jsonl"

# How much of the end of a record is read the first time it is seen.
FIRST_WINDOW_BYTES = 4 * 1024 * 1024

# How many days back `recent` reads by default.
RECENT_DAYS = 7

_MARK = b'"compact_boundary"'

# Per record: how far it was read. Only a shortcut: a record seen again from its window finds the marks already in the
# file by their uuid.
_read_to: dict[str, int] = {}


def watch(record: Path, session_id: str, line_pct: float | None, asks: int) -> int:
    """Look at what the record gained since the last look and note each automatic compaction mark not noted yet
    (`line_pct` = the tab's `working.context_pct`, `asks` = its asks to close now). Blocking.
    → how many marks were noted."""
    noted = 0
    for raw in _new_rows(record):
        mark = _automatic_mark(raw)
        if mark is None or _is_noted(mark["uuid"]):
            continue
        row = {"at": mark["at"] or datetime.now(UTC).isoformat(), "session": session_id, "uuid": mark["uuid"],
               "pre_tokens": mark["pre_tokens"], "line_pct": line_pct, "asks": asks}
        logger.warning("rollover: compacted before the close session=%s pre_tokens=%s line_pct=%s asks=%s",
                       session_id, row["pre_tokens"], line_pct, asks)
        _note(row)
        noted += 1
    return noted


def forget(records: set[str]) -> None:
    """Drop what is kept for records that are gone."""
    for key in [k for k in _read_to if k not in records]:
        del _read_to[key]


def recent(days: int = RECENT_DAYS) -> list[dict]:
    """The rows noted in the last `days` days, newest first. A row that cannot be read is left out. Blocking."""
    since = datetime.now(UTC) - timedelta(days=days)
    rows: list[tuple[datetime, dict]] = []
    for row in _noted_rows():
        at = _parsed(row.get("at"))
        if at is not None and at >= since:
            rows.append((at, row))
    rows.sort(key=lambda entry: entry[0], reverse=True)
    return [row for _, row in rows]


def _new_rows(record: Path) -> list[bytes]:
    """The complete rows the record gained since the last look; at the first look (or after the record got shorter) the
    rows of its last `FIRST_WINDOW_BYTES`. A record that cannot be read gives none."""
    key = str(record)
    try:
        size = record.stat().st_size
        seen = _read_to.get(key)
        is_first = seen is None or size < seen
        start = max(0, size - FIRST_WINDOW_BYTES) if is_first else seen
        with record.open("rb") as fh:
            fh.seek(start)
            data = fh.read(size - start)
    except OSError:
        return []
    # A window that starts inside a row drops that row's rest; the last row not ended by a newline is still being
    # written, so it is read at the next look.
    first_row = data.find(b"\n") + 1 if is_first and start > 0 else 0
    end = data.rfind(b"\n") + 1
    _read_to[key] = start + end
    return [raw for raw in data[first_row:end].split(b"\n") if _MARK in raw]


def _automatic_mark(raw: bytes) -> dict | None:
    """The uuid, time and size of an automatic compaction mark (= `type` `system`, `subtype` `compact_boundary`,
    `trigger` `auto`), None for any other row or a mark without a uuid. Claude Code writes `trigger` and `preTokens`
    in the row's `compactMetadata`; a value in the row itself is read too."""
    try:
        row = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(row, dict) or row.get("type") != "system" or row.get("subtype") != "compact_boundary":
        return None
    nested = row.get("compactMetadata")
    nested = nested if isinstance(nested, dict) else {}
    trigger = row.get("trigger", nested.get("trigger"))
    uuid = row.get("uuid")
    if trigger != "auto" or not isinstance(uuid, str) or not uuid:
        return None
    pre_tokens = row.get("preTokens", nested.get("preTokens"))
    at = row.get("timestamp")
    return {"uuid": uuid, "at": at if isinstance(at, str) and _parsed(at) else None,
            "pre_tokens": pre_tokens if isinstance(pre_tokens, int) and not isinstance(pre_tokens, bool) else None}


def _noted_rows() -> list[dict]:
    """Every row of the file that reads as an object."""
    try:
        text = COMPACTED_FIRST_PATH.read_text(encoding="utf-8")
    except OSError:
        return []
    rows: list[dict] = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _is_noted(uuid: str) -> bool:
    return any(row.get("uuid") == uuid for row in _noted_rows())


def _note(row: dict) -> None:
    try:
        COMPACTED_FIRST_PATH.parent.mkdir(parents=True, exist_ok=True)
        with COMPACTED_FIRST_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        logger.warning("rollover: compacted mark not written uuid=%s", row["uuid"], exc_info=True)


def _parsed(value: object) -> datetime | None:
    """A time written as ISO 8601 (= `Z` or an offset; none = UTC), None when it is not one."""
    if not isinstance(value, str):
        return None
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    return at if at.tzinfo is not None else at.replace(tzinfo=UTC)
