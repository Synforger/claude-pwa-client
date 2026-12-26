"""A task or request that somebody looks at before it is done (its `reviewer`): what the row must hold, who may change the reviewer, what is put out
to be looked at, and who may pass it or send it back. Pure: it takes rows and the writer and answers with the codes of what is wrong, an empty list
when nothing is. Used by `rules/required_fields.py`, `rules/edit_rules.py`, `rules/state_moves.py` and `service/submission_service.py`.
"""
from __future__ import annotations

import re

from backend.deck.item import Item
from backend.deck.vocabulary import OPERATOR, Level, State
from backend.deck.writer import Writer

# The key of the line of the record that says a reviewer's verdict (`pass` or `fix`): the writer of such a line does not hold the row.
VERDICT_KEY = "verdict"
# The levels that are looked at: a task and a request.
REVIEWED_LEVELS = frozenset({Level.TASK, Level.SUBTASK})
# A link in what is put out: a URL, a page path of the client (`/?...`), or a path from the root or the home folder.
_LINK = re.compile(r"https?://\S+|/\?\S+|(?<![\w/.])(?:~|\.{1,2})?/[\w.\-]+(?:/[\w.\-]+)+/?")
# What may stand around a link without being a sentence.
_NOT_WORDS = re.compile(r"[\s\W_]+")


def _blank(text: str | None) -> bool:
    return not (text or "").strip()


def shape_problems(item: Item) -> list[str]:
    """What the fields of `item` must be for its reviewer: only a task or a request has one, it is a tier or the operator (never a person's name) and
    not the tier that holds the row; a row in review names its reviewer and what to look at; a row with a reviewer is done only once they passed it."""
    problems: list[str] = []
    if item.state is State.REVIEW:
        if item.level not in REVIEWED_LEVELS:
            problems.append("review_only_task_or_subtask")
        problems += [f"missing_field:{name}" for name in ("reviewer", "review_note") if _blank(getattr(item, name))]
    if item.reviewer is None:
        return problems
    if item.level not in REVIEWED_LEVELS:
        problems.append("review_only_task_or_subtask")
    agent, separator, tier = item.reviewer.partition(":")
    if item.reviewer != OPERATOR and not (agent and separator and tier):
        problems.append("invalid_value:reviewer")
    if item.reviewer == item.assignee:
        problems.append("reviewer_is_assignee")
    if item.state is State.DONE and _blank(item.review_passed_at):
        problems.append("review_not_passed")
    return list(dict.fromkeys(problems))


def lock_problems(before: Item, after: Item, writer: Writer, requester_tier: str | None) -> list[str]:
    """`reviewer_locked` for a write that takes off or replaces the reviewer by anyone but the operator (on the screen or in their own words), the
    reviewer or the tier that asked for the row (`requester_tier`). The tier that holds the row never may, whatever else it is."""
    if before.reviewer is None or after.reviewer == before.reviewer or writer.answers_for_human:
        return []
    if writer.tier is not None and writer.tier != before.assignee and writer.tier in (before.reviewer, requester_tier):
        return []
    return ["reviewer_locked"]


def note_problems(note: str | None) -> list[str]:
    """What is wrong with the words a row is put out with: they are one sentence and a link to what is to be looked at."""
    if _blank(note):
        return ["missing_field:review_note"]
    if not _LINK.search(note or ""):
        return ["review_note_without_link"]
    return [] if _NOT_WORDS.sub("", _LINK.sub("", note or "")) else ["review_note_without_sentence"]


def submit_problems(item: Item, writer: Writer) -> list[str]:
    """`not_your_row` for anyone but the tier that holds the row."""
    return [] if writer.tier is not None and writer.tier == item.assignee else ["not_your_row"]


def verdict_problems(item: Item, writer: Writer) -> list[str]:
    """What stops `writer` from passing the row or sending it back: it is not in review, or they are neither its reviewer nor the operator."""
    if item.state is not State.REVIEW:
        return ["not_in_review"]
    if writer.answers_for_human or (item.reviewer != OPERATOR and writer.tier is not None and writer.tier == item.reviewer):
        return []
    return ["not_the_reviewer"]


def is_review_for_operator(item: Item) -> bool:
    """Whether the row waits for the operator to look at it now."""
    return item.state is State.REVIEW and item.reviewer == OPERATOR
