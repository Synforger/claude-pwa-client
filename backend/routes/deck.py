"""The doors of Deck for the tabs (`docs/reference/deck.md`): the books a tab may read, the rows of them, the questions a tab asks when
it starts and ends (`mine`, `order`, `review`, `marks`), and every write a tab makes (a row, its fields, its state, its taking up,
its actuals, its review, an answer, the order, the lines and labels, an event only Deck has). `tabs deck` calls them. The caller is the tab (`tab`, its id): the
backend finds its tier and makes the writer, and a tab reads only the books the guard says it may read; each text a tab writes
is judged by the guard as a message to the place of the book first. They answer calls from this machine only. The operator's screen
uses `routes/deck_operator.py`, which the guard closes to the tabs.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import date
from typing import Any, Callable, Sequence, TypeVar

from fastapi import APIRouter, Query, Request, Response

from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend.deck import calendar_door
from backend.deck.book_declaration import BookDeclaration, RemoteBook
from backend.deck.doors import actual_fill, answer_door, book_reader, change_notice, deck_wake, notice_sender, work_door
from backend.deck.doors.assignee_book import refuse_assignee_who_cannot_read
from backend.deck.doors.book_access import chosen_books, default_book_name, readable_books
from backend.deck.doors.caller import Caller, caller_of
from backend.deck.doors.open_books import database_of
from backend.deck.doors.operator_words import operator_quote_is_said, operator_words_of
from backend.deck.doors.outlook import read_outlook
from backend.deck.doors.party import names_another_tab, parties_of_a_write, with_parties_resolved
from backend.deck.doors.proposal_view import proposals_json, proposals_of_caller
from backend.deck.doors.refusal import raise_refused
from backend.deck.doors.row_view import event_json, link_json, log_entry_json, note_json, row_json, totals_json
from backend.deck.doors.write_check import check_write
from backend.deck.relay import relay_merge
from backend.deck.relay.book_names import local_names, names_of, remote_named
from backend.deck.relay.relay_join import joined
from backend.deck.relay.relay_route import RelayRequired, RelayRoute
from backend.deck.relay.relayed_caller import RelayedCaller, relayed_caller_of
from backend.deck.relay.said_words import checked_words
from backend.deck.item import Item
from backend.deck.proposal import ProposalWords
from backend.deck.wait_ask import WaitAsk
from backend.deck.writer import Writer
from backend.deck.refused import Refused
from backend.deck.rules.judged_text import judged_text
from backend.deck.rules.operator_do import DoSpec, made_do_problems
from backend.deck.rules.due_follows import with_operator_follow
from backend.deck.rules.origin_link import with_conversation_origin
from backend.deck.rules.required_fields import is_blank
from backend.deck.rules.source_key import split_source_key
from backend.deck.service import (calendar_service, follow_service, item_service, label_service, link_service, proposal_service,
                                  question_service, read_service, submission_service)
from backend.deck.service.change_result import ChangeResult
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, State
from backend._generated.http_endpoints import (
    PatchDeckItemsBookItemRequest, PostDeckCalendarRequest, PostDeckProposalsBookChangesRequest, PostDeckProposalsBookProposalDecideRequest,
    PostDeckProposalsBookProposalEntriesEntryConfirmRequest, PostDeckProposalsBookProposalWithdrawRequest, PostDeckProposalsBookProvisionalRequest,
    PostDeckProposalsBookRowsRequest, PostDeckItemsBookItemActualRequest,
    PostDeckItemsBookItemAnswerRequest, PostDeckItemsBookItemAskRequest, PostDeckItemsBookItemLabelsRequest, PostDeckItemsBookItemStartRequest,
    PostDeckItemsBookItemLogRequest, PostDeckItemsBookItemStateRequest, PostDeckItemsBookItemWorkRequest, PostDeckItemsBookReorderRequest,
    PostDeckItemsRequest, PostDeckLabelsBookRequest, PostDeckLinksRequest, PostDeckItemsBookItemSubmitRequest, PostDeckItemsBookItemReviewRequest)

router = APIRouter(route_class=RelayRoute)
Result = TypeVar("Result")
OPEN = "open"
ALL = "all"


def _from_this_machine(request: Request) -> None:
    require_this_machine(request, "deck_local_only")


async def _in_thread(work: Callable[..., Result], *args: Any) -> Result:
    """Run a read or a write of a book away from the event loop; a refusal of the rules becomes the door's error."""
    try:
        return await asyncio.to_thread(work, *args)
    except Refused as error:
        raise_refused(error)


async def _serve(request: Request, tab: str) -> Caller:
    """Let a call in: from this machine, by a tab that is there (or by a tab of the other machine whose call was carried here: its caller is on the call)."""
    _from_this_machine(request)
    carried = relayed_caller_of(request)
    return carried if carried is not None else caller_of(tab)


