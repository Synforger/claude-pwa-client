"""JSONL ファイル tail の低レベルプリミティブ。

SSE 配信 (`jsonl_routes._jsonl_sse`) と push 監視 (`monitor_all_sessions_loop`)
が共有する純粋関数群。 backend mem state には触らず、 path + offset → 行リスト
の関数だけを持つ。
"""
from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

# rows_backward が 1 回に遡って読む量。
BACKWARD_STEP_BYTES = 64 * 1024


def split_jsonl_text(text: str) -> list[str]:
    r"""JSONL のテキストを行に割る (= 区切りは改行 1 種だけ)。

    `str.splitlines()` を使ってはいけない。 あれは Unicode の行区切り 8 種でも割る。
    このうち JSON が必ずエスケープする制御文字 5 種 (= \v \f \x1c \x1d \x1e) は本文に
    生で載らないが、 **U+2028 / U+2029 / U+0085 の 3 種はエスケープされず生の 1 文字で
    載る** (= claude は会話ログを ensure_ascii=False で書くので、 貼り付け由来のこれらが
    そのままファイルに入る)。 その行を splitlines で割ると両断されて両方 JSON として
    壊れ、 行ごと捨てられる。

    実障害 (= 2026-09-08): 親 12MB の会話を fork したら鎖 269 行のうち 17 行しか
    引き継がれなかった。 落ちた 1 行がちょうど指示発話で、 分岐先には「指示だけが無い
    作業の続き」 が渡っていた。

    tail 経路 (= read_complete_lines) は byte 単位で `b"\n"` に割るので元から無事。
    ファイルを丸ごと読む経路はこの関数を通す。
    """
    return text.split("\n")


def parse_jsonl_timestamp(ts: str | None) -> float | None:
    """JSONL 行の `timestamp` (= ISO 8601 "Z" 終端) を unix epoch に変換。"""
    if not ts or not isinstance(ts, str):
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return None


def read_complete_lines_with_pos(path: Path, pos: int) -> tuple[list[tuple[str, int]], int]:
    """pos (= バイト位置) から読み、 改行で終わる完全な行を「その行を読み終えた byte 位置」
    とペアで返す。

    書き込み途中の不完全行 (= 末尾が \\n でない) は次回に持ち越すため、 pos は最後の
    完全行の直後までしか進めない。 per-line pos は SSE の id 行 (= client 側 offset の
    前進) に使う。 byte 単位で分割してから decode するので、 マルチバイト文字を跨いでも
    pos がずれない。 返り値 ([(行, 行末 byte 位置)], 新 pos)。
    """
    try:
        with open(path, "rb") as f:
            f.seek(pos)
            data = f.read()
    except OSError:
        return [], pos
    if not data:
        return [], pos
    last_nl = data.rfind(b"\n")
    if last_nl == -1:
        # 完全行がまだ無い (= 書き込み途中)
        return [], pos
    complete = data[: last_nl + 1]
    new_pos = pos + len(complete)
    out: list[tuple[str, int]] = []
    cursor = pos
    for raw in complete.split(b"\n")[:-1]:  # 末尾要素は空 (= 終端 \n の右側)
        cursor += len(raw) + 1  # +1 = 改行分
        if raw:
            out.append((raw.decode("utf-8", errors="replace"), cursor))
    return out, new_pos


def read_complete_lines(path: Path, pos: int) -> tuple[list[str], int]:
    """pos (= バイト位置) から読み、 改行で終わる完全な行だけ返す (= pos なし版 wrapper)。

    実装は read_complete_lines_with_pos に委譲 (= 分割ロジックの二重実装を作らない)。
    返り値 (完全行のリスト, 新 pos)。
    """
    pairs, new_pos = read_complete_lines_with_pos(path, pos)
    return [ln for ln, _ in pairs], new_pos


def read_tail_with_pos(path: Path, pos: int) -> tuple[list[tuple[str, int]], int, str]:
    """path を pos から tail する共通プリミティブ (= per-line pos 付き、 monitor が使う)。

    返り値 (lines_with_pos, new_pos, status):
      - "ok"        : 新規完全行あり (lines / new_pos が進む)
      - "nochange"  : 新着なし (new_pos == pos)
      - "truncated" : size < pos (= rotate / truncate。 new_pos = 現 size)
      - "error"     : stat 失敗 (= ファイル消失等)
    truncate 後にどこから読み直すかは呼び側の方針 (= SSE は先頭再生、 monitor は末尾再同期)。
    """
    try:
        size = path.stat().st_size
    except OSError:
        return [], pos, "error"
    if size < pos:
        return [], size, "truncated"
    if size <= pos:
        return [], pos, "nochange"
    lines_with_pos, new_pos = read_complete_lines_with_pos(path, pos)
    return lines_with_pos, new_pos, "ok"


def read_tail(path: Path, pos: int) -> tuple[list[str], int, str]:
    """read_tail_with_pos の pos なし版 wrapper (= 既存 consumer 互換)。"""
    lines_with_pos, new_pos, status = read_tail_with_pos(path, pos)
    return [ln for ln, _ in lines_with_pos], new_pos, status


def rows_backward(path: Path, end: int | None = None) -> Iterator[tuple[str, int, int]]:
    """end (= バイト位置。 省くと file の末尾) までに終わる完全な行を、 新しい方から (行, 行頭の位置, 行末の位置) で返す。

    末尾から固定の塊ずつ遡って読むので、 file の全体は読まない (= 呼び手が止めた所より手前は読まない)。 改行で
    終わっていない行 (= 書き込み途中、 または end が行の途中) は返さない。 読めない file は何も返さない。
    """
    try:
        size = path.stat().st_size
        handle = path.open("rb")
    except OSError:
        return
    with handle:
        pos = size if end is None else max(0, min(end, size))
        held = b""       # pos から、 まだ返していない一番古い行の改行まで
        trimmed = False  # 末尾の書きかけを捨てたか (= held が改行で終わる)
        while pos > 0:
            step = min(BACKWARD_STEP_BYTES, pos)
            pos -= step
            handle.seek(pos)
            data = handle.read(step) + held
            if not trimmed:
                last_newline = data.rfind(b"\n")
                if last_newline == -1:
                    continue
                data = data[: last_newline + 1]
                trimmed = True
            stop = len(data)  # 次に返す行の改行の直後
            while True:
                head = data.rfind(b"\n", 0, stop - 1) + 1
                if head == 0:
                    break  # この行の頭は、 まだ読んでいない手前かもしれない
                yield data[head: stop - 1].decode("utf-8", errors="replace"), pos + head, pos + stop
                stop = head
            held = data[:stop]
        if held:
            yield held[:-1].decode("utf-8", errors="replace"), 0, len(held)


def rows_forward(path: Path) -> Iterator[tuple[str, int]]:
    """path の完全な行を古い方から (行, 行末の位置) で返す。 呼び手が止めた所より先は読まない。"""
    try:
        with path.open("rb") as handle:
            pos = 0
            for raw in handle:
                if not raw.endswith(b"\n"):
                    return
                pos += len(raw)
                yield raw[:-1].decode("utf-8", errors="replace"), pos
    except OSError:
        return
