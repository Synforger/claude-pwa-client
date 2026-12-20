"""The Deck row a ticket becomes: its kind, state and fields. A ticket waiting for the operator becomes a question under the
standing task `判断待ち` of its holder's tier (a book that holds none leaves the ticket open), in the operator's hands; any
other open ticket becomes a task of that tier under its standing project (the door leaves a ticket open when the book holds none). Pure: the ids of the parents are given. Used by `doors/ticket_mover.py` and the tests.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from backend.deck.rules.judged_text import ASK_DONE_CONDITION
from backend.deck.ticket_move.ticket_facts import WAITING, WAITING_OPERATOR, TicketFacts

#: How much of a ticket's words go into the row. A row is read on a phone in one screen, and the whole ticket stays readable with
#: `tabs ticket show` (a closed ticket is kept), so the row carries its head and the ticket's id.
DESCRIPTION_HEAD_CHARS = 600
CANDIDATE_LABEL_CHARS = 80
#: A question needs at least two candidates to be a choice
CANDIDATES_MIN = 2
TASK_DONE_CONDITION = "票 {ticket} の頼みを果たし、結果を書いた"
TASK_WAIT_CONDITION = "票 {ticket} の本文に書いた待ちが解けた"
KIND_TASK = "task"
KIND_ASK = "ask"
KIND_PROVISIONAL_ASK = "provisional-ask"
_BULLET = re.compile(r"^\s*(?:[-*・]|\d+[.)])\s+(\S.*)$")
_LABEL_END = re.compile(r"\s*(?::|：|\s[-—–]\s)")


@dataclass(frozen=True, slots=True)
class RowDraft:
    """The row a ticket becomes: `kind` (`task`, `ask`, or `provisional-ask` for a question with no recommendation, no
    candidates or no day), and the `fields` the row is made with (the level, the parent, the state among them)."""

    kind: str
    fields: dict[str, Any]


def draft_of(facts: TicketFacts, *, tier_id: str, owner_tab: str, project_id: int | None, waiting_task_id: int | None) -> RowDraft:
    """The draft for `facts`, held by the tier `tier_id` of the tab `owner_tab`, whose standing project and standing task for
    decisions are the rows `project_id` and `waiting_task_id`. A task needs `project_id` (the door leaves such a ticket open when the book holds no standing
    project); a question needs `waiting_task_id` (the door leaves such a ticket open when the book has none)."""
    if facts.status == WAITING_OPERATOR:
        if waiting_task_id is None:
            raise ValueError("a question needs the task it is put under")
        return _ask_draft(facts, owner_tab, waiting_task_id)
    waiting = facts.status == WAITING
    fields: dict[str, Any] = {
        "level": "task", "parent_id": project_id, "title": facts.title, "assignee": tier_id,
        "description": _description(facts, facts.body), "done_condition": TASK_DONE_CONDITION.format(ticket=facts.ticket),
        "state": "waiting" if waiting else "todo", **({"due": facts.due} if facts.due else {})}
    if waiting:
        fields["wait_condition"] = facts.latest or TASK_WAIT_CONDITION.format(ticket=facts.ticket)
    return RowDraft(KIND_TASK, fields)


def candidates_of(question: str) -> list[str]:
    """The choices a question lists as bullets, each as its short label (the words before the first colon or dash, with the
    markup around them taken off). Fewer than two bullets are no choice, so none."""
    labels: list[str] = []
    for line in question.splitlines():
        found = _BULLET.match(line)
        if found is None:
            continue
        label = _LABEL_END.split(found.group(1).strip(), maxsplit=1)[0].strip(" `*_")
        if label and label not in labels:
            labels.append(label[:CANDIDATE_LABEL_CHARS])
    return labels if len(labels) >= CANDIDATES_MIN else []


def _ask_draft(facts: TicketFacts, owner_tab: str, waiting_task_id: int) -> RowDraft:
    ask = facts.ask
    question = ask.question if ask and ask.question else facts.body
    candidates = candidates_of(question)
    recommendation = ask.recommendation if ask else None
    due = (ask.due if ask else None) or facts.due
    complete = bool(recommendation and candidates and due)
    fields: dict[str, Any] = {
        "level": "subtask", "parent_id": waiting_task_id, "title": facts.title, "assignee": "operator", "counterpart_tab": owner_tab,
        "description": _description(facts, question), "done_condition": ASK_DONE_CONDITION,
        "state": "todo" if complete else "provisional", **({"recommendation": recommendation} if recommendation else {}),
        **({"candidates": candidates} if candidates else {}), **({"due": due} if due else {})}
    return RowDraft(KIND_ASK if complete else KIND_PROVISIONAL_ASK, fields)


def _description(facts: TicketFacts, words: str) -> str:
    head = words.strip()
    if len(head) > DESCRIPTION_HEAD_CHARS:
        head = head[:DESCRIPTION_HEAD_CHARS].rstrip() + "…"
    note = f"(票 {facts.ticket} から移した。全文は `tabs ticket show {facts.ticket}`)"
    return f"{head}\n\n{note}" if head else note
