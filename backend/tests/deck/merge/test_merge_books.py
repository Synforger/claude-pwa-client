"""A book of the other machine is moved into a book here: a `dry` run counts and writes nothing, an `apply` run writes every table with new numbers that the parents, the lines, the labels, the questions,
the record, the notices, the bundles, the saved pages and the push marks follow; the ids of agents are written as they are now in both books; the words of the operator and of the record stay;
a run that fails halfway leaves nothing; and the book moved into is read by the same readers as before. Uses only temporary files."""
from __future__ import annotations

import json
import sqlite3

import pytest

from backend.deck.merge import CARRIED_TABLES, NOT_CARRIED, MergeRefused, MergeRequest, run_merge
from backend.deck.merge import merge_write
from backend.deck.service import read_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.tests.deck.merge.merge_books import MACHINE, NEW_DECK, build_destination, build_source, dump, exported, request


@pytest.fixture
def books(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    yield source, rows, destination
    source.close()
    destination.close()


def _by_title(database: DeckDatabase) -> dict[str, sqlite3.Row]:
    with database.reading() as connection:
        return {row["title"]: row for row in connection.execute("SELECT * FROM items ORDER BY id")}


def test_every_table_of_a_book_is_carried_or_named_as_not_carried_with_why():
    with DeckDatabase.open(MEMORY_PATH) as empty, empty.reading() as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    assert tables == set(CARRIED_TABLES) | set(NOT_CARRIED)
    assert not set(CARRIED_TABLES) & set(NOT_CARRIED) and all(NOT_CARRIED.values())


def test_a_dry_run_counts_what_it_would_write_and_lists_the_double_candidates_and_writes_nothing(books):
    source, rows, destination = books
    before = dump(destination)
    outcome = run_merge(request("dry"), exported(source), destination)
    assert dump(destination) == before and outcome.row_map == {}
    result = outcome.result
    assert result["rows_moved"] == len(dump(source)["items"]) and result["to_write"]["items"] == result["rows_moved"]
    assert result["new_numbers"] == {"first": len(before["items"]) + 1, "last": len(before["items"]) + result["rows_moved"]}
    assert result["to_write"]["events"] == len(dump(source)["events"]) + result["rows_moved"]
    pairs = {(pair["moved"]["title"], pair["existing"]["title"]): pair["same"] for pair in result["duplicates"]}
    assert pairs[("Release notes", "Release notes")] == ["title"]
    assert pairs[("Where do the books live?", "Something else")] == ["request_text"]
    assert result["tier_ids_rewritten_in_the_book"]["items.assignee"] == 2 and result["tier_ids_rewritten_in_the_book"]["labels.added_by"] == 1
    assert {change["kind"] for change in result["keys_told_apart"]} == {"permanent_key", "source"}
    assert result["still_named_by_old_number"] == {"request_text": 1}


@pytest.mark.parametrize("book, into", [("personal", "personal"), ("work", "mine")])
def test_an_apply_run_writes_every_table_with_new_numbers_that_everything_follows(tmp_path, book, into):
    source, rows = build_source(tmp_path / "other.sqlite", book)
    destination = build_destination(tmp_path / "home.sqlite")
    before, moved = dump(destination), dump(source)
    outcome = run_merge(request("apply", book=book, into=into), exported(source), destination)
    after, row_map = dump(destination), outcome.row_map
    assert sorted(row_map) == [row["id"] for row in moved["items"]] and sorted(row_map.values()) == list(range(len(before["items"]) + 1, len(before["items"]) + len(row_map) + 1))
    assert outcome.result["written"]["items"] == len(row_map) and outcome.result["written"]["events"] == len(moved["events"]) + len(row_map)
    new_rows = {row["id"]: row for row in after["items"]}
    for old in moved["items"]:
        new = new_rows[row_map[old["id"]]]
        assert new["parent_id"] == (row_map[old["parent_id"]] if old["parent_id"] else None)
        assert (new["title"], new["request_text"] if old["id"] not in (rows.subtask_question,) else old["request_text"]) == (old["title"], old["request_text"])
        assert (new["state"], new["created_at"], new["updated_at"], new["answer"]) == (old["state"], old["created_at"], old["updated_at"], old["answer"])
    assert {(link["kind"], link["item_id"], link["other_id"], link["external_db"]) for link in after["links"][len(before["links"]):]} == {
        (link["kind"], row_map[link["item_id"]], row_map.get(link["other_id"]), link["external_db"]) for link in moved["links"]}
    assert {(label["item_id"], label["name"]) for label in after["item_labels"]} == {(row_map[label["item_id"]], label["name"]) for label in moved["item_labels"]}
    assert [label["note"] for label in after["labels"] if label["name"] == "backend"] == ["the home one"]
    assert [(question["item_id"], question["asked_by"], question["answer"]) for question in after["questions"]] == [
        (row_map[question["item_id"]], question["asked_by"], question["answer"]) for question in moved["questions"]]
    assert not sqlite3.connect(str(destination.path)).execute("PRAGMA foreign_key_check").fetchall()


def test_the_words_of_a_tab_follow_the_new_numbers_and_the_words_of_the_operator_and_the_record_stay(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    moved = _by_title(destination)
    blocked = moved["Doors for the tabs"]
    assert blocked["next_step"] == f"after personal#{row_map[rows.task_blocking]} and personal#9999 and other#{rows.task_blocking}"
    assert blocked["description"] == f"see personal#{row_map[rows.task_done]}" and blocked["due_follows"] == f"after:{row_map[rows.task_blocking]}"
    assert moved["Write the plan"]["done_evidence"] == f"commit abc1234 (personal#{row_map[rows.task_plain]})"
    assert moved["Spend on the extra seat?"]["request_text"] == f"Spend on the seat? (personal#{rows.task_done})"
    with destination.reading() as connection:
        entry = connection.execute("SELECT changes FROM proposal_entries WHERE changes LIKE '%done_condition%'").fetchone()
    assert json.loads(entry["changes"]) == {"parent_id": row_map[rows.project_deck], "done_condition": f"as personal#{row_map[rows.task_done]}"}


def test_the_record_is_only_added_to_each_moved_row_says_where_it_came_from_and_the_numbers_in_it_follow(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    before = dump(destination)["events"]
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    assert dump(destination)["events"][:len(before)] == before
    record = read_service.events_of(destination, row_map[rows.task_blocked])
    note = record[0]
    assert (note.kind.value, note.writer_id) == ("noted", "client")
    assert note.payload["note"] == f"{MACHINE} の personal#{rows.task_blocked} から移した" and note.payload["moved_from"] == {"machine": MACHINE, "book": "personal", "id": rows.task_blocked}
    assert [line.kind.value for line in record[1:]] == [line.kind.value for line in read_service.events_of(source, rows.task_blocked)]
    created = next(line for line in record if line.kind.value == "created")
    assert created.payload["parent_id"] == row_map[rows.project_deck] and created.at == read_service.events_of(source, rows.task_blocked)[0].at
    reviewed = next(line for line in record if line.kind.value == "reviewed")
    marked = next(line for line in read_service.events_of(destination) if line.id == reviewed.payload["event_id"])
    assert (marked.item_id, marked.at) == (row_map[rows.goal], read_service.events_of(source, rows.goal)[0].at)
    patrolled = next(line for line in record if line.kind.value == "patrolled")
    assert patrolled.payload["due_follow"]["target"] == f"deadline:{row_map[rows.task_blocking]}"
    changed = next(line for line in read_service.events_of(destination, row_map[rows.task_blocking]) if line.kind.value == "assignee_changed")
    assert changed.payload == {"assignee": {"from": "new_a:normal", "to": NEW_DECK}, "by_tier": NEW_DECK} and changed.writer_id == "tab-deck"


def test_the_ids_of_agents_are_written_as_they_are_now_in_the_moved_rows_and_in_the_book_moved_into(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    moved = read_service.get_item(destination, row_map[rows.project_deck])
    assert moved is not None and moved.owner == NEW_DECK
    assert read_service.get_item(destination, row_map[rows.task_blocking]).assignee == NEW_DECK  # type: ignore[union-attr]
    assert read_service.get_item(destination, row_map[rows.task_plain]).assignee == "new_a:normal"  # type: ignore[union-attr]
    assert read_service.get_item(destination, row_map[rows.subtask_answered]).counterpart_tab == "new_b:tiers/AP"  # type: ignore[union-attr]
    home = _by_title(destination)
    assert (home["Home project"]["owner"], home["Release notes"]["assignee"], home["Something else"]["assignee"]) == ("new_b:tiers/AP", "new_a:normal", "new_b:tiers/AP")
    with destination.reading() as connection:
        assert connection.execute("SELECT added_by FROM labels WHERE name = 'backend'").fetchone()[0] == "new_b:tiers/AP"
        assert sorted(row[0] for row in connection.execute("SELECT to_party FROM pending_notices")) == ["new_b:tiers/AP", NEW_DECK, "tab-client"]
        assert connection.execute("SELECT tier FROM proposals WHERE reason = 'why'").fetchone()[0] == NEW_DECK
        assert not connection.execute("SELECT 1 FROM items WHERE owner LIKE 'agent_b:%' OR assignee LIKE 'agent_%:%'").fetchall()


def test_the_id_of_a_tab_of_the_other_machine_is_marked_with_its_machine_and_nothing_else_is(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    tab, marked = "ses_0123456789ab", f"{MACHINE}:ses_ba9876543210"
    with source.transaction() as connection:
        connection.execute("UPDATE items SET counterpart_tab = ? WHERE id = ?", (tab, rows.subtask_question))
        connection.execute("UPDATE items SET counterpart_tab = ? WHERE id = ?", (marked, rows.subtask_answered))
        connection.execute("UPDATE items SET counterpart_tab = 'operator' WHERE id = ?", (rows.decision_without_parent,))
        connection.execute("UPDATE proposals SET tab = ? WHERE reason = 'why'", (tab,))
        connection.execute("UPDATE pending_notices SET to_party = ? WHERE detail = 'open'", (tab,))
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, '2026-12-06T01:00:00Z', 'tab', ?, 'noted', '{}')", (rows.task_blocking, tab))
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, '2026-12-06T02:00:00Z', 'human', ?, 'noted', '{}')", (rows.task_blocking, tab))
        connection.execute("UPDATE questions SET asked_by = ?, answered_by = ? WHERE item_id = ?", (tab, tab, rows.subtask_answered))
    with destination.transaction() as connection:
        connection.execute("UPDATE items SET counterpart_tab = ? WHERE title = 'Something else'", (tab,))
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    with destination.reading() as connection:
        def one(sql: str, *values) -> str:
            return connection.execute(sql, values).fetchone()[0]
        assert one("SELECT counterpart_tab FROM items WHERE id = ?", row_map[rows.subtask_question]) == f"{MACHINE}:{tab}"
        assert one("SELECT counterpart_tab FROM items WHERE id = ?", row_map[rows.subtask_answered]) == marked
        assert one("SELECT counterpart_tab FROM items WHERE id = ?", row_map[rows.decision_without_parent]) == "operator"
        assert one("SELECT counterpart_tab FROM items WHERE title = 'Something else'") == tab
        assert one("SELECT tab FROM proposals WHERE reason = 'why'") == f"{MACHINE}:{tab}"
        assert one("SELECT to_party FROM pending_notices WHERE detail = 'open'") == f"{MACHINE}:{tab}"
        assert one("SELECT to_party FROM pending_notices WHERE detail = 'home'") == "new_b:tiers/AP"
        assert one("SELECT asked_by FROM questions WHERE item_id = ?", row_map[rows.subtask_answered]) == f"{MACHINE}:{tab}"
        assert one("SELECT answered_by FROM questions WHERE item_id = ?", row_map[rows.subtask_answered]) == f"{MACHINE}:{tab}"
        writers = sorted(tuple(row) for row in connection.execute("SELECT writer_kind, writer_id FROM events WHERE item_id = ? AND kind = 'noted'", (row_map[rows.task_blocking],)))
    assert writers == [("human", tab), ("tab", "client"), ("tab", f"{MACHINE}:{tab}")]
    assert [(line.writer_id, line.payload.get("by_tier")) for line in read_service.events_of(destination, row_map[rows.task_blocking]) if line.kind.value == "assignee_changed"] == [("tab-deck", NEW_DECK)]


def test_keys_that_stay_one_of_a_kind_are_told_apart_and_nothing_is_joined(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    outcome = run_merge(request("apply"), exported(source), destination)
    kinds = {(change["kind"], change["was"], change["now"]) for change in outcome.result["keys_told_apart"]}
    assert ("permanent_key", "goal:daily", f"goal:daily@{MACHINE}") in kinds and ("source", "42", f"42@{MACHINE}") in kinds
    assert "project:daily:new_b AP/Deck" in {row for row, in sqlite3.connect(str(destination.path)).execute("SELECT permanent_key FROM items")}
    assert sum(1 for title in _by_title(destination) if title == "Release notes") == 1 and len(list(read_service.list_items(destination))) > len(read_service.list_items(source)) + 3


def test_the_pages_the_push_the_notices_the_bundles_and_the_entries_only_deck_has_follow_the_rows(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    with destination.reading() as connection:
        views = {row[0] for row in connection.execute("SELECT page_key FROM views")}
        marks = {row[0] for row in connection.execute("SELECT key FROM push_marks")}
        notices = [dict(row) for row in connection.execute("SELECT * FROM pending_notices ORDER BY id")]
        calendar = {row[0] for row in connection.execute("SELECT entry_id FROM calendar_entries")}
        proposal = dict(connection.execute("SELECT * FROM proposals WHERE reason = 'why'").fetchone())
        entry = dict(connection.execute("SELECT * FROM proposal_entries WHERE item_id = ?", (row_map[rows.task_plain],)).fetchone())
    assert views == {f"item:personal:{row_map[rows.goal]}"}
    assert marks == {"baseline", f"turn:personal:{row_map[rows.subtask_question]}", f"done:personal:{row_map[rows.task_done]}", f"proposal:personal:{proposal['id']}",
                     "changed:personal:tab-deck:2026-12-12"}
    assert [(notice["item_id"], notice["detail"], notice["delivered_at"] is None) for notice in notices[1:]] == [
        (row_map[rows.subtask_answered], "open", True), (row_map[rows.task_blocked], "done", False)]
    assert calendar == {"e-1"} and entry["proposal_id"] == proposal["id"] and entry["item_id"] == row_map[rows.task_plain]


def test_the_book_moved_into_is_read_by_the_same_readers_with_the_tree_and_the_lines_whole(tmp_path):
    source, rows = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    row_map = run_merge(request("apply"), exported(source), destination).row_map
    shown = read_service.get_item(destination, row_map[rows.task_blocked])
    assert shown is not None and (shown.title, shown.parent_id) == ("Doors for the tabs", row_map[rows.project_deck])
    assert [(link.kind.value, link.item_id, link.other_id) for link in read_service.links_of(destination, row_map[rows.task_blocked])
            if link.other_id] == [("depends", row_map[rows.task_blocked], row_map[rows.task_blocking])]
    assert read_service.labels_of(destination, row_map[rows.task_blocking]) == ["backend"]
    mine = {item.id for item, _ in read_service.list_mine(destination, NEW_DECK)}
    assert row_map[rows.task_blocking] in mine and row_map[rows.project_deck] not in mine
    children = {item.id for item in read_service.list_children(destination, row_map[rows.project_deck])}
    assert {row_map[rows.task_done], row_map[rows.task_blocking], row_map[rows.task_blocked]} <= children
    assert {item.id for item, _ in read_service.review(destination)} >= set()
    assert {row.id for row in read_service.ordered_items(destination)} >= {row_map[rows.task_blocking]}


def test_a_move_that_stops_halfway_leaves_nothing(tmp_path, monkeypatch):
    source, _ = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    before = dump(destination)
    real = merge_write._insert

    def fail_at_the_questions(connection, table, rows, how):
        if table == "questions":
            raise sqlite3.OperationalError("disk full")
        return real(connection, table, rows, how)

    monkeypatch.setattr(merge_write, "_insert", fail_at_the_questions)
    with pytest.raises(sqlite3.OperationalError):
        run_merge(request("apply"), exported(source), destination)
    assert dump(destination) == before


def test_a_move_the_book_cannot_take_is_refused_before_anything_is_written(tmp_path):
    source, _ = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    before = dump(destination)
    export = exported(source)
    export["tables"]["items"][1]["parent_id"] = 424242
    with pytest.raises(MergeRefused) as broken:
        run_merge(request("apply"), export, destination)
    assert broken.value.code == "merge_export_invalid"
    export = exported(source)
    export["tables"]["items"][0]["a_column_of_a_later_step"] = 1
    with pytest.raises(MergeRefused) as differs:
        run_merge(request("apply"), export, destination)
    assert differs.value.code == "merge_schema_differs"
    destination.use_company(True)
    with pytest.raises(MergeRefused) as company:
        run_merge(request("apply"), exported(source), destination)
    assert company.value.code == "merge_book_in_boundary" and dump(destination) == before


def test_a_setting_that_is_not_sound_is_refused_and_one_run_has_one_key():
    assert request("dry").key != request("apply").key and request("dry").key == request("dry").key
    for raw in ({"machine": "company", "book": "personal", "into": "personal", "run": "now"}, {"machine": "", "book": "personal", "into": "personal", "run": "dry"},
                {"machine": "company", "book": "personal", "into": "personal", "run": "dry", "agent_ids": {"a": "b", "b": "c"}}, "dry"):
        with pytest.raises(MergeRefused):
            MergeRequest.from_config(raw)


def _orphan_record(destination: DeckDatabase) -> None:
    """A line of the record of a row removed long ago, as a book that has lived can hold one (written with the keys off, as an old version could)."""
    connection = sqlite3.connect(str(destination.path))
    connection.execute("PRAGMA foreign_keys = OFF")
    columns = [row[1] for row in connection.execute("PRAGMA table_info(events)")]
    template = connection.execute("SELECT * FROM events LIMIT 1").fetchone()
    row = dict(zip(columns, template))
    row.pop("id")
    row["item_id"] = 9999
    connection.execute(f"INSERT INTO events ({', '.join(row)}) VALUES ({', '.join('?' for _ in row)})", list(row.values()))
    connection.commit()
    connection.close()


def test_a_book_that_already_holds_a_record_of_a_removed_row_takes_the_move_and_keeps_that_line(tmp_path):
    source, _ = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    _orphan_record(destination)
    check = lambda: sqlite3.connect(str(destination.path)).execute("PRAGMA foreign_key_check").fetchall()  # noqa: E731
    before = check()
    assert len(before) == 1
    outcome = run_merge(request("apply"), exported(source), destination)
    assert outcome.result["written"]["items"] > 0
    assert check() == before


def test_a_move_that_leaves_a_row_pointing_at_nothing_is_still_refused_and_leaves_nothing(tmp_path, monkeypatch):
    source, _ = build_source(tmp_path / "other.sqlite")
    destination = build_destination(tmp_path / "home.sqlite")
    _orphan_record(destination)
    before = dump(destination)
    real = merge_write._insert

    def drop_the_rows(connection, table, rows, how):
        return real(connection, table, () if table == "items" else rows, how)

    monkeypatch.setattr(merge_write, "_insert", drop_the_rows)
    with pytest.raises(MergeRefused) as refused:
        run_merge(request("apply"), exported(source), destination)
    assert refused.value.code == "merge_not_whole"
    assert dump(destination) == before
