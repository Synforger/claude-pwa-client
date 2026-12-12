"""What the doors of the tickets do: open a ticket, add to it, ask the operator through it, take that question back, close
it, read it and list them. Every change goes through the guard's judgements first (`ticket_checks.py`) and is written by
this process alone: the lines to the ticket's file (`ticket_file.py`) and the row of the index (`ticket_index.py`) change
together under the ticket's lock. A tab whose addition the check refused neither asks nor closes until one goes through
(`ticket_add_refusals.py`). Handing a ticket to another tab is `ticket_pass.py`. Called by `routes/tickets.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from backend._common import config as _config
from backend._common import paths
from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.routes.agent_messages import last_operator_text
from backend.terminal.runner import jsonl_path_for_session
from backend.tickets import (ticket_add_refusals, ticket_checks, ticket_decided, ticket_entry, ticket_file, ticket_headline, ticket_id,
                             ticket_index, ticket_notify, ticket_places, ticket_state, ticket_tally_line,
                             ticket_view, ticket_wake)
from backend.tickets.ticket_entry import Writer
from backend.tickets.ticket_index import CLOSED, OPEN, ORIGIN_OPERATOR, ORIGIN_SELF, WAITING_OPERATOR, IndexRow
from backend.tickets.ticket_state import Change

logger = logging.getLogger(__name__)

#: Why the operator's words did not go into a ticket that asked for them (= the answer's `operator_said_left_out`)
NO_OPERATOR_WORDS = "no_operator_words"


def now() -> str:
    """The time of a line: ISO in UTC with milliseconds, so that lines sort by it as text."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def writer_of(tab_id: str) -> Writer:
    """The tab as it is written in a line (= its name and tier as they are now)."""
    meta = sessions_meta[tab_id]
    return Writer(tab_id, meta.title, meta.tier or "")


def row_of(ticket: str, *, open_only: bool = False) -> IndexRow:
    """The index's row of a ticket. `ticket_unknown` when there is none; `ticket_closed` when `open_only` and it is closed."""
    row = ticket_index.get(ticket)
    if row is None:
        raise_error(404, "ticket_unknown", f"その id の票がありません: {ticket}", id=ticket)
    if open_only and row.status == CLOSED:
        raise_error(409, "ticket_closed", f"その票は閉じています。 書き足せません: {ticket}", id=ticket)
    return row


def write_entry(ticket: str, folder: Path, entry: dict, change: Change | None = None, *, must_be_open: bool = False,
                check: Callable[[IndexRow], None] | None = None, after: Callable[[], None] | None = None) -> IndexRow:
    """Add a line and, with it, change the ticket's row (`change` = fields of `IndexRow`, or a function that gives them from
    the row as it is under the lock: `ticket_state.py`). A ticket that closed since the
    caller looked is refused here, which is the check that counts (= the lock is held). `must_be_open` refuses a ticket
    that waits for the operator as well. `check` sees the row under the lock and raises to refuse the change, and `after`
    runs under the lock once the line and the row are written (= what must not be seen half done by another change).
    → the row after the change."""
    with ticket_file.lock_for(ticket), ticket_index.locked():
        row = row_of(ticket, open_only=True)
        if must_be_open and row.status == WAITING_OPERATOR:
            raise_error(409, "ticket_waiting_operator", f"その票は操作者の返事を待っています。 渡せません: {ticket}", id=ticket)
        if check is not None:
            check(row)
        ticket_file.append(folder, ticket, entry)
        fields = change(row) if callable(change) else change
        if fields:
            row = row._replace(**fields)
            ticket_index.put(ticket, row)
        if after is not None:
            after()
    ticket_wake.wake()
    return row


def record(ticket: str, folder: Path, entry: dict) -> None:
    """Add a line the client writes about what happened to the ticket (= `answered` is written by `write_entry`; this is
    for `delivered`). It changes no row and is let onto a closed ticket, since the operator's answer reaches the holder
    of a ticket that closed meanwhile."""
    with ticket_file.lock_for(ticket):
        ticket_file.append(folder, ticket, entry)
    ticket_wake.wake()


