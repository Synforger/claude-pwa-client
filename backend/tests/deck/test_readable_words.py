"""The words the operator cannot read: four kinds a tab writes into a question or a proposal as if the operator knew them (the number of a row, the hash of a
commit, the number of a stocktaking, the name of a slip), each told from the things that look like it and are fine (a day, a time, a version, a port)."""
from __future__ import annotations

import pytest

from backend.deck.rules.readable_words import unreadable_problems, unreadable_words


@pytest.mark.parametrize("text, found", [
    ("personal#87 の付け替え", ["personal#87"]),
    ("company#12 を見る", ["company#12"]),
    ("票personal#87を", ["personal#87"]),
    ("行 #325 は済", ["#325"]),
    ("(#712)", ["#712"]),
    ("hash 89af0a9 を戻す", ["89af0a9"]),
    ("89af0a9の後", ["89af0a9"]),
    ("full 8e6a28a9d95037f5a1b2c3d4e5f60718293a4b5c here", ["8e6a28a9d95037f5a1b2c3d4e5f60718293a4b5c"]),
    ("棚卸し P3-76・P4-191", ["P3-76", "P4-191"]),
    ("票 company-261212-28 と home-261207-23です", ["company-261212-28", "home-261207-23"]),
    ("personal#87 and personal#87 again", ["personal#87"]),
])
def test_the_four_kinds_of_word_are_found_each_once_in_the_order_they_stand(text: str, found: list[str]) -> None:
    assert unreadable_words(text) == found


@pytest.mark.parametrize("text", [
    "12-20 に答えた",
    "2026-12-21 10:30 まで",
    "v1.12.0 を入れる",
    "port 8765 と 8775",
    "20261221 の 8 桁",
    "1234567 円",
    "defaced という語",
    "abcdef の 6 字",
    "## 見出し",
    "a#b",
    "P3 と 76",
    "company-26 の話",
    "",
])
def test_a_day_a_time_a_version_a_port_and_other_words_that_only_look_like_one_are_not_found(text: str) -> None:
    assert unreadable_words(text) == []


def test_none_has_no_word() -> None:
    assert unreadable_words(None) == []


def test_a_refusal_names_the_field_and_the_words_found_in_it_and_leaves_the_fields_that_are_fine() -> None:
    texts = {"question": "personal#87 の付け替えを打つか", "since_last": "12-20 に答えた", "outcomes": ["打つ: 89af0a9 が入る", "待つ: 何も起きない", "P3-76 の話"],
             "now_state": None}
    assert unreadable_problems(texts) == ["unreadable_words:question:personal#87", "unreadable_words:outcomes:89af0a9,P3-76"]
