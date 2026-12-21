"""Setting the rows of a book against the rules as they are now: the open rows, the provisional rows and the live entries of the proposals that the rules
would refuse today, each with the codes it would be refused for and the one to tell (`rows_off_the_rules`), and the lines that are not told yet
(`untold_lines`). The question is the one every other place asks, `confirm_problems` (a row) and `entry_problems` (an entry of a proposal): a row made
before a rule, or put forward under a parent that has closed since, is found here. Called by `doors/follow_notice.py` (when Deck is deployed) and
`routes/deck.py` (`mine` says how many rows of the tier are off the rules until they are mended). Reads only.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.item import Item
from backend.deck.proposal import EntryKind, Proposal
from backend.deck.rules.confirm_rules import confirm_problems
from backend.deck.rules.labels_wanted import labels_wanted
from backend.deck.rules.proposal_rules import entry_is_live
from backend.deck.rules.question_rules import form_problems, holds_asked_question
from backend.deck.rules.why_end_rules import standing_problems
from backend.deck.service import proposal_service
from backend.deck.store import item_rows, label_rows, proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, State


# How a question that is not in the form the operator reads stands in the line that names it.
QUESTION_WHERE = "問い"
# An open standing row (one with a `permanent_key`): Deck no longer makes them, and one left open is closed by its holder once nothing open is left below it.
STANDING_OPEN = "standing_row_open"


@dataclass(frozen=True, slots=True)
class OffRule:
    """A row (or an entry of a proposal) the rules would refuse now: `item` the row, `codes` what it would be refused for, `to` the tab or tier to tell, `tier`
    the tier that holds it, `where` how it stands ("" for a row, `提案 <name> の項目 <number>` for an entry of a proposal, `QUESTION_WHERE` for the question a task asks)."""

    item: Item
    codes: tuple[str, ...]
    to: str
    tier: str
    where: str = ""

    @property
    def line(self) -> str:
        """The line that says it: the row's number, where it stands when it is an entry, and the codes (no title: a title that changes is not a new fault).
        The same line is the mark that it was told."""
        return f"#{self.item.id}{f' ({self.where})' if self.where else ''}: {', '.join(self.codes)}"


def holder_of(item: Item) -> str:
    """The tier that holds an open row: the owner of a project or a milestone, the assignee of a task or a subtask (the operator's own rows and goals are held by no tab)."""
    if item.level in (Level.PROJECT, Level.MILESTONE):
        return item.owner or ""
    if item.level in (Level.TASK, Level.SUBTASK):
        return "" if item.assignee in (None, OPERATOR) else item.assignee or ""
    return ""


def rows_off_the_rules(database: DeckDatabase) -> list[OffRule]:
    """Every open or provisional row, and every live entry of a change or a cancel, that the rules would refuse now. A row put back to provisional is left out
    (it is held as the row it was). A standing row left open is off the rules as a whole (`STANDING_OPEN`, told to its holder; one with no holder, a goal,
    is closed by the operator once the rows below are), whatever its fields."""
    found: list[OffRule] = []
    with database.reading() as connection:
        items = {item.id: item for item in item_rows.list_all(connection)}
        bundles: dict[int, Proposal] = {bundle.id: bundle for bundle in proposal_rows.list_proposals(connection)}
        entries = proposal_rows.all_entries(connection)
        backed = proposal_rows.live_back_marks(connection)
        every_item, labelled = list(items.values()), label_rows.names_by_item(connection).keys()
        said_by = {entry.item_id: bundles[entry.proposal_id] for entry in entries if entry.kind is EntryKind.ADD and entry.settled_at is None and entry.proposal_id in bundles}
        for item in items.values():
            if item.state in CLOSED_STATES or item.id in backed:
                continue
            if item.permanent_key is not None:
                if holder := holder_of(item):
                    found.append(OffRule(item, (STANDING_OPEN,), holder, holder))
                continue
            if holds_asked_question(item) and (asked := _question_form_codes(item)):
                found.append(OffRule(item, tuple(asked), item.counterpart_tab or holder_of(item), holder_of(item), QUESTION_WHERE))
            codes = list(dict.fromkeys([*confirm_problems(item, items.get(item.parent_id)), *standing_problems(item, company_book=database.is_company), *labels_wanted(item, every_item, labelled)]))
            if not codes:
                continue
            bundle = said_by.get(item.id) if item.state is State.PROVISIONAL else None
            holder = holder_of(item)
            to = bundle.tab if bundle is not None else holder
            if to:
                found.append(OffRule(item, tuple(codes), to, bundle.tier if bundle is not None and bundle.tier else holder))
        for entry in entries:
            item, bundle = items.get(entry.item_id), bundles.get(entry.proposal_id)
            if entry.kind is EntryKind.ADD or item is None or bundle is None or not entry_is_live(entry, item):
                continue
            if codes := proposal_service.entry_problems(connection, entry, item):
                found.append(OffRule(item, tuple(codes), bundle.tab, bundle.tier or holder_of(item), f"提案 {bundle.name} の項目 {entry.id}"))
    return found


def _question_form_codes(item: Item) -> list[str]:
    """What the question a task asks lacks of the form the operator reads it in (`rules/question_rules.py`): a question asked before the form was asked for."""
    return form_problems(question=item.wait_condition, recommendation=item.recommendation, conclusion=item.conclusion, since_last=item.since_last,
                         now_state=item.now_state, outcomes=item.outcomes, candidates=item.candidates)


def untold_lines(off: list[OffRule], told: list[tuple[str, str]]) -> dict[str, list[str]]:
    """{the one to tell: the lines of `off` that none of the `told` notices of that one carries}, in the order of the rows."""
    said = {(to, line) for to, detail in told for line in detail.splitlines()}
    lines: dict[str, list[str]] = {}
    for found in off:
        if (found.to, found.line) not in said:
            lines.setdefault(found.to, []).append(found.line)
    return lines