async def _books(caller: Caller, names: str | None) -> list[tuple[BookDeclaration, DeckDatabase]]:
    """The books a read names (`a,b`, the default book when left out) that are kept here, opened; each one the tab may read. The ones the other machine keeps are `_remote_books`."""
    wanted = names_of(names) or [default_book_name(caller)]
    kept = local_names(read_declarations(), wanted)
    return [(book, await asyncio.to_thread(database_of, book)) for book in (await chosen_books(caller, ",".join(kept)) if kept else [])]


def _remote_books(caller: Caller, names: str | None) -> list[RemoteBook]:
    """The books a read names (the default book when left out) that the other machine keeps: the door joins its own answer with the same door of that machine."""
    return remote_named(read_declarations(), names_of(names) or [default_book_name(caller)])


async def _book(caller: Caller, name: str) -> tuple[BookDeclaration, DeckDatabase]:
    """The one book a door names (in its path, or in the body of a write). Several are not one: `deck_unknown_book`. A book the other machine keeps gives the call up (`RelayRequired`)."""
    remote = read_declarations().find_remote(name)
    if remote is not None:
        raise RelayRequired(remote, caller)
    chosen = await _books(caller, name)
    if len(chosen) != 1:
        raise_error(404, "deck_unknown_book", f"その帳面はありません: {name}", book=name)
    return chosen[0]


def _rows(book: BookDeclaration, database: DeckDatabase) -> list[dict[str, Any]]:
    return book_reader.read_rows(database, book.name)


def _row(book: BookDeclaration, database: DeckDatabase, item_id: int) -> dict[str, Any]:
    found = next((row for row in _rows(book, database) if row["id"] == item_id), None)
    if found is None:
        raise Refused(["not_found"])
    return found


async def _write(book: BookDeclaration, text: str, work: Callable[[], Result]) -> Result:
    """Judge the words of a write for the place of the book, then make it. The screens are woken when it went in."""
    await check_write(book.place, text)
    result = await _in_thread(work)
    deck_wake.changed(book.name)
    return result


def _tell(caller: Caller, book: BookDeclaration, database: DeckDatabase, result: ChangeResult | proposal_service.Decision | proposal_service.Withdrawal) -> list[str]:
    """Tell the tabs a write names, except the writing tab itself (it knows). → whom (`to` of each notice)."""
    others = tuple(notice for notice in result.notices if notice_sender.tab_for(notice.to) != caller.tab_id)
    return notice_sender.tell(book.name, database, others)


# --- reading ---


@router.get("/deck/books")
async def get_books(request: Request, tab: str) -> dict:
    """The books the tab may read, and its default one. → `{ok, default, books: [{name, boundary}], problems}`."""
    caller = await _serve(request, tab)
    declared = read_declarations()
    books = await readable_books(caller, declared)
    return {"ok": True, "default": default_book_name(caller), "problems": list(declared.problems),
            "books": [{"name": book.name, "boundary": book.boundary} for book in books] + [{"name": book.name, "boundary": None} for book in declared.remote]}


@router.get("/deck/items")
async def get_items(request: Request, tab: str, book: str | None = None, assignee: str | None = None, level: str | None = None,
                    state: str = OPEN, parent: int | None = None, label: str | None = None) -> dict:
    """The rows of the books, filtered. `assignee` may be `me`, `operator`, a tier id or a tab's name; `state` is `open`, `all` or
    one state; `parent` (one book) names the rows just under a row."""
    caller = await _serve(request, tab)
    chosen = await _books(caller, book)
    remotes = _remote_books(caller, book)
    if parent is not None and len(chosen) + len(remotes) != 1:
        raise_error(400, "deck_parent_needs_one_book", "parent は帳面を 1 つに決めた時だけ使えます")
    wanted = with_parties_resolved({"assignee": assignee}, caller)["assignee"] if assignee else None
    items: list[dict[str, Any]] = []
    for declaration, database in chosen:
        for row in await asyncio.to_thread(_rows, declaration, database):
            if _matches(row, wanted, level, state, parent, label):
                items.append(row)
    return await joined(request, caller, {"ok": True, "books": [declaration.name for declaration, _ in chosen], "items": items}, remotes, relay_merge.merge_items)


def _matches(row: dict[str, Any], assignee: str | None, level: str | None, state: str, parent: int | None,
             label: str | None) -> bool:
    if assignee is not None and row["assignee"] != assignee:
        return False
    if level is not None and row["level"] != level:
        return False
    if state == OPEN and row["state"] in {closed.value for closed in CLOSED_STATES}:
        return False
    if state not in (OPEN, ALL) and row["state"] != state:
        return False
    if parent is not None and row["parent_id"] != parent:
        return False
    return label is None or label in row["labels"]


