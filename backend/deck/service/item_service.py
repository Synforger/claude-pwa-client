"""Make a row, change its fields, move its state, answer a question of the operator's, put the siblings in a new order. Every
write takes the writer (a kind and an id; the mouth that received the write decides them, this file records them), is
judged by `rules/`, is written in one transaction together with its lines of the record, and gives back the tabs to tell.
A refused write raises `Refused` and writes nothing. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Mapping, Sequence

from backend.deck.item import ACTUAL_FIELDS, ESTIMATE_FIELDS, FIELD_NAMES, Item
from backend.deck.notice import Notice
from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules import change_events
from backend.deck.rules.approval_line import (
    GUARDED_TEXT_FIELDS, PROJECT_REVIEWED_FIELDS, REVIEW_KEY, Requester, cancel_is_reviewed, cancel_problems, has_grounds,
    reorder_is_reviewed, reorder_problems, requester_of, reviewed_fields, writer_words,
)
from backend.deck.rules.dates import parse_time
from backend.deck.rules.deadline_rules import BROUGHT_BACK_STATES, parent_date_problems
from backend.deck.rules.edit_rules import edit_problems, unknown_or_fixed_fields
from backend.deck.rules.notices import answer_notice, assigned_notice, dependents_of, did_notice, review_asked_notice, review_dropped_notice, unblocked_notices
from backend.deck.rules.confirm_rules import CLOSED_WITH_ROWS_BELOW, confirm_problems, open_below_problems
from backend.deck.rules.required_fields import given_owner_problems, given_parent_problems, is_blank, item_problems
from backend.deck.rules.said_evidence import evidence_with_said
from backend.deck.rules.state_moves import back_problems, move_problems
from backend.deck.rules.theme_links import makes_theme_cycle
from backend.deck.rules.wait_rules import wait_problems
from backend.deck.rules.why_end_rules import done_problems, write_problems
from backend.deck.service import link_service, wait_line_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.service.estimate_rollup_service import roll_up_from
from backend.deck.service.follow_targets import follow_target_problems
from backend.deck.service.item_insert import checked_insert
from backend.deck.service.label_service import attach_listed
from backend.deck.service.milestone_question_service import refresh_within
from backend.deck.service.proposal_attach import attach_row
from backend.deck.store import event_log, item_rows, link_rows, proposal_rows
from backend.deck.store.deck_database import DeckDatabase, company_of
from backend.deck.vocabulary import CLOSED_STATES, EventKind, Health, Level, LinkKind, State
from backend.deck.wait_ask import WaitAsk
from backend.deck.writer import Writer


# What the line of the record says of a value the client counted itself (`fill_actuals`), in the `auto` key of its details.
AUTO_FILLED = "cost_record"
# The key a line of the record carries when a row that was still provisional is closed (done or cancelled) without being confirmed first: it
# was closed as it stood, and the entries that put it forward are settled, so it leaves its bundle.
KEPT_PROVISIONAL_KEY = "kept_provisional"
# What a mouth may not set when it makes a row from the fields it received: the row's own bookkeeping and the keys the service
# fills in (a standing row of an older book is not made here, an outside list's key through `upsert_by_source`).
NOT_FROM_FIELDS = frozenset({"id", "position", "created_at", "updated_at", "permanent_key", "source_name", "source_id",
                             "work_path", "question_due", "since_last", "now_state", "outcomes", "review_note", "review_passed_at"})


def item_from_fields(fields: Mapping[str, Any]) -> Item:
    """A new row from the fields a mouth received (`level`, `parent_id`, `title` and the rest, as words: a state or a health as
    its text, the candidates as a list). Raises `Refused` for a field that is not one of the row's or that the mouth may not
    set, and for a value that is not of its kind."""
    unknown = [name for name in fields if name not in FIELD_NAMES or name in NOT_FROM_FIELDS]
    if unknown:
        raise Refused([f"field_not_allowed:{name}" for name in unknown])
    return Item(**_coerce_values(fields))


def create_item(database: DeckDatabase, writer: Writer, item: Item, *, at: str | None = None) -> Item:
    """Add a row at the end of its siblings. `item` carries the level, the parent and the fields; the id, the position and
    the times are set here (`at` names the time the record keeps, the time now when left out). A tab may make a row in any
    open state; a standing row is not made here."""
    return make_item(database, writer, item, at=at).item


def make_item(database: DeckDatabase, writer: Writer, item: Item, *, at: str | None = None,
              proposal: str | None = None, words: ProposalWords | None = None, labels: Sequence[str] = (),
              wait: WaitAsk = WaitAsk()) -> ChangeResult:
    """`create_item` that also gives back the tab to tell: the tier the row was given to (not the operator, not the writer's own).
    A provisional row a tab makes is put into a proposal in the same transaction: the one named `proposal`, else the tab's of the
    day, with the texts of `words` when they are given. A `proposal` with a row that is not provisional is refused, and so is one that
    makes a new bundle without its summary, reason and context (the door of the proposals names a `proposal`; the others do not).
    The `labels` (names on the list of the book) are tied to the row in the same transaction, each with its line of the record as
    `label_add` does; a name that is not on the list refuses the whole write (`label_not_listed:<name>`) and no row is made."""
    now = database.stamp(at)
    with database.transaction() as connection:
        if proposal is not None and item.state is not State.PROVISIONAL:
            raise Refused(["proposal_row_not_provisional"])
        made = checked_insert(connection, now, writer, item)
        if _is_milestone_task(made, item_rows.ancestors_of(connection, made.parent_id)):
            refresh_within(connection, now)
        if made.state is State.PROVISIONAL and not writer.is_human:
            attach_row(connection, now, writer, made.id or 0, proposal, words, require=proposal is not None)
        for name in labels:
            attach_listed(connection, now, writer, made.id or 0, name)
        wait_line_service.check_within(connection, now, writer, None, made, wait)
        return _inserted(made, writer)


def update_item(database: DeckDatabase, writer: Writer, item_id: int, changes: Mapping[str, Any], *, at: str | None = None,
                wait: WaitAsk = WaitAsk()) -> ChangeResult:
    """Change fields of a row. `changes` names only what changes (`EDITABLE_FIELDS`; the state moves with `move_state`).
    `at` names the time the record keeps (the time now when left out)."""
    now = database.stamp(at)
    with database.transaction() as connection:
        before, _ = _load(connection, item_id)
        result = _update(connection, now, writer, item_id, changes)
        wait_line_service.check_within(connection, now, writer, before, result.item, wait)
        return result



def _theme_due_problems(after: Item, above: Sequence[Item]) -> list[str]:
    """A proposal confirmed under a theme must hold a due day, as a row made there does; the rest of the span (a start under a dated row) is not asked of it."""
    return [problem for problem in parent_date_problems(None, after, above)
            if problem == "missing_field:due" and any(row.level is Level.GOAL and row.permanent_key is None for row in above)]

def move_state(database: DeckDatabase, writer: Writer, item_id: int, to_state: State | str, *, reason: str | None = None,
               evidence: str | None = None, session_id: str | None = None, filled: Mapping[str, float] | None = None,
               substituted: Mapping[str, Mapping[str, str]] | None = None, due: str | None = None, at: str | None = None,
               changes: Mapping[str, Any] | None = None, wait: WaitAsk = WaitAsk()) -> ChangeResult:
    """Move a row to `to_state`. `reason` is the line a cancel needs, `evidence` the proof a task needs to be done, and
    `session_id` (only when starting, `doing`) the conversation that takes the work up, kept in the record. `due` is the due day
    the move writes with it: a row put away for `someday` holds none, so the move drops the one it has, and a row brought back from
    `someday` under a row that holds a date is asked for one (`rules/deadline_rules.py`).
    `filled` is the actuals the client counted from the cost records (`{actual field: value}`): each one the row has no value
    for is written, with a line of the record that says it was filled in by itself (`"auto": "cost_record"`), in the same
    transaction as the move, so a move that is refused leaves none of it. `substituted` is, by actual field, the models a
    value counts at another's price (`{model: that one}`), kept in that value's line as `substitute_prices`. `at` names the
    time the record keeps.
    A wait is written whole: the `depends` lines of `wait`, then the fields `changes` (whom it waits on, the condition, the next check), then the move."""
    now = database.stamp(at)
    with database.transaction() as connection:
        if filled:
            _fill_actuals(connection, now, writer, item_id, filled, substituted or {})
        before, _ = _load(connection, item_id)
        for other_id in wait.depends:
            link_service.add_within(connection, now, writer, item_id, LinkKind.DEPENDS, other_id)
        changed = _update(connection, now, writer, item_id, changes) if changes else None
        moved = _move(connection, now, writer, item_id, State(to_state), reason, evidence, session_id, due)
        wait_line_service.check_within(connection, now, writer, before, moved.item, wait)
        return moved if changed is None else ChangeResult(moved.item, (*changed.notices, *moved.notices))


def start_item(database: DeckDatabase, writer: Writer, item_id: int, session_id: str, *, at: str | None = None) -> ChangeResult:
    """Take a row up: move it to `doing` and write `session_id`, the conversation that takes the work, into the record as a
    `started` line. A row that is already `doing` is not moved; the line is added all the same, so that a
    session taking over from another leaves a point to cut the actuals at."""
    if not session_id.strip():
        raise Refused(["session_id_required"])
    now = database.stamp(at)
    with database.transaction() as connection:
        before, _ = _load(connection, item_id)
        if before.state is not State.DOING:
            return _move(connection, now, writer, item_id, State.DOING, None, None, session_id)
        event_log.append(connection, item_id, now, writer, EventKind.STARTED, {"session_id": session_id})
        return ChangeResult(before)


def set_work_path(database: DeckDatabase, writer: Writer, item_id: int, work_path: str, *, at: str | None = None) -> ChangeResult:
    """Write where a row keeps its writing (`work_path`, from the agent's folder). It is not a field `update_item` changes: only the mouth that
    makes the folder (`doors/work_door.py`) writes it, and the record says it as a change of that field."""
    now = database.stamp(at)
    with database.transaction() as connection:
        before, _ = _load(connection, item_id)
        if before.work_path == work_path:
            return ChangeResult(before)
        after = before.with_changes(work_path=work_path, updated_at=now)
        item_rows.replace(connection, after)
        event_log.append(connection, item_id, now, writer, EventKind.FIELDS_CHANGED, {"work_path": {"from": before.work_path, "to": work_path}})
        return ChangeResult(after)


def add_log_line(database: DeckDatabase, writer: Writer, item_id: int, *, what: str, decided: str | None = None, next_step: str | None = None,
                 at: str | None = None) -> Item:
    """Write one entry of the work done on a row into the row's record (a `logged` line: what happened, what was decided, the next step), whether the row has a folder or not. The row is
    touched (`updated_at`) so that a screen that has it open reads its record again. Raises `Refused` (`not_found`, `missing_field:what`). → the row."""
    if is_blank(what):
        raise Refused(["missing_field:what"])
    now = database.stamp(at)
    with database.transaction() as connection:
        before, _ = _load(connection, item_id)
        payload = {name: value.strip() for name, value in (("what", what), ("decided", decided), ("next", next_step)) if value is not None and value.strip()}
        touched = before.with_changes(updated_at=now)
        item_rows.replace(connection, touched)
        event_log.append(connection, item_id, now, writer, EventKind.LOGGED, payload)
        return touched


def record_actual(database: DeckDatabase, writer: Writer, item_id: int, *, head_pct: float | None = None,
                  children_pct: float | None = None, hours: float | None = None, at: str | None = None) -> ChangeResult:
    """Write the actuals of a row: the head's % and the children's % of the 7-day window, and hours (the value is given, never counted
    here). Only the numbers given are written; each change is a line of the record."""
    given = dict(zip(ACTUAL_FIELDS, (head_pct, children_pct, hours)))
    changes = {name: value for name, value in given.items() if value is not None}
    if not changes:
        raise Refused(["nothing_to_record"])
    return update_item(database, writer, item_id, changes, at=at)


def upsert_by_source(database: DeckDatabase, writer: Writer, source_name: str, source_id: str, fields: Mapping[str, Any], *,
                     at: str | None = None) -> ChangeResult:
    """Make the row of an outside list, or mend it: the row with this source key is changed in the fields named in `fields`
    (a line of the record for each field that changed), and when there is none it is made from them (the level and the
    parent are then named in `fields`; a row made with no state is made `provisional`, since what is moved from another
    list has no recommendation or candidates yet). A state in `fields` moves a row that is there. The level and the parent
    of a row that is there cannot change. `at` names the time the record keeps (a row moved from another list keeps the
    day it was written there)."""
    if not source_name.strip() or not source_id.strip():
        raise Refused(["source_needs_name_and_id"])
    unknown = [name for name in fields if name not in FIELD_NAMES or name in ("id", "source_name", "source_id", "review_note", "review_passed_at")]
    if unknown:
        raise Refused([f"field_not_allowed:{name}" for name in unknown])
    now = database.stamp(at)
    with database.transaction() as connection:
        existing = item_rows.find_by_source(connection, source_name, source_id)
        if existing is None:
            made_from = {**fields, "state": fields.get("state") or State.PROVISIONAL.value}
            made = checked_insert(connection, now, writer, Item(source_name=source_name, source_id=source_id, **_coerce_values(made_from)), from_outside_list=True)
            return _inserted(made, writer)
        return _mend(connection, now, writer, existing, dict(fields))


def answer_item(database: DeckDatabase, writer: Writer, item_id: int, answer: str, *, at: str | None = None) -> ChangeResult:
    """Record the answer to a row and close it, in one write: the operator deciding on the screen, or the tab that holds the
    question writing what the operator said in its conversation. A row that needs a human answer is refused to a tab unless the
    writer quotes the operator (`Writer.answers_human_row`). The words a tab carries are kept in the row as its proof."""
    now = database.stamp(at)
    with database.transaction() as connection:
        changes = {"answer": answer}
        if writer.operator_said and not writer.is_human:
            changes["done_evidence"] = evidence_with_said(_load(connection, item_id)[0].done_evidence, writer.operator_said)
        answered = _update(connection, now, writer, item_id, changes)
        if answered.item.state is State.DONE:
            return answered
        closed = _move(connection, now, writer, item_id, State.DONE, None, None, None)
        return ChangeResult(closed.item, (*answered.notices, *closed.notices))


def reorder_children(database: DeckDatabase, writer: Writer, parent_id: int | None, ordered_ids: Sequence[int], *,
                     at: str | None = None) -> list[Item]:
    """Put the rows under `parent_id` (the goals for `None`) in the order of `ordered_ids`, which must name each of them
    once. → the rows in their new order. `at` names the time the record keeps."""
    now = database.stamp(at)
    with database.transaction() as connection:
        children = item_rows.list_children(connection, parent_id)
        if sorted(ordered_ids) != sorted(child.id or 0 for child in children):
            raise Refused(["not_exactly_the_children"])
        _refuse(reorder_problems(children, writer))
        told = reorder_is_reviewed(children, writer)
        by_id = {child.id: child for child in children}
        for position, item_id in enumerate(ordered_ids):
            child = by_id[item_id]
            if child.position != position:
                item_rows.replace(connection, child.with_changes(position=position, updated_at=now))
                event_log.append(connection, item_id, now, writer, EventKind.REORDERED,
                                 {"from": child.position, "to": position, **({REVIEW_KEY: True} if told else {})})
        return item_rows.list_children(connection, parent_id)


def update_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, changes: Mapping[str, Any]) -> ChangeResult:
    """`update_item` inside a transaction the caller holds (a decision of a proposal writes several rows in one)."""
    return _update(connection, now, writer, item_id, changes)


def move_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, to_state: State, reason: str | None = None) -> ChangeResult:
    """`move_state` (with nothing but a reason) inside a transaction the caller holds."""
    return _move(connection, now, writer, item_id, to_state, reason, None, None)


def back_to_provisional_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, bundle: str) -> State:
    """Put an open row back to provisional inside a transaction the caller holds, on the operator's words the writer carries (`back_problems`).
    Only the state moves: the number, the parent, the title, the condition, the dates, the assignee and the record stay as they were, and the
    record gets a line that says it went back and in which bundle. → the state the row was in, which the bundle's entry keeps."""
    before, _ = _load(connection, item_id)
    _refuse(back_problems(before, writer))
    item_rows.replace(connection, before.with_changes(state=State.PROVISIONAL, updated_at=now))
    event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED,
                     {"from": before.state.value, "to": State.PROVISIONAL.value, "back_to_provisional": True, "proposal": bundle, **writer_words(writer)})
    return before.state


def restore_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, to_state: State, bundle: str) -> None:
    """Undo a `back_to_provisional_within` inside a transaction the caller holds: the bundle that put the row back is taken back, so the row is
    in the state it was in. Not a confirmation (the operator's word is not asked); only the withdrawal of a bundle calls it."""
    before, _ = _load(connection, item_id)
    if before.state is not State.PROVISIONAL:
        return
    item_rows.replace(connection, before.with_changes(state=to_state, updated_at=now))
    event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED,
                     {"from": State.PROVISIONAL.value, "to": to_state.value, "withdrawn": True, "proposal": bundle})