def _create(folder: Path, opener: str, entries: list[dict], origin: str, due: str | None) -> str:
    """Give the next free id of this machine and day to a new ticket, write its first lines and its row (= `origin` and `due`
    are set here and `origin` never again). A file of that id left by an earlier run counts as taken."""
    key = ticket_places.remember(folder)
    machine, today = _config.MACHINE_NAME, datetime.now().date()
    with ticket_index.locked():
        taken = ticket_index.rows()
        number = 1
        while True:
            candidate = ticket_id.ticket_id(machine, today, number)
            if candidate not in taken and ticket_file.create(folder, candidate, entries):
                break
            number += 1
        ticket_index.put(candidate, IndexRow(key, opener, opener, OPEN, None, origin, due))
    ticket_wake.wake()
    return candidate


async def open_ticket(sender: str, title: str, text: str, *, operator_said: bool, due: str | None = None) -> dict:
    """Open a ticket for the tab `sender`. With `operator_said`, the operator's last words in the tab (as the conversation's
    record has them, never as the tab says them) are the second line, and the ticket's `origin` is the operator's only when
    they went in. `due` is a day (`ticket_state.parse_due`). The place is decided by the guard; the first lines
    are judged for it before anything is written.
    → `{"ok", "id", "place_outside", "operator_said"}` and, when the words were asked for and could not go in,
    `operator_said_left_out`."""
    said = last_operator_text(jsonl_path_for_session(sender)) if operator_said else None
    folder = await ticket_checks.decide_place(sender, sender if said else None)
    if folder != paths.TICKETS_DIR and not folder.parent.is_dir():
        raise_error(503, "ticket_place_unknown", "検査コマンドが答えた票の置き場の、 親の folder がありません")
    writer, at = writer_of(sender), now()
    entries = [ticket_entry.make_entry(ticket_entry.OPENED, writer, text, at=at, title=title, **({"due": due} if due else {}))]
    if said:
        entries.append(ticket_entry.make_entry(ticket_entry.OPERATOR, writer, said, at=at, typed_in=sender))
    for entry in entries:
        await ticket_checks.check_write(folder, ticket_entry.judged_text(entry), sender if said else None)
    new_id = await asyncio.to_thread(_create, folder, sender, entries, ORIGIN_OPERATOR if said else ORIGIN_SELF, due)
    answer = {"ok": True, "id": new_id, "place_outside": folder == paths.TICKETS_DIR, "operator_said": bool(said)}
    return {**answer, "operator_said_left_out": NO_OPERATOR_WORDS} if operator_said and not said else answer


async def _prepare(sender: str, ticket: str, judged: str, *, held_back: str = "",
                   judging: AbstractContextManager | None = None) -> tuple[IndexRow, Path]:
    """What every change needs first: the ticket is open, and `judged` may be added there (= nothing is judged when it is
    empty). Who the sender is makes no difference to that: the text is judged as a message to a reader that has read the
    whole place (`ticket_checks.check_write`), whatever `sender` has read. `held_back` names the command that a refused
    addition of `sender` stops (`ticket_add_refused`), and `judging` is entered around the judgement of the text."""
    row = row_of(ticket, open_only=True)
    if held_back:
        ticket_add_refusals.refuse_while_remembered(ticket, sender, held_back)
    folder = await ticket_places.folder_for(row.place_key)
    if judged.strip():
        with judging or nullcontext():
            await ticket_checks.check_write(folder, judged)
    return row, folder


async def add(sender: str, ticket: str, text: str, *, waiting: bool = False, due: str | None = None,
              decided: bool = False) -> dict:
    """Add what `sender` did to the ticket. The ticket stays with whoever holds it. Its state follows what was added
    (`ticket_state.after_add`): `waiting` sets it aside (the text says what it waits for), a plain line puts it back to open,
    and `due` is the day it is due. `decided` says the line is a decision the tab went on with: its first paragraph must be
    exactly three lines (`ticket_decided.refuse_unless_shape`). A text the check refuses is remembered (`ticket_add_refusals`) until
    an addition of `sender` goes through."""
    if decided:
        ticket_decided.refuse_unless_shape(text)
    _row, folder = await _prepare(sender, ticket, text, judging=ticket_add_refusals.remembering(ticket, sender))
    extra = {**({"waiting": True} if waiting else {}), **({"due": due} if due else {}), **({"decided": True} if decided else {})}
    row = await asyncio.to_thread(write_entry, ticket, folder,
                                  ticket_entry.make_entry(ticket_entry.ADDED, writer_of(sender), text, at=now(), **extra),
                                  ticket_state.after_add(waiting=waiting, due=due))
    ticket_add_refusals.remove(ticket, sender)
    return {"ok": True, "id": ticket, "status": row.status}