@router.get("/deck/items/{book}/{item}")
async def get_item(request: Request, book: str, item: int, tab: str) -> dict:
    """One row with its path from the goal, its lines and its totals."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book)
    return await _in_thread(book_reader.read_one, database, declaration.name, item)


@router.get("/deck/items/{book}/{item}/record")
async def get_record(request: Request, book: str, item: int, tab: str) -> dict:
    """The lines of the record of a row, oldest first, and the entries of its `log.md`."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book)
    await _in_thread(_known, database, item)
    row = await _in_thread(read_service.get_item, database, item)
    return {"ok": True, "events": [event_json(event) for event in await _in_thread(read_service.events_of, database, item)],
            "work_log": [log_entry_json(entry) for entry in await asyncio.to_thread(work_door.read_log, declaration, row)],
            "notes": [note_json(event) for event in await _in_thread(read_service.notes_of, database, item)]}


@router.get("/deck/items/{book}/{item}/totals")
async def get_totals(request: Request, book: str, item: int, tab: str) -> dict:
    """The estimates and the actuals added up from the leaves in and under a row."""
    caller = await _serve(request, tab)
    _declaration, database = await _book(caller, book)
    await _in_thread(_known, database, item)
    return {"ok": True, **totals_json(await _in_thread(read_service.totals_under, database, item))}


def _known(database: DeckDatabase, item_id: int) -> None:
    if read_service.get_item(database, item_id) is None:
        raise Refused(["not_found"])


@router.get("/deck/mine")
async def get_mine(request: Request, tab: str, book: str | None = None) -> dict:
    """The rows held by the tab's tier that are not done, in the one order of what to do: the rows assigned to it, the tasks under
    a project it owns and the rows in review it is the reviewer of, each with how it holds it (`held_by`). The provisional rows wait for the operator and are only counted
    (`provisional_count`), except those that were put back to provisional, which are held like the rows they were and named (`back_marked`, each with
    the state it was put back from: only their shape waits for the operator). The rows of the tier that the rules would refuse now are listed (`off_rule`, each with its
    codes) until they are mended, and the changes of Deck the tab has not been told (`changes`, each said once: it is marked told to this tab by the read). The open bundles of the tier that have no summary are listed (`missing_summary`) so that the tab mends them."""
    caller = await _serve(request, tab)
    chosen = await _books(caller, book)
    items: list[dict[str, Any]] = []
    missing_summary: list[dict[str, Any]] = []
    provisional_count = 0
    back_marked: list[dict[str, Any]] = []
    off_rule: list[dict[str, Any]] = []
    for declaration, database in chosen:
        off_rule += [{"book": declaration.name, "id": found.item.id, "codes": list(found.codes), "where": found.where}
                     for found in await asyncio.to_thread(follow_service.rows_off_the_rules, database) if found.tier == caller.tier_id]
        back_marked += [{"book": declaration.name, "id": found.id, "title": found.title, "back_to": state.value}
                        for found, state in await asyncio.to_thread(read_service.list_back_marked_mine, database, caller.tier_id)]
        missing_summary += await asyncio.to_thread(_bundles_without_summary, caller, declaration.name, database)
        rows = {row["id"]: row for row in await asyncio.to_thread(_rows, declaration, database)}
        mine = await asyncio.to_thread(read_service.list_mine, database, caller.tier_id)
        items.extend({**rows[found.id], "held_by": [kind.value for kind in held_by]} for found, held_by in mine)
        provisional_count += await asyncio.to_thread(read_service.count_provisional_mine, database, caller.tier_id)
    changes = [note.as_json() for note in await asyncio.to_thread(change_notice.unread_for, caller.tab_id)] if caller.tab_id else []
    local = {"ok": True, "tier": caller.tier_id, "books": [declaration.name for declaration, _ in chosen], "items": items,
             "provisional_count": provisional_count, "back_marked": back_marked,
             "missing_summary": missing_summary, "off_rule": off_rule, "changes": changes}
    return await joined(request, caller, local, _remote_books(caller, book), relay_merge.merge_mine)


def _bundles_without_summary(caller: Caller, book: str, database: DeckDatabase) -> list[dict[str, Any]]:
    """The caller's bundles of the book that still have something to decide and say in no sentence what they do, each as book, number, name and how many rows."""
    return [{"book": book, "id": bundle["id"], "name": bundle["name"], "entry_count": len(bundle["entries"])}
            for bundle in _proposals_of(caller, book, database) if bundle["id"] is not None and is_blank(bundle["summary"])]


@router.get("/deck/order")
async def get_order(request: Request, tab: str, book: str | None = None) -> dict:
    """The open tasks and subtasks of the books in the one order of what to do. The provisional ones wait for the operator and are only
    counted (`provisional_count`)."""
    caller = await _serve(request, tab)
    chosen = await _books(caller, book)
    items: list[dict[str, Any]] = []
    provisional_count = 0
    for declaration, database in chosen:
        ranked = [row for row in await asyncio.to_thread(_rows, declaration, database) if row["rank"] is not None]
        items.extend(sorted(ranked, key=lambda row: row["rank"]))
        provisional_count += await asyncio.to_thread(read_service.count_provisional_open, database)
    local = {"ok": True, "books": [declaration.name for declaration, _ in chosen], "items": items, "provisional_count": provisional_count}
    return await joined(request, caller, local, _remote_books(caller, book), relay_merge.merge_order)


