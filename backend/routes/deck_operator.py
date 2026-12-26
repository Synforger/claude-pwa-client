"""The doors of Deck for the operator's screen (`docs/reference/deck.md`): every book is read (the list, today and week, your turn,
the outlook, the calendar), and the operator writes as a human: answers a row that waits for them, confirms a provisional row,
makes, changes, moves and orders rows. The guard closes this whole prefix (`/deck/operator`) to the tabs, so nothing here
asks which tab is calling, and nothing the operator writes is judged. The screen reaches them through `tailscale serve`,
so they answer this machine and the tailnet's devices. The doors of the tabs are `routes/deck.py`.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, Callable, TypeVar

from fastapi import APIRouter, Query, Request, Response

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._common.local_door import LOCAL_ONLY_MESSAGE, from_this_machine_or_its_screen
from backend.deck import calendar_door
from backend.deck.book_declaration import BookDeclaration, RemoteBook
from backend.deck.doors.agent_names import agent_names, machine_display_name
from backend.deck.doors import actual_fill, answer_door, book_reader, deck_wake, decision_door, notice_sender, peer_books, peer_carry, proposal_conversation, question_history, row_conversation, tab_opener
from backend.deck.doors.changes_view import read_changes
from backend.deck.doors.caller import OPERATOR_WRITER
from backend.deck.writer import Writer
from backend.deck.doors.book_picture import book_picture
from backend.deck.doors.open_books import database_of
from backend.deck.doors.outlook import read_outlook
from backend.deck.doors.timeline_view import read_timeline
from backend.deck.relay import relay_merge, remote_conversation
from backend.deck.relay.book_names import names_of, remote_named
from backend.deck.relay.relay_join import joined
from backend.deck.relay.relay_route import RelayRequired, RelayRoute
from backend.deck.relay.relayed_caller import relayed_caller_of
from backend.deck.doors.refusal import raise_refused
from backend.deck.doors import work_door
from backend.deck.rules.due_follows import with_operator_follow
from backend.deck.rules.required_fields import with_operator_owner
from backend.deck.doors.row_view import event_json, link_json, log_entry_json, note_json
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.refused import Refused
from backend.deck.rules.milestone_question import is_open_milestone_question
from backend.deck.rules.question_rules import waits_on_operator
from backend.deck.rules.source_key import split_source_key
from backend.deck.service import item_service, label_service, link_service, read_service, review_service, submission_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.view_presets import ViewPresets, default_file
from backend.deck.vocabulary import OPERATOR, State
from backend._generated.http_endpoints import (
    PatchDeckOperatorItemsBookItemRequest, PostDeckOperatorAnswerRequest, PostDeckOperatorItemsBookItemMessageRequest, PostDeckOperatorPeersMachineDecideRequest, PostDeckOperatorChangesSeenRequest, PostDeckOperatorConfirmRequest,
    PostDeckOperatorItemsBookItemStateRequest, PostDeckOperatorLinksRequest, PostDeckOperatorItemsBookReorderRequest, PostDeckOperatorItemsRequest,
    PostDeckOperatorProposalsBookProposalDecideRequest, PostDeckOperatorProposalsBookProposalEntriesEntryConfirmRequest,
    PostDeckOperatorProposalsBookProposalWithdrawRequest, PutDeckOperatorViewPresetsRequest,
    PostDeckOperatorItemsBookItemReviewRequest)

router = APIRouter(route_class=RelayRoute)
Result = TypeVar("Result")
BOOK_SEPARATOR = ","


def _from_the_operators_screen(request: Request) -> None:
    """The doors the screen reads and writes through: this machine, or a device of the tailnet (`tailscale serve`)."""
    if not from_this_machine_or_its_screen(request):
        raise_error(403, "deck_local_only", LOCAL_ONLY_MESSAGE)


async def _in_thread(work: Callable[..., Result], *args: Any) -> Result:
    try:
        return await asyncio.to_thread(work, *args)
    except Refused as error:
        raise_refused(error)


def _writer(request: Request) -> Writer:
    """Who writes what the screen asks: the operator, or the operator at the other machine's screen when the call was carried here (`operator@<machine>`)."""
    carried = relayed_caller_of(request)
    return carried.writer if carried is not None else OPERATOR_WRITER


