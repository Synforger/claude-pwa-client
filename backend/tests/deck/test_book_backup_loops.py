"""Which file a book is, opening a book by its id, the day's copy with its thirty days, and the timer that makes it."""
from __future__ import annotations

import asyncio
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from backend._common import config as _config
from backend._common import paths
from backend.deck import loops
from backend.deck.book_declaration import BookDeclaration, BookDeclarations
from backend.deck.refused import Refused
from backend.deck.rules.book_declarations import parse_declarations, resolve_book
from backend.deck.service import item_service, read_service
from backend.deck.store import daily_backup
from backend.deck.store.book_declarations import declaration_folder, read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_book
from backend.tests.deck.builders import HUMAN, goal

HOME = Path("/home/someone")
LINE = "{name} {db} {place} {boundary}"


def declared(*texts: str):
    return parse_declarations([(f"file{n}.txt", text) for n, text in enumerate(texts)], HOME)


def test_a_line_names_the_book_its_file_its_place_and_its_boundary() -> None:
    result = declared("area /areas/area/_deck/deck.sqlite /areas/area area\n")
    assert result.problems == ()
    assert result.books == (BookDeclaration("area", Path("/areas/area/_deck/deck.sqlite"), Path("/areas/area"), "area"),)


def test_a_dash_is_no_boundary_and_a_tilde_opens_to_the_home_folder() -> None:
    (book,) = declared("personal ~/state/deck/personal.sqlite ~ -").books
    assert (book.database_file, book.place, book.boundary) == (HOME / "state/deck/personal.sqlite", HOME, None)


def test_comments_empty_lines_and_indented_comments_are_skipped() -> None:
    result = declared("# the books\n\n   \n  # more\na /x/a.sqlite /x -\n")
    assert [book.name for book in result.books] == ["a"] and result.problems == ()


def test_the_books_of_all_the_files_are_read_in_the_order_the_files_are_given() -> None:
    result = declared("a /x/a.sqlite /x -", "b /x/b.sqlite /x -")
    assert [book.name for book in result.books] == ["a", "b"]


def test_a_bad_line_is_reported_with_its_file_and_line_and_stops_no_other_book() -> None:
    result = declared("a /x/a.sqlite /x -\ntoo few\nb /x/b.sqlite /x - extra\nc /x/c.sqlite /x -")
    assert [book.name for book in result.books] == ["a", "c"]
    assert result.problems == ("file0.txt:2: bad_line:needs_4_fields", "file0.txt:3: bad_line:needs_4_fields")


def test_a_name_that_is_used_twice_stands_once_and_the_second_is_reported() -> None:
    result = declared("a /x/a.sqlite /x -", "a /y/a.sqlite /y -")
    assert [book.database_file for book in result.books] == [Path("/x/a.sqlite")]
    assert result.problems == ("file1.txt:1: duplicate_book:a",)


@pytest.mark.parametrize("name", ["a/b", "a,b", ".hidden"])
def test_a_book_name_that_could_name_another_place_or_break_a_list_is_refused(name: str) -> None:
    result = declared(f"{name} /x/a.sqlite /x -")
    assert result.books == () and result.problems == (f"file0.txt:1: invalid_book_name:{name}",)


def test_a_path_that_is_not_absolute_is_refused() -> None:
    assert declared("a relative/a.sqlite /x -").problems == ("file0.txt:1: path_not_absolute:a",)
    assert declared("a /x/a.sqlite relative -").problems == ("file0.txt:1: path_not_absolute:a",)


def test_a_book_is_found_by_name_and_a_name_no_file_declares_is_refused() -> None:
    books = declared("a /x/a.sqlite /x -")
    assert resolve_book(books, "a").name == "a"
    with pytest.raises(Refused) as caught:
        resolve_book(books, "shared")
    assert caught.value.codes == ["unknown_book"]


def fake_config(values: dict):
    """A stand-in for `config.get_config`; it has the `cache_clear` the shared fixture calls when a test ends."""
    def get_config() -> dict:
        return values
    get_config.cache_clear = lambda: None  # type: ignore[attr-defined]
    return get_config


def write_declarations(folder: Path, **files: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / f"{name}.txt").write_text(text, encoding="utf-8")
    return folder