@router.get("/deck/review")
async def get_review(request: Request, tab: str, book: str | None = None) -> dict:
    """The open rows that carry a mark of the review."""
    caller = await _serve(request, tab)
    chosen = await _books(caller, book)
    items: list[dict[str, Any]] = []
    for declaration, database in chosen:
        rows = {row["id"]: row for row in await asyncio.to_thread(_rows, declaration, database)}
        for found, marks in await asyncio.to_thread(read_service.review, database):
            items.append({"item": rows[found.id or 0], "marks": [mark.value for mark in marks]})
    return await joined(request, caller, {"ok": True, "books": [declaration.name for declaration, _ in chosen], "items": items}, _remote_books(caller, book), relay_merge.merge_review)


@router.get("/deck/marks")
async def get_marks(request: Request, tab: str, book: str | None = None) -> dict:
    """The marks of the rows that have any."""
    caller = await _serve(request, tab)
    found: list[dict[str, Any]] = []
    for declaration, database in await _books(caller, book):
        for item_id, marks in (await asyncio.to_thread(read_service.marks_of_all, database)).items():
            if marks:
                found.append({"book": declaration.name, "item_id": item_id, "marks": [mark.value for mark in marks]})
    return await joined(request, caller, {"ok": True, "marks": found}, _remote_books(caller, book), relay_merge.merge_marks)


@router.get("/deck/outlook")
async def get_outlook(request: Request, tab: str, book: str | None = None) -> dict:
    """Each account's 7-day window and what the rows due in it add up to, over the books the tab may read."""
    caller = await _serve(request, tab)
    chosen = await _books(caller, book)
    local = await asyncio.to_thread(read_outlook, [(declaration.name, database) for declaration, database in chosen], date.today())
    return await joined(request, caller, local, _remote_books(caller, book), relay_merge.merge_outlook)


@router.get("/deck/calendar")
async def get_calendar(request: Request, response: Response, tab: str, time_from: str = Query(..., alias="from"),
                       time_to: str = Query(..., alias="to"), book: str | None = None) -> dict:
    """The events of the calendars of the book between two times (the one `book` names, else the one the tab uses; kept in the
    book, read by `calendar_door.py`)."""
    caller = await _serve(request, tab)
    book, database = await _book(caller, book or default_book_name(caller))
    return await calendar_door.read_calendar(response, book.name, database, time_from, time_to)


# --- writing ---


async def _writer_on_words(caller: Caller, last_said: bool | None, quote: str | None) -> tuple[Writer, str | None]:
    """The writer of a write and the operator's words it carries. With `operator_quote` the backend looks for the quote in the
    conversation of the tab (`operator_quote_not_found` when it is not there); with `operator_said` it reads what the operator last
    typed there (`no_operator_words` when it holds none). The tab cannot make the words up: both are read from the record. A call carried from
    the other machine brings the words that machine read from its record of the tab (`relay_take.py` asked it back first).
    The writer knows which of the two it was, since only a quote answers a row that needs a human's answer."""
    words = caller.operator_words if isinstance(caller, RelayedCaller) else await checked_words(caller.tab_id, last_said, quote, quote_is_said=operator_quote_is_said, last_words=operator_words_of)
    if words is None:
        return caller.writer, None
    return caller.writer.with_operator_said(words.text, quoted=words.quoted), words.text


async def _fields_of(fields: dict[str, Any], caller: Caller, declaration: BookDeclaration) -> dict[str, Any]:
    """The fields of a row a tab wrote in the book `declaration`: the parties resolved (a name no tab answers to is refused, and so is
    a tier that cannot read the book as the assignee), and a question of the operator's given the tab that asks it."""
    try:
        resolved = parties_of_a_write(fields, caller)
        await refuse_assignee_who_cannot_read(resolved, declaration)
    except Refused as error:
        raise_refused(error)
    if resolved.get("assignee") == OPERATOR and not resolved.get("counterpart_tab"):
        resolved["counterpart_tab"] = caller.tab_id
    return resolved


def _refuse_a_question_made_as_a_request(fields: dict[str, Any]) -> None:
    """Refuse (`operator_request_is_a_do`) a new request for the operator that carries a recommendation or candidates: what the operator does is made without them."""
    try:
        problems = made_do_problems(item_service.item_from_fields(fields))
    except Refused:
        return
    if problems:
        raise_refused(Refused(problems))


def _wait_ask(fields: dict[str, Any], caller: Caller, depends: Sequence[int] = (), no_row: str | None = None) -> WaitAsk:
    """What the judgement of a wait is given with a write of `fields`: the lines to draw, why there is none, and whether `waiting_on` names a tab."""
    waiting_on = fields.get("waiting_on")
    return WaitAsk(tuple(depends), no_row, isinstance(waiting_on, str) and names_another_tab(waiting_on, caller))


