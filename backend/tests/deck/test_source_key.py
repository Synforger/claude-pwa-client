"""The key of a row of an outside list written as one text is cut at its first colon."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.source_key import split_source_key


def test_the_text_is_cut_at_the_first_colon_so_the_id_may_hold_colons() -> None:
    assert split_source_key("vikunja:42") == ("vikunja", "42")
    assert split_source_key("slack:C123:1700000000.000100") == ("slack", "C123:1700000000.000100")
    assert split_source_key("list:a:b:") == ("list", "a:b:")


def test_spaces_around_the_name_and_the_id_are_dropped() -> None:
    assert split_source_key(" list : 7 ") == ("list", "7")


@pytest.mark.parametrize("text", ["", "no-colon", ":42", "list:", " : ", "list:  "])
def test_a_text_without_a_colon_a_name_or_an_id_is_refused(text: str) -> None:
    with pytest.raises(Refused) as caught:
        split_source_key(text)
    assert caught.value.codes == ["source_key_invalid"]
