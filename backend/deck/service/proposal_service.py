"""Proposals: a tab puts a change forward for the operator instead of writing it (`propose_change`), takes a proposal back (`withdraw`),
and the operator decides it, all of it or one entry at a time (`decide`, `decide_entry`): a row put forward as provisional is
confirmed, a change that was only recorded is written then. A decision is one transaction: if any entry of it is refused, none is
written, and the refusal says every fault of the bundle at once (each code with the rows and entries it is about). A row an open state holds is put back to provisional with `put_back`, many rows at once, into the bundle of each tier that holds a row, on the operator's words (any tab that carries them, whichever tier holds the rows); the entry
keeps the state the row was in, which confirming writes back and withdrawing the bundle restores. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from typing import Any, Callable, Mapping, Sequence

from backend.deck.item import Item
from backend.deck.notice import NOTE_BREAK, Notice
from backend.deck.proposal import EntryKind, Proposal, ProposalEntry, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.proposal_rules import (BACK_TO, CANCEL, CHANGE_FIELDS, back_to_of, change_problems, changes_left, default_name, entry_is_live,
                                               is_proposer, one_line, word_problems)
from backend.deck.rules.question_rules import holds_asked_question
from backend.deck.rules.confirm_rules import confirm_problems, open_below_problems
from backend.deck.rules.state_moves import back_holder, back_problems
from backend.deck.rules.why_end_rules import write_problems
from backend.deck.service import item_service
from backend.deck.service.proposal_attach import proposal_of, words_of
from backend.deck.store import event_log, item_rows, proposal_rows
from backend.deck.store.deck_database import DeckDatabase, company_of
from backend.deck.vocabulary import EventKind, NoticeKind, State, WriterKind
from backend.deck.writer import Writer

# The fields of a change entry that hold words the rules of why and end judge (a title, a done condition).
WORDED_FIELDS = ("title", "done_condition")


@dataclass(frozen=True, slots=True)
class Decision:
    """What a decision wrote: how many entries it settled, the entries still to decide in the proposal, and the tab to tell."""

    proposal: Proposal
    settled: int
    left: int
    notices: tuple[Notice, ...] = ()


@dataclass(frozen=True, slots=True)
class Withdrawal:
    """What taking a proposal back did: how many entries it took back, and the tab to tell (the one that put it forward; none when a tab of its own took it back)."""

    taken: int
    notices: tuple[Notice, ...] = ()


@dataclass(frozen=True, slots=True)
class PutBack:
    """What putting rows back to provisional did: the bundles they went into (one for each tier that holds rows among them; none when none moved), the rows that moved, the rows that were provisional already, and the tasks that wait on the operator with a question (`kept`: they stay on the operator's turn with their dates)."""

    proposals: tuple[Proposal, ...]
    moved: tuple[int, ...]
    already: tuple[int, ...]
    kept: tuple[int, ...] = ()

    @property
    def proposal(self) -> Proposal | None:
        """The first bundle (the one a call that touched only one tier's rows made), None when no row moved."""
        return self.proposals[0] if self.proposals else None


def put_back(database: DeckDatabase, writer: Writer, item_ids: Sequence[int], *, proposal: str | None = None, words: ProposalWords | None = None,
             at: str | None = None, book: str = "") -> PutBack:
    """Put the open rows `item_ids` back to provisional, in one transaction (a row that is refused makes the whole call a refusal that names every
    row and code; a row that is provisional already, and a task that waits on the operator with a question put by `ask` (`holds_asked_question`), are left as they are and told; a request assigned to the operator, and a row that only waits for the operator's hand, go back like any row). The operator's words
    the writer carries are the whole permission (`back_problems`), so a tab puts back the rows of any tier whose book it reads. Each row goes into the
    bundle of the tier that holds it (`back_holder`), named `proposal` (the writer's bundle of the day when it names none) in each tier and made with
    the three texts when it is not there yet; each entry keeps the state its row was in (`BACK_TO`), and the record of the row keeps the tier of the
    tab that put it back and the operator's words. A row that was in an earlier bundle is in the new one only."""
    now = database.stamp(at)
    wanted = list(dict.fromkeys(item_ids))
    if not wanted:
        raise Refused(["proposal_back_empty"])
    with database.transaction() as connection:
        faults: dict[str, list[str]] = {}
        moving: dict[str, list[int]] = {}
        already: list[int] = []
        kept: list[int] = []
        for item_id in wanted:
            item = item_rows.get(connection, item_id)
            if item is None:
                faults.setdefault("not_found", []).append(f"{book}#{item_id}")
            elif item.state is State.PROVISIONAL:
                already.append(item_id)
            elif holds_asked_question(item):
                kept.append(item_id)
            else:
                for code in back_problems(item, writer):
                    faults.setdefault(code, []).append(f"{book}#{item_id}")
                moving.setdefault(back_holder(item, writer), []).append(item_id)
        given = words or ProposalWords()
        chosen = (proposal or "").strip() or default_name(now)
        lacking = []
        if any(proposal_rows.find_proposal(connection, writer.id if holder == (writer.tier or "") else holder, holder, chosen) is None for holder in moving):
            lacking = word_problems(words_of(given), new_bundle=True)
        if faults or lacking:
            raise Refused([*faults, *lacking], faults)
        bundles: list[Proposal] = []
        for holder, numbers in moving.items():
            bundle = proposal_of(connection, now, writer if holder == (writer.tier or "") else replace(writer, id=holder, tier=holder), proposal, words, require=True)
            bundles.append(bundle)
            for item_id in numbers:
                before = item_service.back_to_provisional_within(connection, now, writer, item_id, bundle.name)
                found = proposal_rows.find_entry(connection, bundle.id, EntryKind.ADD, item_id)
                if found is None:
                    entry_id = proposal_rows.add_entry(connection, bundle.id, EntryKind.ADD, item_id, {BACK_TO: before.value}, now)
                else:
                    entry_id = found.id
                    proposal_rows.replace_changes(connection, entry_id, {BACK_TO: before.value})
                proposal_rows.settle_adds_of(connection, item_id, now, except_entry=entry_id)
        went = {number for numbers in moving.values() for number in numbers}
        return PutBack(tuple(bundles), tuple(number for number in wanted if number in went), tuple(already), tuple(kept))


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
        if not problems:
            problems += written_problems(connection, item, {name: value for name, value in wanted.items() if name != CANCEL}, writer=writer)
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


def written_problems(connection: sqlite3.Connection, item: Item, changes: Mapping[str, Any], *, writer: Writer | None = None) -> list[str]:
    """What writing `changes` (the fields of a change entry, a new parent among them) over the open row `item` would be refused for, by the one function
    that says what a confirming is refused for (`confirm_problems`): asked when a change is put forward, when it is decided, and by the pass over the books. The rules of why and end
    (`write_problems`) are asked only of a tab's write, so only when a tab puts the change forward (`writer`): the operator's decision is never refused for them."""
    fields = {name: value for name, value in changes.items() if name in CHANGE_FIELDS}
    if not fields:
        return []
    parent_changed = "parent_id" in fields and fields["parent_id"] != item.parent_id
    parent_id = fields["parent_id"] if "parent_id" in fields else item.parent_id
    parent = item_rows.get(connection, parent_id) if parent_id is not None else None
    after = item.with_changes(**{name: value for name, value in fields.items() if name in WORDED_FIELDS})
    judged_as_tab = writer is not None and not writer.is_human
    return list(dict.fromkeys([*confirm_problems(item, parent, changes=fields, parent_changed=parent_changed),
                               *(write_problems(item, after, company_book=company_of(connection)) if judged_as_tab else [])]))


def entry_problems(connection: sqlite3.Connection, entry: ProposalEntry | None, item: Item) -> list[str]:
    """What deciding `entry` now would be refused for: a row put forward as provisional is judged as confirmed (a row put back to provisional is not: it was in its
    state), a change as written over the row, a cancel by the rows left open below it. `entry` None is a provisional row that is in no proposal (judged as confirmed).
    Asked when a change is put forward, when the operator decides, when the screen and `tabs deck proposals` list the proposals, and by the pass over the books."""
    if entry is None or entry.kind is EntryKind.ADD:
        if entry is not None and back_to_of(entry) is not None:
            return []
        above = item_rows.ancestors_of(connection, item.parent_id)
        return confirm_problems(item, above[0] if above else None)
    left = changes_left(entry, item)
    problems = written_problems(connection, item, {name: value for name, value in left.items() if name != CANCEL})
    if CANCEL in left:
        problems += open_below_problems(item, item_rows.open_rows_below(connection, item.id or 0))
    return list(dict.fromkeys(problems))


def _depth(connection: sqlite3.Connection, item_id: int) -> int:
    """How many rows stand above the row `item_id` (0 for a goal, and for a row that is not there)."""
    item = item_rows.get(connection, item_id)
    return len(item_rows.ancestors_of(connection, item.parent_id)) if item is not None else 0


def parent_not_found(connection: sqlite3.Connection, changes: Mapping[str, Any]) -> bool:
    """Whether the changes name a parent that is not there."""
    parent = changes.get("parent_id")
    return parent is not None and item_rows.get(connection, parent) is None


def decide(database: DeckDatabase, writer: Writer, proposal_id: int, *, at: str | None = None, book: str = "", note: str | None = None) -> Decision:
    """Decide the whole proposal by what it recommends: confirm every row put forward and write every change. The entries that are live
    are all written in one transaction, or none is. Every entry that cannot be written is tried, and the refusal names all of them
    (`book` is the name of the book, said in front of each row's number). `note` is the sentence written with the decision: a line of the record
    of each row it settled, and said to the tab that put the proposal forward."""
    return _decide(database, writer, proposal_id, None, at, book, note)


def decide_entry(database: DeckDatabase, writer: Writer, proposal_id: int, entry_id: int, *, at: str | None = None, book: str = "", note: str | None = None) -> Decision:
    """Decide one entry of a proposal. A `note` (the sentence written with it) is kept in the record of the row and told to the tab that put the proposal forward, also while
    other entries are left to decide (the screen decides the entries that pass one by one, the sentence with the last)."""
    return _decide(database, writer, proposal_id, entry_id, at, book, note)


def _label_of(bundle: Proposal) -> str:
    """What a notice calls the proposal: its sentence, the bundle's name when it has none."""
    return one_line(bundle.summary) or bundle.name


def _noted(connection: sqlite3.Connection, now: str, writer: Writer, bundle: Proposal, item_ids: Sequence[int], decision: str, note: str) -> None:
    """Keep the operator's sentence as a line of the record of each row the decision went to."""
    for item_id in dict.fromkeys(item_ids):
        event_log.append(connection, item_id, now, writer, EventKind.NOTED, {"proposal": bundle.name, "decision": decision, "note": note})


def _decide(database: DeckDatabase, writer: Writer, proposal_id: int, only: int | None, at: str | None, book: str, note: str | None) -> Decision:
    now = database.stamp(at)
    words = (note or "").strip()
    with database.transaction() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None:
            raise Refused(["not_found:proposal"])
        entries = [entry for entry in proposal_rows.entries_of(connection, proposal_id) if only in (None, entry.id)]
        if only is not None and not entries:
            raise Refused(["not_found:proposal_entry"])
        entries.sort(key=lambda found: -_depth(connection, found.item_id))
        settled = 0
        written: list[int] = []
        faults: dict[str, list[str]] = {}
        for entry in entries:
            item = item_rows.get(connection, entry.item_id)
            if item is None or not entry_is_live(entry, item):
                continue
            if problems := entry_problems(connection, entry, item):
                for code in problems:
                    faults.setdefault(code, []).append(f"{book}#{item.id} 項目 {entry.id}")
                continue
            try:
                _write_entry(connection, now, writer, entry, item)
            except Refused as error:
                for code in error.codes:
                    faults.setdefault(code, []).append(f"{book}#{item.id} 項目 {entry.id}")
                continue
            settled += 1
            written.append(entry.item_id)
        if faults:
            raise Refused(list(faults), faults)
        if words:
            _noted(connection, now, writer, bundle, written, "decided", words)
        left = _live_count(connection, proposal_id)
        detail = f"{_label_of(bundle)}{NOTE_BREAK}{words}" if words else bundle.name
        notices = (Notice(NoticeKind.DECIDED, bundle.tab, _first_item(connection, proposal_id), detail),) if settled and (not left or words) else ()
        return Decision(bundle, settled, left, notices)


def _write_entry(connection: sqlite3.Connection, now: str, writer: Writer, entry: ProposalEntry, item: Item) -> None:
    """Write one entry. Its steps (the fields, the parent, the cancel) are each tried even when an earlier one is refused, so that the
    refusal of the decision names everything the entry lacks; the refused entry is raised as one `Refused` with all its codes."""
    if entry.kind is EntryKind.ADD:
        if back_to_of(entry) is not None:
            _undone_when_refused(connection, lambda: item_service.confirm_back_within(connection, now, writer, item.id or 0))
        else:
            _undone_when_refused(connection, lambda: item_service.move_within(connection, now, writer, item.id or 0, State.TODO))
        proposal_rows.settle(connection, entry.id, now)
        return
    left = changes_left(entry, item)
    fields = {name: value for name, value in left.items() if name in CHANGE_FIELDS and name != "parent_id"}
    steps = []
    if fields:
        steps.append(lambda: item_service.update_within(connection, now, writer, item.id or 0, fields))
    if "parent_id" in left:
        steps.append(lambda: item_service.reparent_within(connection, now, writer, item.id or 0, left["parent_id"]))
    if CANCEL in left:
        steps.append(lambda: item_service.move_within(connection, now, writer, item.id or 0, State.CANCELLED, left[CANCEL]))
    codes: list[str] = []
    for step in steps:
        try:
            _undone_when_refused(connection, step)
        except Refused as error:
            codes += [code for code in error.codes if code not in codes]
    if codes:
        raise Refused(codes)
    proposal_rows.settle(connection, entry.id, now)


def _undone_when_refused(connection: sqlite3.Connection, step: Callable[[], object]) -> None:
    """Run `step`; if it is refused, what it had written is undone before the refusal goes on (a savepoint inside the decision's transaction)."""
    connection.execute("SAVEPOINT entry_step")
    try:
        step()
    except Refused:
        connection.execute("ROLLBACK TO entry_step")
        raise
    finally:
        connection.execute("RELEASE entry_step")


def withdraw(database: DeckDatabase, writer: Writer, proposal_id: int, *, at: str | None = None) -> int:
    """`withdraw_noted` without a sentence, for the caller that is only told how many entries it took back."""
    return withdraw_noted(database, writer, proposal_id, at=at).taken


def withdraw_noted(database: DeckDatabase, writer: Writer, proposal_id: int, *, at: str | None = None, note: str | None = None) -> Withdrawal:
    """The tab that put the proposal forward takes it back: the rows it put forward as provisional are cancelled, the changes it
    recorded are dropped, and the operator is no longer asked. Any tab of the tier that put the proposal forward may, and the operator (a human
    writer) may whichever tab put it forward; no other. The operator's taking it back is told to the tab that put it forward, with `note` (the
    sentence written with it, also a line of the record of each row it took back) when there is one; a tab's taking it back tells the tab only when it wrote a sentence (the route leaves out the tab that took it back).
    → how many entries it took back, and the notice."""
    now = database.stamp(at)
    words = (note or "").strip()
    with database.transaction() as connection:
        bundle = proposal_rows.get_proposal(connection, proposal_id)
        if bundle is None:
            raise Refused(["not_found:proposal"])
        entries = proposal_rows.entries_of(connection, proposal_id)
        first = item_rows.get(connection, entries[0].item_id) if entries else None
        if writer.kind is not WriterKind.HUMAN and not is_proposer(bundle, first.owner if first is not None else None, writer):
            raise Refused(["not_the_proposer"])
        taken = 0
        gone: list[int] = []
        for entry in sorted(entries, key=lambda found: -_depth(connection, found.item_id)):
            item = item_rows.get(connection, entry.item_id)
            if item is None or not entry_is_live(entry, item):
                continue
            gone.append(entry.item_id)
            if entry.kind is EntryKind.ADD and (back := back_to_of(entry)) is not None:
                item_service.restore_within(connection, now, writer, item.id or 0, back, bundle.name)
                proposal_rows.settle(connection, entry.id, now)
            elif entry.kind is EntryKind.ADD:
                item_service.move_within(connection, now, writer, item.id or 0, State.CANCELLED, f"withdrawn: {bundle.name}")
            else:
                proposal_rows.settle(connection, entry.id, now)
            taken += 1
        if words:
            _noted(connection, now, writer, bundle, gone, "withdrawn", words)
        told = taken > 0 and (writer.kind is WriterKind.HUMAN or bool(words))
        detail = f"{_label_of(bundle)}{NOTE_BREAK}{words}" if words else _label_of(bundle)
        return Withdrawal(taken, (Notice(NoticeKind.WITHDRAWN, bundle.tab, _first_item(connection, proposal_id), detail),) if told else ())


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
        bundled = {entry.item_id for entry in proposal_rows.all_entries(connection) if entry.kind is EntryKind.ADD and entry.settled_at is None}
        return [item for item in item_rows.list_all(connection) if item.state is State.PROVISIONAL and item.id not in bundled and item.permanent_key is None]


def get_proposal(database: DeckDatabase, proposal_id: int) -> Proposal | None:
    """The proposal `proposal_id`, None when there is no such proposal."""
    with database.reading() as connection:
        return proposal_rows.get_proposal(connection, proposal_id)