@router.post("/deck/items")
async def post_item(request: Request, body: PostDeckItemsRequest) -> dict:
    """Make a row, or mend the row of an outside list (`source`)."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, body.book or default_book_name(caller))
    fields = await _fields_of(body.fields, caller, declaration)
    if not body.source:
        _refuse_a_question_made_as_a_request(fields)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    if not body.source:
        fields = with_conversation_origin(fields, caller.tab_id, database.stamp(body.at), operator_words=said is not None)
        fields = with_operator_follow(fields, said_by_operator=said is not None)

    def work() -> ChangeResult:
        if body.source:
            if body.labels:
                raise Refused(["labels_not_with_source"])
            name, source_id = split_source_key(body.source)
            return item_service.upsert_by_source(database, writer, name, source_id, fields, at=body.at)
        return item_service.make_item(database, writer, item_service.item_from_fields(fields), at=body.at, labels=body.labels or (),
                                      wait=_wait_ask(fields, caller))

    result = await _write(declaration, judged_text(fields, said, *(body.labels or ()), parties=database.parties), work)
    _tell(caller, declaration, database, result)
    return {"ok": True, "book": declaration.name, "created": result.created,
            "item": await _in_thread(_row, declaration, database, result.item.id or 0)}


@router.patch("/deck/items/{book}/{item}")
async def patch_item(request: Request, book: str, item: int, body: PatchDeckItemsBookItemRequest) -> dict:
    """Change fields of a row."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    changes = await _fields_of(body.changes, caller, declaration)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    changes = with_operator_follow(changes, said_by_operator=said is not None)
    result = await _write(declaration, judged_text(changes, said, parties=database.parties),
                          lambda: item_service.update_item(database, writer, item, changes, at=body.at, wait=_wait_ask(changes, caller)))
    _tell(caller, declaration, database, result)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/items/{book}/{item}/state")
async def post_state(request: Request, book: str, item: int, body: PostDeckItemsBookItemStateRequest) -> dict:
    """Move a row to a state, with the reason of a cancel and the proof of a done."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)

    waits = {name: value for name, value in (("next_check", body.next_check), ("waiting_on", body.waiting_on), ("wait_condition", body.wait_condition))
             if value is not None}
    ask = _wait_ask(waits, caller, body.depends or (), body.no_row)

    def move() -> ChangeResult:
        return item_service.move_state(database, writer, item, State(body.to), reason=body.reason, evidence=body.evidence,
                                       due=body.due, at=body.at, changes=waits, wait=ask)

    def work() -> ChangeResult:
        if State(body.to) is not State.DONE:
            return move()
        if body.due is not None:
            raise Refused(["due_not_with_done"])
        return actual_fill.done_with_fill(database, writer, item, evidence=body.evidence, at=body.at)

    result = await _write(declaration, judged_text(waits, body.reason, body.evidence, said, body.no_row, parties=database.parties), work)
    logged = State(body.to) is State.DONE and await asyncio.to_thread(work_door.note_done, database, declaration, item, body.evidence)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item),
            "told": _tell(caller, declaration, database, result), "log_written": logged}


@router.post("/deck/items/{book}/{item}/submit")
async def post_submit(request: Request, book: str, item: int, body: PostDeckItemsBookItemSubmitRequest) -> dict:
    """The tier that holds a row puts it out to its reviewer, with what to look at."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    named = await _fields_of({"reviewer": body.reviewer} if body.reviewer else {}, caller, declaration)
    result = await _write(declaration, judged_text(named, body.show, parties=database.parties), lambda: submission_service.submit(
        database, caller.writer, item, body.show, reviewer=named.get("reviewer"), at=body.at))
    told = _tell(caller, declaration, database, result)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item), "told": told}


@router.post("/deck/items/{book}/{item}/review")
async def post_review(request: Request, book: str, item: int, body: PostDeckItemsBookItemReviewRequest) -> dict:
    """The reviewer of a row passes it or sends it back (a tab writes for the operator only with their words)."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    result = await _write(declaration, judged_text({}, body.reason, said), lambda: submission_service.judge(
        database, writer, item, body.verdict, reason=body.reason, at=body.at))
    told = _tell(caller, declaration, database, result)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item), "told": told}


@router.post("/deck/items/{book}/{item}/start")
async def post_start(request: Request, book: str, item: int, body: PostDeckItemsBookItemStartRequest) -> dict:
    """Take a row up with the conversation that works on it."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    result = await _write(declaration, "", lambda: item_service.start_item(
        database, caller.writer, item, body.session_id, at=body.at))
    _tell(caller, declaration, database, result)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/items/{book}/{item}/actual")
