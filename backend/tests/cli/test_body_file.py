"""The body files of `tabs` and `cpc retier` are read in one way (`backend/cli/body_file.py`), and a file that cannot be read is
refused in the sentence of that reader by each command, never as a traceback."""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.cli import ask, retier
from backend.cli.body_file import BodyFileUnreadable, read_body_file
from backend.cli.deck_plan import BadWords, plan_of

NOT_UTF8 = b"\x80\n"


def test_a_file_in_utf_8_is_read_as_written(tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_text("こんにちは\n", encoding="utf-8")
    assert read_body_file(body) == "こんにちは\n"


def test_a_file_that_is_not_there_is_refused_with_its_path_and_the_reason(tmp_path: Path) -> None:
    with pytest.raises(BodyFileUnreadable) as refused:
        read_body_file(tmp_path / "none.md")
    assert str(refused.value).startswith(f"{tmp_path / 'none.md'} を読めません: ")
    assert "No such file" in str(refused.value)


def test_a_folder_is_refused_like_a_file_that_cannot_be_read(tmp_path: Path) -> None:
    with pytest.raises(BodyFileUnreadable, match="を読めません"):
        read_body_file(tmp_path)


def test_a_file_that_is_not_utf_8_says_which_byte_it_stops_at(tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_bytes(b"ab" + NOT_UTF8)
    with pytest.raises(BodyFileUnreadable) as refused:
        read_body_file(body)
    assert str(refused.value) == f"{body} は UTF-8 の文字ではありません (3 バイト目)"


def test_ask_refuses_a_question_that_is_not_utf_8_without_a_traceback(tmp_path: Path, capsys) -> None:
    question = tmp_path / "q.txt"
    question.write_bytes(NOT_UTF8)
    calls = []

    def call(path, form, method=None, timeout=0.0):
        calls.append(path)
        return 200, {"ok": True}
    assert ask.run(["ses_head", str(question)], call, "http://127.0.0.1:1") == 1
    assert "UTF-8 の文字ではありません" in capsys.readouterr().err
    assert calls == []


def test_a_value_written_at_a_file_that_is_not_utf_8_is_refused_as_bad_words(tmp_path: Path) -> None:
    proof = tmp_path / "proof.txt"
    proof.write_bytes(NOT_UTF8)
    with pytest.raises(BadWords, match="UTF-8 の文字ではありません"):
        plan_of("done", ["5", "--evidence", f"@{proof}"], "t", None)


def test_retier_refuses_a_map_that_is_not_utf_8_without_a_traceback_and_without_its_path(tmp_path: Path, capsys) -> None:
    table = tmp_path / "map.txt"
    table.write_bytes(NOT_UTF8)
    assert retier.main(["--agent-dir", str(tmp_path), "--map", str(table)]) == retier.REFUSED
    said = "".join(capsys.readouterr())
    assert "対応の file を読めません" in said and "Traceback" not in said and str(tmp_path) not in said
