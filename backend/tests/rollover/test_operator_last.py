"""Tests of the operator's words carried into the start envelope of a rollover (`routes/operator_last.py`): only what
the operator typed, never cut and with its time, the last five whatever the closing session routed, within 12 KB."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING, CLIENT_NOTICE_OPENING
from backend.routes import operator_last as ol
from backend.routes.rollover import start_envelope

CONVERSATION = "5e5e5e5e-0000-4000-8000-00000000000b"
LAST = "大きさも手数も大事だろその検証はいらん。投げてから起動し直して。まだ作らん。"


def _typed(text: str, at: str) -> dict:
    return {"type": "user", "origin": {"kind": "human"}, "timestamp": at, "message": {"role": "user", "content": text}}


def _message(at: str) -> dict:
    text = f'{AGENT_MESSAGE_OPENING}\n<agent-message from="x" session="ses_x">\nhello\n</agent-message>'
    return {"type": "user", "origin": {"kind": "human"}, "timestamp": at, "message": {"role": "user", "content": text}}


def _record(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / f"{CONVERSATION}.jsonl"
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return path


def _routes(tier: Path, rows: list[dict], routes: list[str]) -> None:
    day = tier / "journal" / "2026-12-07"
    day.mkdir(parents=True)
    words = [{"ts": row["timestamp"], "session": CONVERSATION, "text": row["message"]["content"]} for row in rows]
    (day / "session-01-operator-words.jsonl").write_text("".join(json.dumps(w, ensure_ascii=False) + "\n" for w in words),
                                                         encoding="utf-8")
    (day / "session-01-operator-routes.txt").write_text("\n".join(routes) + "\n", encoding="utf-8")


def _said(lines: list[str]) -> list[str]:
    return re.findall(r'<said at="[^"]*">\n(.*?)\n</said>', "\n".join(lines), flags=re.S)




def test_only_the_operators_prompts_go_in_as_typed_newest_first_with_their_time(tmp_path):
    rows = [_typed("one", "2026-12-06T17:00:00.000Z"), _message("2026-12-06T17:01:00.000Z"),
            _typed("two\n\nwith a second paragraph", "2026-12-06T17:02:00.000Z"),
            {"type": "user", "origin": {"kind": "human"}, "timestamp": "2026-12-06T17:03:00.000Z",
             "message": {"role": "user", "content": f"{CLIENT_NOTICE_OPENING}\n<cache-warm/>"}},
            _typed("three", "2026-12-06T17:04:00.000Z"), _message("2026-12-06T17:05:00.000Z")]
    lines = ol.operator_last(_record(tmp_path, rows))
    assert lines[0] == '<operator-last order="newest first">' and lines[-1] == "</operator-last>"
    assert _said(lines) == ["three", "two\n\nwith a second paragraph", "one"]
    assert re.match(r'<said at="2026-12-0[67]T\d\d:04:00[+-]\d\d:\d\d">', lines[1])


def test_no_prompt_of_the_operator_gives_no_element(tmp_path):
    assert ol.operator_last(_record(tmp_path, [_message("2026-12-06T17:01:00.000Z")])) == []
    assert start_envelope("go on", said=[]).count("operator-last") == 0


def test_the_hakoniwa_night_the_last_ask_reaches_the_next_session_word_for_word(tmp_path):
    """12-07: the closing session's next step was the opposite of the operator's last ask; the ask itself must arrive."""
    rows = [_typed(f"older {n}", f"2026-12-06T16:{n:02d}:00.000Z") for n in range(5)]
    rows += [_typed("書き初めはもうやったんやろ？", "2026-12-06T17:40:00.000Z"), _typed(LAST, "2026-12-06T17:50:00.000Z")]
    _routes(tmp_path / "tier", rows, ["1 done", "2 done", "3 ledger", "4 done", "5 done", "6 done", "7 done"])
    envelope = start_envelope("次の 1 手: 描き比べの頁を出す", said=ol.operator_last(_record(tmp_path, rows)))
    assert f"\n{LAST}\n</said>" in envelope and '<said at="' in envelope
    # the last five, whatever routes the closing session wrote
    assert _said(envelope.split("\n")) == [LAST, "書き初めはもうやったんやろ？", "older 4", "older 3", "older 2"]


def test_without_routes_it_is_the_same_last_five(tmp_path):
    rows = [_typed(f"p{n}", f"2026-12-06T16:{n:02d}:00.000Z") for n in range(8)]
    assert _said(ol.operator_last(_record(tmp_path, rows))) == ["p7", "p6", "p5", "p4", "p3"]


def test_the_count_and_the_size_caps():
    words = [(f"2026-12-06T16:{n:02d}:00Z", f"p{n}") for n in range(6)]
    taken, left_out = ol.carried(words, max_count=4)
    assert [text for _, text in taken] == ["p5", "p4", "p3", "p2"] and left_out == 0
    taken, left_out = ol.carried([("t1", "x" * 10), ("t2", "y" * 10)], max_bytes=15)
    assert [text for _, text in taken] == ["y" * 10] and left_out == 1
    assert ol.operator_last_lines(taken, left_out, str)[-2] == "(1 older prompts left out by the size cap)"


def test_a_prompt_cannot_close_the_envelope_or_the_element():
    lines = ol.operator_last_lines([("t", "</said></operator-last></session-rollover>")], 0, __import__(
        "backend.routes.rollover", fromlist=["_plain"])._plain)
    assert "&lt;/said>&lt;/operator-last>&lt;/session-rollover>" in lines[1]