def test_every_txt_file_of_the_folder_is_read_by_name_and_other_files_are_not(tmp_path) -> None:
    folder = write_declarations(tmp_path / "books", b=f"b {tmp_path}/b.sqlite {tmp_path} -", a=f"a {tmp_path}/a.sqlite {tmp_path} -")
    (folder / "notes.md").write_text(f"z {tmp_path}/z.sqlite {tmp_path} -")
    result = read_declarations(folder)
    assert [book.name for book in result.books] == ["a", "b"] and result.problems == ()


def test_a_folder_that_is_not_there_declares_no_book(tmp_path) -> None:
    assert read_declarations(tmp_path / "none") == BookDeclarations()


def test_a_file_that_cannot_be_read_is_reported_and_the_others_are_read(tmp_path) -> None:
    folder = write_declarations(tmp_path / "books", ok=f"a {tmp_path}/a.sqlite {tmp_path} -")
    (folder / "bad.txt").write_bytes(b"\xff\xfe\x00")
    result = read_declarations(folder)
    assert [book.name for book in result.books] == ["a"] and result.problems == ("bad.txt: unreadable (UnicodeDecodeError)",)


def test_the_declaration_folder_is_the_configured_one_else_the_default_under_the_platform_root(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(_config, "get_config", fake_config({"deck_books_dir": str(tmp_path / "configured")}))
    assert declaration_folder() == tmp_path / "configured"
    monkeypatch.setattr(_config, "get_config", fake_config({}))
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path / "root")
    assert declaration_folder() == tmp_path / "root" / "config" / "deck" / "books"
    monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    assert declaration_folder() == Path.home() / "agent-platform" / "config" / "deck" / "books"


def test_a_book_is_opened_by_its_name_and_two_books_do_not_share_rows(tmp_path) -> None:
    folder = write_declarations(tmp_path / "books",
                                personal=f"personal {tmp_path}/state/personal.sqlite {tmp_path}/state -",
                                shared=f"shared {tmp_path}/area/_deck/deck.sqlite {tmp_path}/area area")
    with open_book("personal", folder=folder) as personal, open_book("shared", folder=folder) as shared:
        item_service.create_item(personal, HUMAN, goal(title="mine"))
        assert [i.title for i in read_service.list_items(personal)] == ["mine"]
        assert read_service.list_items(shared) == []
    assert (tmp_path / "state" / "personal.sqlite").is_file() and (tmp_path / "area" / "_deck" / "deck.sqlite").is_file()


def test_opening_a_book_makes_the_folder_of_the_file_and_the_folder_of_the_copies_with_their_parents(tmp_path) -> None:
    target = tmp_path / "not" / "there" / "yet" / "deck.sqlite"
    folder = write_declarations(tmp_path / "books", shared=f"shared {target} {tmp_path} area")
    assert not target.parent.exists()
    open_book("shared", folder=folder).close()
    assert target.is_file() and (target.parent / "backups").is_dir()


def test_a_book_no_file_declares_is_not_opened_and_nothing_is_made(tmp_path) -> None:
    folder = write_declarations(tmp_path / "books", personal=f"personal {tmp_path}/state/p.sqlite {tmp_path} -")
    with pytest.raises(Refused) as caught:
        open_book("shared", folder=folder)
    assert caught.value.codes == ["unknown_book"] and not (tmp_path / "state").exists()


def made_file(folder: Path) -> Path:
    path = folder / "personal.sqlite"
    with DeckDatabase.open(path) as database:
        item_service.create_item(database, HUMAN, goal(title="kept"))
    return path


def test_the_days_copy_is_a_whole_readable_file_in_a_backups_folder_beside_the_file(tmp_path) -> None:
    path = made_file(tmp_path)
    copy = daily_backup.take_daily_copy(path, date(2026, 12, 12))
    assert copy == tmp_path / "backups" / "2026-12-12.sqlite"
    with DeckDatabase.open(copy) as opened:
        assert [i.title for i in read_service.list_items(opened)] == ["kept"]
    assert list((tmp_path / "backups").glob("*.tmp")) == []