def reparent_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, parent_id: int | None) -> ChangeResult:
    """Put a row under another parent, at the end of its siblings, inside a transaction the caller holds. The parent must be of the level
    above the row's, and the dates the row holds must still fit under it. A row has no other way to move: the parent is fixed when it
    is made, and only an approved proposal moves it."""
    before, _ = _load(connection, item_id)
    if before.parent_id == parent_id:
        return ChangeResult(before)
    above = item_rows.ancestors_of(connection, parent_id)
    parent = above[0] if above else None
    if parent_id is not None and parent is None:
        raise Refused(["not_found"])
    if parent is not None and (parent.id == item_id or any(row.id == item_id for row in above)):
        raise Refused(["parent_loop"])
    if before.level is Level.GOAL and parent is not None and makes_theme_cycle(item_id, parent.id or 0, item_rows.list_all(connection), link_rows.list_all(connection)):
        raise Refused(["theme_cycle"])
    after = before.with_changes(parent_id=parent_id, position=item_rows.next_position(connection, parent_id), updated_at=now)
    _refuse(item_problems(after, parent) or given_parent_problems(after, parent) or parent_date_problems(before, after, above))
    item_rows.replace(connection, after)
    event_log.append(connection, item_id, now, writer, EventKind.FIELDS_CHANGED, {"parent_id": {"from": before.parent_id, "to": parent_id}})
    roll_up_from(connection, now, writer, before.parent_id)
    roll_up_from(connection, now, writer, parent_id)
    if _is_milestone_task(before, item_rows.ancestors_of(connection, before.parent_id)) or _is_milestone_task(after, above):
        refresh_within(connection, now)
    return ChangeResult(after)


