"""The sample notebook: four levels, a dependency (and a wait on another file), a row of the operator's with its candidates,
an answered one, a provisional row, a cancelled one, a waiting row that names its condition, a row put away for someday,
a row mirrored from an outside list, a task put out for the operator to review, labels, a standing project with a decision under it, and the actuals of a finished
task. It is built through the same mouths as real writes, so its record is complete. The tests and the screens' checks
use this one file's builder (`open_sample`) and nothing else. The dates are around `SAMPLE_TODAY`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from backend.deck.item import Item
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import item_service, label_service, link_service, submission_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.vocabulary import OPERATOR, Level, LinkKind, State, WriterKind
from backend.deck.writer import Writer

# The day the dates of the sample are set around (the sample's clock is `TickingClock`, which starts on 2026-12-01).
SAMPLE_TODAY = date(2026, 12, 12)

TIER_DECK = "deck"
TIER_CLIENT = "client-app"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")
DECK_TAB = Writer(WriterKind.TAB, "tab-deck", tier=TIER_DECK)
CLIENT_TAB = Writer(WriterKind.TAB, "tab-client", tier=TIER_CLIENT)


@dataclass(frozen=True, slots=True)
class SampleRows:
    """The ids of the rows the sample made, by what each is for."""

    goal: int
    project_deck: int
    project_client: int
    task_done: int
    task_blocking: int
    task_blocked: int
    task_provisional: int
    task_cancelled: int
    task_waiting: int
    task_someday: int
    task_plain: int
    subtask_own: int
    subtask_question: int
    subtask_answered: int
    task_from_source: int
    standing_goal: int
    standing_project: int
    standing_waiting_task: int
    decision_without_parent: int


def open_sample(path: Path | str = MEMORY_PATH) -> tuple[DeckDatabase, SampleRows]:
    """Open a new file at `path` (in memory by default) and fill it with the sample. → the file and the ids."""
    database = DeckDatabase.open(path, clock=TickingClock())
    return database, build_sample(database)


def build_sample(database: DeckDatabase) -> SampleRows:
    """Fill an empty file with the sample. → the ids of its rows."""
    make = lambda writer, **fields: item_service.create_item(database, writer, Item(**fields)).id or 0  # noqa: E731
    goal = make(OPERATOR_WRITER, level=Level.GOAL, title="Ship Deck", owner=OPERATOR, deadline="2026-12-31", deadline_with="the operator",
                due="2026-12-28", done_condition="Deck runs on the real machine and the tabs use it")
    project_deck = make(OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="Deck core", owner=TIER_DECK,
                        deliverable="backend/deck/ in the client repo", done_condition="The core is merged",
                        purpose="One place for the work of every tab", origin="https://example.test/talks/deck-core", start_planned="2026-12-10", due="2026-12-20")
    project_client = make(OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="Deploy", owner=TIER_CLIENT,
                          deliverable="the signed app", done_condition="The app runs on the phone", purpose="Put Deck in a hand", origin="https://example.test/talks/deploy", start_planned="2026-12-12", due="2026-12-24")
    task_done = make(DECK_TAB, level=Level.TASK, parent_id=project_deck, title="Write the plan", assignee=TIER_DECK,
                     done_condition="The plan is in the repo", start_planned="2026-12-10", due="2026-12-15", estimate_hours=4.0, estimate_head_pct=0.04,
                     estimate_children_pct=0.07)
    item_service.start_item(database, DECK_TAB, task_done, "session-plan")
    item_service.record_actual(database, DECK_TAB, task_done, head_pct=0.05, children_pct=0.1, hours=3.5)
    item_service.move_state(database, DECK_TAB, task_done, State.DONE, evidence="commit abc1234")
    task_blocking = make(DECK_TAB, level=Level.TASK, parent_id=project_deck, title="Tables and rules", assignee=TIER_DECK,
                         done_condition="The tests pass", estimate_hours=8.0, estimate_head_pct=0.14, estimate_children_pct=0.35,
                         start_planned="2026-12-12", due="2026-12-13")
    task_blocked = make(CLIENT_TAB.with_operator_said("put the deadline on this task"), level=Level.TASK, parent_id=project_deck, title="Doors for the tabs", assignee=TIER_CLIENT,
                        done_condition="`tabs deck mine` answers", deadline="2026-12-14", deadline_with="the operator",
                        start_planned="2026-12-12", due="2026-12-14")
    link_service.add_link(database, DECK_TAB, task_blocked, LinkKind.DEPENDS, task_blocking)
    link_service.add_link(database, DECK_TAB, task_blocked, LinkKind.DEPENDS, external_db="shared")
    task_provisional = make(DECK_TAB, level=Level.TASK, parent_id=project_deck, title="Maybe a map screen", assignee=TIER_CLIENT,
                            done_condition="A map of the screens is in the plan", start_planned="2026-12-14", due="2026-12-19", state=State.PROVISIONAL)
    task_cancelled = make(DECK_TAB, level=Level.TASK, parent_id=project_deck, title="Own calendar widget",
                          assignee=TIER_DECK, done_condition="A widget exists", start_planned="2026-12-12", due="2026-12-18")
    item_service.move_state(database, OPERATOR_WRITER, task_cancelled, State.CANCELLED, reason="FullCalendar is used instead")
    task_waiting = make(CLIENT_TAB, level=Level.TASK, parent_id=project_client, title="Phone signing", assignee=TIER_CLIENT,
                        done_condition="The app is installed", start_planned="2026-12-12", due="2026-12-22", waiting_on="the operator's unlock", next_check="2026-12-24")
    item_service.move_state(database, CLIENT_TAB, task_waiting, State.WAITING)
    item_service.update_item(database, CLIENT_TAB, task_waiting, {"wait_condition": "the phone is on the desk"})
    task_someday = make(CLIENT_TAB, level=Level.TASK, parent_id=project_client, title="Widget on the lock screen",
                        assignee=TIER_CLIENT, done_condition="A widget shows the next task", state=State.PROVISIONAL)
    item_service.move_state(database, OPERATOR_WRITER, task_someday, State.SOMEDAY)
    task_plain = make(CLIENT_TAB, level=Level.TASK, parent_id=project_client, title="Release notes", assignee=TIER_CLIENT,
                      done_condition="Notes are written", start_planned="2026-12-12", due="2026-12-20", estimate_hours=2.0,
                      estimate_head_pct=0.0, estimate_children_pct=0.0)
    item_service.start_item(database, CLIENT_TAB, task_plain, "session-notes")
    submission_service.submit(database, CLIENT_TAB, task_plain, "The draft of the notes is ready: https://example.test/pages/notes",
                              reviewer=OPERATOR)
    subtask_own = make(DECK_TAB, level=Level.SUBTASK, parent_id=task_blocking, title="Write the migration", assignee=TIER_DECK,
                       done_condition="The file opens at version 1", start_planned="2026-12-12", due="2026-12-12")
    subtask_question = make(DECK_TAB, level=Level.SUBTASK, parent_id=task_blocking, title="Where do the books live?",
                            assignee=OPERATOR, counterpart_tab="tab-deck", needs_human=True, due="2026-12-13",
                            conclusion="One file for each boundary", recommendation="Under the boundary",
                            candidates=("Under the boundary", "In the state folder"), done_condition="The place is decided")
    subtask_answered = make(DECK_TAB, level=Level.SUBTASK, parent_id=task_blocking, title="Name of the table",
                            assignee=OPERATOR, counterpart_tab="tab-deck", due="2026-12-12", recommendation="items",
                            candidates=("items", "rows"), done_condition="The name is chosen")
    item_service.answer_item(database, OPERATOR_WRITER, subtask_answered, "items")
    task_from_source = item_service.upsert_by_source(
        database, CLIENT_TAB, "outside-list", "42",
        {"level": "task", "parent_id": project_client, "title": "Mirror of an outside row", "assignee": TIER_CLIENT,
         "done_condition": "Done in the outside list", "start_planned": "2026-12-12", "due": "2026-12-24"}).item.id or 0
    label_service.add_to_list(database, DECK_TAB, "backend", "work on the backend")
    label_service.add_label(database, DECK_TAB, task_blocking, "backend")
    label_service.add_label(database, DECK_TAB, task_blocked, "backend")
    standing = legacy_standing.ensure_standing_rows(database, DECK_TAB, tab_name="deck", tier_id=TIER_DECK)
    decision = legacy_standing.add_decision_without_parent(
        database, DECK_TAB, tab_name="deck", tier_id=TIER_DECK,
        item=Item(title="Spend on the extra seat?", counterpart_tab="tab-deck", needs_human=True, due="2026-12-15",
                  recommendation="Yes", candidates=("Yes", "No"), done_condition="A decision is written"))
    return SampleRows(goal, project_deck, project_client, task_done, task_blocking, task_blocked, task_provisional,
                      task_cancelled, task_waiting, task_someday, task_plain, subtask_own, subtask_question,
                      subtask_answered, task_from_source, standing.goal_id, standing.project_id, standing.waiting_task_id,
                      decision.id or 0)
