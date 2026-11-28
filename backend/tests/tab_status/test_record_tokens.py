"""`backend/tab_status/record_tokens.py`: each answer's tokens once, reading only what is new."""
from __future__ import annotations

from backend.tab_status.record_tokens import answer_tokens
from backend.tests.tab_status.samples import answer_row, write_rows


def test_the_four_counts_of_an_answer_are_added_and_the_rows_of_one_answer_count_once(tmp_path):
    record = write_rows(tmp_path / "r.jsonl",
                        answer_row("a", 1.0, input_tokens=1, cache_creation_input_tokens=20,
                                   cache_read_input_tokens=300, output_tokens=4),
                        answer_row("a", 2.0, input_tokens=1, cache_creation_input_tokens=20,
                                   cache_read_input_tokens=300, output_tokens=4000),
                        answer_row("b", 3.0, output_tokens=7))
    assert answer_tokens(record) == {"a": 4321, "b": 7}


def test_rows_that_are_no_answer_or_cannot_be_read_count_nothing(tmp_path):
    record = write_rows(tmp_path / "r.jsonl",
                        {"type": "user", "toolUseResult": {"usage": {"output_tokens": 9}}},
                        {"type": "assistant", "message": {"id": "none", "usage": None}},
                        tail='{"usage" broken\n')
    assert answer_tokens(record) == {}


def test_a_row_still_being_written_is_read_once_it_is_whole(tmp_path):
    record = write_rows(tmp_path / "r.jsonl", answer_row("a", 1.0, output_tokens=1),
                        tail='{"type": "assistant", "message": {"id": "b", ')
    assert answer_tokens(record) == {"a": 1}
    with record.open("a", encoding="utf-8") as file:
        file.write('"usage": {"output_tokens": 2}}}\n')
    assert answer_tokens(record) == {"a": 1, "b": 2}


def test_a_record_that_became_shorter_is_read_from_its_start(tmp_path):
    record = write_rows(tmp_path / "r.jsonl", answer_row("a", 1.0, output_tokens=1), answer_row("b", 2.0, output_tokens=2))
    assert answer_tokens(record) == {"a": 1, "b": 2}
    record.unlink()
    write_rows(record, answer_row("c", 3.0, output_tokens=3))
    assert answer_tokens(record) == {"c": 3}