def _is_milestone_task(item: Item, above: Sequence[Item]) -> bool:
    """Whether `item` is a task directly under a milestone (`above` are the rows above it, nearest first), so that it counts in the question Deck puts on the milestone."""
    return item.level is Level.TASK and bool(above) and above[0].level is Level.MILESTONE


def _inserted(made: Item, writer: Writer) -> ChangeResult:
    notice = assigned_notice(None, made, writer)
    return ChangeResult(made, (notice,) if notice else (), created=True)


def _fill_actuals(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, values: Mapping[str, float],
                  substituted: Mapping[str, Mapping[str, str]]) -> None:
    """Write the actuals of `values` that the row has no value for (a value that is there is not touched)."""
    before, _ = _load(connection, item_id)
    empty = {name: value for name, value in values.items() if name in ACTUAL_FIELDS and getattr(before, name) is None}
    if empty:
        _update(connection, now, writer, item_id, empty, auto=AUTO_FILLED, substituted=substituted)


def _refuse(problems: list[str]) -> None:
    if problems:
        raise Refused(list(dict.fromkeys(problems)))


def _load(connection: sqlite3.Connection, item_id: int) -> tuple[Item, Item | None]:
    item = item_rows.get(connection, item_id)
    if item is None:
        raise Refused(["not_found"])
    return item, item_rows.get(connection, item.parent_id) if item.parent_id is not None else None


