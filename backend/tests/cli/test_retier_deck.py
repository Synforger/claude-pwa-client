"""`cpc retier` and the Deck books: the owner and the assignee of the agent's rows and the address of the notices owed move
with the tiers, the standing rows follow the new tab names (the key and the text they are made from), a pair of standing rows
the new tier made first is folded into with the old pair, and `--deck-only` changes the books alone."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from backend._common import paths
from backend.cli import retier_changes
from backend.deck.doors.tier_id import make_tier_id, standing_name
from backend.deck.item import Item
from backend.deck.sample.legacy_standing import TAB_PROJECT_DELIVERABLE, TAB_PROJECT_TITLE
from backend.deck.service import item_service, label_service, link_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, LinkKind
from backend.tests.cli import retier_sample
from backend.tests.cli.retier_sample import NEW_SUB, NEW_TOP, OLD_BOUND, OLD_SUB, OLD_TOP, Sample
from backend.tests.deck.builders import ESTIMATES, HUMAN, goal, operator_subtask, project, subtask, tab, task

BOOK = "personal"
#: The map that renames the tab names of the standing rows, not only the first word of the tier
RENAMING_MAP = """projects/org-a tiers/renamed-a
projects/org-a/subprojects/unit-b tiers/renamed-a/tiers/unit-b
"""
RENAMED_TOP = "tiers/renamed-a"
RENAMED_SUB = "tiers/renamed-a/tiers/unit-b"


def tier_id(tier: str, agent: str = "main") -> str:
    return make_tier_id(agent, tier)


@pytest.fixture
def sample(tmp_path, monkeypatch) -> Sample:
    """The sample, whose configuration names the folder of the declaration files (= `deck-books`, not made yet)."""
    made = retier_sample.make_sample(tmp_path, monkeypatch)
    settings = made.config()
    paths.CONFIG_PATH.write_text(json.dumps({**settings, "deck_books_dir": str(made.root / "deck-books")}, indent=4) + "\n",
                                 encoding="utf-8")
    return made


@pytest.fixture
def book(sample) -> Path:
    """The declared book of the sample (= an empty Deck file)."""
    folder = sample.root / "deck-books"
    folder.mkdir()
    file = sample.root / "deck" / "personal.sqlite"
    (folder / "personal.txt").write_text(f"{BOOK} {file} {file.parent} -\n", encoding="utf-8")
    DeckDatabase.open(file).close()
    return file


def rows_of(file: Path) -> dict[int, dict]:
    with closing(sqlite3.connect(file)) as connection:
        connection.row_factory = sqlite3.Row
        return {row["id"]: dict(row) for row in connection.execute("SELECT * FROM items ORDER BY id")}


def table_of(file: Path, name: str) -> list[tuple]:
    with closing(sqlite3.connect(file)) as connection:
        return connection.execute(f"SELECT * FROM {name} ORDER BY 1").fetchall()


def standing(database: DeckDatabase, tier: str, agent: str = "main") -> legacy_standing.StandingRows:
    """The standing rows of the tab of `tier`, as the backend makes them when that tier's tab starts."""
    identifier = tier_id(tier, agent)
    return legacy_standing.ensure_standing_rows(database, tab(identifier), tab_name=standing_name(identifier), tier_id=identifier)


