"""The move itself: read every open ticket, say what each becomes in Deck (`plan_moves`, which writes nothing), and make the rows and
close the tickets (`apply_moves`). A ticket whose row (its source key `ticket:<id>`) is there already is only closed, so a run that
stopped half way is run again and goes on. Used by `tickets_to_deck.py` and the tests.
"""
from __future__ import annotations

from collections.abc import Sequence

from scripts.ticket_move.deck_backend import (STANDING_PROJECT_PREFIX, STANDING_TASK_PREFIX, TICKET_SOURCE, BackendRefused,
                                              DeckBackend, Seat)
from scripts.ticket_move.move_plan import ATTACH, CREATE, FAILED, MOVED, SKIP, MoveOutcome, MovePlan
from scripts.ticket_move.row_draft import draft_of
from scripts.ticket_move.ticket_facts import TicketFacts, facts_of

MOVED_WORDS = "Deck #{book}#{row} へ移した"
#: A holder written `<machine>:<tab>` is a tab of the other machine, which moves its own tickets
OTHER_MACHINE_MARK = ":"


def plan_moves(backend: DeckBackend) -> list[MovePlan]:
    """The plan for each open ticket, oldest first. Nothing is written, except that asking as a tab makes its tier's standing
    rows when they are not there yet (`DeckBackend.seat_of`)."""
    seated = [(summary, *_owner_of(backend, summary)) for summary in backend.open_tickets()]
    moved = _moved_rows(backend)
    rows_by_book: dict[str, list[dict]] = {}
    plans: list[MovePlan] = []
    for summary, owner_tab, seat in seated:
        ticket, title = str(summary["id"]), str(summary.get("title") or summary["id"])
        if seat is None:
            plans.append(MovePlan(ticket, str(summary.get("status", "")), title, SKIP, reason="この機械に、持つタブも開いたタブも居ない"))
            continue
        try:
            plans.append(_plan_of(backend, summary, owner_tab, seat, moved, rows_by_book))
        except BackendRefused as refused:
            plans.append(MovePlan(ticket, str(summary.get("status", "")), title, SKIP, owner_tab=owner_tab, tier_id=seat.tier_id,
                                  book=seat.book, reason=refused.reason))
    return plans


def apply_moves(backend: DeckBackend, plans: Sequence[MovePlan]) -> list[MoveOutcome]:
    """Do the plans: make each row that is to be made, then close its ticket. A plan that fails leaves its ticket open and does not
    stop the others."""
    return [_apply(backend, plan) for plan in plans]


def _owner_of(backend: DeckBackend, summary: dict) -> tuple[str, Seat | None]:
    """The tab whose tier takes the ticket (the tab that holds it, else the one that opened it) and its seat; the seat is None
    when no tab of this machine is left to take it."""
    for tab in (str(summary.get("holder") or ""), str(summary.get("opener") or "")):
        if tab and OTHER_MACHINE_MARK not in tab and (seat := backend.seat_of(tab)) is not None:
            return tab, seat
    return "", None


def _moved_rows(backend: DeckBackend) -> dict[str, tuple[str, int]]:
    """The rows an earlier run made, by ticket: (book, row number), over every book this tab reads."""
    found: dict[str, tuple[str, int]] = {}
    for book in backend.readable_books():
        for row in backend.rows(book):
            if row.get("source_name") == TICKET_SOURCE:
                found[str(row["source_id"])] = (book, int(row["id"]))
    return found


def _plan_of(backend: DeckBackend, summary: dict, owner_tab: str, seat: Seat, moved: dict[str, tuple[str, int]],
             rows_by_book: dict[str, list[dict]]) -> MovePlan:
    facts = facts_of(summary, backend.ticket_lines(str(summary["id"]), owner_tab))
    if facts.ticket in moved:
        book, row = moved[facts.ticket]
        return MovePlan(facts.ticket, facts.status, facts.title, ATTACH, owner_tab, seat.tier_id, book, row=row)
    rows = rows_by_book.setdefault(seat.book, backend.rows(seat.book))
    project_id, waiting_task_id = _standing_ids(rows, seat.tier_id)
    if project_id is None or waiting_task_id is None:
        return _skip(facts, owner_tab, seat, "持ち主の段の常設の行 (日々の用事・判断待ち) がこの帳面に無い、または読めない")
    draft = draft_of(facts, tier_id=seat.tier_id, owner_tab=owner_tab, project_id=project_id, waiting_task_id=waiting_task_id)
    return MovePlan(facts.ticket, facts.status, facts.title, CREATE, owner_tab, seat.tier_id, seat.book, draft.kind, fields=draft.fields)


def _standing_ids(rows: Sequence[dict], tier_id: str) -> tuple[int | None, int | None]:
    """The numbers of the standing project and of the standing task for decisions of the tier `tier_id`, None for one not there."""
    project = next((row for row in rows if str(row.get("permanent_key") or "").startswith(STANDING_PROJECT_PREFIX)
                    and row.get("owner") == tier_id), None)
    if project is None:
        return None, None
    waiting = next((row for row in rows if str(row.get("permanent_key") or "").startswith(STANDING_TASK_PREFIX)
                    and row.get("parent_id") == project["id"]), None)
    return int(project["id"]), int(waiting["id"]) if waiting else None


def _skip(facts: TicketFacts, owner_tab: str, seat: Seat, reason: str) -> MovePlan:
    return MovePlan(facts.ticket, facts.status, facts.title, SKIP, owner_tab, seat.tier_id, seat.book, reason=reason)


def _apply(backend: DeckBackend, plan: MovePlan) -> MoveOutcome:
    if plan.action == SKIP:
        return MoveOutcome(plan.ticket, SKIP, reason=plan.reason)
    book, row = plan.book, plan.row
    try:
        if plan.action == CREATE:
            row = backend.add_row(plan.book, plan.ticket, plan.fields)
        backend.close_ticket(plan.ticket, MOVED_WORDS.format(book=book, row=row))
    except BackendRefused as refused:
        return MoveOutcome(plan.ticket, FAILED, book, row, refused.reason)
    return MoveOutcome(plan.ticket, MOVED, book, row)
