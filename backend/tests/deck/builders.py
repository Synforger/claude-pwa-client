"""Valid rows of each level and the writers the tests use, so that a test names only what it is about. Used by the tests of
`backend/deck/`."""
from __future__ import annotations

from typing import Any

from backend.deck.item import Item
from backend.deck.service import item_service
from backend.deck.store import item_rows
from backend.deck.vocabulary import OPERATOR, Level, State, WriterKind
from backend.deck.writer import Writer

HUMAN = Writer(WriterKind.HUMAN, "operator")
# The estimates a task or subtask is taken up with and the actuals it is done with: a test of a move spreads them into the row
# (`task(**ESTIMATES, **ACTUALS)`), so that it names only what it is about.
ESTIMATES: dict[str, Any] = dict(estimate_head_pct=1.0, estimate_children_pct=2.0, estimate_hours=3.0)
ACTUALS: dict[str, Any] = dict(actual_head_pct=1.5, actual_children_pct=2.5, actual_hours=3.5)


# The start and the due day a project, a task and a subtask are made with: inside the deadline of the goal, which holds one, so that a row
# made under it holds a start and a due day as the rule of the rows above asks. A test of a row with none names `start_planned=None` or
# `due=None`.
# What a question is asked with besides its question, recommendation and candidates (`tabs deck ask`): in plain sentences, naming no row, commit or slip.
QUESTION_FORM = dict(since_last="You said yes on Tuesday; the build has run since.", now_state="The build is green and waits for the release.",
                     conclusion="It is the smaller change.")


def outcomes_for(candidates: tuple[str, ...] | list[str]) -> list[str]:
    """One sentence of what would happen for each of `candidates`."""
    return [f"{name} goes ahead." for name in candidates]


def asked_form(candidates: tuple[str, ...] | list[str]) -> dict:
    """The words of a question that pass the form for `candidates`: `QUESTION_FORM` and an outcome for each candidate."""
    return {**QUESTION_FORM, "outcomes": outcomes_for(candidates)}


PROJECT_START = "2026-12-01"
PROJECT_DUE = "2026-12-25"
TASK_START = "2026-12-01"
TASK_DUE = "2026-12-20"
SUBTASK_START = "2026-12-01"
SUBTASK_DUE = "2026-12-10"


def tab(tier: str, tab_id: str | None = None) -> Writer:
    return Writer(WriterKind.TAB, tab_id or f"tab-{tier}", tier=tier)


def goal(**changes: Any) -> Item:
    values: dict[str, Any] = dict(level=Level.GOAL, title="goal", owner="alpha", deadline="2026-12-31", deadline_with="the operator", due="2026-12-28", done_condition="shipped")
    return Item(**{**values, **changes})


def milestone(**changes: Any) -> Item:
    values: dict[str, Any] = dict(level=Level.MILESTONE, title="milestone", owner="alpha", due="2026-12-28", done_condition="the event is held")
    return Item(**{**values, **changes})


def project(**changes: Any) -> Item:
    values: dict[str, Any] = dict(level=Level.PROJECT, parent_id=1, title="project", owner="alpha", deliverable="a repo",
                                  done_condition="merged", purpose="to ship", origin="https://example.test/meeting/1", start_planned=PROJECT_START,
                                  due=PROJECT_DUE)
    return Item(**{**values, **changes})


def task(**changes: Any) -> Item:
    values: dict[str, Any] = dict(level=Level.TASK, parent_id=2, title="task", assignee="alpha", done_condition="it works",
                                  start_planned=TASK_START, due=TASK_DUE)
    return Item(**{**values, **changes})


def subtask(**changes: Any) -> Item:
    values: dict[str, Any] = dict(level=Level.SUBTASK, parent_id=3, title="subtask", assignee="alpha", done_condition="one line",
                                  start_planned=SUBTASK_START, due=SUBTASK_DUE)
    return Item(**{**values, **changes})


def operator_subtask(**changes: Any) -> Item:
    values: dict[str, Any] = dict(assignee=OPERATOR, due="2026-12-14", recommendation="yes", candidates=("yes", "no"),
                                  counterpart_tab="tab-alpha", state=State.TODO)
    return subtask(**{**values, **changes})


def tab_project(database, writer: Writer, **changes: Any) -> int:
    """A project the tab `writer` put forward as a proposal and the operator confirmed: the tab asked for it, the operator did not,
    and it is not provisional now. A tab cannot make a project any other way without the operator's words."""
    made = item_service.create_item(database, writer, project(**{**changes, "state": State.PROVISIONAL})).id or 0
    item_service.move_state(database, HUMAN, made, State.TODO)
    return made


def emptied(database, item_id: int, *fields: str) -> None:
    """Empty `fields` of a row, as a row made before they were asked for holds them: a provisional row a tab puts forward is asked for the fields
    it is confirmed with now, so a test of what a decision does with a row that lacks one makes the row whole and then empties it here."""
    with database.transaction() as connection:
        item = item_rows.get(connection, item_id)
        item_rows.replace(connection, item.with_changes(**{field: None for field in fields}))


def build_tree(database) -> dict[str, int]:
    """A goal, a project of `alpha` under it and a task of `alpha` under that (with its estimates, so that it may be taken up),
    made through the service. → their ids."""
    from backend.deck.service import item_service

    goal_id = item_service.create_item(database, HUMAN, goal()).id
    project_id = item_service.create_item(database, HUMAN, project(parent_id=goal_id)).id
    task_id = item_service.create_item(database, tab("alpha"), task(parent_id=project_id, **ESTIMATES)).id
    return {"goal": goal_id, "project": project_id, "task": task_id}
