"""What a proposal may hold and when an entry of it is still to be decided. A change names only the fields the operator's approval is asked
for (`CHANGE_FIELDS`, and a cancel with its reason); an entry is live while there is still something to decide: an `add` while its row is
provisional and the entry is not settled (an `add` that carries the mark of a row put back, `BACK_TO`, while its row is open: the row went on in the
state it was put back from and only its shape waits for the operator), a `change` while it is not settled, its row is open and the change is not already what the row is. Pure. Used by
`service/proposal_attach.py`, `service/proposal_service.py` and `doors/proposal_view.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping

from backend.deck.item import Item
from backend.deck.proposal import EntryKind, Proposal, ProposalEntry
from backend.deck.rules.dates import is_valid_date, local_day
from backend.deck.rules.readable_words import unreadable_problems
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import CLOSED_STATES, State
from backend.deck.writer import Writer

# The fields of a row a tab may put forward a change of, for the operator to decide (the others it writes itself, or are the operator's).
CHANGE_FIELDS = ("title", "done_condition", "overview", "parent_id", "deadline", "deadline_with")
CANCEL = "cancel"
# What an `add` entry of a row that was put back to provisional keeps in its changes: the state the row was in, which confirming it writes back.
BACK_TO = "back_to"


def change_problems(item: Item, changes: Mapping[str, Any]) -> list[str]:
    """The codes of what is wrong with putting `changes` forward for `item`: nothing to change, a field that is not one of those a proposal
    carries, an empty title, a date that is not one, a deadline with nobody named, a cancel with no reason, or a row that is closed already."""
    problems: list[str] = []
    if not changes:
        return ["proposal_change_empty"]
    if item.state in CLOSED_STATES:
        problems.append("proposal_row_closed")
    unknown = [name for name in changes if name not in (*CHANGE_FIELDS, CANCEL)]
    problems += [f"proposal_field_not_allowed:{name}" for name in unknown]
    if "title" in changes and is_blank(changes["title"]):
        problems.append("empty_title")
    deadline = changes.get("deadline")
    if deadline and not is_valid_date(deadline):
        problems.append("invalid_date:deadline")
    if deadline and is_valid_date(deadline) and is_blank(changes.get("deadline_with", item.deadline_with)):
        problems.append("deadline_with_required")
    if CANCEL in changes and is_blank(changes[CANCEL]):
        problems.append("cancel_reason_required")
    return problems


def entry_is_live(entry: ProposalEntry, item: Item | None) -> bool:
    """Whether there is still something to decide in `entry`, given the row it is about now."""
    if item is None:
        return False
    if entry.kind is EntryKind.ADD:
        if back_to_of(entry) is not None:
            return item.state not in CLOSED_STATES and entry.settled_at is None
        return item.state is State.PROVISIONAL and entry.settled_at is None
    return entry.settled_at is None and item.state not in CLOSED_STATES and bool(changes_left(entry, item))


def back_to_of(entry: ProposalEntry) -> State | None:
    """The state a row that was put back to provisional returns to when `entry` is confirmed; None for a row that was made provisional."""
    kept = entry.changes.get(BACK_TO) if entry.kind is EntryKind.ADD else None
    return State(kept) if kept else None


def changes_left(entry: ProposalEntry, item: Item) -> dict[str, Any]:
    """The changes of `entry` that the row `item` does not already have (a cancel is always left while the row is open)."""
    left: dict[str, Any] = {}
    for name, value in entry.changes.items():
        if name == CANCEL or (getattr(item, name) or None) != (value or None):
            left[name] = value
    return left


def tier_of(proposal: Proposal, first_owner: str | None) -> str | None:
    """The id of the tier that put the proposal forward: the one the backend wrote when the bundle was made, else (a bundle made before
    that was kept) the owner of the row of its first entry. None when neither is there."""
    return proposal.tier or first_owner or None


def tiers_holding(proposal: Proposal, row_holders: list[str]) -> list[str]:
    """The names that may be the tiers that hold the proposal, the nearest first: the tier the backend wrote when the bundle was made, then the
    owners and assignees of its rows (`row_holders`). Names that are no tier's are told apart by the one that looks the tier up."""
    return list(dict.fromkeys(name for name in (proposal.tier, *row_holders) if name))


def is_proposer(proposal: Proposal, first_owner: str | None, writer: Writer) -> bool:
    """Whether the writer may take the proposal back: a tab of the tier that put it forward (the tier of `tier_of`), or the tab that did when
    the bundle has no tier."""
    tier = tier_of(proposal, first_owner)
    return writer.id == proposal.tab or (tier is not None and tier == writer.tier)


def default_name(now: str) -> str:
    """The name of a tab's bundle when it gives none: the day (on this machine) of the time `now`."""
    return local_day(now) or date.today().isoformat()


# The texts a new bundle must come with, in the order they are asked, each with the code of its being missing.
REQUIRED_WORDS = {"summary": "proposal_summary_missing", "reason": "proposal_reason_missing", "context": "proposal_context_missing",
                  "since_last": "proposal_since_last_missing", "now_state": "proposal_now_state_missing", "if_passed": "proposal_if_passed_missing"}


def word_problems(texts: Mapping[str, str], *, new_bundle: bool) -> list[str]:
    """The codes of the texts of a bundle (`summary`, `reason`, `context`, `since_last`, `now_state`, `if_passed`, each as written) that are wrong: for a bundle
    that is made now, the sentence that says what it does, the line that says why, the gist of the conversation it came out of, what happened since the
    operator last touched the matter, how things stand now and what passing it would do, each `proposal_<name>_missing` when blank; for any bundle, the
    words the operator cannot read in a text given (`unreadable_words:<name>:<words>`, `rules/readable_words.py`). A bundle that is there already needs
    none of the texts again."""
    lacking = [code for name, code in REQUIRED_WORDS.items() if new_bundle and is_blank(texts.get(name))]
    return lacking + unreadable_problems({name: texts.get(name) for name in REQUIRED_WORDS})


def one_line(text: str | None) -> str:
    """The reason as one line: the words of `text` with its line breaks and runs of spaces made one space."""
    return " ".join((text or "").split())
