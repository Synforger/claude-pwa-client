"""Whether the words of a write can be written down: the place of a lone surrogate, and none for any other text."""
from __future__ import annotations

from backend.deck.rules.writable_text import around, lone_surrogate_at


def test_a_text_of_ordinary_characters_has_no_break_even_with_a_section_mark_and_an_emoji():
    assert lone_surrogate_at("起動の hook § 6.16 (全部) 😀") is None
    assert lone_surrogate_at("") is None


def test_the_first_lone_surrogate_is_found_by_its_place_in_characters():
    assert lone_surrogate_at("ab\udcc2\udca7c") == 2
    assert lone_surrogate_at("\ud83d") == 0


def test_the_characters_near_a_break_are_written_so_that_the_break_can_be_seen():
    assert "\\udcc2" in around("あい\udcc2う", 2)
