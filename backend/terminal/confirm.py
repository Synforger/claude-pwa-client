"""送信本文 (= text / slash command) が tmux 経由で claude に届いたかを JSONL から確認する。

`pty_routes` の endpoint (= /pty/{sid}/send, /send-with-files) から呼ばれる。 旧実装は
pty_routes.py に同居していたが、 純粋な「JSONL カウント + wait」 の責務なので分離した。

挙動:
    1. 送信直前に jsonl_path の現在 file size (= initial_pos) を取る
    2. tmux send-keys が成功したら _confirm_after_send を呼ぶ
    3. initial_pos から差分行だけ tail (= read_complete_lines) で読み、 該当 user 行が +1 されるか
       を 4s 監視 → 結果を confirmed として返すだけ (= 観測専用)
    4. slash command は、 待つ間にタブの記録が別の file に替わったら、 新しい file を頭から数える
       (= `/clear` は新しい会話を開き、 その `<command-name>` 行は新しい記録の方に書かれる)

救済 Enter は退役 (= 2026-07-05): 生 PTY 直 write 時代の paste/Enter 競合対策だったが、
control mode + send-keys -H 移行後の実発生が確認できず、 一方で /model 等の picker を
開く slash command で「JSONL 確認 timeout → 救済 Enter → picker の現選択を誤確定」 の
実害が出た。 取りこぼしが再発したらこの header に発生条件を記録して対策を設計し直す。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from backend._internal.stop_signal import BackendStopping, until_stop
from backend.jsonl.jsonl_predicates import (
    INTERRUPT_USER_RE, blocks_text, is_meta, is_sidechain, message_body, message_tag, unwrap_pasted,
)
from backend.jsonl.jsonl_predicates import is_user_prompt as _is_user_prompt_pred
from backend.jsonl.jsonl_tail import read_complete_lines
from backend.terminal.runner import jsonl_path_for_session

logger = logging.getLogger(__name__)

# 送達確認の監視窓。 これを過ぎても confirmed=False は送達失敗と限らない
# (= picker 等の対話 UI や turn 実行中の queue 送信では確認行が書かれない)。
CONFIRM_TIMEOUT_SEC: float = 4.0

# How much of a typed text a queued prompt has to begin with to count as that text (= whitespace folded).
TAKEN_HEAD_CHARS = 30

# slash command (= /deep-research, /clear 等) を素プロンプトと区別して数える。
# `_count_user_prompts` が harness XML として除外する `<command-name>` 行をこちらで拾う。
_COMMAND_NAME_RE = re.compile(r"^\s*<command-name\b")


def _count_in_lines(lines, predicate) -> int:
    """JSONL string lines のうち predicate(parsed_dict) が True のものを数える。
    user 行で sidechain / meta は最初に除外する (= 全 counter 共通)。"""
    count = 0
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            d = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            continue
        if d.get("type") != "user" or d.get("isSidechain") or d.get("isMeta"):
            continue
        if predicate(d):
            count += 1
    return count


def _is_plain_user_prompt(d: dict) -> bool:
    """素プロンプト (= 実ユーザ発言): harness XML / interrupt marker / 空文字 を除外。

    W1-C 引継: 旧版は events.HARNESS_XML_RE / INTERRUPT_USER_RE を直 import して独自実装
    していたが、 session_status.is_user_prompt と判定がズレる潜在 race があった
    (= backend-F-05)。 真値は predicates.is_user_prompt に集約済みなのでそこに委譲する。
    `_count_in_lines` が事前に type=="user" / sidechain / meta を弾いてるが、 predicates
    も同じ gate を持つので redundant でも安全。
    """
    return _is_user_prompt_pred(d)


def _is_command_line(d: dict) -> bool:
    """slash command の harness XML `<command-name>` 行。"""
    c = (d.get("message") or {}).get("content")
    return isinstance(c, str) and bool(_COMMAND_NAME_RE.match(c.strip()))


def _count_user_prompts(path, from_pos: int = 0) -> tuple[int, int]:
    """from_pos 以降の JSONL を読んで素プロンプト件数と次回 from_pos を返す。

    旧 signature (path のみ) は file 全体を毎回読み直していたが、 wait ループ (= 50 回 poll)
    で大型 JSONL を read し直すコストが増える。 from_pos 起点で `read_complete_lines` を使う
    ことで初回以降は新規行だけ走査する。 初回呼び出しは from_pos=0 で従来通り (= 全読み)。"""
    if not path:
        return (0, 0)
    try:
        lines, end_pos = read_complete_lines(path, from_pos)
    except OSError:
        return (0, from_pos)
    return (_count_in_lines(lines, _is_plain_user_prompt), end_pos)


def _count_command_lines(path, from_pos: int = 0) -> tuple[int, int]:
    """from_pos 以降の `<command-name>` user 行件数と次回 from_pos を返す (slash 確認用)。"""
    if not path:
        return (0, 0)
    try:
        lines, end_pos = read_complete_lines(path, from_pos)
    except OSError:
        return (0, from_pos)
    return (_count_in_lines(lines, _is_command_line), end_pos)


def _is_interrupt_line(d: dict) -> bool:
    """claude が turn を止めた時に書く中断の印の行か (= `[Request interrupted by user]` とその `for tool use`)。"""
    content = (d.get("message") or {}).get("content")
    if isinstance(content, str):
        return bool(INTERRUPT_USER_RE.match(content))
    if isinstance(content, list):
        return any(isinstance(b, dict) and b.get("type") == "text" and INTERRUPT_USER_RE.match(b.get("text") or "")
                   for b in content)
    return False


def _count_interrupts(path, from_pos: int = 0) -> tuple[int, int]:
    """from_pos 以降に書かれた中断の印の行の数と、 読み終えた位置。"""
    try:
        lines, end_pos = read_complete_lines(path, from_pos)
    except OSError:
        return (0, from_pos)
    return (_count_in_lines(lines, _is_interrupt_line), end_pos)


async def _wait_count_added(counter, path, initial_pos: int, timeout: float, *,
                            follow: Callable[[], Path | None] | None = None) -> bool:
    """counter(path, pos) -> (new_count, new_pos) が new_count > 0 を返すまで wait。

    initial_pos = 呼出時点のファイルサイズ (= initial_count 取得済の境界)。 以降は new_pos を
    引き継いで差分だけ読む (= 全読みなし)。 `follow` は今のタブの記録を返す関数で、 それが `path` と
    別の file になったら、 以降はその file を頭から数える。"""
    poll = 0.1
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    pos = initial_pos
    while loop.time() < deadline:
        current = follow() if follow is not None else None
        if current is not None and current != path:
            path, pos = current, 0
        n, pos = counter(path, pos)
        if n > 0:
            return True
        await asyncio.sleep(poll)
    n, _ = counter(path, pos)
    return n > 0


def _flat(text: str) -> str:
    return " ".join(unwrap_pasted(text).split())


def _is_queued_text(d: dict, head: str) -> bool:
    """A row saying Claude put a prompt that begins with `head` in its queue. Text typed while Claude answers is queued
    and read at the turn's next break; it gets no row of a person's prompt, but this row is written as it is queued."""
    return (d.get("type") == "queue-operation" and d.get("operation") == "enqueue"
            and isinstance(d.get("content"), str) and _flat(d["content"]).startswith(head))


def _is_text_row(d: dict, head: str) -> bool:
    """A row of a prompt, of any kind, that begins with `head`."""
    return (d.get("type") == "user" and not is_sidechain(d) and not is_meta(d)
            and _flat(blocks_text((d.get("message") or {}).get("content"))).startswith(head))


def _text_row_counter(text: str):
    """A counter of the rows that are `text` itself: a prompt row that begins with it, or the queueing of it."""
    head = _flat(text)[:TAKEN_HEAD_CHARS]

    def count(path, from_pos: int = 0) -> tuple[int, int]:
        if path is None or not head:
            return (0, from_pos)
        try:
            lines, end_pos = read_complete_lines(path, from_pos)
        except OSError:
            return (0, from_pos)
        found = 0
        for raw in lines:
            try:
                d = json.loads(raw)
            except (json.JSONDecodeError, ValueError):
                continue
            found += isinstance(d, dict) and (_is_text_row(d, head) or _is_queued_text(d, head))
        return (found, end_pos)
    return count


def _row_time(d: dict) -> float | None:
    """When a row of the record was written (epoch seconds), None when it has no readable time."""
    stamp = d.get("timestamp")
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _body_head(text: str) -> str:
    """What tells a message from the others of its kind, whitespace folded: the tag line of its envelope (the sender, or
    the child a notice is about: `message_tag`) and the beginning of its words without the envelope (`message_body`).
    "" for a message with no words."""
    body = _flat(message_body(text))[:TAKEN_HEAD_CHARS]
    return f"{_flat(message_tag(text))} {body}" if body else ""


def _is_body_row(d: dict, head: str) -> bool:
    """A row of the record that is the message whose `_body_head` is `head`: a prompt row (not a sidechain's, not a
    harness's) or the queueing of one (`enqueue`, written when Claude was answering and reads it at the turn's next
    break)."""
    if d.get("type") == "user" and not is_sidechain(d) and not is_meta(d):
        return _body_head(blocks_text((d.get("message") or {}).get("content"))) == head
    return (d.get("type") == "queue-operation" and d.get("operation") == "enqueue"
            and isinstance(d.get("content"), str) and _body_head(d["content"]) == head)


def typed_body_row(path: Path, pos: int, at: float, text: str) -> bool:
    """Whether the record `path` holds, after `pos` and written at `at` or later, a row of a prompt (or the queueing of
    one) whose words, without the envelope, begin as those of `text`. The envelope is left out because its first line is
    the same in every message of a kind (a beginning of 30 characters of the whole text would not tell one from
    another). A row without a readable time is counted, since `pos` already says it is after the typing. Blocking."""
    head = _body_head(text)
    if not head:
        return False
    try:
        lines, _end = read_complete_lines(path, pos)
    except OSError:
        return False
    for raw in lines:
        try:
            d = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(d, dict) or ((written := _row_time(d)) is not None and written < at):
            continue
        if _is_body_row(d, head):
            return True
    return False


def _body_row_counter(text: str):
    """A counter of the rows that are the message `text` (`_is_body_row`): the rows of a person's prompt, or of other
    messages, do not count. A text with no words has no key and counts nothing."""
    head = _body_head(text)

    def count(path, from_pos: int = 0) -> tuple[int, int]:
        if path is None or not head:
            return (0, from_pos)
        try:
            lines, end_pos = read_complete_lines(path, from_pos)
        except OSError:
            return (0, from_pos)
        found = 0
        for raw in lines:
            try:
                d = json.loads(raw)
            except (json.JSONDecodeError, ValueError):
                continue
            found += isinstance(d, dict) and _is_body_row(d, head)
        return (found, end_pos)
    return count


async def wait_body_row(path, initial_pos: int, timeout: float, text: str, *,
                        follow: Callable[[], Path | None] | None = None) -> bool:
    """Wait until the record shows the message `text` after `initial_pos`: a row of a prompt, or the row of its queueing,
    whose words (without the envelope) and tag line are those of `text`. Another message or a person's words typed at
    the same time do not count. True when one is written within `timeout` seconds. `path` may be None while the tab's
    record is not bound yet: `follow` (= the tab's record now) is then what is read, from its start."""
    return await _wait_count_added(_body_row_counter(text), path, initial_pos, timeout=timeout, follow=follow)


async def wait_text_row(path, initial_pos: int, timeout: float, text: str, *,
                        follow: Callable[[], Path | None]) -> bool:
    """Wait until the record holds a row of `text` itself, written after `initial_pos` of `path` (= None while the
    record is not bound; `follow` is then read from its start). It keys on the beginning of the whole text, where
    `wait_body_row` keys on the words without the envelope: a conversation started by an envelope holds the envelope's
    row before the text's."""
    return await _wait_count_added(_text_row_counter(text), path, initial_pos, timeout=timeout, follow=follow)


def _delivery_counter(text: str):
    """送信本文に応じた確認カウンタを返す。 slash command は `<command-name>` 行、
    素プロンプトは素の user 行で確認する。 返り値 (counter, is_slash)。"""
    is_slash = bool(text) and text.lstrip().startswith("/")
    return (_count_command_lines if is_slash else _count_user_prompts), is_slash


async def _confirm_after_send(session_id, text, jsonl_path, initial_pos, is_slash) -> dict:
    """送信直後の到達確認 (= text 経路 / 添付経路 共通、 観測専用)。

    initial_pos = 送信直前のファイルサイズ。 そこから新規 user 行 (slash なら
    `<command-name>`、 そうでなければ素プロンプト) が出るかを 4s 監視して confirmed を
    返す。 confirmed=False でも送達失敗とは限らない (= picker 等の対話 UI が開いてる間
    は command 完了行が書かれない)。 介入 (= 再送 / 救済キー) はしない。
    """
    counter = _count_command_lines if is_slash else _count_user_prompts
    follow = (lambda: jsonl_path_for_session(session_id)) if is_slash else None
    try:
        if await until_stop(_wait_count_added(
            counter, jsonl_path, initial_pos, timeout=CONFIRM_TIMEOUT_SEC, follow=follow
        )):
            return {"ok": True, "confirmed": True}
    except BackendStopping:
        # The text was typed with its Enter before this wait began: a backend that stops cannot watch the record on,
        # which is the answer of a wait that ran out (= observation only).
        logger.info("pty_send: the backend is stopping; not waiting to confirm sid=%s text_len=%d", session_id,
                    len(text or ""))
        return {"ok": True, "confirmed": False}
    logger.info(
        "pty_send: not confirmed within %.0fs (interactive UI or slow turn; "
        "no intervention): sid=%s text_len=%d slash=%s",
        CONFIRM_TIMEOUT_SEC, session_id, len(text or ""), is_slash,
    )
    return {"ok": True, "confirmed": False}
