"""The declaration of the `personal` book that the backend places at its start when a machine has none, and that it never
touches when one is there. Uses only a temporary folder."""
from __future__ import annotations

import logging
from pathlib import Path

import pytest

from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.default_declaration import DEFAULT_FILE_NAME, place_default_declaration

HOME = Path("/home/someone")


def snapshot(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def test_with_no_declaration_the_personal_line_is_placed_and_read_back(tmp_path: Path) -> None:
    root = tmp_path / "platform"
    folder = root / "config" / "deck" / "books"
    placed = place_default_declaration(folder, root=root)
    assert placed == folder / DEFAULT_FILE_NAME
    declarations = read_declarations(folder, home=HOME)
    assert declarations.problems == ()
    (book,) = declarations.books
    assert (book.name, book.database_file, book.place, book.boundary) == (
        "personal", root / "state" / "deck" / "books" / "personal.sqlite", root / "state" / "deck", None)
    assert placed.read_text(encoding="utf-8").startswith("# ")


def test_an_empty_folder_gets_the_line_too(tmp_path: Path) -> None:
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "notes.md").write_text("not a declaration", encoding="utf-8")
    assert place_default_declaration(folder, root=tmp_path) == folder / DEFAULT_FILE_NAME


@pytest.mark.parametrize("name", ["area.txt", "personal.txt"])
def test_with_one_declaration_there_the_folder_is_left_byte_for_byte(tmp_path: Path, name: str) -> None:
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / name).write_bytes(b"area /a/db.sqlite /a area\r\n\xe3\x81\x82")
    before = snapshot(folder)
    assert place_default_declaration(folder, root=tmp_path) is None
    assert snapshot(folder) == before


def test_a_second_start_changes_nothing(tmp_path: Path) -> None:
    folder = tmp_path / "books"
    place_default_declaration(folder, root=tmp_path)
    before = snapshot(folder)
    assert place_default_declaration(folder, root=tmp_path) is None
    assert snapshot(folder) == before


def test_a_folder_that_cannot_be_written_logs_a_warning_and_goes_on(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the folder should be", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert place_default_declaration(blocker / "books", root=tmp_path) is None
    assert any(record.levelno == logging.WARNING for record in caplog.records)


def test_a_root_with_a_space_places_nothing_and_warns(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    folder = tmp_path / "books"
    with caplog.at_level(logging.WARNING):
        assert place_default_declaration(folder, root=tmp_path / "with space") is None
    assert not folder.exists()
    assert any(record.levelno == logging.WARNING for record in caplog.records)