def make_rows(file: Path) -> dict[str, int]:
    """Rows of the agent in old tiers and, beside them, rows that must stay as they are."""
    with DeckDatabase.open(file) as database:
        top = item_service.create_item(database, HUMAN, goal()).id
        owned = item_service.create_item(database, tab(tier_id(OLD_SUB)).with_operator_said("make the project"), project(
            parent_id=top, owner=tier_id(OLD_SUB), title="about projects/org-a", description="in projects/org-a")).id
        ids = {"owned": owned}
        for name, assignee in {"moved": tier_id(OLD_TOP), "below": tier_id(OLD_BOUND), "other_agent": tier_id(OLD_TOP, "other"),
                               "normal": tier_id("normal"), "person": "Taro", "operator": OPERATOR}.items():
            ids[name] = item_service.create_item(database, tab(tier_id(OLD_SUB)), task(
                parent_id=owned, assignee=assignee, title=f"{name} in projects/org-a", **ESTIMATES)).id
        ids["subtask"] = item_service.create_item(database, tab(tier_id(OLD_SUB)), subtask(
            parent_id=ids["moved"], assignee=tier_id(OLD_SUB), title="sub")).id
        ids["operator_subtask"] = item_service.create_item(database, tab(tier_id(OLD_SUB)), operator_subtask(
            parent_id=ids["moved"], title="ask")).id
        ids["standing"] = standing(database, OLD_TOP).project_id
        standing(database, OLD_TOP, "other")
    notices = [("assigned", tier_id(OLD_SUB), ids["moved"], None), ("assigned", tier_id(OLD_SUB), ids["moved"], "2026-12-01T00:00:00Z"),
               ("assigned", "ses_a", ids["moved"], None), ("assigned", tier_id(OLD_TOP, "other"), ids["moved"], None)]
    with closing(sqlite3.connect(file)) as connection, connection:
        connection.executemany("INSERT INTO pending_notices (kind, to_party, item_id, created_at, delivered_at) "
                               "VALUES (?, ?, ?, '2026-11-30T00:00:00Z', ?)", notices)
    return ids


# --- the owner and the assignee --------------------------------------------------------------------------------------

def test_the_rows_of_the_agent_in_old_tiers_move_and_every_other_row_and_every_word_stay(sample, book, capsys):
    ids = make_rows(book)
    before, notices, events = rows_of(book), table_of(book, "pending_notices"), table_of(book, "events")
    sample.move_folders()
    assert sample.run("--stopped") == 0
    after = rows_of(book)
    moved = {"owned": ("owner", NEW_SUB), "moved": ("assignee", NEW_TOP), "below": ("assignee", NEW_SUB + "/tiers/walled"),
             "subtask": ("assignee", NEW_SUB)}
    for name, (column, tier) in moved.items():
        assert after[ids[name]][column] == tier_id(tier)
        assert {**after[ids[name]], column: None} == {**before[ids[name]], column: None}
    for name in ("other_agent", "normal", "person", "operator", "operator_subtask"):
        assert after[ids[name]] == before[ids[name]]
    assert after[ids["standing"]] == {**before[ids["standing"]], "owner": tier_id(NEW_TOP)}
    assert not [row for row in after.values() if any(str(row[c]).startswith(f"main:{OLD_TOP.split('/')[0]}/")
                                                     for c in ("owner", "assignee"))]
    assert after[ids["owned"]]["title"] == "about projects/org-a" and after[ids["owned"]]["description"] == "in projects/org-a"
    assert table_of(book, "events") == events
    assert [row[2] for row in table_of(book, "pending_notices")] == [
        tier_id(NEW_SUB), tier_id(OLD_SUB), "ses_a", tier_id(OLD_TOP, "other")]
    assert "Deck の保留の知らせの宛先: 1 件" in capsys.readouterr().out


def test_a_standing_row_whose_tab_name_does_not_change_keeps_its_key_and_its_text(sample, book):
    with DeckDatabase.open(book) as database:
        project_id = standing(database, OLD_TOP).project_id
    before = rows_of(book)[project_id]
    sample.move_folders()
    assert sample.run("--stopped") == 0
    after = rows_of(book)[project_id]
    assert after == {**before, "owner": tier_id(NEW_TOP)}


def test_a_dry_run_counts_the_rows_and_writes_nothing(sample, book, capsys):
    ids = make_rows(book)
    before = book.read_bytes()
    sample.move_folders()
    assert sample.run("--dry-run") == 0
    out = capsys.readouterr().out
    assert "Deck の行の持ち主・担当・常設の鍵: 6 件" in out and "Deck の畳む常設の行: 0 件" in out
    assert "Deck の保留の知らせの宛先: 1 件" in out
    assert book.read_bytes() == before
    assert rows_of(book)[ids["owned"]]["owner"] == tier_id(OLD_SUB)


