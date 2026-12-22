"""The declaration of a book kept on the other machine (`<name> peer:<machine> <place> -`): it is read into `remote` and never into `books`, so no
mouth that opens a book's file meets it, and a line that would put a book inside a boundary on the other machine is refused. Uses only a temporary folder."""
from __future__ import annotations

from pathlib import Path

from backend.deck.book_declaration import RemoteBook
from backend.deck.rules.book_declarations import parse_declarations
from backend.deck.store.book_declarations import read_declarations

HOME = Path("/home/someone")


def test_a_peer_line_is_a_remote_book_and_not_a_book() -> None:
    read = parse_declarations([("books.txt", "personal peer:home ~/platform/state/deck -\nwork /db/work.sqlite /work company\n")], HOME)
    assert read.problems == ()
    assert [book.name for book in read.books] == ["work"]
    assert read.remote == (RemoteBook("personal", "home", HOME / "platform" / "state" / "deck"),)
    assert read.find("personal") is None
    assert read.find_remote("personal") == read.remote[0]
    assert read.remote[0].kind == "personal"


def test_a_peer_book_inside_a_boundary_is_refused() -> None:
    read = parse_declarations([("books.txt", "work peer:home /work company\n")], HOME)
    assert read.remote == () and read.books == ()
    assert read.problems == ("books.txt:1: peer_book_has_boundary:work",)


def test_a_peer_line_without_a_machine_is_refused() -> None:
    read = parse_declarations([("books.txt", "personal peer: /deck -\n")], HOME)
    assert read.problems == ("books.txt:1: invalid_peer_machine:personal",)


def test_a_name_kept_here_and_on_the_other_machine_is_a_duplicate() -> None:
    read = parse_declarations([("a.txt", "personal /db/p.sqlite /deck -\n"), ("b.txt", "personal peer:home /deck -\n")], HOME)
    assert [book.name for book in read.books] == ["personal"] and read.remote == ()
    assert read.problems == ("b.txt:1: duplicate_book:personal",)


def test_the_folder_read_keeps_the_remote_books(tmp_path: Path) -> None:
    (tmp_path / "personal.txt").write_text("personal peer:home /deck -\n", encoding="utf-8")
    read = read_declarations(tmp_path, home=HOME)
    assert read.books == () and read.remote == (RemoteBook("personal", "home", Path("/deck")),)