def _coerce_values(changes: Mapping[str, Any]) -> dict[str, Any]:
    """The values of `changes` as an `Item` holds them (a health given as text, a list of candidates)."""
    try:
        return _typed(changes)
    except ValueError as error:
        raise Refused([f"invalid_value:{error}"]) from error


def _typed(changes: Mapping[str, Any]) -> dict[str, Any]:
    values = dict(changes)
    for name, kind in (("level", Level), ("state", State)):
        if name in values:
            values[name] = kind(values[name])
    if values.get("health") is not None:
        values["health"] = Health(values["health"])
    if "candidates" in values:
        values["candidates"] = tuple(values["candidates"] or ())
    if "needs_human" in values:
        values["needs_human"] = bool(values["needs_human"])
    if "reviewer" in values:
        values["reviewer"] = (values["reviewer"] or "").strip() or None
    return values


def _update(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, changes: Mapping[str, Any], *,
            auto: str | None = None, substituted: Mapping[str, Mapping[str, str]] | None = None,
            from_outside_list: bool = False) -> ChangeResult:
    before, _ = _load(connection, item_id)
    above = item_rows.ancestors_of(connection, before.parent_id)
    parent = above[0] if above else None
    _refuse(unknown_or_fixed_fields(changes))
    values = _coerce_values(changes)
    if "reviewer" in values and values["reviewer"] != before.reviewer:
        values.update(_with_another_reviewer(before, values["reviewer"]))
    after = before.with_changes(**values)
    if after == before:
        return ChangeResult(before)
    requester = _requester_for_words(connection, before, after, writer)
    _refuse([*edit_problems(before, after, above, writer, requester, item_rows.list_children(connection, item_id), from_outside_list=from_outside_list),
             *([] if from_outside_list or writer.is_human else write_problems(before, after, company_book=company_of(connection))),
             *follow_target_problems(connection, before, after)])
    told = frozenset() if from_outside_list else reviewed_fields(before, after, requester, writer)
    if after.state is State.PROVISIONAL and not writer.is_human and not from_outside_list and _back_mark_of(connection, before) is None:
        _refuse(confirm_problems(after, parent))
    after = after.with_changes(updated_at=now)
    item_rows.replace(connection, after, answered_by=writer.id)
    if after.state is not before.state:
        event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED, {"from": before.state.value, "to": after.state.value})
    for kind, details in change_events.field_events(before, after, frozenset(values) - {"state"}):
        details = {**details, "auto": auto} if auto else details
        for name in (substituted or {}).keys() & details.keys():
            details = {**details, "substitute_prices": dict(substituted[name])}
        details = {**details, **writer_words(writer)} if kind is EventKind.ASSIGNEE_CHANGED else details
        event_log.append(connection, item_id, now, writer, kind, {**details, REVIEW_KEY: True} if told & details.keys() else details)
    if any(getattr(before, name) != getattr(after, name) for name in ESTIMATE_FIELDS):
        roll_up_from(connection, now, writer, after.parent_id)
    notices = [notice for notice in (answer_notice(before, after, parent), assigned_notice(before, after, writer),
                                     review_asked_notice(before, after, writer), review_dropped_notice(before, after, writer)) if notice]
    return ChangeResult(after, tuple(notices))


