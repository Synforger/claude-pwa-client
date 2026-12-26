"""Whom a write tells: the tab whose row was blocked once the last thing it waited for is done, the tab that holds a question
of the operator's once the operator answers, and the tab of the tier a row was given to. Pure: it names the tab, the mouth sends.
Used by `service/item_service.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.operator_do import is_operator_do
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, LinkKind, NoticeKind, State
from backend.deck.notice import NOTE_BREAK, Notice
from backend.deck.writer import Writer


def dependents_of(done_id: int, links: Sequence[Link], items_by_id: Mapping[int, Item]) -> list[Item]:
    """The open rows that needed `done_id` first."""
    waiting = [items_by_id.get(link.item_id) for link in links if link.kind is LinkKind.DEPENDS and link.other_id == done_id]
    return [item for item in waiting if item is not None and item.state not in CLOSED_STATES]


def unblocked_notices(done: Item, links: Sequence[Link], items_by_id: Mapping[int, Item]) -> list[Notice]:
    """A notice for each open row that waited for `done` and waits for nothing else now. `items_by_id` holds the rows as
    they are after `done` was marked done."""
    found = [unblocked_notice(dependent, links, items_by_id, done.title) for dependent in dependents_of(done.id or 0, links, items_by_id)]
    return [notice for notice in found if notice is not None]


def unblocked_notice(item: Item, links: Sequence[Link], items_by_id: Mapping[int, Item], detail: str) -> Notice | None:
    """The notice to the tab that holds `item` (the owner of a project, the assignee of a task or a request) when `item` is open and waits for nothing (None when it
    still waits, is closed, or is held by the operator or nobody)."""
    holder = item.owner if item.level is Level.PROJECT else item.assignee
    if item.state in CLOSED_STATES or is_blank(holder) or holder == OPERATOR:
        return None
    if _still_waits(item, links, items_by_id):
        return None
    return Notice(NoticeKind.UNBLOCKED, holder or "", item.id or 0, detail)


def answer_notice(before: Item, after: Item, parent: Item | None) -> Notice | None:
    """The notice to the tab that holds a row of the operator's when the answer went in: its `counterpart_tab`, else the
    assignee of the task above. None when nothing new was answered or no tab can be named."""
    if after.assignee != OPERATOR or is_blank(after.answer) or after.answer == before.answer:
        return None
    if not is_blank(after.counterpart_tab):
        return Notice(NoticeKind.ANSWERED, after.counterpart_tab or "", after.id or 0, after.answer or "")
    if parent is not None and parent.level is Level.TASK and not is_blank(parent.assignee) and parent.assignee != OPERATOR:
        return Notice(NoticeKind.ANSWERED, parent.assignee or "", after.id or 0, after.answer or "")
    return None


def did_notice(before: Item, after: Item, writer: Writer) -> Notice | None:
    """The notice to the tab that made a do when the operator closed it (pressed "did it"): its `counterpart_tab`, naming the do and carrying the operator's
    sentence after `NOTE_BREAK` when they wrote one. None when anyone else closed it (a tab that closed it knows) or no tab can be named."""
    if not writer.is_human or not is_operator_do(before) or is_blank(after.counterpart_tab):
        return None
    note = (after.done_evidence or "").strip()
    return Notice(NoticeKind.DID, after.counterpart_tab or "", after.id or 0, f"{after.title}{NOTE_BREAK}{note}" if note else after.title)


def assigned_notice(before: Item | None, after: Item, writer: Writer) -> Notice | None:
    """The notice to the tier that was given `after` (made with an assignee, or changed to one): None when the assignee did not
    change, is nobody or the operator, or is the writer's own tier (it knows). `before` is `None` for a row being made."""
    if is_blank(after.assignee) or after.assignee == OPERATOR or after.assignee == writer.tier:
        return None
    if before is not None and before.assignee == after.assignee:
        return None
    return Notice(NoticeKind.ASSIGNED, after.assignee or "", after.id or 0, after.title)


def review_asked_notice(before: Item, after: Item, writer: Writer) -> Notice | None:
    """The notice to the tier that is to review `after`, when the row was put out to it (it came into review, or its reviewer changed while there). None
    for the operator (they see it on their turn) and for the writer's own tier."""
    if after.state is not State.REVIEW or after.reviewer in (None, OPERATOR, writer.tier):
        return None
    if before.state is State.REVIEW and before.reviewer == after.reviewer:
        return None
    return Notice(NoticeKind.REVIEW_ASKED, after.reviewer or "", after.id or 0)


def review_verdict_notice(after: Item, writer: Writer, reason: str | None) -> Notice | None:
    """The notice to the tier that holds `after` once it was passed (`reason` None) or sent back with `reason`. None when the operator holds it, nobody
    does, or the writer is that tier."""
    if is_blank(after.assignee) or after.assignee in (OPERATOR, writer.tier):
        return None
    kind = NoticeKind.REVIEW_PASSED if reason is None else NoticeKind.REVIEW_FIX
    return Notice(kind, after.assignee or "", after.id or 0, reason or "")


def review_dropped_notice(before: Item, after: Item, writer: Writer) -> Notice | None:
    """The notice to the tier that holds a row whose review ended with no verdict: its reviewer was taken off while it was in review, so it is at work again
    (a `review_fix` with no reason)."""
    if before.state is not State.REVIEW or after.reviewer is not None or is_blank(after.assignee) or after.assignee in (OPERATOR, writer.tier):
        return None
    return Notice(NoticeKind.REVIEW_FIX, after.assignee or "", after.id or 0)


def _still_waits(item: Item, links: Sequence[Link], items_by_id: Mapping[int, Item]) -> bool:
    for link in links:
        if link.kind is not LinkKind.DEPENDS or link.item_id != item.id:
            continue
        if link.other_id is None:
            return True
        other = items_by_id.get(link.other_id)
        if other is None or other.state is not State.DONE:
            return True
    return False