def _remote_books(names: str | None) -> list[RemoteBook]:
    """The books a read names (every one the other machine keeps when it names none) that the other machine keeps: the door joins its own answer with the same door of that machine."""
    return remote_named(read_declarations(), names_of(names))


def _declared(names: str | None) -> list[BookDeclaration]:
    """The declared books a read names (`a,b`), every declared book when left out, that are kept here (`_remote_books` are the other machine's). `deck_unknown_book` for one not declared."""
    declared = read_declarations()
    if not names:
        return list(declared.books)
    chosen: list[BookDeclaration] = []
    for name in dict.fromkeys(part.strip() for part in names.split(BOOK_SEPARATOR) if part.strip()):
        if declared.find_remote(name) is not None:
            continue
        book = declared.find(name)
        if book is None:
            raise_error(404, "deck_unknown_book", f"その帳面はありません: {name}", book=name)
        chosen.append(book)
    return chosen


def _read_books(names: str | None) -> list[tuple[BookDeclaration, DeckDatabase]]:
    """The books to read, opened; a book whose file is not there yet has nothing to read and is left alone."""
    return [(book, database_of(book)) for book in _declared(names) if book.database_file.is_file()]


def _written_book(name: str) -> tuple[BookDeclaration, DeckDatabase]:
    """The one book a write goes into (its file is made when it is not there yet). A book the other machine keeps gives the call up (`RelayRequired`)."""
    remote = read_declarations().find_remote(name)
    if remote is not None:
        raise RelayRequired(remote)
    chosen = _declared(name)
    if len(chosen) != 1:
        raise_error(404, "deck_unknown_book", f"その帳面はありません: {name}", book=name)
    return chosen[0], database_of(chosen[0])


def _row(book: BookDeclaration, database: DeckDatabase, item_id: int) -> dict[str, Any]:
    found = next((row for row in book_reader.read_rows(database, book.name) if row["id"] == item_id), None)
    if found is None:
        raise Refused(["not_found"])
    return found


async def _write(book: BookDeclaration, work: Callable[[], Result]) -> Result:
    result = await _in_thread(work)
    deck_wake.changed(book.name)
    return result


# --- reading ---


@router.get("/deck/operator/books")
async def get_books(request: Request) -> dict:
    """Every declared book."""
    _from_the_operators_screen(request)
    declared = read_declarations()
    return {"ok": True, "problems": list(declared.problems),
            "books": [{"name": book.name, "boundary": book.boundary} for book in declared.books] + [{"name": book.name, "boundary": None} for book in declared.remote]}


def _names() -> dict[str, Any]:
    """This machine's name and the name the operator reads for it, and its table of agent names, which the screen writes the agents of a tier id by (the other machines' tables are in `peer_agents`)."""
    return {"machine": _config.MACHINE_NAME, "machine_display_name": machine_display_name(), "agents": agent_names()}


def _book_kinds() -> dict[str, str]:
    """Which of this machine's declared books is the company's and which personal, the books kept on another machine included, by name: the screen splits
    what it read by it, and offers the split only when it has both (the rows of another machine are personal: only such books leave it)."""
    declared = read_declarations()
    return {declaration.name: declaration.kind for declaration in (*declared.books, *declared.remote)}


@router.get("/deck/operator/your-turn")
async def get_your_turn(request: Request, book: str | None = None) -> dict:
    """What waits for the operator in the books, what they answered, and the rows to confirm."""
    _from_the_operators_screen(request)
    books = await asyncio.to_thread(_read_books, book)
    own, found = await asyncio.gather(asyncio.to_thread(read_your_turn, [(declaration.name, database) for declaration, database in books]),
                                      peer_books.read(peer_books.PEER_YOUR_TURN_PATH))
    merged = peer_books.merge_your_turn(own, found)
    return {**await joined(request, None, merged, _remote_books(book), peer_books.merge_own_your_turn), "book_kinds": _book_kinds(), **_names()}


@router.get("/deck/operator/changes")
async def get_changes(request: Request, book: str | None = None) -> dict:
    """The changes a tab made on its own that the operator has not seen, one line of the record each, newest first."""
    _from_the_operators_screen(request)
    books = await asyncio.to_thread(_read_books, book)
    local = {"ok": True, "changes": await asyncio.to_thread(read_changes, [(declaration.name, database) for declaration, database in books])}
    return await joined(request, None, local, _remote_books(book), relay_merge.merge_changes)