async def post_actual(request: Request, book: str, item: int, body: PostDeckItemsBookItemActualRequest) -> dict:
    """Write the actuals of a row."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    await _write(declaration, "", lambda: item_service.record_actual(
        database, caller.writer, item, head_pct=body.head_pct, children_pct=body.children_pct, hours=body.hours, at=body.at))
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/items/{book}/{item}/work")
async def post_work(request: Request, book: str, item: int, body: PostDeckItemsBookItemWorkRequest) -> dict:
    """Make the folder of a project or a task, with its `log.md`; a row that has one is answered with it, or its folder is given the new `name` (`moved_from`
    is the path it had). Only the tier that holds the row."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    opened = await _write(declaration, body.name or "", lambda: work_door.open_work(database, declaration, caller.writer, item, body.name))
    return {"ok": True, "made": opened.made, "work_path": opened.item.work_path, "moved_from": opened.moved_from, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/items/{book}/{item}/log")
async def post_log(request: Request, book: str, item: int, body: PostDeckItemsBookItemLogRequest) -> dict:
    """Add an entry (what happened, what was decided, the next step) to the `log.md` of a row; the folder is made first when it is not there."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    kept = await _write(declaration, judged_text({}, body.what, body.decided, body.next),
                        lambda: work_door.add_log(database, declaration, caller.writer, item, what=body.what, decided=body.decided,
                                                  next_step=body.next, name=body.name, at=body.at))
    return {"ok": True, "work_path": kept.work_path, "item": await _in_thread(_row, declaration, database, kept.id or item)}


@router.post("/deck/items/{book}/{item}/ask")
async def post_ask(request: Request, book: str, item: int, body: PostDeckItemsBookItemAskRequest) -> dict:
    """Put a question to the operator on a task: the task waits on them, with the recommendation and the candidates, and the asking tab as the
    one that holds the question (`needs_human` makes it one only a human answers)."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    outcomes = body.outcomes or []
    words = {"wait_condition": body.question, "recommendation": body.recommendation, "candidates": body.candidates, "conclusion": body.conclusion,
             "since_last": body.since_last, "now_state": body.now_state, "outcomes": outcomes}
    result = await _write(declaration, judged_text(words), lambda: question_service.ask_item(
        database, caller.writer, item, question=body.question, recommendation=body.recommendation, candidates=body.candidates, due=body.due,
        conclusion=body.conclusion, since_last=body.since_last, now_state=body.now_state, outcomes=outcomes,
        needs_human=bool(body.needs_human), rewrite=bool(body.rewrite), at=body.at))
    _tell(caller, declaration, database, result)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/items/{book}/{item}/answer")
async def post_answer(request: Request, book: str, item: int, body: PostDeckItemsBookItemAnswerRequest) -> dict:
    """The tab that holds a question of the operator's writes the answer the operator gave it. With `operator_said` or
    `operator_quote` the backend reads or finds the operator's words in the tab's conversation and keeps them with the row; a row
    that needs a human's answer is answered by a quote alone (`human_answer_required`)."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    does = None if body.operator_does is None else DoSpec(body.operator_does, body.does_due, body.does_done_condition, body.does_check)
    answered = await _write(declaration, judged_text({"done_condition": body.does_done_condition, "title": body.operator_does}, body.answer, said), lambda: answer_door.answer(
        database, declaration, writer, item, body.answer, operator_does=does, at=body.at))
    _tell(caller, declaration, database, answered.change)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item), "log_written": answered.log_written}


@router.post("/deck/items/{book}/reorder")
async def post_reorder(request: Request, book: str, body: PostDeckItemsBookReorderRequest) -> dict:
    """Put the rows under a parent in a new order."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    moved = await _write(declaration, judged_text({}, said), lambda: item_service.reorder_children(
        database, writer, body.parent_id, body.ids, at=body.at))
    rows = {row["id"]: row for row in await _in_thread(_rows, declaration, database)}
    return {"ok": True, "items": [rows[found.id or 0] for found in moved]}


@router.post("/deck/links")
async def post_link(request: Request, body: PostDeckLinksRequest) -> dict:
    """Tie two rows with a line."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, body.book or default_book_name(caller))
    link = await _write(declaration, "", lambda: link_service.add_link(
        database, caller.writer, body.item_id, body.kind, body.other_id, external_db=body.external_db, at=body.at))
    return {"ok": True, "book": declaration.name, "link": link_json(link)}


@router.delete("/deck/links/{book}/{link}")
async def delete_link(request: Request, book: str, link: int, tab: str, at: str | None = None) -> dict:
    """Cut a line."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book)
    notices = await _write(declaration, "", lambda: link_service.remove_link(database, caller.writer, link, at=at))
    return {"ok": True, "told": notice_sender.tell(declaration.name, database, notices)}


@router.post("/deck/items/{book}/{item}/labels")
async def post_label(request: Request, book: str, item: int, body: PostDeckItemsBookItemLabelsRequest) -> dict:
    """Tie a label to a row."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    changed = await _write(declaration, judged_text({}, body.name), lambda: label_service.add_label(
        database, caller.writer, item, body.name, at=body.at))
    return {"ok": True, "changed": changed}


@router.delete("/deck/items/{book}/{item}/labels/{name}")
async def delete_label(request: Request, book: str, item: int, name: str, tab: str, at: str | None = None) -> dict:
    """Let a label go from a row."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book)
    changed = await _write(declaration, "", lambda: label_service.remove_label(database, caller.writer, item, name, at=at))
    return {"ok": True, "changed": changed}