def _with_another_reviewer(before: Item, reviewer: str | None) -> dict[str, Any]:
    """What goes with a change of the reviewer: a pass was that reviewer's and is emptied; with nobody left to review, what was to be
    looked at is emptied too and a row that was in review is at work again."""
    values: dict[str, Any] = {"review_passed_at": None}
    if reviewer is None:
        values["review_note"] = None
        if before.state is State.REVIEW:
            values["state"] = State.DOING
    return values


def _requester_for_words(connection: sqlite3.Connection, before: Item, after: Item, writer: Writer) -> Requester | None:
    """Who asked for the row `before` when a tab changes its title, its condition or its deliverable (the words of a row the operator
    asked for or made are asked, the others' are told); the record is read only then."""
    changed = any(getattr(before, name) != getattr(after, name) for name in (*GUARDED_TEXT_FIELDS, *PROJECT_REVIEWED_FIELDS, "reviewer"))
    if not changed or has_grounds(writer):
        return None
    return requester_of(event_log.read(connection, before.id))


def _move(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, to_state: State,
          reason: str | None, evidence: str | None, session_id: str | None, due: str | None = None, *,
          from_outside_list: bool = False) -> ChangeResult:
    before, _ = _load(connection, item_id)
    above = item_rows.ancestors_of(connection, before.parent_id)
    parent = above[0] if above else None
    if session_id is not None and to_state is not State.DOING:
        raise Refused(["session_id_only_when_starting"])
    back = _back_mark_of(connection, before)
    if back is not None and to_state is back:
        return ChangeResult(_restore_marked(connection, now, writer, before, back))
    changes: dict[str, Any] = {"state": to_state, "updated_at": now}
    changes["cancel_reason"] = reason if to_state is State.CANCELLED else None
    if evidence is not None:
        changes["done_evidence"] = evidence
    if due is not None:
        changes["due"] = due
    elif to_state is State.SOMEDAY and not before.deadline:
        changes["due"] = None
    if before.state is State.WAITING and to_state is not State.WAITING:
        changes["next_check"] = None
    if to_state is State.DOING and before.start_actual is None:
        changes["start_actual"] = parse_time(now).astimezone().date().isoformat()
    after = before.with_changes(**changes)
    judged = before.with_changes(state=back) if back is not None else before
    # a row brought back from someday and a proposal confirmed come in as a made row: the move asks for the days the rows above ask of one (the span does not change, so judging it by `before` lets it through)
    brought_back = judged.state is State.SOMEDAY and to_state in BROUGHT_BACK_STATES
    confirming = back is None and before.state is State.PROVISIONAL and to_state not in CLOSED_STATES
    _refuse(move_problems(before, after, parent, writer, _prerequisites_of(connection, before), _open_below_standing(connection, before, to_state), back)
            or (confirm_problems(before, parent) if confirming else [])
            or (given_owner_problems(before) if confirming else [])
            or (done_problems(after, evidence) if to_state is State.DONE and not writer.is_human else [])
            or (wait_problems(before, after) if to_state is State.WAITING and not writer.is_human else [])
            or parent_date_problems(None if brought_back else judged, after, above)
            or (_theme_due_problems(after, above) if confirming else [])
            or _cancel_problems(connection, judged, above, writer, to_state, from_outside_list)
            or _open_below_closed(connection, before, to_state))
    item_rows.replace(connection, after)
    state_details: dict[str, Any] = {"from": before.state.value, "to": to_state.value}
    if to_state is State.CANCELLED and not from_outside_list and cancel_is_reviewed(judged, writer):
        state_details[REVIEW_KEY] = True
    if to_state is State.CANCELLED:
        state_details["reason"] = reason
    if before.state is State.PROVISIONAL and to_state in CLOSED_STATES:
        state_details[KEPT_PROVISIONAL_KEY] = True
        proposal_rows.settle_adds_of(connection, item_id, now)
    event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED, state_details)
    for kind, details in change_events.field_events(before, after, {"done_evidence", "start_actual", "due", "next_check"}):
        event_log.append(connection, item_id, now, writer, kind, details)
    if session_id is not None:
        event_log.append(connection, item_id, now, writer, EventKind.STARTED, {"session_id": session_id})
    if before.level is Level.PROJECT or _is_milestone_task(before, above):
        refresh_within(connection, now)
    notices = _resolve_dependents(connection, now, writer, after) if to_state is State.DONE else []
    if to_state is State.DONE and (did := did_notice(before, after, writer)) is not None:
        notices.append(did)
    return ChangeResult(after, tuple(notices))