def _refuse_unless_holder(sender: str, row: IndexRow, *, what: str = "操作者に訊けます") -> None:
    if row.holder != sender:
        raise_error(409, "ticket_not_holder", f"この票を今持っているタブだけが、 {what}")


def _refuse_without_due(row: IndexRow, due: str | None) -> None:
    if not (due or row.due):
        raise_error(400, "ticket_ask_needs_due",
                    "操作者に訊く票には期限が要ります。 --due YYYY-MM-DD を付けて訊いてください (= 期限を過ぎた票は画面の一番上に出ます)")


async def ask(sender: str, ticket: str, kind: str, text: str, recommend: str | None, *, due: str | None = None,
              urgent: bool = False) -> dict:
    """Put the ticket in front of the operator: a `kind` (= one of `ticket_entry.ASK_KINDS`) of request, with the
    recommendation the operator may take as it stands. The ticket waits for the operator from here (`waiting-operator`).
    Only the tab that holds the ticket may ask (`ticket_not_holder`): the operator's answer goes to the holder, so another
    tab's question would put the answer where nobody reads it. The ticket must have a due day, or `due` gives it one
    (`ticket_ask_needs_due`): a question with no day would wait for the operator with nothing to say it is late. The
    operator's devices are told only when it is `urgent` (= a danger happening now); every question shows on the ticket
    screen and in its count either way."""
    row, folder = await _prepare(sender, ticket, f"{text}\n\n{recommend}" if recommend else text, held_back="ask")
    _refuse_unless_holder(sender, row)
    _refuse_without_due(row, due)
    extra = {"ask_kind": kind, **({"recommend": recommend} if recommend else {}), **({"due": due} if due else {})}

    def check(current: IndexRow) -> None:
        _refuse_unless_holder(sender, current)
        _refuse_without_due(current, due)

    row = await asyncio.to_thread(
        write_entry, ticket, folder, ticket_entry.make_entry(ticket_entry.ASKED, writer_of(sender), text, at=now(), **extra),
        {"status": WAITING_OPERATOR, "wants": kind, **({"due": due} if due else {})}, check=check)
    if urgent:
        ticket_notify.schedule(ticket, ticket_view.ATTENTION_WAITING)
    return {"ok": True, "id": ticket, "status": row.status}


async def withdraw(sender: str, ticket: str, text: str) -> dict:
    """Take back the question the ticket puts to the operator, when the operator answered it elsewhere (in the tab's chat):
    the ticket is open again with nothing wanted, and a `withdrawn` line keeps the reason `text` and the `asked_at` of the
    question it took back, for the operator to read later. Only the tab that holds the ticket may, and only while the ticket
    waits for the operator (`ticket_not_waiting`). The line is the tab's own words, never an answer: the operator's screen
    can no longer answer the question (`ticket_answer.py` refuses a ticket that does not wait), and nothing is delivered."""
    row, folder = await _prepare(sender, ticket, text)
    _refuse_unless_holder(sender, row, what="問いを下ろせます")
    _refuse_unless_waiting(row, ticket)
    asked = next((entry for entry in reversed(await asyncio.to_thread(ticket_file.read, folder, ticket))
                  if entry.get("kind") == ticket_entry.ASKED), None)
    extra = {"asked_at": str(asked["at"])} if asked is not None else {}

    def check(current: IndexRow) -> None:
        _refuse_unless_holder(sender, current, what="問いを下ろせます")
        _refuse_unless_waiting(current, ticket)

    row = await asyncio.to_thread(
        write_entry, ticket, folder, ticket_entry.make_entry(ticket_entry.WITHDRAWN, writer_of(sender), text, at=now(), **extra),
        {"status": OPEN, "wants": None}, check=check)
    return {"ok": True, "id": ticket, "status": row.status}


def _refuse_unless_waiting(row: IndexRow, ticket: str) -> None:
    if row.status != WAITING_OPERATOR:
        raise_error(409, "ticket_not_waiting", f"その票は操作者の返事を待っていません: {ticket}", id=ticket)


