"""What the once-a-day digest of what stands still tells, and to whom: tasks and requests past their due day (to the tier that holds them, and from two days
past to the tier that asked), rows done (to the tier that asked), projects with everything under them done (to their owner) and `assigned` notices given up
(to the tier that gave the row). What was told once is a `patrolled` line of the record of the row. Pure: it takes the rows, the record and the day and
answers. Used by `service/stall_digest_service.py`; the words are `rules/stall_digest_text.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Callable, Mapping, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.pending_notice import PendingNotice
from backend.deck.rules.dates import parse_date, parse_time
from backend.deck.rules.derived_progress import DerivedState, derive_all
from backend.deck.rules.party_form import DEFAULT_TIER, SEPARATOR, TIERS_FOLDER
from backend.deck.rules.request_recheck import giving_line_of
from backend.deck.rules.tier_writers import last_writers_of_tiers
from backend.deck.vocabulary import CLOSED_STATES, EventKind, Level, State, WriterKind

# How many days past its due a row is before the tier that asked for it is told too.
LATE_DAYS_FOR_REQUESTER = 2
# How many rows of one kind a digest names; the rest are counted and come in a later digest.
LINES_PER_SECTION = 25

# The keys of the `patrolled` lines that keep what was told: the due day the asker was told of, that a done row was told, that a project was
# told as ready (False once it is not ready any more) and the id of the given up notice that was told.
LATE_KEY = "digest_late"
DONE_KEY = "digest_done"
READY_KEY = "digest_done_ready"
GIVEN_UP_KEY = "digest_gave_up"

_ROW_LEVELS = frozenset({Level.TASK, Level.SUBTASK})
_STALLED_STATES = frozenset({State.TODO, State.DOING})

# The machine a writer's tab is on: None for this machine.
MachineOf = Callable[[str], "str | None"]


class Section(StrEnum):
    """The kinds of a digest, in the order they are listed."""

    OVERDUE = "overdue"
    LATE_REQUEST = "late_request"
    DONE_REQUEST = "done_request"
    DONE_READY = "done_ready"
    GIVEN_UP = "given_up"


@dataclass(frozen=True, slots=True)
class BookState:
    """What the judgement reads of a book. `events` are all the lines of the record, oldest first; `given_up` the `assigned` notices given up since
    the first look; `started_at` that first look (nothing done before it is told)."""

    items: Sequence[Item]
    events: Sequence[Event]
    done_times: Mapping[int, str]
    given_up: Sequence[PendingNotice]
    today: date
    started_at: datetime
    machine_of: MachineOf


@dataclass(frozen=True, slots=True)
class Finding:
    """One row one recipient is to be told of; `mark` is the line to keep once it is told (None for what is told every day)."""

    to: str
    section: Section
    item_id: int
    due: str | None = None
    mark: tuple[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class Digest:
    """What one recipient is told in one message: the rows it names, and how many of each kind it leaves for a later one."""

    to: str
    listed: tuple[Finding, ...]
    rest: Mapping[Section, int]

    @property
    def row_count(self) -> int:
        return len(self.listed) + sum(self.rest.values())


def findings_of(state: BookState) -> list[Finding]:
    """Everything the book holds that someone is to be told of now."""
    record = _by_row(state.events)
    places = _Places(state)
    found: list[Finding] = []
    for item in state.items:
        if item.level in _ROW_LEVELS:
            found += _of_row(state, places, item, record.get(item.id or 0, ()))
    found += _ready_projects(state, places, record)
    found += _given_up(state, places, record)
    return found


def digests_of(findings: Sequence[Finding]) -> list[Digest]:
    """`findings` as one digest for each recipient, by recipient; each kind oldest due day first, at most `LINES_PER_SECTION` rows."""
    by_recipient: dict[str, list[Finding]] = {}
    for finding in findings:
        by_recipient.setdefault(finding.to, []).append(finding)
    digests: list[Digest] = []
    for to, owed in sorted(by_recipient.items()):
        listed: list[Finding] = []
        rest: dict[Section, int] = {}
        for section in Section:
            of_section = sorted((one for one in owed if one.section is section), key=lambda one: (one.due or "", one.item_id))
            listed += of_section[:LINES_PER_SECTION]
            if len(of_section) > LINES_PER_SECTION:
                rest[section] = len(of_section) - LINES_PER_SECTION
        digests.append(Digest(to, tuple(listed), rest))
    return digests


def projects_no_longer_ready(items: Sequence[Item], events: Sequence[Event]) -> list[int]:
    """The projects told as ready that are not ready now, so that they are told again when they get there again."""
    record = _by_row(events)
    derived = derive_all(items)
    return [item.id or 0 for item in items
            if item.level is Level.PROJECT and _was_told_ready(record.get(item.id or 0, ())) and not _is_ready(item, derived)]


class _Places:
    """Where a recipient is: the address of the tier that holds a row and of the tier that asked for it."""

    def __init__(self, state: BookState) -> None:
        self._machine_of = state.machine_of
        self._writers = last_writers_of_tiers(state.events, {item.id or 0: item.assignee for item in state.items})

    def holder(self, tier: str) -> str:
        """The tier `tier` on the machine its tab wrote from last."""
        writer = self._writers.get(tier)
        return self._address(tier, writer)

    def requester(self, item: Item, record: Sequence[Event]) -> tuple[str, str] | None:
        """`(tier, address)` of who made the row or last gave it to someone; None for the operator or a line that names no tier."""
        line = giving_line_of(record)
        if line is None or line.writer_kind is WriterKind.HUMAN:
            return None
        tier = str(line.payload.get("by_tier") or item.owner or "")
        return (tier, self._address(tier, line.writer_id)) if _is_tier(tier) else None

    def _address(self, tier: str, writer: str | None) -> str:
        machine = self._machine_of(writer) if writer else None
        return f"{machine}{SEPARATOR}{tier}" if machine else tier


def _is_tier(text: str | None) -> bool:
    """Whether `text` is a tier id (not the operator, a person's name or nothing)."""
    agent, separator, tier = (text or "").partition(SEPARATOR)
    return bool(agent and separator) and (tier == DEFAULT_TIER or tier.startswith(f"{TIERS_FOLDER}/"))


def _is_held_row(item: Item) -> bool:
    """Whether the digest looks at the row at all: a tier holds it, and it is no proposal and no standing row."""
    return item.permanent_key is None and item.state is not State.PROVISIONAL and _is_tier(item.assignee)


def _of_row(state: BookState, places: _Places, item: Item, record: Sequence[Event]) -> list[Finding]:
    if not _is_held_row(item):
        return []
    number, holder = item.id or 0, item.assignee or ""
    asker = places.requester(item, record)
    if asker is not None and asker[0] == holder:
        asker = None
    if item.state is State.DONE:
        done_at = parse_time(state.done_times.get(number))
        if asker is None or done_at is None or done_at < state.started_at or _was_told(record, DONE_KEY, True):
            return []
        return [Finding(asker[1], Section.DONE_REQUEST, number, item.due, (DONE_KEY, True))]
    due = parse_date(item.due)
    if item.state not in _STALLED_STATES or due is None or due >= state.today:
        return []
    found = [Finding(places.holder(holder), Section.OVERDUE, number, item.due)]
    if asker is not None and (state.today - due).days >= LATE_DAYS_FOR_REQUESTER and not _was_told(record, LATE_KEY, item.due):
        found.append(Finding(asker[1], Section.LATE_REQUEST, number, item.due, (LATE_KEY, item.due)))
    return found


def _is_ready(item: Item, derived) -> bool:
    if item.state in CLOSED_STATES or item.state in (State.PROVISIONAL, State.SOMEDAY) or item.permanent_key is not None:
        return False
    below = derived.get(item.id or 0)
    return below is not None and below.state is DerivedState.DONE_READY


def _ready_projects(state: BookState, places: _Places, record: Mapping[int, Sequence[Event]]) -> list[Finding]:
    derived = derive_all(state.items)
    return [Finding(places.holder(item.owner or ""), Section.DONE_READY, item.id or 0, item.due, (READY_KEY, True))
            for item in state.items
            if item.level is Level.PROJECT and _is_tier(item.owner) and _is_ready(item, derived) and not _was_told_ready(record.get(item.id or 0, ()))]


def _given_up(state: BookState, places: _Places, record: Mapping[int, Sequence[Event]]) -> list[Finding]:
    """The rows whose `assigned` notice never arrived, still open and still the tier's, to the tier that gave them."""
    by_id = {item.id: item for item in state.items}
    found: list[Finding] = []
    for pending in state.given_up:
        item = by_id.get(pending.notice.item_id)
        if item is None or not _is_held_row(item) or item.state in CLOSED_STATES or item.state is State.WAITING or item.assignee != pending.notice.to:
            continue
        lines = record.get(item.id or 0, ())
        asker = places.requester(item, lines)
        if asker is None or asker[0] == item.assignee or _was_told(lines, GIVEN_UP_KEY, pending.id):
            continue
        found.append(Finding(asker[1], Section.GIVEN_UP, item.id or 0, item.due, (GIVEN_UP_KEY, pending.id)))
    return found


def _was_told(record: Sequence[Event], key: str, value: Any) -> bool:
    return any(event.kind is EventKind.PATROLLED and event.payload.get(key) == value for event in record)


def _was_told_ready(record: Sequence[Event]) -> bool:
    """Whether the last line about the project being ready says it was told (and it did not leave that state since)."""
    for event in reversed(record):
        if event.kind is EventKind.PATROLLED and READY_KEY in event.payload:
            return event.payload[READY_KEY] is True
    return False


def _by_row(events: Sequence[Event]) -> dict[int, list[Event]]:
    found: dict[int, list[Event]] = {}
    for event in events:
        found.setdefault(event.item_id, []).append(event)
    return found