@router.post("/deck/operator/changes/seen")
async def post_changes_seen(request: Request, body: PostDeckOperatorChangesSeenRequest) -> dict:
    """The operator saw the changes named (or put them back first): they are marked seen and leave the list and the count, and the tab that wrote them is told when the operator wrote a sentence or put them back."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, body.book)
    looked = await _write(declaration, lambda: review_service.look_at_changes(database, _writer(request), body.event_ids, how=body.decision or "seen", note=body.note, label=body.label))
    # a tab that is gone is not told (as a proposal taken back is not)
    alive = tuple(notice for notice in looked.notices if notice_sender.tab_for(notice.to) is not None)
    return {"ok": True, "seen": looked.marked, "told": notice_sender.tell(declaration.name, database, alive)}


def _book_pictures(books: list[tuple[BookDeclaration, DeckDatabase]]) -> list[dict[str, Any]]:
    """The picture of each book, read in one go (the list of the screen)."""
    return [book_picture(declaration, database) for declaration, database in books]


@router.get("/deck/operator/items")
async def get_items(request: Request, book: str | None = None) -> dict:
    """Every row of the books with its labels, marks and place in the order, the lines between rows, and the advised health."""
    _from_the_operators_screen(request)
    books = await asyncio.to_thread(_read_books, book)
    pictures, found = await asyncio.gather(asyncio.to_thread(_book_pictures, books), peer_books.read(peer_books.PEER_ITEMS_PATH))
    merged = peer_books.merge_items({"ok": True, "today": date.today().isoformat(), "books": pictures}, found)
    return {**await joined(request, None, merged, _remote_books(book), relay_merge.merge_pictures), "book_kinds": _book_kinds(), **_names()}


@router.get("/deck/operator/items/{book}/{item}/record")
async def get_record(request: Request, book: str, item: int) -> dict:
    """The lines of the record of a row, oldest first, and the entries of its `log.md` (what a tab reads at `/deck/items/{book}/{item}/record`, for the sheet of a row)."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    row = await _in_thread(read_service.get_item, database, item)
    if row is None:
        raise_error(404, "deck_not_found", "その行はありません", item=item)
    return {"ok": True, "events": [event_json(event) for event in await _in_thread(read_service.events_of, database, item)],
            "work_log": [log_entry_json(entry) for entry in await asyncio.to_thread(work_door.read_log, declaration, row)],
            "notes": [note_json(event) for event in await _in_thread(read_service.notes_of, database, item)]}


@router.get("/deck/operator/items/{book}/{item}/questions")
async def get_questions(request: Request, book: str, item: int) -> dict:
    """Every question put to the operator on a row, the newest first, each with its answer once there is one (for the sheet and the page of a row)."""
    _from_the_operators_screen(request)
    _declaration, database = await asyncio.to_thread(_written_book, book)
    if await _in_thread(read_service.get_item, database, item) is None:
        raise_error(404, "deck_not_found", "その行はありません", item=item)
    return {"ok": True, "questions": [question_history.question_json(question) for question in await _in_thread(question_history.read_history, database, item)]}


@router.get("/deck/operator/items/{book}/{item}/timeline")
async def get_timeline(request: Request, book: str, item: int) -> list[dict[str, Any]]:
    """The timeline of the page of a row, newest first: what was done, decided and answered in the row and under it (under a milestone: in the projects tied to it and under them)."""
    _from_the_operators_screen(request)
    _declaration, database = await asyncio.to_thread(_written_book, book)
    return await _in_thread(read_timeline, database, item)


@router.post("/deck/operator/tabs/{tab}/open")
async def post_open_tab(request: Request, tab: str) -> dict:
    """Open the tab of a row, so that the screen moves to its conversation: a tab asleep or with no claude running is started in
    its own conversation, one that runs is left. `deck_tab_gone` (404) for a tab that is closed."""
    _from_the_operators_screen(request)
    return await tab_opener.open_tab(tab)


