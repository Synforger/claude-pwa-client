"""Proposals: a tab puts a change forward for the operator instead of writing it (`propose_change`), takes a proposal back (`withdraw`),
and the operator decides it, all of it or one entry at a time (`decide`, `decide_entry`): a row put forward as provisional is
confirmed, a change that was only recorded is written then. A decision is one transaction: if any entry of it is refused, none is
written. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any, Mapping

from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.proposal import EntryKind, Proposal, ProposalEntry, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.proposal_rules import CANCEL, CHANGE_FIELDS, change_problems, changes_left, entry_is_live, is_proposer
from backend.deck.service import item_service
from backend.deck.service.proposal_attach import proposal_of
from backend.deck.store import item_rows, proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind, State
from backend.deck.writer import Writer


@dataclass(frozen=True, slots=True)
class Decision:
    """What a decision wrote: how many entries it settled, the entries still to decide in the proposal, and the tab to tell."""

    proposal: Proposal
    settled: int
    left: int
    notices: tuple[Notice, ...] = ()


def propose_change(database: DeckDatabase, writer: Writer, item_id: int, changes: Mapping[str, Any], *, proposal: str | None = None,
                   words: ProposalWords | None = None, at: str | None = None) -> tuple[Proposal, ProposalEntry]:
    """Put `changes` to the row `item_id` forward, in the proposal the tab names (its bundle of the day when it gives none). Nothing
    is written to the row: the operator's decision writes it. A second change to the same row in one proposal adds to the first.
    → the proposal and the entry."""
    now = database.stamp(at)
    with database.transaction() as connection:
        item = item_rows.get(connection, item_id)
        if item is None:
            raise Refused(["not_found"])
        wanted = {name: (value.strip() if isinstance(value, str) else value) for name, value in changes.items()}
        problems = change_problems(item, wanted)
        if not problems and parent_not_found(connection, wanted):
            problems.append("not_found:parent")
        if not problems and not changes_left(ProposalEntry(0, 0, EntryKind.CHANGE, item_id, now, wanted), item):
            problems.append("proposal_no_change")
        if problems:
            raise Refused(problems)
        bundle = proposal_of(connection, now, writer, proposal, words, require=True, reason_for_new_only=CANCEL in wanted)
        found = proposal_rows.find_entry(connection, bundle.id, EntryKind.CHANGE, item_id)
        if found is None:
            entry_id = proposal_rows.add_entry(connection, bundle.id, EntryKind.CHANGE, item_id, wanted, now)
        else:
            entry_id = found.id
            proposal_rows.replace_changes(connection, entry_id, {**found.changes, **wanted})
        entry = proposal_rows.get_entry(connection, entry_id)
        assert entry is not None
        return bundle, entry


def parent_not_found(connection: sqlite3.Connection, changes: Mapping[str, Any]) -> bool:
    """Whether the changes name a parent that is not there."""
    parent = changes.get("parent_id")
    return parent is not None and item_rows.get(connection, parent) is None


def decide(database: DeckDatabase, writer: Writer, proposal_id: int, *, at: str | None = None) -> Decision:
    """Decide the whole proposal by what it recommends: confirm every row put forward and write every change. The entries that are live
    are all written in one transaction, or none is (the refusal of the first that cannot be written is raised)."""
    return _decide(database, writer, proposal_id, None, at)


def decide_entry(database: DeckDatabase, writer: Writer, proposal_id: int, entry_id: int, *, at: str | None = None) -> Decision:
    """Decide one entry of a proposal."""
    return _decide(database, writer, proposal_id, entry_id, at)


def _decide(database: DeckDatabase, writer: Writer, proposal_id: int, only: int | None, at: str | None) -> Decision:
    now = database.stamp(at)
    with database.transaction() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None:
            raise Refused(["not_found:proposal"])
        entries = [entry for entry in proposal_rows.entries_of(connection, proposal_id) if only in (None, entry.id)]
        if only is not None and not entries:
            raise Refused(["not_found:proposal_entry"])
        settled = 0
        for entry in entries:
            item = item_rows.get(connection, entry.item_id)
            if item is None or not entry_is_live(entry, item):
                continue
            _write_entry(connection, now, writer, entry, item)
            settled += 1
        left = _live_count(connection, proposal_id)
        notices = (Notice(NoticeKind.DECIDED, bundle.tab, _first_item(connection, proposal_id), bundle.name),) if settled and not left else ()
        return Decision(bundle, settled, left, notices)


def _write_entry(connection: sqlite3.Connection, now: str, writer: Writer, entry: ProposalEntry, item: Item) -> None:
    if entry.kind is EntryKind.ADD:
        item_service.move_within(connection, now, writer, item.id or 0, State.TODO)
        return
    left = changes_left(entry, item)
    fields = {name: value for name, value in left.items() if name in CHANGE_FIELDS and name != "parent_id"}
    if fields:
        item_service.update_within(connection, now, writer, item.id or 0, fields)
    if "parent_id" in left:
        item_service.reparent_within(connection, now, writer, item.id or 0, left["parent_id"])
    if CANCEL in left:
        item_service.move_within(connection, now, writer, item.id or 0, State.CANCELLED, left[CANCEL])
    proposal_rows.settle(connection, entry.id, now)


def withdraw(database: DeckDatabase, writer: Writer, proposal_id: int, *, at: str | None = None) -> int:
    """The tab that put the proposal forward takes it back: the rows it put forward as provisional are cancelled, the changes it
    recorded are dropped, and the operator is no longer asked. Any tab of the tier that put the proposal forward may, no other. → how many entries it took back."""
    now = database.stamp(at)
    with database.transaction() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None:
            raise Refused(["not_found:proposal"])
        entries = proposal_rows.entries_of(connection, proposal_id)
        first = item_rows.get(connection, entries[0].item_id) if entries else None
        if not is_proposer(bundle, first.owner if first is not None else None, writer):
            raise Refused(["not_the_proposer"])
        taken = 0
        for entry in entries:
            item = item_rows.get(connection, entry.item_id)
            if item is None or not entry_is_live(entry, item):
                continue
            if entry.kind is EntryKind.ADD:
                item_service.move_within(connection, now, writer, item.id or 0, State.CANCELLED, f"withdrawn: {bundle.name}")
            else:
                proposal_rows.settle(connection, entry.id, now)
            taken += 1
        return taken


def _live_count(connection: sqlite3.Connection, proposal_id: int) -> int:
    return sum(1 for entry in proposal_rows.entries_of(connection, proposal_id) if entry_is_live(entry, item_rows.get(connection, entry.item_id)))


def _first_item(connection: sqlite3.Connection, proposal_id: int) -> int:
    entries = proposal_rows.entries_of(connection, proposal_id)
    return entries[0].item_id if entries else 0


def live_proposals(database: DeckDatabase) -> list[tuple[Proposal, list[tuple[ProposalEntry, Item]]]]:
    """The proposals that still have something to decide, oldest first, each with its live entries and the rows they are about."""
    with database.reading() as connection:
        items = {item.id: item for item in item_rows.list_all(connection)}
        entries = proposal_rows.all_entries(connection)
        found = []
        for bundle in proposal_rows.list_proposals(connection):
            live = [(entry, items[entry.item_id]) for entry in entries
                    if entry.proposal_id == bundle.id and entry_is_live(entry, items.get(entry.item_id))]
            if live:
                found.append((bundle, live))
        return found


def unbundled_provisional(database: DeckDatabase) -> list[Item]:
    """The provisional rows that are in no proposal (made by the operator, or by a door that is not a tab's). A standing row (one with a
    `permanent_key`) is left out, provisional or not: it says nothing the operator has to decide."""
    with database.reading() as connection:
        bundled = {entry.item_id for entry in proposal_rows.all_entries(connection) if entry.kind is EntryKind.ADD}
        return [item for item in item_rows.list_all(connection) if item.state is State.PROVISIONAL and item.id not in bundled and item.permanent_key is None]


def tier_and_row_holders(database: DeckDatabase, proposal_id: int) -> tuple[Proposal, list[str]] | None:
    """The proposal and the owners and assignees of the rows of all its entries (the rows still to decide first, each name once), what names
    the tiers that hold it when the tier the bundle was made by is gone or was never kept; None when there is no such proposal."""
    with database.reading() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None:
            return None
        rows = [(entry, item_rows.get(connection, entry.item_id)) for entry in proposal_rows.entries_of(connection, proposal_id)]
        live = [item for entry, item in rows if entry_is_live(entry, item)]
        rest = [item for entry, item in rows if item is not None and item not in live]
        names = [name for item in (*live, *rest) for name in (item.owner, item.assignee)]
        return bundle, list(dict.fromkeys(name for name in names if name))


def first_item_of(database: DeckDatabase, proposal_id: int) -> int:
    """The id of the row of the first entry of the proposal (0 when it holds none): what a notice about the proposal names."""
    with database.reading() as connection:
        return _first_item(connection, proposal_id)


def hand_over(database: DeckDatabase, proposal_id: int, tab: str) -> None:
    """Make `tab` the tab of the proposal (the one that put it forward is gone): it reads it with `tabs deck proposals` and may take it back.
    A name that `tab` has for another bundle of its own gets a number after it."""
    with database.transaction() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None or bundle.tab == tab:
            return
        name, number = bundle.name, 1
        while proposal_rows.find_proposal(connection, tab, bundle.tier, name) is not None:
            number += 1
            name = f"{bundle.name} ({number})"
        proposal_rows.set_tab(connection, proposal_id, tab, name)