def test_a_second_run_changes_no_book(sample, book, capsys):
    make_rows(book)
    sample.move_folders()
    assert sample.run("--stopped") == 0
    after = rows_of(book)
    capsys.readouterr()
    assert sample.run("--stopped") == 0
    assert "計: 0 件・file 0 本" in capsys.readouterr().out
    assert rows_of(book) == after


def test_a_book_is_copied_before_it_is_written_and_put_back_from_the_copy(sample, book):
    make_rows(book)
    before = rows_of(book)
    sample.move_folders()
    assert sample.run("--stopped") == 0
    [copy] = list(paths.BACKUPS_DIR.glob("retier-*/deck/personal.sqlite"))
    assert rows_of(copy) == before
    written = rows_of(book)
    change = retier_changes.FileChange(book, "deck/personal.sqlite", statements=(("UPDATE items SET title = 'x'", ()),))
    copies = retier_changes.backup([change], "again")
    retier_changes.apply([change])
    assert {row["title"] for row in rows_of(book).values()} == {"x"}
    assert retier_changes.restore(copies) == 0
    assert rows_of(book) == written


def test_a_write_that_fails_halfway_leaves_the_book_as_it_was(book):
    with DeckDatabase.open(book) as database:
        item_service.create_item(database, HUMAN, goal())
    before = rows_of(book)
    change = retier_changes.FileChange(book, None, statements=(("UPDATE items SET title = 'x'", ()), ("UPDATE nowhere SET a = 1", ())))
    with pytest.raises(sqlite3.Error):
        retier_changes.apply([change])
    assert rows_of(book) == before


# --- the standing rows -----------------------------------------------------------------------------------------------

def hand_fixed_old_pair(database: DeckDatabase) -> legacy_standing.StandingRows:
    """What the old tier's tab made, its owner and assignee set to the new tier by hand, its key left under the old name."""
    old = standing(database, OLD_SUB)
    with database.transaction() as connection:
        connection.execute("UPDATE items SET owner = ? WHERE id = ?", (tier_id(RENAMED_SUB), old.project_id))
        connection.execute("UPDATE items SET assignee = ? WHERE id = ?", (tier_id(RENAMED_SUB), old.waiting_task_id))
    return old


def children_of(file: Path, parent_id: int) -> list[str]:
    return [row["title"] for row in sorted((row for row in rows_of(file).values() if row["parent_id"] == parent_id),
                                           key=lambda row: (row["position"], row["id"]))]


def test_the_standing_rows_of_a_renamed_tier_get_the_new_key_and_keep_the_words_that_hold_no_tab_name(sample, book):
    with DeckDatabase.open(book) as database:
        old = standing(database, OLD_SUB)
        with database.transaction() as connection:
            connection.execute("UPDATE items SET title = 'my own title' WHERE id = ?", (old.waiting_task_id,))
    sample.map.write_text(RENAMING_MAP, encoding="utf-8")
    assert sample.run("--deck-only", "--stopped") == 0
    rows = rows_of(book)
    name = standing_name(tier_id(RENAMED_SUB))
    assert (rows[old.project_id]["permanent_key"], rows[old.project_id]["title"], rows[old.project_id]["deliverable"]) == (
        f"project:daily:{name}", TAB_PROJECT_TITLE, TAB_PROJECT_DELIVERABLE)
    assert (rows[old.waiting_task_id]["permanent_key"], rows[old.waiting_task_id]["title"]) == (f"task:waiting:{name}", "my own title")
    assert rows[old.project_id]["owner"] == tier_id(RENAMED_SUB)
    with DeckDatabase.open(book) as database:
        count = len(rows)
        assert standing(database, RENAMED_SUB) == old
        assert len(rows_of(book)) == count


