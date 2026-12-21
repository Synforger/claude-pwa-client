"""Ask the operator a question on a task, and take their answer: the task waits on them (`ask_item`), and the answer puts it back to work
(`answer_question`). Both are written in one transaction with their lines of the record and give back the tab to tell. A refused write raises
`Refused` and writes nothing. Called by the HTTP mouths (`routes/deck.py`, `routes/deck_operator.py`).
"""
from __future__ import annotations

import sqlite3
from typing import Any, Sequence

from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.refused import Refused
from backend.deck.rules import change_events
from backend.deck.rules.approval_line import writer_words
from backend.deck.rules.dates import parse_time
from backend.deck.rules.milestone_question import DONE_CANDIDATE, is_open_milestone_question
from backend.deck.rules.operator_do import DoSpec, do_row
from backend.deck.rules.question_rules import STATE_AFTER_ANSWER, answer_problems, ask_problems
from backend.deck.rules.required_fields import is_blank, item_problems
from backend.deck.service import item_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.service.item_insert import checked_insert
from backend.deck.store import event_log, item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, EventKind, NoticeKind, State
from backend.deck.writer import Writer


def ask_item(database: DeckDatabase, writer: Writer, task_id: int, *, question: str, recommendation: str, candidates: Sequence[str],
             due: str | None, conclusion: str | None, since_last: str | None, now_state: str | None, outcomes: Sequence[str],
             needs_human: bool = False, rewrite: bool = False, at: str | None = None) -> ChangeResult:
    """Put `question` to the operator on the task `task_id`: the task waits on them with the question as its condition, the recommendation, the
    candidates, the conclusion (why the recommendation) and the three sentences it is asked with (what happened since the operator last touched it,
    how things stand now, what each candidate would do), the writer's tab as its counterpart, and `due` as the day the answer is due (the task's own
    `due` stays). A question that only a human may answer (`needs_human`) is closed by the operator's own write or a quote of them alone,
    and the flag stays on a task that is asked again before a human answered it. With `rewrite` a question the task asks now is written again in
    the form (by the tab that asked it, its tier or the operator), the answer still waiting. Raises `Refused` (`not_found`, `ask_under_not_task`,
    `already_asking`, `already_waiting:<whom>`, `not_askable:<state>`, `not_asking`, `not_the_asker`, `missing_field:<name>`,
    `outcomes_per_candidate:<n>/<m>`, `unreadable_words:<field>:<words>`)."""
    now = database.stamp(at)
    with database.transaction() as connection:
        before, parent = _load(connection, task_id)
        problems = ask_problems(before, question=question, recommendation=recommendation, candidates=candidates, due=due, conclusion=conclusion,
                                since_last=since_last, now_state=now_state, outcomes=outcomes, rewrite=rewrite)
        if rewrite and not {"ask_under_not_task", "not_asking"} & set(problems):
            problems = _asker_problems(before, writer) + problems
        if problems:
            raise Refused(problems)
        after = before.with_changes(
            state=State.WAITING, waiting_on=OPERATOR, wait_condition=question.strip(), recommendation=recommendation.strip(),
            candidates=tuple(part.strip() for part in candidates if part.strip()), conclusion=(conclusion or "").strip() or None,
            since_last=(since_last or "").strip() or None, now_state=(now_state or "").strip() or None,
            outcomes=tuple(part.strip() for part in outcomes if part.strip()),
            counterpart_tab=writer.id, needs_human=needs_human or before.needs_human, question_due=due, answer=None, updated_at=now)
        _write(connection, now, writer, before, after, parent)
        return ChangeResult(after)