@router.get("/deck/labels")
async def get_labels(request: Request, tab: str, book: str | None = None) -> dict:
    """The labels the book lists, with what each gathers."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book or default_book_name(caller))
    labels = await asyncio.to_thread(label_service.list_labels, database)
    return {"ok": True, "book": declaration.name, "labels": [asdict(label) for label in labels]}


@router.post("/deck/labels/{book}")
async def post_label_listed(request: Request, book: str, body: PostDeckLabelsBookRequest) -> dict:
    """Put a label on the book's list."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    added = await _write(declaration, judged_text({}, f"{body.name} {body.note}"), lambda: label_service.add_to_list(
        database, caller.writer, body.name, body.note, on=body.on_row, at=body.at))
    return {"ok": True, "added": added}


@router.post("/deck/calendar")
async def post_calendar_entry(request: Request, body: PostDeckCalendarRequest) -> dict:
    """Keep an event only Deck has in the book (never written to Google; a book with a CalDAV key file has the CalDAV patrol woken to write it to its CalDAV calendar too). The title is judged as a row's words are."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, body.book or default_book_name(caller))
    entry = await _write(declaration, body.title, lambda: calendar_service.add_deck_entry(
        database, title=body.title, starts_at=body.starts_at, ends_at=body.ends_at, all_day=bool(body.all_day)))
    return {"ok": True, "book": declaration.name,
            "event": {"id": entry.entry_id, "title": entry.title, "start": entry.starts_at, "end": entry.ends_at, "all_day": entry.all_day}}


# --- proposals: what a tab puts forward for the operator to decide ---


@router.post("/deck/proposals/{book}/rows")
async def post_proposed_row(request: Request, book: str, body: PostDeckProposalsBookRowsRequest) -> dict:
    """Put a row forward as provisional, in the proposal the tab names (its bundle of the day when it names none)."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    fields = {**await _fields_of(body.fields, caller, declaration), "state": State.PROVISIONAL.value}
    _refuse_a_question_made_as_a_request(fields)
    fields = with_conversation_origin(fields, caller.tab_id, database.stamp(body.at), operator_words=False)
    words = ProposalWords(body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed)
    result = await _write(declaration, judged_text(fields, body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed, parties=database.parties), lambda: item_service.make_item(
        database, caller.writer, item_service.item_from_fields(fields), at=body.at, proposal=body.proposal or "", words=words))
    _tell(caller, declaration, database, result)
    bundle = await _in_thread(_proposal_of_row, database, caller.tab_id, result.item.id or 0)
    return {"ok": True, "proposal": bundle, "item": await _in_thread(_row, declaration, database, result.item.id or 0)}


def _proposal_of_row(database: DeckDatabase, tab: str, item_id: int) -> int:
    """The id of the proposal of `tab` that holds the provisional row `item_id`."""
    found = next((bundle.id for bundle, live in proposal_service.live_proposals(database) if bundle.tab == tab
                  and any(entry.item_id == item_id for entry, _ in live)), None)
    if found is None:
        raise Refused(["not_found:proposal"])
    return found


@router.post("/deck/proposals/{book}/changes")
async def post_proposed_change(request: Request, book: str, body: PostDeckProposalsBookChangesRequest) -> dict:
    """Put a change to a row forward instead of writing it: nothing is written to the row until the operator confirms it."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    words = [value for value in body.changes.values() if isinstance(value, str)]
    texts = ProposalWords(body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed)
    bundle, entry = await _write(declaration, judged_text({}, *words, body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed), lambda: proposal_service.propose_change(
        database, caller.writer, body.item_id, body.changes, proposal=body.proposal, words=texts, at=body.at))
    return {"ok": True, "proposal": bundle.id, "entry": entry.id}


@router.post("/deck/proposals/{book}/provisional")
async def post_back_to_provisional(request: Request, book: str, body: PostDeckProposalsBookProvisionalRequest) -> dict:
    """Put open rows back to provisional, on the operator's own words the tab carries (whichever tier holds the rows), many at once in one transaction, into one proposal for each tier that holds rows."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    writer, said = await _writer_on_words(caller, body.operator_said, body.operator_quote)
    if not writer.answers_for_human:
        raise_refused(Refused(["needs_approval:back_to_provisional"]))
    words = ProposalWords(body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed)
    done = await _write(declaration, judged_text({}, said, body.reason, body.summary, body.context, body.since_last, body.now_state, body.if_passed), lambda: proposal_service.put_back(
        database, writer, body.item_ids, proposal=body.proposal, words=words, at=body.at, book=declaration.name))
    return {"ok": True, "proposal": done.proposal.id if done.proposal else None, "proposals": [bundle.id for bundle in done.proposals],
            "moved": list(done.moved), "already": list(done.already), "kept": list(done.kept)}


