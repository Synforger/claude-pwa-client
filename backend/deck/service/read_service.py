"""Reading Deck: one row, the rows under a parent, the rows of one assignee that are not done, the one order of what to do, the marks, the totals, what a project, a milestone and a theme come to from the rows under them
(the derived state, the progress, the situation and a theme's counts), the timeline of a page, the record and the lines of a row. Reads
only; writes none. Called by the HTTP and command mouths and by the screens.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Callable, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules import marks as marks_rules
from backend.deck.rules.operator_waits import operator_waits
from backend.deck.rules.dates import parse_time
from backend.deck.rules.derived_progress import Derived, derive_all
from backend.deck.rules.due_slips import due_slips
from backend.deck.rules.health_advice import advised_health, late_tasks
from backend.deck.rules.priority_order import RANKED_LEVELS, priority_order
from backend.deck.rules.milestone_progress import MilestoneProgress, milestone_progress_all
from backend.deck.rules.rows_under import rows_under
from backend.deck.rules.situation import Situation, situation_all
from backend.deck.rules.theme_counts import ThemeCounts, theme_counts_all
from backend.deck.rules.timeline_entries import TimelineEntry, timeline_of
from backend.deck.rules.totals import Totals, totals_of
from backend.deck.rules.working_children import working_children
from backend.deck.store import calendar_rows, event_log, item_rows, label_rows, link_rows, proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, EventKind, Health, Holding, Mark, State


def get_item(database: DeckDatabase, item_id: int) -> Item | None:
    with database.reading() as connection:
        return item_rows.get(connection, item_id)


def list_items(database: DeckDatabase) -> list[Item]:
    """Every row, by id."""
    with database.reading() as connection:
        return item_rows.list_all(connection)


def list_children(database: DeckDatabase, parent_id: int | None) -> list[Item]:
    """The rows under `parent_id` (the goals for `None`), in their position."""
    with database.reading() as connection:
        return item_rows.list_children(connection, parent_id)


def list_assigned(database: DeckDatabase, assignee: str, *, today: date | None = None) -> list[Item]:
    """The rows whose assignee is `assignee` and that are neither done nor cancelled, in the one order of what to do
    (tasks and subtasks first, in their order; a goal or a project after them)."""
    with database.reading() as connection:
        mine = item_rows.list_assigned_open(connection, assignee)
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return _in_the_one_order(mine, priority_order(everything, links, today or database.today()))


def list_mine(database: DeckDatabase, tier_id: str, *, today: date | None = None) -> list[tuple[Item, tuple[Holding, ...]]]:
    """The rows a tier holds that are neither done nor cancelled nor provisional (those wait for the operator: `count_provisional_mine`; a row put
    back to provisional is not one of them: it carries a mark and is held as the row it was, `list_back_marked_mine`), each with how it holds it: the rows assigned to it (`list_assigned`), the tasks under a project it owns and the rows in review it is the
    reviewer of, a row that is several having each word. In the one order of what to do."""
    held, everything, links = _held_by(database, tier_id)
    marked = _back_marks(database)
    ordered = _in_the_one_order([item for item, _ in held if item.state is not State.PROVISIONAL or item.id in marked],
                                priority_order(everything, links, today or database.today()))
    how = dict((item.id, kinds) for item, kinds in held)
    return [(item, how[item.id]) for item in ordered]


def count_provisional_mine(database: DeckDatabase, tier_id: str) -> int:
    """How many provisional rows the tier holds, counted the way `list_mine` holds: the rows `list_mine` leaves out (a row put back is not one)."""
    marked = _back_marks(database)
    return sum(1 for item, _ in _held_by(database, tier_id)[0] if item.state is State.PROVISIONAL and item.id not in marked)


def list_back_marked_mine(database: DeckDatabase, tier_id: str) -> list[tuple[Item, State]]:
    """The rows the tier holds that carry the mark of having been put back to provisional (the shape the operator has not confirmed), each with the
    state it was put back from, whatever state it is in now: `list_mine` has them like any row, and `mine` says which they are."""
    marked = _back_marks(database)
    return [(item, marked[item.id or 0]) for item, _ in _held_by(database, tier_id)[0] if item.id in marked]


def _back_marks(database: DeckDatabase) -> dict[int, State]:
    """{row number: the state it was put back from} for each open row that carries the mark."""
    with database.reading() as connection:
        found = proposal_rows.live_back_marks(connection)
        rows = {number: item_rows.get(connection, number) for number in found}
    return {number: State(kept) for number, kept in found.items() if rows[number] is not None and rows[number].state not in CLOSED_STATES}


def count_provisional_open(database: DeckDatabase) -> int:
    """How many provisional tasks and subtasks the file has: the rows `ordered_items` leaves out."""
    return sum(1 for item in list_items(database) if item.state is State.PROVISIONAL and item.level in RANKED_LEVELS)


def _held_by(database: DeckDatabase, tier_id: str) -> tuple[list[tuple[Item, tuple[Holding, ...]]], list[Item], list[Link]]:
    """The rows `tier_id` holds, each with how (assigned, owner, reviewer of a row in review, or several), then every row and every line of the file."""
    with database.reading() as connection:
        assigned = item_rows.list_assigned_open(connection, tier_id)
        owned = item_rows.list_open_tasks_under_owner(connection, tier_id)
        to_review = item_rows.list_in_review_of(connection, tier_id)
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    holding: dict[int, set[Holding]] = {}
    found: dict[int, Item] = {}
    for kind, rows in ((Holding.ASSIGNEE, assigned), (Holding.OWNER, owned), (Holding.REVIEWER, to_review)):
        for item in rows:
            found[item.id or 0] = item
            holding.setdefault(item.id or 0, set()).add(kind)
    return [(item, tuple(kind for kind in Holding if kind in holding[item_id])) for item_id, item in found.items()], everything, links


def _in_the_one_order(rows: list[Item], ranked: list[Item]) -> list[Item]:
    """`rows` in the order of `ranked` (the one order of what to do); the rows it leaves out come after, by id."""
    rank = {item.id: place for place, item in enumerate(ranked)}
    return sorted(rows, key=lambda item: (item.id not in rank, rank.get(item.id, 0), item.id or 0))


def ordered_items(database: DeckDatabase, *, today: date | None = None) -> list[Item]:
    """The open tasks and subtasks of the whole file in the one order of what to do."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return priority_order(everything, links, today or database.today())


