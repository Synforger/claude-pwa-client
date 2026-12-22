"""The two books the tests of the move use: a source book (the sample of Deck, made to look like a book the other machine kept: the old ids of agents, words that name a row by its
number, a review mark, bundles, saved pages, push marks and notices owed) and a book to move into (a few rows, some of them the same as the source's). Used by the tests of `backend/deck/merge/`."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.deck.merge import MergeRequest, export_book
from backend.deck.sample import legacy_standing
from backend.deck.sample.sample_deck import DECK_TAB, SampleRows, open_sample
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import item_service
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.deck.builders import HUMAN, goal, project, task

OLD_DECK = "agent_b:tiers/AP/tiers/Deck"
NEW_DECK = "new_b:tiers/AP/tiers/Deck"
AGENT_IDS = {"agent_b": "new_b", "agent_a": "new_a"}
MACHINE = "company"
TABLES = ("items", "links", "labels", "item_labels", "events", "pending_notices", "proposals", "proposal_entries", "questions", "views", "push_marks", "calendar_entries")


def request(run: str = "apply", *, book: str = "personal", into: str = "personal", **more: Any) -> MergeRequest:
    parsed = MergeRequest.from_config({"machine": MACHINE, "book": book, "into": into, "agent_ids": AGENT_IDS, "run": run, **more})
    assert parsed is not None
    return parsed


def build_source(path: Path, book: str = "personal") -> tuple[DeckDatabase, SampleRows]:
    """The sample, kept the way the other machine kept it."""
    database, rows = open_sample(path)
    with database.reading() as connection:
        first_event = connection.execute("SELECT MIN(id) FROM events").fetchone()[0]
    with database.transaction() as connection:
        connection.execute("UPDATE items SET owner = ? WHERE id = ?", (OLD_DECK, rows.project_deck))
        connection.execute("UPDATE items SET assignee = ? WHERE id = ?", (OLD_DECK, rows.task_blocking))
        connection.execute("UPDATE items SET assignee = 'agent_a:normal' WHERE id = ?", (rows.task_plain,))
        connection.execute("UPDATE items SET counterpart_tab = 'agent_b:tiers/AP' WHERE id = ?", (rows.subtask_answered,))
        connection.execute("UPDATE items SET permanent_key = 'project:daily:agent_b AP/Deck' WHERE id = ?", (rows.standing_project,))
        connection.execute("UPDATE items SET next_step = ?, description = ?, due_follows = ? WHERE id = ?",
                           (f"after {book}#{rows.task_blocking} and {book}#9999 and other#{rows.task_blocking}", f"see {book}#{rows.task_done}", f"after:{rows.task_blocking}",
                            rows.task_blocked))
        connection.execute("UPDATE items SET done_evidence = ? WHERE id = ?", (f"commit abc1234 ({book}#{rows.task_plain})", rows.task_done))
        connection.execute("UPDATE items SET request_text = 'Where do the books live?' WHERE id = ?", (rows.subtask_question,))
        connection.execute("UPDATE items SET request_text = ? WHERE id = ?", (f"Spend on the seat? ({book}#{rows.task_done})", rows.decision_without_parent))
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, '2026-12-05T01:00:00Z', 'human', 'operator', 'reviewed', ?)",
                           (rows.task_blocked, json.dumps({"event_id": first_event})))
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, '2026-12-05T02:00:00Z', 'tab', 'tab-deck', 'patrolled', ?)",
                           (rows.task_blocked, json.dumps({"due_follow": {"target": f"deadline:{rows.task_blocking}", "seen": "2026-12-14"}})))
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, '2026-12-05T03:00:00Z', 'tab', 'tab-deck', 'assignee_changed', ?)",
                           (rows.task_blocking, json.dumps({"assignee": {"from": "agent_a:normal", "to": OLD_DECK}, "by_tier": OLD_DECK})))
        bundle = connection.execute("INSERT INTO proposals (name, tab, reason, created_at, tier) VALUES ('2026-12-10', 'tab-deck', 'why', '2026-12-10T00:00:00Z', ?)", (OLD_DECK,)).lastrowid
        connection.execute("INSERT INTO proposal_entries (proposal_id, kind, item_id, changes, created_at) VALUES (?, 'change', ?, ?, '2026-12-10T00:00:00Z')",
                           (bundle, rows.task_plain, json.dumps({"parent_id": rows.project_deck, "done_condition": f"as {book}#{rows.task_done}"})))
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES ('answered', ?, ?, 'open', '2026-12-11T00:00:00Z')", (OLD_DECK, rows.subtask_answered))
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at, delivered_at) VALUES ('unblocked', 'tab-client', ?, 'done', '2026-12-11T00:00:00Z', '2026-12-11T00:01:00Z')",
                           (rows.task_blocked,))
        connection.execute("INSERT INTO views (page_key, kind, filters, sort, hidden_columns, closed_mode, show_requests, show_provisional, show_cancelled, updated_at) "
                           "SELECT ?, 'table', '{}', '[]', '[]', 'all', 1, 1, 1, '2026-12-01T00:00:00Z'", (f"item:{book}:{rows.goal}",))
        connection.execute("INSERT INTO views (page_key, kind, filters, sort, hidden_columns, closed_mode, show_requests, show_provisional, show_cancelled, updated_at) "
                           "SELECT ?, 'table', '{}', '[]', '[]', 'all', 1, 1, 1, '2026-12-01T00:00:00Z'", (f"book:{book}",))
        connection.executemany("INSERT INTO push_marks (key, sent_at) VALUES (?, '2026-12-11T00:00:00Z')",
                               [("baseline",), (f"turn:{book}:{rows.subtask_question}",), (f"done:{book}:{rows.task_done}",), (f"proposal:{book}:{bundle}",), (f"changed:{book}:tab-deck:2026-12-12",)])
        connection.execute("INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, deck_only, span_start, span_end, created_at, updated_at) "
                           "VALUES ('own', 'e-1', 'Dentist', '2026-12-20T09:00', '2026-12-20T10:00', 0, 1, 0, 1, '2026-12-01', '2026-12-01')")
        connection.execute("INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, deck_only, span_start, span_end, created_at, updated_at) "
                           "VALUES ('google', 'g-1', 'Mirrored', '2026-12-20T09:00', '2026-12-20T10:00', 0, 0, 0, 1, '2026-12-01', '2026-12-01')")
    return database, rows


def build_destination(path: Path) -> DeckDatabase:
    """A book with a goal, a project and two tasks, one titled as a row of the source, a row of the same words of the operator, the standing rows of the same tab and the mirror of the same outside row."""
    database = DeckDatabase.open(path, clock=TickingClock())
    made_goal = item_service.create_item(database, HUMAN, goal(title="Home goal")).id or 0
    made_project = item_service.create_item(database, HUMAN, project(parent_id=made_goal, title="Home project", owner="agent_b:tiers/AP")).id or 0
    item_service.create_item(database, HUMAN, task(parent_id=made_project, title="Release notes", assignee="agent_a:normal"))
    same_words = item_service.create_item(database, HUMAN, task(parent_id=made_project, title="Something else", assignee="agent_b:tiers/AP")).id or 0
    legacy_standing.ensure_standing_rows(database, DECK_TAB, tab_name="deck", tier_id="deck")
    item_service.upsert_by_source(database, DECK_TAB, "outside-list", "42", {"level": "task", "parent_id": made_project, "title": "Home mirror", "assignee": "deck",
                                                                           "done_condition": "x", "start_planned": "2026-12-12", "due": "2026-12-24"})
    with database.transaction() as connection:
        connection.execute("UPDATE items SET request_text = 'where do the books live?' WHERE id = ?", (same_words,))
        connection.execute("INSERT INTO labels (name, note, added_by, added_at) VALUES ('backend', 'the home one', 'agent_b:tiers/AP', '2026-12-01')")
        connection.execute("INSERT INTO push_marks (key, sent_at) VALUES ('baseline', '2026-11-01T00:00:00Z')")
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES ('answered', 'agent_b:tiers/AP', ?, 'home', '2026-12-11T00:00:00Z')", (same_words,))
    return database


def exported(database: DeckDatabase) -> dict[str, Any]:
    """What the other machine's door gives, as the receiving end reads it from JSON."""
    return json.loads(json.dumps(export_book(database)))


def dump(database: DeckDatabase) -> dict[str, list[dict[str, Any]]]:
    """Every row of every carried table, to tell that a run wrote nothing."""
    with database.reading() as connection:
        return {table: [dict(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY rowid")] for table in (*TABLES, "calendar_syncs", "schema_version")}