def _back_mark_of(connection: sqlite3.Connection, item: Item) -> State | None:
    """The state a provisional row was put back from, when it still carries that mark (its shape waits for the operator and nothing else does);
    None for a row that is not provisional and for a row made provisional (a proposal)."""
    if item.state is not State.PROVISIONAL:
        return None
    kept = proposal_rows.live_back_to(connection, item.id or 0)
    return State(kept) if kept else None


def _restore_marked(connection: sqlite3.Connection, now: str, writer: Writer, before: Item, to_state: State, *, confirmed: bool = False) -> Item:
    """Take the provisional state off a row that carries the mark of being put back: the row is in the state it was put back from again and nothing
    else changes (no field is asked for: the row was in that state, and no move into it is judged). The mark stays until the operator decides it."""
    after = before.with_changes(state=to_state, updated_at=now)
    item_rows.replace(connection, after)
    event_log.append(connection, before.id or 0, now, writer, EventKind.STATE_CHANGED,
                     {"from": State.PROVISIONAL.value, "to": to_state.value, "back_restored": True, **({"confirmed": True} if confirmed else {}), **writer_words(writer)})
    return after


def confirm_back_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int) -> None:
    """The operator confirms a row that was put back, inside a transaction the caller holds: a row that is still provisional is in the state it was put
    back from again (`operator_only:confirm_provisional` to a writer that carries no word of the operator's), and a row that went on in that state is left as it is.
    Nothing is asked of its fields, however long ago the row was put back: it was in that state."""
    before, _ = _load(connection, item_id)
    back = _back_mark_of(connection, before)
    if back is None:
        return
    if not writer.answers_for_human:
        raise Refused(["operator_only:confirm_provisional"])
    _restore_marked(connection, now, writer, before, back, confirmed=True)