@router.post("/deck/operator/items/{book}/{item}/conversation")
async def post_open_row_conversation(request: Request, book: str, item: int) -> dict:
    """Open the conversation a row is talked about in, so that the screen moves to it: the row's own tab as the door of a
    tab opens it, and for a row whose tab is gone or that has none, the tab of the tier that holds the row, which takes the row
    over (`taken_over`). `deck_no_conversation` (409) only when this machine has no tab, no tier above and no agent of the book to hold it."""
    _from_the_operators_screen(request)
    if (remote := read_declarations().find_remote(book)) is not None:
        return await remote_conversation.open_row_conversation(remote, item)
    declaration, database = await asyncio.to_thread(_written_book, book)
    try:
        result = await row_conversation.open_row_conversation(declaration, database, item)
    except Refused as error:
        raise_refused(error)
    deck_wake.changed(declaration.name)
    return result


@router.post("/deck/operator/items/{book}/{item}/message")
async def post_row_message(request: Request, book: str, item: int, body: PostDeckOperatorItemsBookItemMessageRequest) -> dict:
    """Send what the operator wrote in the open sheet of a row to the tab that holds it, as the operator's words (`row_conversation.send_row_message`). The guard closes this
    prefix to the tabs, so no tab can send words as the operator's. `deck_message_empty` (400), `deck_row_gone` (404), `deck_no_conversation` (409)."""
    _from_the_operators_screen(request)
    if (remote := read_declarations().find_remote(book)) is not None:
        return await remote_conversation.send_row_message(remote, item, body.text)
    declaration, database = await asyncio.to_thread(_written_book, book)
    return await row_conversation.send_row_message(declaration, database, item, body.text)


@router.post("/deck/operator/proposals/{book}/{proposal}/conversation")
async def post_open_proposal_conversation(request: Request, book: str, proposal: int) -> dict:
    """Open the conversation a proposal is talked about in, so that the screen moves to it: the tab that put it forward (a sleeping one is
    woken). For a proposal whose tab is gone, the tab of the tier that put it forward (`deck_no_conversation`, 409, only when this machine has none to hold it); the proposal is given to no tab."""
    _from_the_operators_screen(request)
    if (remote := read_declarations().find_remote(book)) is not None:
        return await remote_conversation.open_proposal_conversation(remote, proposal)
    declaration, database = await asyncio.to_thread(_written_book, book)
    return await proposal_conversation.open_proposal_conversation(declaration, database, proposal)


@router.post("/deck/operator/proposals/{book}/{proposal}/withdraw")
async def post_withdraw_proposal(request: Request, book: str, proposal: int, body: PostDeckOperatorProposalsBookProposalWithdrawRequest | None = None) -> dict:
    """The operator takes a proposal back (the button in the head of its card): its provisional rows are cancelled and its recorded changes
    dropped, by the service a tab's `tabs deck withdraw` uses, written as the operator. The tab that put it forward is told, with the sentence
    the operator wrote with it (a line of the record of each row it took back)."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    return await decision_door.withdraw(declaration, database, _writer(request), proposal, body.note if body else None)


@router.get("/deck/operator/outlook")
async def get_outlook(request: Request, book: str | None = None) -> dict:
    """Each account's 7-day window and what the rows due in it add up to, over the books."""
    _from_the_operators_screen(request)
    books = await asyncio.to_thread(_read_books, book)
    local = await asyncio.to_thread(read_outlook, [(declaration.name, database) for declaration, database in books], date.today())
    return await joined(request, None, local, _remote_books(book), relay_merge.merge_outlook)


@router.get("/deck/operator/labels")
async def get_labels(request: Request, book: str | None = None) -> dict:
    """The labels the books list, once each by name, with what each gathers."""
    _from_the_operators_screen(request)
    books = await asyncio.to_thread(_read_books, book)
    listed = await asyncio.to_thread(lambda: [label for _, database in books for label in label_service.list_labels(database)])
    notes = {label.name: label.note for label in reversed(listed)}
    local = {"ok": True, "labels": [{"name": name, "note": notes[name]} for name in sorted(notes)]}
    return await joined(request, None, local, _remote_books(book), relay_merge.merge_labels)


def _presets_answer(presets: ViewPresets, kept: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "available": presets.available, **kept}