def answer_question(database: DeckDatabase, writer: Writer, task_id: int, answer: str, *, operator_does: DoSpec | None = None,
                    at: str | None = None) -> ChangeResult:
    """Write the answer to the question of a task and put the task back to work: the answer is kept in the row, the wait, the question's day
    and the flag of a human's answer are taken off, and the state is `doing` again. The tab that asked is told.
    The operator's own words a tab carries are kept in the line of the record. With `operator_does` the answer also makes the do it describes under
    the task, in the same transaction (the task does not wait for it: a task that waits on the operator would be a question again), with the writer's
    tab as its counterpart. Raises `Refused` (`not_found`, `not_asking`, `human_answer_required`, `not_the_asker`, and what a new do is refused for:
    `missing_field:due`, `missing_field:done_condition`, `invalid_date:due`, `invalid_check:<reason>`)."""
    now = database.stamp(at)
    with database.transaction() as connection:
        before, parent = _load(connection, task_id)
        problems = answer_problems(before, answers_human_row=writer.answers_human_row) or _asker_problems(before, writer)
        if problems:
            raise Refused(problems)
        started = parse_time(now)
        after = before.with_changes(
            state=STATE_AFTER_ANSWER, answer=answer, waiting_on=None, wait_condition=None, needs_human=False, question_due=None,
            start_actual=before.start_actual or (started.astimezone().date().isoformat() if started else None), updated_at=now)
        _write(connection, now, writer, before, after, parent)
        if operator_does is not None:
            checked_insert(connection, now, writer, do_row(after, operator_does, writer.id))
        return ChangeResult(after, _told(before, after))


def answer_milestone_question(database: DeckDatabase, writer: Writer, milestone_id: int, answer: str, *, at: str | None = None) -> ChangeResult:
    """Write the answer to the question Deck put on a milestone; the answer `DONE_CANDIDATE` also closes the milestone as done, in the same write. Only the operator answers it
    (`operator_only:milestone`). Raises `Refused` (`not_found`, `not_asking`, `operator_only:milestone`, and what the close is refused for)."""
    now = database.stamp(at)
    with database.transaction() as connection:
        before, parent = _load(connection, milestone_id)
        if not is_open_milestone_question(before):
            raise Refused(["not_asking"])
        if not writer.is_human:
            raise Refused(["operator_only:milestone"])
        after = before.with_changes(answer=answer, updated_at=now)
        _write(connection, now, writer, before, after, parent)
        if answer.strip() == DONE_CANDIDATE:
            return item_service.move_within(connection, now, writer, milestone_id, State.DONE)
        return ChangeResult(after)


def _asker_problems(task: Item, writer: Writer) -> list[str]:
    """Only the operator, the tab that asked and the tier that holds the task write the answer."""
    if writer.is_human or writer.id == task.counterpart_tab or (writer.tier is not None and writer.tier == task.assignee):
        return []
    return ["not_the_asker"]


def _told(before: Item, after: Item) -> tuple[Notice, ...]:
    """The tab to tell of the answer: the one that asked, else the tier that holds the task."""
    to = before.counterpart_tab if not is_blank(before.counterpart_tab) else before.assignee
    if is_blank(to) or to == OPERATOR:
        return ()
    return (Notice(NoticeKind.ANSWERED, to or "", after.id or 0, after.answer or ""),)


def _load(connection: sqlite3.Connection, task_id: int) -> tuple[Item, Item | None]:
    item = item_rows.get(connection, task_id)
    if item is None:
        raise Refused(["not_found"])
    return item, item_rows.get(connection, item.parent_id) if item.parent_id is not None else None


def _write(connection: sqlite3.Connection, now: str, writer: Writer, before: Item, after: Item, parent: Item | None) -> None:
    """Keep `after` and one line of the record for each field and for the state that changed; the row must still be sound."""
    problems = item_problems(after, parent)
    if problems:
        raise Refused(list(dict.fromkeys(problems)))
    item_rows.replace(connection, after, answered_by=writer.id)
    item_id = before.id or 0
    if before.state is not after.state:
        event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED, {"from": before.state.value, "to": after.state.value})
    names = frozenset(name for name in _QUESTION_FIELDS if getattr(before, name) != getattr(after, name))
    for kind, details in change_events.field_events(before, after, names):
        event_log.append(connection, item_id, now, writer, kind, _with_words(kind, details, writer))


def _with_words(kind: EventKind, details: dict[str, Any], writer: Writer) -> dict[str, Any]:
    """The line of an answer keeps the operator's words the write carried, as the record of any write on their word does."""
    return {**details, **writer_words(writer)} if kind is EventKind.ANSWERED else details


# What asking and answering write besides the state.
_QUESTION_FIELDS = ("waiting_on", "wait_condition", "recommendation", "candidates", "conclusion", "since_last", "now_state", "outcomes",
                    "counterpart_tab", "needs_human", "question_due", "answer", "start_actual")