def _cancel_problems(connection: sqlite3.Connection, before: Item, above: Sequence[Item], writer: Writer, to_state: State,
                     from_outside_list: bool) -> list[str]:
    """What stops a tab from cancelling the row (`rules/approval_line.py`); the record that says who asked is read only for a cancel.
    A row of an outside list that the list itself cancelled is not asked."""
    if to_state is not State.CANCELLED or has_grounds(writer) or from_outside_list:
        return []
    return cancel_problems(before, above, writer, requester_of(event_log.read(connection, before.id)))


def _open_below_standing(connection: sqlite3.Connection, item: Item, to_state: State) -> list[Item]:
    """The open rows under a standing row that is being closed (read only then: no other move needs them)."""
    if item.permanent_key is None or to_state not in CLOSED_STATES:
        return []
    return item_rows.open_rows_below(connection, item.id or 0)


def _open_below_closed(connection: sqlite3.Connection, item: Item, to_state: State) -> list[str]:
    """`open_row_below:<number>` for each open row left under a project or a task that is closed, done (also a provisional row kept as it stood) or cancelled (asked after the approval line: who may close comes first)."""
    if to_state not in CLOSED_STATES or item.level not in CLOSED_WITH_ROWS_BELOW or item.permanent_key is not None:
        return []
    return open_below_problems(item, item_rows.open_rows_below(connection, item.id or 0))


