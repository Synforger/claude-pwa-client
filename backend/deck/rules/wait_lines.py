"""A wait a tab writes keeps the line to the row it waits on, so that the row is told when that one is done. A write that puts a row into a wait is refused
when (a) `waiting_on` or `wait_condition` names an open row of the book by its number (`#12`, `<book>#12`) and there is no `depends` line to it
(`wait_line_missing:<number>`), or (b) `waiting_on` is another tier or tab and the row has no `depends` line to any open row (`wait_line_missing`).
Not asked: a wait on the operator, a wait on a person or an outside event, the operator's own write, a row that waits already, a proposal, a write that says
why there is no row to draw a line to, and a named row no line can reach (another level, or the line would close a loop). Pure. Used by
`service/wait_line_service.py`.
"""
from __future__ import annotations

import re
from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.link_rules import link_problems
from backend.deck.rules.operator_do import is_operator_request
from backend.deck.rules.question_rules import holds_asked_question
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, LinkKind, State
from backend.deck.writer import Writer

# `#12` or `<book>#12`; not the `#12` of another word (`owner/repo#12`).
_ROW_NUMBER = re.compile(r"(?<![A-Za-z0-9_/.\-])([A-Za-z0-9_\-]*)#(\d+)")
# What stands before a number that is no row of a book.
_NOT_A_ROW = re.compile(r"(?:\bPR|\bMR|pull request|\bissue)\s*$", re.IGNORECASE)
# A tier id (with its agent, or `tiers/...` alone) and a tab id, either with a machine's name in front.
_TIER_WORD = re.compile(r"(?<![A-Za-z0-9_/.:\-])(?:(?:[A-Za-z0-9_.\-]+:)+(?:normal(?![A-Za-z0-9_])|tiers/[^\s、。,()（）]+)|tiers/[^\s、。,()（）]+)")
_TAB_WORD = re.compile(r"(?<![A-Za-z0-9_])(?:[A-Za-z0-9_.\-]+:)?ses_[A-Za-z0-9]+")


def wait_line_problems(before: Item | None, after: Item, writer: Writer, rows_by_id: Mapping[int, Item], links: Sequence[Link], *,
                       book: str, waits_on_tab: bool = False, no_row: str | None = None) -> list[str]:
    """The codes of the lines the write that makes `after` out of `before` (`None` for a row being made) lacks. `rows_by_id` and `links` are the book
    as the write leaves it."""
    if writer.is_human or not _is_wait_to_judge(before, after) or not is_blank(no_row):
        return []
    open_named: list[Item] = []
    for number in _rows_named(f"{after.waiting_on or ''}\n{after.wait_condition or ''}", book):
        row = rows_by_id.get(number)
        if row is not None and number != after.id and row.state not in CLOSED_STATES:
            open_named.append(row)
    needed = {link.other_id for link in links if link.kind is LinkKind.DEPENDS and link.item_id == after.id}
    unreachable = [row for row in open_named if row.id not in needed and link_problems(LinkKind.DEPENDS, after, row, None, links)]
    missing = [f"wait_line_missing:{row.id}" for row in open_named if row.id not in needed and row not in unreachable]
    if missing:
        return missing
    if unreachable or _has_open_line(after, rows_by_id, links):
        return []
    return ["wait_line_missing"] if waits_on_tab or _names_another(after.waiting_on or "", writer) else []


def _is_wait_to_judge(before: Item | None, after: Item) -> bool:
    """Whether the write puts the row into a wait that is not the operator's: a row that waits already, a proposal and a closed row are not asked."""
    if not _waits(after) or (before is not None and _waits(before)):
        return False
    if after.state is State.PROVISIONAL or after.state in CLOSED_STATES:
        return False
    on_operator = (after.waiting_on or "").strip().lower() == OPERATOR
    return not (on_operator or not is_blank(after.question_due) or holds_asked_question(after) or is_operator_request(after))


def _waits(item: Item) -> bool:
    return item.state is State.WAITING or not is_blank(item.waiting_on)


def _rows_named(text: str, book: str) -> list[int]:
    """The numbers of the rows of `book` named in `text`, each once, as they come."""
    found = [int(match.group(2)) for match in _ROW_NUMBER.finditer(text)
             if match.group(1) in ("", book) and not _NOT_A_ROW.search(text[:match.start()])]
    return list(dict.fromkeys(found))


def _has_open_line(item: Item, rows_by_id: Mapping[int, Item], links: Sequence[Link]) -> bool:
    """Whether the row has a `depends` line to a row that is not closed, or to another book (which cannot be looked at)."""
    for link in links:
        if link.kind is LinkKind.DEPENDS and link.item_id == item.id:
            other = rows_by_id.get(link.other_id) if link.other_id is not None else None
            if link.external_db is not None or (other is not None and other.state not in CLOSED_STATES):
                return True
    return False


def _names_another(waiting_on: str, writer: Writer) -> bool:
    """Whether `waiting_on` holds the id of a tier or of a tab that is not the writer's."""
    tiers = [word for word in _TIER_WORD.findall(waiting_on) if not _is_same(word, writer.tier)]
    tabs = [word for word in _TAB_WORD.findall(waiting_on) if not _is_same(word, writer.id)]
    return bool(tiers or tabs)


def _is_same(word: str, own: str | None) -> bool:
    """Whether `word` is `own`, either of them written with more in front (a machine, or the agent of a tier)."""
    return own is not None and (word == own or word.endswith(f":{own}") or own.endswith(f":{word}"))