@router.get("/deck/operator/view-presets")
async def get_view_presets(request: Request) -> dict:
    """The named views of this machine's screen and the one each screen opens with, as this machine keeps them (a machine with no platform root keeps none)."""
    _from_the_operators_screen(request)
    presets = ViewPresets(default_file())
    return _presets_answer(presets, await asyncio.to_thread(presets.read))


@router.put("/deck/operator/view-presets")
async def put_view_presets(request: Request, body: PutDeckOperatorViewPresetsRequest) -> dict:
    """The operator keeps the presets and the defaults in place of what was kept before; the screen sends the whole of them."""
    _from_the_operators_screen(request)
    presets = ViewPresets(default_file())
    return _presets_answer(presets, await _in_thread(presets.replace, body.model_dump(exclude_unset=True)))


@router.get("/deck/operator/calendar")
async def get_calendar(request: Request, response: Response, time_from: str = Query(..., alias="from"),
                       time_to: str = Query(..., alias="to"), book: str | None = None) -> dict:
    """The events of the calendars of every book (or the named ones) between two times, merged, each event with its `book`; a book
    that cannot be read says why on its own line and leaves the others be (`calendar_door.read_calendars`)."""
    _from_the_operators_screen(request)
    declared = _declared(book)
    books = [(declaration, await asyncio.to_thread(database_of, declaration)) for declaration in declared]
    local = await calendar_door.read_calendars(response, books, time_from, time_to)
    return await joined(request, None, local, _remote_books(book), relay_merge.merge_calendars)


# --- writing, as the operator ---


@router.post("/deck/operator/answer")
async def post_answer(request: Request, body: PostDeckOperatorAnswerRequest) -> dict:
    """The operator answers a row that waits for them (their words, or the recommendation of the row): the row is done. The question Deck puts on a milestone is answered the same way: `済にする` closes the milestone."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, body.book)

    def work() -> ChangeResult:
        found = read_service.get_item(database, body.item_id)
        if found is None:
            raise Refused(["not_found"])
        if found.assignee != OPERATOR and not waits_on_operator(found) and not is_open_milestone_question(found):
            raise Refused(["not_the_operators"])
        if body.recommend:
            if not (found.recommendation or "").strip():
                raise Refused(["no_recommendation"])
            answer = found.recommendation or ""
        else:
            answer = (body.text or "").strip()
            if not answer:
                raise_error(400, "deck_empty", "答えが空です")
        return answer_door.answer(database, declaration, _writer(request), body.item_id, answer).change

    result = await _write(declaration, work)
    told = notice_sender.tell(declaration.name, database, result.notices)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, body.item_id), "told": told}


@router.post("/deck/operator/confirm")
async def post_confirm(request: Request, body: PostDeckOperatorConfirmRequest) -> dict:
    """The operator confirms a provisional row: it moves to todo."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, body.book)
    return await decision_door.confirm_row(declaration, database, _writer(request), body.item_id)


@router.post("/deck/operator/proposals/{book}/{proposal}/decide")
async def post_decide_proposal(request: Request, book: str, proposal: int, body: PostDeckOperatorProposalsBookProposalDecideRequest | None = None) -> dict:
    """The operator decides a whole proposal by what it recommends: its rows are confirmed and its changes written, or none is. The sentence the
    operator wrote with it is kept in the record of each row it settled and told to the tab that put the proposal forward."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    return await decision_door.decide(declaration, database, _writer(request), proposal, body.note if body else None)


@router.post("/deck/operator/proposals/{book}/{proposal}/entries/{entry}/confirm")
async def post_confirm_entry(request: Request, book: str, proposal: int, entry: int,
                             body: PostDeckOperatorProposalsBookProposalEntriesEntryConfirmRequest | None = None) -> dict:
    """The operator decides one entry of a proposal (with the sentence they wrote, when they wrote one)."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    return await decision_door.decide_entry(declaration, database, _writer(request), proposal, entry, body.note if body else None)


@router.post("/deck/operator/peers/{machine}/decide")
async def post_decide_on_peer(request: Request, machine: str, body: PostDeckOperatorPeersMachineDecideRequest) -> dict:
    """The operator's decision of a proposal (or of a row of no proposal) of the other machine `machine`, carried there and written in its book (`peer_carry.py`): that machine holds the
    proposal and the tab that put it forward, so it writes the decision and tells the tab. A machine that does not answer is a 504 `deck_peer_no_answer` and nothing is written or kept."""
    _from_the_operators_screen(request)
    return await peer_carry.carry(machine, body.kind, book=body.book, proposal=body.proposal, entry=body.entry, item=body.item, note=body.note)


