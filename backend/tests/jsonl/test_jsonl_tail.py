"""backend/jsonl/jsonl_tail.py の unit test (= 記録の file を行に割って読む部品、 F-41)。"""
import json

from backend.jsonl import jsonl_tail as jt


def _write_lines(p, n, prefix="L"):
    p.write_bytes(b"".join(f"{prefix}{i}\n".encode() for i in range(n)))


# --- rows_backward / rows_forward (= 呼び手が止めた所までしか読まない) ---

def test_rows_backward_gives_the_newest_first_with_byte_positions(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_bytes("a\nあい\nbb\n".encode())
    assert list(jt.rows_backward(p)) == [("bb", 9, 12), ("あい", 2, 9), ("a", 0, 2)]


def test_rows_backward_stops_at_the_end_asked_for(tmp_path):
    """end が行の途中なら、 その行は返さない。 end が行末ちょうどなら返す。"""
    p = tmp_path / "a.jsonl"
    p.write_bytes(b"a\nbb\nccc\n")
    assert [row for row, _start, _end in jt.rows_backward(p, 5)] == ["bb", "a"]
    assert [row for row, _start, _end in jt.rows_backward(p, 4)] == ["a"]
    assert list(jt.rows_backward(p, 0)) == []


def test_rows_backward_holds_back_the_row_being_written(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_bytes(b"a\nhalf")
    assert list(jt.rows_backward(p)) == [("a", 0, 2)]
    p.write_bytes(b"half")
    assert list(jt.rows_backward(p)) == []


def test_rows_backward_joins_rows_longer_than_one_step(tmp_path, monkeypatch):
    monkeypatch.setattr(jt, "BACKWARD_STEP_BYTES", 8)
    p = tmp_path / "a.jsonl"
    rows = ["first", "x" * 30, "", "last" * 5]
    p.write_bytes("".join(row + "\n" for row in rows).encode())
    read = list(jt.rows_backward(p))
    assert [row for row, _start, _end in read] == rows[::-1]
    data = p.read_bytes()
    assert all(data[start:end] == (row + "\n").encode() for row, start, end in read)


def test_rows_forward_gives_the_oldest_first_and_holds_back_the_row_being_written(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_bytes(b"a\nbb\nhalf")
    assert list(jt.rows_forward(p)) == [("a", 2), ("bb", 5)]


def test_rows_of_a_missing_file_are_none(tmp_path):
    assert list(jt.rows_backward(tmp_path / "nope.jsonl")) == []
    assert list(jt.rows_forward(tmp_path / "nope.jsonl")) == []


# --- read_complete_lines_with_pos (= per-line byte pos、 SSE id 前進の土台) ---

def test_with_pos_returns_per_line_end_positions(tmp_path):
    """各行の pos は「その行 (+ 改行) を読み終えた byte 位置」。 最終行の pos == new_pos。"""
    p = tmp_path / "a.jsonl"
    p.write_bytes(b'{"a":1}\n{"bb":2}\n')
    pairs, new_pos = jt.read_complete_lines_with_pos(p, 0)
    assert [ln for ln, _ in pairs] == ['{"a":1}', '{"bb":2}']
    assert pairs[0][1] == 8            # len('{"a":1}') + 1
    assert pairs[1][1] == 17           # 8 + len('{"bb":2}') + 1
    assert new_pos == 17
    assert pairs[-1][1] == new_pos


def test_with_pos_multibyte_utf8_positions_are_bytes(tmp_path):
    """pos は文字数でなく byte 数 (= マルチバイト日本語行でずれない)。"""
    p = tmp_path / "a.jsonl"
    line = '{"t":"日本語"}'.encode("utf-8")
    p.write_bytes(line + b"\n" + b'{"x":1}\n')
    pairs, new_pos = jt.read_complete_lines_with_pos(p, 0)
    assert pairs[0][1] == len(line) + 1
    assert new_pos == len(line) + 1 + 8


def test_with_pos_partial_trailing_line_not_consumed(tmp_path):
    """書き込み途中の不完全行は返らず pos も進まない (= read_complete_lines と同じ規約)。"""
    p = tmp_path / "a.jsonl"
    p.write_bytes(b'{"a":1}\n{"incomplete"')
    pairs, new_pos = jt.read_complete_lines_with_pos(p, 0)
    assert [ln for ln, _ in pairs] == ['{"a":1}']
    assert new_pos == 8


def test_with_pos_skips_blank_lines_but_advances_pos(tmp_path):
    """空行は行 list に入らないが、 後続行の pos は空行分も前進している。"""
    p = tmp_path / "a.jsonl"
    p.write_bytes(b"\n\n" + b'{"a":1}\n')
    pairs, new_pos = jt.read_complete_lines_with_pos(p, 0)
    assert [ln for ln, _ in pairs] == ['{"a":1}']
    assert pairs[0][1] == 10
    assert new_pos == 10


def test_plain_wrappers_delegate_to_with_pos(tmp_path):
    """read_complete_lines / read_tail は with_pos 版の薄い wrapper (= 二重実装しない)。"""
    p = tmp_path / "a.jsonl"
    p.write_bytes(b'{"a":1}\n{"b":2}\n')
    lines, new_pos = jt.read_complete_lines(p, 0)
    pairs, new_pos2 = jt.read_complete_lines_with_pos(p, 0)
    assert lines == [ln for ln, _ in pairs]
    assert new_pos == new_pos2
    tl, tp, ts = jt.read_tail(p, 0)
    twl, twp, tws = jt.read_tail_with_pos(p, 0)
    assert tl == [ln for ln, _ in twl]
    assert (tp, ts) == (twp, tws)


def test_split_jsonl_text_only_breaks_on_newline():
    r"""JSONL の行分割は改行 1 種だけ (= Unicode の行区切りでは割らない)。

    `str.splitlines()` は Unicode の行区切り 8 種でも割る。 このうち JSON が必ず
    エスケープする制御文字 5 種 (= \v \f \x1c \x1d \x1e) は本文に生で載らないが、
    **U+2028 / U+2029 / U+0085 の 3 種はエスケープされず生の 1 文字で載る**
    (= claude は会話ログを ensure_ascii=False で書く)。 その行を splitlines で割ると
    両断されて両方 JSON として壊れ、 行ごと捨てられる (= 2026-09-08 の fork 引き継ぎ
    欠落の真因)。
    """
    from backend.jsonl.jsonl_tail import split_jsonl_text
    # 本文に生で載る 3 種: splitlines は割る、 split_jsonl_text は割らない
    for cp in (0x2028, 0x2029, 0x0085):
        body = json.dumps({"text": "before" + chr(cp) + "after"}, ensure_ascii=False)
        assert chr(cp) in body, f"前提: U+{cp:04X} は JSON にエスケープされず生で載る"
        assert len(body.splitlines()) == 2, f"前提: splitlines は U+{cp:04X} で割る"
        assert split_jsonl_text(body) == [body]
    # JSON がエスケープする制御文字も、 万一素で来ても割らない (= 防御は広い側に倒す)
    for cp in (0x0b, 0x0c, 0x1c, 0x1d, 0x1e):
        raw = "before" + chr(cp) + "after"
        assert split_jsonl_text(raw) == [raw]


def test_split_jsonl_text_splits_plain_newlines():
    from backend.jsonl.jsonl_tail import split_jsonl_text
    assert split_jsonl_text("a\nb\n") == ["a", "b", ""]