def _prerequisites_of(connection: sqlite3.Connection, item: Item) -> list[Item]:
    """The rows of this book that `item` depends on (a dependency on another Deck file is not one: it cannot be looked at)."""
    links = link_rows.list_of_item(connection, item.id or 0)
    found = [item_rows.get(connection, link.other_id) for link in links
             if link.kind is LinkKind.DEPENDS and link.item_id == item.id and link.other_id is not None]
    return [other for other in found if other is not None]


def _resolve_dependents(connection: sqlite3.Connection, now: str, writer: Writer, done: Item) -> list[Notice]:
    """Record on every open row that waited for `done` that the wait is over, and name the tabs whose rows wait for nothing
    else now."""
    links = link_rows.list_all(connection)
    by_id = {item.id: item for item in item_rows.list_all(connection)}
    for dependent in dependents_of(done.id or 0, links, by_id):
        event_log.append(connection, dependent.id or 0, now, writer, EventKind.DEPENDENCY_RESOLVED,
                         {"prerequisite_id": done.id, "prerequisite_title": done.title})
    return unblocked_notices(done, links, by_id)


def _mend(connection: sqlite3.Connection, now: str, writer: Writer, existing: Item, fields: dict[str, Any]) -> ChangeResult:
    """Change the row of a source key to what `fields` says (the state last, so that its proof and reason are in)."""
    typed = _coerce_values(fields)
    if "request_text" in typed and typed["request_text"] == existing.request_text:
        typed.pop("request_text")
    for name in ("level", "parent_id"):
        if name in typed and typed.pop(name) != getattr(existing, name):
            raise Refused([f"field_not_editable:{name}"])
    state, reason = typed.pop("state", None), typed.pop("cancel_reason", None)
    result = _update(connection, now, writer, existing.id or 0, typed, from_outside_list=True) if typed else ChangeResult(existing)
    if state is None or state is result.item.state:
        return result
    moved = _move(connection, now, writer, existing.id or 0, state, reason, None, None, from_outside_list=True)
    return ChangeResult(moved.item, (*result.notices, *moved.notices))