@router.post("/deck/operator/items")
async def post_item(request: Request, body: PostDeckOperatorItemsRequest) -> dict:
    """The operator makes a row, or mends the row of an outside list."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, body.book)

    def work() -> ChangeResult:
        if body.source:
            name, source_id = split_source_key(body.source)
            return item_service.upsert_by_source(database, _writer(request), name, source_id, body.fields, at=body.at)
        return item_service.make_item(database, _writer(request), item_service.item_from_fields(with_operator_follow(with_operator_owner(body.fields), said_by_operator=True)), at=body.at)

    result = await _write(declaration, work)
    notice_sender.tell(declaration.name, database, result.notices)
    return {"ok": True, "created": result.created, "item": await _in_thread(_row, declaration, database, result.item.id or 0)}


@router.patch("/deck/operator/items/{book}/{item}")
async def patch_item(request: Request, book: str, item: int, body: PatchDeckOperatorItemsBookItemRequest) -> dict:
    """The operator changes fields of a row."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    result = await _write(declaration, lambda: item_service.update_item(database, _writer(request), item, with_operator_follow(body.changes, said_by_operator=True), at=body.at))
    notice_sender.tell(declaration.name, database, result.notices)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item)}


@router.post("/deck/operator/items/{book}/{item}/state")
async def post_state(request: Request, book: str, item: int, body: PostDeckOperatorItemsBookItemStateRequest) -> dict:
    """The operator moves a row to a state (a goal is closed here only)."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    def move() -> ChangeResult:
        return item_service.move_state(database, _writer(request), item, State(body.to), reason=body.reason, evidence=body.evidence,
                                       due=body.due, at=body.at)

    def done() -> ChangeResult:
        if body.due is not None:
            raise Refused(["due_not_with_done"])
        return actual_fill.done_with_fill(database, _writer(request), item, evidence=body.evidence, at=body.at)

    result = await _write(declaration, lambda: move() if State(body.to) is not State.DONE else done())
    told = notice_sender.tell(declaration.name, database, result.notices)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item), "told": told}


@router.post("/deck/operator/items/{book}/{item}/review")
async def post_review(request: Request, book: str, item: int, body: PostDeckOperatorItemsBookItemReviewRequest) -> dict:
    """The operator passes a row in review or sends it back with a reason, whoever its reviewer is."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    result = await _write(declaration, lambda: submission_service.judge(database, _writer(request), item, body.verdict, reason=body.reason))
    told = notice_sender.tell(declaration.name, database, result.notices)
    return {"ok": True, "item": await _in_thread(_row, declaration, database, item), "told": told}


@router.post("/deck/operator/links")
async def post_link(request: Request, body: PostDeckOperatorLinksRequest) -> dict:
    """The operator ties two rows with a line (a project to a milestone it works toward, or a dependency, a relation, a duplicate)."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, body.book)
    link = await _write(declaration, lambda: link_service.add_link(database, _writer(request), body.item_id, body.kind, body.other_id, at=body.at))
    return {"ok": True, "book": declaration.name, "link": link_json(link)}


@router.delete("/deck/operator/links/{book}/{link}")
async def delete_link(request: Request, book: str, link: int, at: str | None = None) -> dict:
    """The operator cuts a line."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    notices = await _write(declaration, lambda: link_service.remove_link(database, _writer(request), link, at=at))
    return {"ok": True, "told": notice_sender.tell(declaration.name, database, notices)}


@router.post("/deck/operator/items/{book}/reorder")
async def post_reorder(request: Request, book: str, body: PostDeckOperatorItemsBookReorderRequest) -> dict:
    """The operator puts the rows under a parent in a new order."""
    _from_the_operators_screen(request)
    declaration, database = await asyncio.to_thread(_written_book, book)
    moved = await _write(declaration, lambda: item_service.reorder_children(database, _writer(request), body.parent_id, body.ids))
    rows = {row["id"]: row for row in await _in_thread(book_reader.read_rows, database, declaration.name)}
    return {"ok": True, "items": [rows[found.id or 0] for found in moved]}
