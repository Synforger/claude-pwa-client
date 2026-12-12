"""The book a tab uses when it names none: the book of the deepest boundary whose place holds the folder the tab works in, and
`personal` for a tab that works in none."""
from __future__ import annotations

from pathlib import Path

from backend.deck.book_declaration import BookDeclaration, BookDeclarations
from backend.deck.rules.default_book import default_book

ROOT = Path("/firm")
DECLARED = BookDeclarations((
    BookDeclaration("personal", Path("/state/personal.sqlite"), Path("/state"), None),
    BookDeclaration("company", ROOT / "company.sqlite", ROOT, "company"),
    BookDeclaration("hub", ROOT / "hub.sqlite", ROOT / "_hub", "hub"),
))


def test_a_tab_that_works_in_no_boundary_uses_personal() -> None:
    assert default_book(DECLARED, Path("/agents/agent_a/tiers/AP")) == "personal"
    assert default_book(BookDeclarations(), Path("/anywhere")) == "personal"


def test_a_tab_uses_the_book_of_the_deepest_boundary_that_holds_its_folder() -> None:
    assert default_book(DECLARED, ROOT / "tiers" / "team") == "company"
    assert default_book(DECLARED, ROOT / "_hub" / "tiers" / "summary") == "hub"
    assert default_book(DECLARED, ROOT) == "company"


def test_the_place_of_a_book_with_no_boundary_does_not_make_it_the_default() -> None:
    assert default_book(DECLARED, Path("/state/anything")) == "personal"