@router.post("/deck/proposals/{book}/{proposal}/withdraw")
async def post_withdraw(request: Request, book: str, proposal: int, body: PostDeckProposalsBookProposalWithdrawRequest) -> dict:
    """The tab that put a proposal forward takes it back."""
    caller = await _serve(request, body.tab)
    declaration, database = await _book(caller, book)
    taken = await _write(declaration, judged_text({}, body.note), lambda: proposal_service.withdraw_noted(database, caller.writer, proposal, at=body.at, note=body.note))
    told = _tell(caller, declaration, database, taken)
    return {"ok": True, "taken": taken.taken, "told": told}


async def _decide(request: Request, book: str, tab: str, said: bool | None, quote: str | None, at: str | None,
                  entry: int | None, proposal: int, note: str | None = None) -> dict:
    """Decide a proposal (one `entry` of it, else all) on the operator's words the tab carries: refused as `needs_approval:decide` when the
    write carries none, so a tab never decides on its own word (the proposal may be its own)."""
    caller = await _serve(request, tab)
    declaration, database = await _book(caller, book)
    writer, _ = await _writer_on_words(caller, said, quote)
    if not writer.answers_for_human:
        raise_refused(Refused(["needs_approval:decide"]))

    def work() -> proposal_service.Decision:
        if entry is None:
            return proposal_service.decide(database, writer, proposal, at=at, book=declaration.name, note=note)
        return proposal_service.decide_entry(database, writer, proposal, entry, at=at, book=declaration.name, note=note)

    decision = await _write(declaration, judged_text({}, writer.operator_said, note), work)
    told = _tell(caller, declaration, database, decision)
    return {"ok": True, "settled": decision.settled, "left": decision.left, "told": told}


@router.post("/deck/proposals/{book}/{proposal}/decide")
async def post_decide(request: Request, book: str, proposal: int, body: PostDeckProposalsBookProposalDecideRequest) -> dict:
    """A tab decides a whole proposal by what it recommends, on the operator's own words: its rows are confirmed and its changes written, or none is."""
    return await _decide(request, book, body.tab, body.operator_said, body.operator_quote, body.at, None, proposal, body.note)


@router.post("/deck/proposals/{book}/{proposal}/entries/{entry}/confirm")
async def post_confirm_entry(request: Request, book: str, proposal: int, entry: int,
                             body: PostDeckProposalsBookProposalEntriesEntryConfirmRequest) -> dict:
    """A tab decides one entry of a proposal on the operator's own words."""
    return await _decide(request, book, body.tab, body.operator_said, body.operator_quote, body.at, entry, proposal, body.note)


def _proposals_of(caller: Caller, book: str, database: DeckDatabase) -> list[dict[str, Any]]:
    """The bundles of the book that are the caller's (its tier's, or put forward by its own tab), the provisional rows that are in none among them."""
    items = read_service.list_items(database)
    labels = read_service.labels_by_item(database)
    return proposals_of_caller(proposals_json(book, database, items, labels), caller.tier_id, caller.tab_id)


@router.get("/deck/proposals")
async def get_proposals(request: Request, tab: str, book: str | None = None, check: bool = False) -> dict:
    """The proposals of the tab's tier that still have something to decide, whichever of its tabs put them forward, each entry with what deciding it would be refused for now
    (`problems`) and each bundle with how many entries have some (`blocked`). With `check` only the entries that would be refused, in the bundles that hold them."""
    caller = await _serve(request, tab)
    found: list[dict[str, Any]] = []
    for declaration, database in await _books(caller, book):
        found += await _in_thread(_proposals_of, caller, declaration.name, database)
    if check:
        found = [{**bundle, "entries": [entry for entry in bundle["entries"] if entry["problems"]]} for bundle in found if bundle["blocked"]]
    return await joined(request, caller, {"ok": True, "proposals": found, "check": check}, _remote_books(caller, book), relay_merge.merge_proposals)


@router.get("/deck/proposals/missing-summary-count")
async def get_missing_summary_count(request: Request, tab: str) -> dict:
    """How many open proposals of the books the tab may read have no summary, whichever tier put them forward: the one number, no title or text."""
    caller = await _serve(request, tab)
    counted = 0
    for declaration in await readable_books(caller):
        counted += await _in_thread(_count_without_summary, await asyncio.to_thread(database_of, declaration))
    return await joined(request, caller, {"ok": True, "count": counted}, remote_named(read_declarations(), None), relay_merge.merge_missing_summary_count)


def _count_without_summary(database: DeckDatabase) -> int:
    """The proposals of the book that still have something to decide and say in no sentence what they do."""
    return sum(is_blank(bundle.summary) for bundle, _ in proposal_service.live_proposals(database))