def done_times_of_all(database: DeckDatabase) -> dict[int, str]:
    """The time each row was last moved into done (the line of its record that says so), by id; a row never done is left out."""
    with database.reading() as connection:
        return event_log.done_times(connection)


def event_titles(database: DeckDatabase, entry_ids: Sequence[str]) -> dict[str, str]:
    """The title of each event of the book named in `entry_ids` that a calendar of the book holds, by id."""
    with database.reading() as connection:
        found = {entry_id: calendar_rows.entry_title_of(connection, entry_id) for entry_id in dict.fromkeys(entry_ids)}
    return {entry_id: title for entry_id, title in found.items() if title is not None}


def state_times_of_all(database: DeckDatabase) -> dict[int, str]:
    """The time of the last line of the record that wrote the state of each row (made it or moved it), by id."""
    with database.reading() as connection:
        return event_log.state_times(connection)


def marks_of_all(database: DeckDatabase, *, today: date | None = None, now: datetime | None = None) -> dict[int, list[Mark]]:
    """The marks of every row that has any, by id. The days a row has been quiet are counted from the last line of its
    record, and the pushes of its due day from the lines that moved it."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        last_times = event_log.last_times(connection)
        slips = due_slips(event_log.read_due_changes(connection))
        links = link_rows.list_all(connection)
    last_changed = {item_id: moment for item_id, text in last_times.items() if (moment := parse_time(text)) is not None}
    return marks_rules.all_marks(everything, today or database.today(), now or parse_time(database.now()), last_changed, slips, links)


def operator_waits_of_all(database: DeckDatabase) -> dict[int, list[int]]:
    """For each open row that waits behind a row waiting for the operator, the numbers of those rows, by id."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return operator_waits({item.id or 0: item for item in everything}, links)


def review(database: DeckDatabase, *, today: date | None = None, now: datetime | None = None) -> list[tuple[Item, list[Mark]]]:
    """The rows that are not done and have a mark of the review (past its date, a date within 3 days, a wait that names its
    condition, a wait quiet for 5 days, a `someday` quiet for 14), each with those marks; by id."""
    marks = marks_of_all(database, today=today, now=now)
    shown = {item_id: [mark for mark in found if mark in marks_rules.REVIEW_MARKS] for item_id, found in marks.items()}
    return [(item, shown[item.id]) for item in list_items(database) if item.id in shown and shown[item.id]]