def test_a_pair_the_new_tier_made_first_takes_the_children_of_the_old_pair_and_the_old_pair_goes(sample, book, capsys):
    with DeckDatabase.open(book) as database:
        old = hand_fixed_old_pair(database)
        new = standing(database, RENAMED_SUB)
        assert new.project_id != old.project_id
        owner = tab(tier_id(RENAMED_SUB))
        kept = item_service.create_item(database, owner, task(parent_id=new.project_id, assignee=tier_id(RENAMED_SUB), title="new 1")).id
        first = item_service.create_item(database, owner, task(parent_id=old.project_id, assignee=tier_id(RENAMED_SUB), title="old 1")).id
        second = item_service.create_item(database, owner, task(parent_id=old.project_id, assignee=tier_id(RENAMED_SUB), title="old 2")).id
        item_service.create_item(database, owner, operator_subtask(parent_id=old.waiting_task_id, title="ask old"))
        item_service.create_item(database, owner, operator_subtask(parent_id=new.waiting_task_id, title="ask new"))
        link_service.add_link(database, owner, second, LinkKind.DEPENDS, first)
        link_service.add_link(database, owner, first, LinkKind.DEPENDS, old.waiting_task_id)
        label_service.add_to_list(database, owner, "kept", "rows that stay")
        label_service.add_label(database, owner, old.project_id, "kept")
    sample.map.write_text(RENAMING_MAP, encoding="utf-8")
    other_files = sample.written_files()
    assert sample.run("--deck-only", "--dry-run") == 0
    dry = capsys.readouterr().out
    for line in (f"Deck で畳む常設の行: {BOOK} #{old.project_id} → #{new.project_id}",
                 f"Deck で畳む常設の行: {BOOK} #{old.waiting_task_id} → #{new.waiting_task_id}", "Deck の畳む常設の行: 2 件"):
        assert line in dry
    assert old.project_id in rows_of(book)
    assert sample.run("--deck-only", "--stopped") == 0
    rows = rows_of(book)
    assert old.project_id not in rows and old.waiting_task_id not in rows
    assert children_of(book, new.project_id) == ["判断待ち", "new 1", "old 1", "old 2"]
    assert children_of(book, new.waiting_task_id) == ["ask new", "ask old"]
    assert [row["permanent_key"] for row in rows.values() if (row["permanent_key"] or "").startswith("project:daily:")] == [
        f"project:daily:{standing_name(tier_id(RENAMED_SUB))}"]
    assert [(row[2], row[3]) for row in table_of(book, "links")] == [(second, first), (first, new.waiting_task_id)]
    assert table_of(book, "item_labels") == [(new.project_id, "kept")]
    with DeckDatabase.open(book) as database:
        count = len(rows)
        assert standing(database, RENAMED_SUB) == new
        assert len(rows_of(book)) == count
    assert {path: data for path, data in sample.written_files().items() if path in other_files} == other_files


def test_only_the_standing_rows_are_folded_and_those_of_another_agent_stay(sample, book):
    with DeckDatabase.open(book) as database:
        hand_fixed_old_pair(database)
        standing(database, RENAMED_SUB)
        other = standing(database, OLD_SUB, "other")
        plain = item_service.create_item(database, HUMAN, goal(title="plain goal")).id
    before = rows_of(book)
    sample.map.write_text(RENAMING_MAP, encoding="utf-8")
    assert sample.run("--deck-only", "--stopped") == 0
    after = rows_of(book)
    assert after[other.project_id] == before[other.project_id] and after[plain] == before[plain]


def test_deck_only_writes_no_other_place_and_refuses_a_command_that_moves_folders(sample, book, capsys):
    make_rows(book)
    sample.move_folders()
    others = sample.written_files()
    assert sample.run("--deck-only", "--stopped") == 0
    assert sample.written_files() == others
    assert rows_of(book)
    assert sample.run("--deck-only", "--stopped", "--", *sample.move_command) == 2
    assert "--deck-only は folder を移す命令と一緒に使えません" in capsys.readouterr().err


def test_a_book_that_is_declared_and_not_there_is_left_alone(sample, capsys):
    folder = sample.root / "deck-books"
    folder.mkdir()
    (folder / "gone.txt").write_text(f"gone {sample.root}/deck/gone.sqlite {sample.root}/deck -\n", encoding="utf-8")
    sample.move_folders()
    assert sample.run("--stopped") == 0
    assert "Deck の行の持ち主・担当・常設の鍵: 0 件" in capsys.readouterr().out
