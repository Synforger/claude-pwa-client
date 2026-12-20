"""What the start's move of the tickets kept outside every boundary (`ticket_relocate.py`) remembers of its judgements, so that
a ticket whose answer cannot change is not judged again at every start: the codes a judgement ends in, the file that keeps the
remembered ones (`data/ticket_relocate_judged.json`, ticket id → one row), the fingerprint of the guard's rules, and whether a
remembered row still holds. Called by `ticket_relocate.py` and by the door `GET /tickets/relocate-stays`.

A row is `{"code", "sha", "rule", "opener_listed", "opener_folder", "at"}`: the code the judgement ended in, and the keys it
was made under (the sha-256 of the ticket's file, the fingerprint of the rules, whether the tab that opened the ticket is in
the tab list, the folder of that tab's tier, and the time in epoch seconds). It holds while every key is the same as now
and no more than `REMEMBER_SECONDS` have passed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable, NamedTuple

from backend._common import paths, state
from backend.terminal.tab_memo import tier_folder

MEMORY_NAME = "ticket_relocate_judged.json"

#: The codes a judgement ends in
FITS = "fits"
MOVED = "moved"
OPENER_REMOVED = "opener_removed"
OUTSIDE_BOUNDARY = "outside_boundary"
PLACE_SPLIT = "place_split"
NOT_FIT = "not_fit"
JUDGE_FAILED = "judge_failed"
NO_FILE = "no_file"
CHANGED_MEANWHILE = "changed_meanwhile"

#: The codes that are remembered: what a person has to decide, and no run of the same rules and the same ticket gives another
#: answer. `fits` is judged again at every start, so that a guard that became stricter is noticed; `moved` leaves the list of
#: tickets outside; the rest did not come to an answer.
REMEMBERED_CODES = frozenset({OPENER_REMOVED, OUTSIDE_BOUNDARY, PLACE_SPLIT, NOT_FIT})

#: How long a remembered judgement holds (= after it, the ticket is judged again)
REMEMBER_SECONDS = 7 * 24 * 60 * 60

#: The fields of a row and their types (`opener_listed` is a bool, `at` a number)
_TEXT_FIELDS = ("code", "sha", "rule", "opener_folder")


class Key(NamedTuple):
    """What a judgement of one ticket was made under, as it is now."""

    sha: str
    rule: str
    opener_listed: bool
    opener_folder: str


def memory_path() -> Path:
    """The file that keeps the remembered judgements."""
    return paths.DATA_DIR / MEMORY_NAME


def sha_of(text: str) -> str:
    """The sha-256 of a ticket's file."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rule_of(place_command: list[str], write_command: list[str], places: list[Path]) -> str:
    """The fingerprint of the guard's rules: the words of the two judgement commands, and the folders a ticket may be kept in
    (sorted). A ticket judged under other rules is judged again."""
    rules = {"place": place_command, "write": write_command, "places": sorted(str(place) for place in places)}
    return hashlib.sha256(json.dumps(rules, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def key_of(raw: str, rule: str, opener: str) -> Key:
    """The key a ticket (its file `raw`, opened by tab `opener`) is judged under now. A tab that is not in the tab list has no
    tier folder."""
    listed = opener in state.sessions_meta
    return Key(sha_of(raw), rule, listed, str(tier_folder(opener)) if listed else "")


def row_of(code: str, key: Key, now: float) -> dict:
    """The row that remembers a judgement that ended in `code` under `key` at `now`."""
    return {"code": code, "sha": key.sha, "rule": key.rule, "opener_listed": key.opener_listed,
            "opener_folder": key.opener_folder, "at": now}


def holds(row: dict, key: Key, now: float) -> bool:
    """Whether the remembered `row` answers for the ticket under `key` at `now` (every key the same, `at` not in the future,
    and at most `REMEMBER_SECONDS` old)."""
    same = (row["sha"], row["rule"], row["opener_listed"], row["opener_folder"]) == tuple(key)
    return same and 0 <= now - row["at"] <= REMEMBER_SECONDS


def is_remembered(code: str) -> bool:
    """Whether a judgement that ended in `code` is remembered."""
    return code in REMEMBERED_CODES


def is_valid(row: object, now: float) -> bool:
    """Whether `row` is a row this module wrote: every field there and of its type, a code that is remembered, and a time that
    is not in the future."""
    if not isinstance(row, dict):
        return False
    at = row.get("at")
    return (all(isinstance(row.get(field), str) for field in _TEXT_FIELDS) and row["code"] in REMEMBERED_CODES
            and isinstance(row.get("opener_listed"), bool) and isinstance(at, (int, float)) and not isinstance(at, bool)
            and at <= now)


def parse(text: str, now: float) -> tuple[dict[str, dict], list[str]]:
    """The rows of the file's `text` that are valid, and a sentence for each thing that was not (the whole file when it is not
    a JSON object, else one for each row). A row that is not valid is judged again."""
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return {}, ["the remembered judgements are not readable; every ticket is judged again"]
    rows = {ticket: row for ticket, row in data.items() if is_valid(row, now)}
    return rows, [f"the remembered judgement of {ticket} is not valid; it is judged again" for ticket in data if ticket not in rows]


def load(now: float) -> tuple[dict[str, dict], list[str]]:
    """The valid remembered rows, and the sentences of what could not be used (= for the log). Without the file, no rows."""
    try:
        text = memory_path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, ["no judgement is remembered yet; every ticket is judged"]
    except (OSError, UnicodeDecodeError):
        return {}, ["the remembered judgements are not readable; every ticket is judged again"]
    return parse(text, now)


def save(rows: dict[str, dict]) -> None:
    """Write the remembered rows whole (= the old file stays whole until the new one is there)."""
    paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
    state.atomic_write_text(memory_path(), json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True))


def stays_of(rows: dict[str, dict], status_of: Callable[[str], str | None]) -> dict[str, list[dict]]:
    """The tickets that were left where they are for a person to decide, by code (sorted by id): `{"id", "status"}` each,
    the status as `status_of` gives it (the index's, None for a ticket the index has no row of). A closed ticket is a record
    that went to Deck, so only an open one leaves something to decide."""
    stays: dict[str, list[dict]] = {}
    for ticket in sorted(rows):
        stays.setdefault(rows[ticket]["code"], []).append({"id": ticket, "status": status_of(ticket)})
    return stays


def judged_at_of(rows: dict[str, dict]) -> float | None:
    """The time (epoch seconds) of the newest remembered judgement, or None without one."""
    return max((row["at"] for row in rows.values()), default=None)