def health_advice(database: DeckDatabase, *, today: date | None = None) -> dict[int, Health]:
    """The health Deck advises for each goal and project where it differs from what the owner set."""
    everything = list_items(database)
    day = today or database.today()
    found: dict[int, Health] = {}
    for item in everything:
        advice = advised_health(item, everything, day)
        if advice is not None and advice is not item.health:
            found[item.id or 0] = advice
    return found


def late_task_titles(database: DeckDatabase, *, today: date | None = None) -> dict[int, list[str]]:
    """For each goal and project that has late tasks under it, their titles (the obstacle it shows)."""
    everything = list_items(database)
    day = today or database.today()
    found = {item.id or 0: [row.title for row in late_tasks(item, everything, day)] for item in everything}
    return {item_id: titles for item_id, titles in found.items() if titles}


def working_children_of_subtasks(database: DeckDatabase, is_working_child: Callable[[str], bool]) -> dict[int, int]:
    """For each open subtask, how many child tabs that took it up are working now (`is_working_child` says it of a conversation)."""
    return working_children(list_items(database), events_of(database), is_working_child)


def derived_of_all(database: DeckDatabase) -> dict[int, Derived]:
    """The derived state and the progress of every project, by id (worked out from the rows under them; none is kept)."""
    return derive_all(list_items(database))


def situations_of_all(database: DeckDatabase, *, today: date | None = None) -> dict[int, Situation]:
    """How every project and milestone is going (on track, at risk, late) with the reasons, by id."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return situation_all(everything, links, today or database.today())


def milestone_progress_of_all(database: DeckDatabase) -> dict[int, MilestoneProgress]:
    """How many of its projects and how many of its direct tasks are done, of every milestone, by id (worked out from the rows; none is kept)."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return milestone_progress_all(everything, links)


def theme_counts_of_all(database: DeckDatabase, *, today: date | None = None) -> dict[int, ThemeCounts]:
    """How many rows are open and how many of them are late under every theme, by id (a theme says nothing else of what is under it)."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
    return theme_counts_all(everything, links, today or database.today())


def timeline_under(database: DeckDatabase, item_id: int) -> list[TimelineEntry] | None:
    """The timeline of the page of a row, newest first: what was done, decided and answered in the row and under it (under a milestone: in the projects tied to it and under them). None for a row that is not there."""
    with database.reading() as connection:
        everything = item_rows.list_all(connection)
        links = link_rows.list_all(connection)
        record = event_log.read(connection)
        done_times = event_log.done_times(connection)
    subject = next((item for item in everything if item.id == item_id), None)
    if subject is None:
        return None
    scope = [subject, *rows_under(subject, everything, links)]
    kept = {row.id for row in scope}
    return timeline_of(scope, [event for event in record if event.item_id in kept], done_times)


def totals_under(database: DeckDatabase, item_id: int) -> Totals:
    """The estimates and the actuals added up from the leaves under (and in) the row."""
    return totals_of(item_id, list_items(database))


def notes_of(database: DeckDatabase, item_id: int) -> list[Event]:
    """The entries of the work done on a row (the `logged` lines of its record), newest first."""
    return [event for event in reversed(events_of(database, item_id)) if event.kind is EventKind.LOGGED]


def events_of(database: DeckDatabase, item_id: int | None = None) -> list[Event]:
    """The record of one row (of every row for `None`), oldest first."""
    with database.reading() as connection:
        return event_log.read(connection, item_id)


def links_of(database: DeckDatabase, item_id: int) -> list[Link]:
    """The lines that start at, or end at, the row."""
    with database.reading() as connection:
        return link_rows.list_of_item(connection, item_id)


def labels_of(database: DeckDatabase, item_id: int) -> list[str]:
    with database.reading() as connection:
        return label_rows.names_of(connection, item_id)


def labels_by_item(database: DeckDatabase) -> dict[int, list[str]]:
    """The labels of every row that has any, by row id."""
    with database.reading() as connection:
        return label_rows.names_by_item(connection)


def list_links(database: DeckDatabase) -> list[Link]:
    """Every line between rows, by id."""
    with database.reading() as connection:
        return link_rows.list_all(connection)