def test_the_copy_is_taken_while_the_file_is_open_and_a_second_copy_that_day_replaces_the_first(tmp_path) -> None:
    path = tmp_path / "personal.sqlite"
    with DeckDatabase.open(path) as database:
        item_service.create_item(database, HUMAN, goal(title="one"))
        daily_backup.take_daily_copy(path, date(2026, 12, 12))
        item_service.create_item(database, HUMAN, goal(title="two"))
        daily_backup.take_daily_copy(path, date(2026, 12, 12))
    with sqlite3.connect(tmp_path / "backups" / "2026-12-12.sqlite") as connection:
        assert connection.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 2


def test_thirty_days_of_copies_are_kept_and_older_ones_are_removed(tmp_path) -> None:
    assert daily_backup.BACKUP_KEEP_DAYS == 30
    path = made_file(tmp_path)
    today = date(2026, 12, 12)
    for back in reversed(range(40)):
        daily_backup.take_daily_copy(path, today - timedelta(days=back))
    kept = sorted(p.name for p in (tmp_path / "backups").iterdir())
    assert kept[0] == "2026-11-13.sqlite" and kept[-1] == "2026-12-12.sqlite" and len(kept) == 30


def test_removing_old_copies_touches_nothing_that_is_not_a_dated_copy(tmp_path) -> None:
    folder = tmp_path / "backups"
    folder.mkdir()
    for name in ("2020-01-01.sqlite", "notes.txt", "2020-01-01.sqlite.tmp", "2020-13-45.sqlite", "latest.sqlite"):
        (folder / name).write_text("x")
    removed = daily_backup.remove_old_copies(folder, date(2026, 12, 12))
    assert [p.name for p in removed] == ["2020-01-01.sqlite"]
    assert sorted(p.name for p in folder.iterdir()) == ["2020-01-01.sqlite.tmp", "2020-13-45.sqlite", "latest.sqlite", "notes.txt"]


def test_the_timer_copies_each_file_that_has_no_copy_for_the_day_and_skips_one_that_is_not_there(tmp_path) -> None:
    path = made_file(tmp_path)
    files = lambda: [path, tmp_path / "missing.sqlite"]  # noqa: E731
    assert loops.copy_missing(files, date(2026, 12, 12)) == [tmp_path / "backups" / "2026-12-12.sqlite"]
    assert loops.copy_missing(files, date(2026, 12, 12)) == []
    assert len(loops.copy_missing(files, date(2026, 12, 13))) == 1


async def _nothing_owed() -> int:
    return 0


def test_the_timers_that_start_loops_gives_back_are_tasks_that_make_the_copy_and_stop_when_cancelled(tmp_path) -> None:
    path = made_file(tmp_path)

    async def run() -> list[Path]:
        tasks = loops.start_loops(lambda: [path], resend=_nothing_owed, calendar_books=lambda: [])
        assert len(tasks) == 3 and not any(task.done() for task in tasks)
        for _ in range(50):
            await asyncio.sleep(0.05)
            if list((tmp_path / "backups").glob("*.sqlite")):
                break
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        assert all(task.cancelled() for task in tasks)
        return list((tmp_path / "backups").glob("*.sqlite"))

    assert len(asyncio.run(run())) == 1


def test_the_timer_looks_hourly_and_copies_the_file_of_every_declared_book_when_no_list_is_given(tmp_path, monkeypatch) -> None:
    folder = write_declarations(tmp_path / "books", a=f"a {tmp_path}/a.sqlite {tmp_path} -", b=f"b {tmp_path}/b.sqlite {tmp_path} -")
    monkeypatch.setattr(_config, "get_config", fake_config({"deck_books_dir": str(folder)}))
    assert loops.BACKUP_CHECK_INTERVAL_SEC == 3600.0
    assert loops.declared_book_files() == [tmp_path / "a.sqlite", tmp_path / "b.sqlite"]


def test_the_notice_patrol_looks_once_soon_after_the_start_and_again_every_interval_and_goes_on_after_a_failed_look() -> None:
    looks: list[int] = []

    async def resend() -> int:
        looks.append(len(looks))
        if len(looks) == 1:
            raise RuntimeError("one look fails")
        return 1

    async def run() -> int:
        task = asyncio.create_task(loops.notice_loop(resend, first_look_sec=0.01, interval_sec=0.01))
        for _ in range(100):
            await asyncio.sleep(0.01)
            if len(looks) >= 3:
                break
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled()
        return len(looks)

    assert asyncio.run(run()) >= 3