async def add_tally(ticket: str, folder: Path) -> None:
    """Add how long a ticket just closed took and what it cost (`ticket_tally_line.py`). The ticket is closed already, so
    a failure is logged and nothing else."""
    def write() -> None:
        if (entry := ticket_tally_line.line_of(ticket_file.read(folder, ticket), now())) is not None:
            record(ticket, folder, entry)

    try:
        await asyncio.to_thread(write)
    except Exception:
        logger.warning("ticket %s closed without its tally", ticket, exc_info=True)


async def close(sender: str, ticket: str, text: str) -> dict:
    """Close the ticket, with a last word when there is one. A closed ticket stays as the record of the request, and the
    client adds how long it took and what it cost."""
    _row, folder = await _prepare(sender, ticket, text, held_back="close")
    row = await asyncio.to_thread(write_entry, ticket, folder,
                                  ticket_entry.make_entry(ticket_entry.CLOSED, writer_of(sender), text, at=now()),
                                  {"status": CLOSED, "wants": None})
    await add_tally(ticket, folder)
    return {"ok": True, "id": ticket, "status": row.status}


def _waiting_of(ticket: str, pending: list[str]) -> dict[str, dict]:
    """What each answer of the operator's still on its way waits for (`answer_delivery.waiting_of`)."""
    # read here, not at the top: `answer_delivery` imports this module
    from backend.tickets import answer_delivery
    return answer_delivery.waiting_of(ticket, pending)


async def show(reader: str, ticket: str) -> dict:
    """The ticket as the tab `reader` may read it: every line by time, the ones the guard does not let it read replaced, and
    what each answer of the operator's still on its way waits for (`answer_waiting`, by the `asked_at` of its question)."""
    row = row_of(ticket)
    folder = await ticket_places.folder_for(row.place_key)
    raw = await asyncio.to_thread(ticket_file.read, folder, ticket)
    entries = await ticket_checks.filter_for_reader(reader, raw)
    entries = await ticket_checks.hide_writers(ticket_checks.session_of(reader), entries)
    return {"ok": True, "id": ticket, "status": row.status, "wants": row.wants, "holder": row.holder,
            "opener": row.opener, "place_outside": row.place_key == ticket_places.outside_key(), "entries": entries,
            "answer_waiting": _waiting_of(ticket, ticket_view.answer_pending(raw))}


async def list_tickets() -> dict:
    """Every ticket with its title, for the operator's screen (= read by the operator, who reads everything, so no line is
    judged). A ticket whose place is not known has no title. Each one carries what the screen sorts it by: the answers still on
    their way (`answer_pending`) and what each waits for (`answer_waiting`), the time of its last line (`last_at`), how its
    last delivery ended (`last_delivery`) and why it wants a look (`attention`, `ticket_view.attention`), and what the
    operator reads of it: where it came from
    (`origin`), the day it is due (`due`), the marks that say it needs another look (`marks`, `ticket_view.marks`) and what the
    head of the ticket says, in one line (`next`, `ticket_headline.headline`: a ticket need not be opened to read it)."""
    summaries = []
    today, moment = datetime.now().date(), datetime.now(timezone.utc)
    for ticket, row in ticket_index.rows().items():
        entries: list[dict] = []
        try:
            folder = await ticket_places.folder_for(row.place_key)
            entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
        except HTTPException as error:
            # the list still shows the ticket, without its title, when its place cannot be found now
            logger.info("ticket %s listed without its title: %s", ticket, error.detail)
        first = entries[0] if entries else {}
        delivery = ticket_view.last_delivery(entries)
        pending = ticket_view.answer_pending(entries)
        summaries.append({"id": ticket, "title": first.get("title"), "opened_at": first.get("at"), "status": row.status,
                          "wants": row.wants, "holder": row.holder, "opener": row.opener,
                          "place_outside": row.place_key == ticket_places.outside_key(),
                          "answer_pending": pending, "answer_waiting": _waiting_of(ticket, pending),
                          "last_at": ticket_view.last_at(entries),
                          "last_delivery": delivery, "attention": ticket_view.attention(row.status, row.holder, delivery),
                          "origin": row.origin, "due": row.due,
                          "marks": ticket_view.marks(row.status, row.due, ticket_view.last_tab_time(entries), today, moment),
                          "next": ticket_headline.headline(entries, row.status)})
    return {"ok": True, "tickets": sorted(summaries, key=lambda s: (s["opened_at"] or "", s["id"]), reverse=True)}
