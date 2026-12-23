"""WebSocket endpoint for the PTY runner (= phase 1 PTY 経路、 旧 SDK 経路と共存)。

Wire protocol (= xterm.js に直接食わせる前提):
    Server → Client:
        - binary frame: PTY 子プロセスからの raw stdout バイト列。
          そのまま xterm.write() に渡すと ANSI 含めて render される。
          接続直後の最初の frame は pane の今の画面の写し (= connect_snapshot)。
        - text frame (JSON): {"type": "snapshot", "status": "none"} = 写しを撮れなかった
          (= client は TUI に再描画させる Ctrl-L を自分で送る)。
    Client → Server:
        - binary frame: user 入力 (= stdin に流すバイト列、 keystroke そのまま)。
        - text frame (JSON): control message。
            {"type": "resize", "rows": <int>, "cols": <int>}

接続契機:
    - 新規 session_id: claude プロセスを spawn して PtySession を作る
    - 既存 session_id (= 生存中): 既存セッションに再アタッチ、 切断中の出力は捨てて pane の今の画面の写しが最初に流れる
    - 既存 session_id (= exit 済): 新規 spawn し直し
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid as _uuid_mod
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Coroutine

from fastapi import APIRouter, Body, File, Form, Header, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from backend.terminal.chat_content import save_to_tmp
from backend._common import config as _config

from backend.terminal.runner import (
    PtySession,
    has_tmux_session,
    jsonl_path_for_session,
    pty_sessions,
    resize_pty,
    read_input_box,
    send_text_two_stage,
    spawn_pty_session,
    tmux_send_keys,
    wipe_input_line,
    write_pty,
)
from backend._common.state import is_read_aloud, sessions_meta, stream_states
from backend._common.tab_landing import note_landed
from backend._common.busy_mark import lower_busy_at_interrupt
from backend.permission_window import answer_words, window_answer, window_hold, window_state
from backend.permission_window.window_judgement import Action, Caller, INPUT_LOOKS_TO_RELEASE, WindowInTheWay
from backend.ide import operator_send

# 送信確認 (= JSONL カウント + wait + 救済再送) は pty_confirm に分離。
# session 解決 + spawn は pty_session_resolver に分離。 ここは endpoint と pump のみ持つ。
from backend.terminal.confirm import (
    _confirm_after_send,
    _count_command_lines,
    _count_in_lines,
    _count_interrupts,
    _count_user_prompts,
    _delivery_counter,
    _is_command_line,
    _is_plain_user_prompt,
    _wait_count_added,
)
from backend.terminal.connect_snapshot import send_connect_snapshot
from backend.terminal.first_message import hold_while_launching, launch_with_first_message
from backend.speech.speech import CONVERSATION, VOICE_VALUES, mark_voice_input, without_input_marks
from backend.terminal.input_ready import launching, wait_ready
from backend.terminal.pane_order import in_typing_order
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.send_dedup import send_dedup
from backend.terminal.session_resolver import (
    ensure_pty_session_for,
    move_before_reopening,
    uses_launcher,
    last_resumable_claude_sid as _last_resumable_claude_sid,
    resolve_agent_cfg as _resolve_agent_cfg,
    resolve_autoresume_fallback as _resolve_autoresume_fallback,
    resolve_launch_alias as _resolve_launch_alias,
    spawn_lock,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# 声の発話で turn を止めた後、 止まった印 (= 中断の行) が書かれるのを待つ上限 (= 秒)。 実測 (= Claude Code 2.1.299:
# ツールの実行中 0.25 秒、 文を書いている途中 0.22 秒) の 12 倍。 過ぎても本文は送る (= 発話を落とさない)。
VOICE_INTERRUPT_WAIT_SEC = 3.0
# Escape の後、 claude の受け方 (= 中断の行 / 入力欄へ戻す) を見に行く間隔
ESCAPE_POLL_SEC = 0.05
# 入力欄へ戻った文を見てから打ち始めるまでの猶予 (= 戻すのは実測 0.17〜0.19 秒で、 見えた後の描き残しを待つ)
ESCAPE_SETTLE_SEC = 0.1

# 停止ボタンの後の、 入力欄を消す task (= 走っている間は参照を持っておく。 試験はこれを待つ)
_stop_clears: dict[str, asyncio.Task] = {}
# 声の会話で、 話している途中に先に打った Escape を claude が受けた形 (= 話し終えた発話を送る時に使い、 捨てる)
_voice_escapes: dict[str, "_Escaped"] = {}
# When the operator last sent words that Claude Code queued in a turn, per tab (= wall-clock seconds, taken before the
# typing so that the row written for it is newer). Claude Code writes such words to the record only at the next end of
# a tool, so until then nothing but this says they are on their way (`rollover/operator_waiting.py`). In memory only.
_person_queued_at: dict[str, float] = {}


def _note_queue_on_unconfirmed(
    session_id: str, was_busy: bool, is_slash: bool, result: dict
) -> dict:
    """turn 実行中 (= was_busy) の送信が JSONL 確認できなかった (= confirmed:False) 場合、
    claude の message queue に積まれた未処理送信として StreamState.queued_sends を +1 する。
    これで直前 turn の END を見ても queue が残る間は busy=True が維持され、 「次の queue
    message を claude が取り込むまでの無言時間」 を推論中のまま繋げる。 was_busy=False の
    confirmed:False は picker 等の対話 UI or 送達失敗であって queue ではないので数えない。

    slash command (= is_slash) は除外する: /clear 等は claude の message queue に積まれる
    本文送信ではなく TUI コマンドで、 素ユーザ発話 (START) として JSONL に user 行が出ない。
    数えると queued_sends が START で二度と減らず busy が永久張り付く (= 「/command 後に
    推論中が残る」 の主因、 2026-07-09)。"""
    if was_busy and not is_slash and result.get("confirmed") is False:
        st = stream_states.get(session_id)
        if st is not None and not st.user_stopped:
            st.queued_sends += 1
    return result




def _may_have_terminal(session_id: str) -> bool:
    """Whether the terminal's door serves this id: a tab, or an agent of the configuration."""
    return session_id in _config.AGENTS or session_id in sessions_meta


async def _refuse_socket(ws: WebSocket, code: int, reason: str, message: str | None = None) -> None:
    try:
        await ws.send_text(json.dumps({"type": "error", "message": message or reason}))
    finally:
        await ws.close(code=code, reason=reason)


@router.websocket("/ws/pty/{session_id}")
async def pty_socket(ws: WebSocket, session_id: str) -> None:
    await ws.accept()
    # 未知 session_id を弾く (= 任意 sid で backend cwd の zsh を起こさない)。
    if not _may_have_terminal(session_id):
        await _refuse_socket(ws, 4004, "unknown session")
        return

    # scrollback の自動復元は無効化 (= 2026-05-21 再試行で描画破綻、 旧症状再発)。
    # capture-pane の history を流すと、 中に含まれる ANSI cursor 制御 (= claude
    # streaming 中の途中再描画指示等) が新接続側の状態と整合せず画面が壊れる。

    # ADR-022 CPC_E2E mode: skip the real PTY spawn entirely. A minimal
    # PtySession with just queue + exit_event is enough for _pump_to_client
    # (= the WS output side). pump_from_client tolerates the missing process
    # because the e2e harness never sends user input through this WS - it
    # writes via /debug/e2e/pty-write instead.
    # 置くのは「生きている session が無い時」。 チャット画面の接続 (= ensure_pty_session_for) が先に
    # 本物を起こそうとして、 終了済みの session を残していることがある。 それを「在る」 と数えると
    # 作り物に替わらず、 下の起こし直しへ進んで、 つないだ画面に終了だけが返り続ける。
    if os.environ.get("CPC_E2E") == "1":
        existing = pty_sessions.get(session_id)
        if existing is None or existing.exit_event.is_set():
            pty_sessions[session_id] = PtySession(
                session_id=session_id,
                process=None,  # type: ignore[arg-type]
                master_fd=-1,
                output_queue=asyncio.Queue(maxsize=1024),
                exit_event=asyncio.Event(),
            )

    # 見てから立てるまでは、 チャット画面の接続 (= ensure_pty_session_for) と、 タブを閉じる口と 1 本の並び。
    # 接続へは並びを抜けてから返す (= 遅い画面が、 立てる物と閉じる物を待たせない)
    refusal: tuple[int, str, str] | None = None    # (code, reason, message)
    # A tab with no terminal that has a conversation to reopen is put on the account it may run on first: the move opens
    # the tab again itself, so it is made before the lock is taken. The screen opens the tab where it is when it cannot.
    await move_before_reopening(session_id)
    async with spawn_lock(session_id):
        session = pty_sessions.get(session_id)
        if not _may_have_terminal(session_id):
            refusal = (4004, "unknown session", "unknown session")
        elif session is None or session.exit_event.is_set():
            # backend 再起動跨ぎ: in-memory PtySession は空でも tmux server には pwa-<sid> が
            # 生き残ってる場合がある (= 既存 claude TUI が継続中)。 そのまま autoresume の
            # launch_alias / fallback_alias を渡して spawn すると、 spawn_pty_session 内の
            # is_new_tmux_session 判定が race / 失敗で True に倒れた時に、 既存 claude TUI に
            # `claude --resume <id>` という文字列がそのまま入力されて pane を乗っ取り、
            # 元の会話が別 jsonl に切り替わる。
            # 既存 tmux にぶら下がるだけの再 attach では絶対に alias を投入しないよう、
            # ここで明示的に None を渡す (= ensure_pty_session_for は has_tmux_session で早期
            # return するので alias 投入経路自体を踏まない、 こちらはそれと整合する経路)。
            tmux_alive = await asyncio.to_thread(has_tmux_session, session_id)
            cfg = _resolve_agent_cfg(session_id) or {}
            cwd = cfg.get("cwd")
            if tmux_alive:
                launch_alias = None
                fallback_alias = None
            else:
                launch_alias = _resolve_launch_alias(session_id)
                fallback_alias = _resolve_autoresume_fallback(session_id)
            try:
                if not _may_have_terminal(session_id):    # closed while tmux was asked
                    refusal = (4004, "unknown session", "unknown session")
                else:
                    from backend.terminal.session_resolver import resolve_extra_env  # noqa: PLC0415
                    extra_env = resolve_extra_env(session_id, cfg)
                    session = await spawn_pty_session(
                        session_id, cwd=cwd, launch_alias=launch_alias,
                        fallback_alias=fallback_alias,
                        extra_env=extra_env,
                    )
                    pty_sessions[session_id] = session
            except Exception as e:
                logger.exception("PTY spawn failed session=%s", session_id)
                refusal = (4002, "spawn failed", str(e))
    if refusal is not None:
        await _refuse_socket(ws, *refusal)
        return

    # The client's first size must reach tmux before the screen is captured, so the input
    # side starts first. send_connect_snapshot drops the backlog that built up while no
    # client was attached (replaying it stacks the same screen 2-3 times) and sends the
    # pane's current screen as the first output; live output flows only after that.
    resized: asyncio.Future[tuple[int, int]] = asyncio.get_running_loop().create_future()
    pump_in = asyncio.create_task(_pump_from_client(ws, session, resized))
    await send_connect_snapshot(ws, session, resized, pump_in)
    pump_out = asyncio.create_task(_pump_to_client(ws, session))

    done, pending = await asyncio.wait(
        [pump_out, pump_in],
        return_when=asyncio.FIRST_COMPLETED,
    )
    for task in pending:
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            # benign: WS pump teardown — cancellation is the expected outcome and any
            # straggling exception from the cancelled coroutine is irrelevant after close.
            pass
    # 子プロセスは閉じない (= 再接続できるよう生かしておく、 idle GC は別途)
    try:
        await ws.close()
    except Exception:
        # benign: ws.close() can race with the peer hangup; either way the socket ends up
        # closed, so we don't escalate this into the connection lifecycle.
        pass


async def _pump_to_client(ws: WebSocket, session: PtySession) -> None:
    """PTY 出力 queue → client へバイナリで流す。

    backend-F-15: 旧版は `wait_for(queue.get(), timeout=0.5)` で 0.5s ごとに wake up
    する polling 経路で、 idle 時にも CPU を浪費し、 さらに「子 exit を 0.5s 遅れて検知
    する」 タイムラグもあった。 asyncio.wait(FIRST_COMPLETED) で queue.get と
    exit_event.wait を並走させ、 idle wake-up 0 / exit 検知ゼロ遅延に変える。
    backend-F-26: WS 切断後の send は starlette が "Unexpected ASGI message
    'websocket.send'" の RuntimeError を投げる。 それだけ debug、 他の RuntimeError は
    exception で残す (= 旧版は全部 debug で潰してたので別の RuntimeError も静かに死んでた)。
    """
    queue_task: asyncio.Task | None = None
    exit_task: asyncio.Task | None = None
    try:
        while True:
            if ws.client_state != WebSocketState.CONNECTED:
                return
            if session.exit_event.is_set() and session.output_queue.empty():
                try:
                    await ws.send_text(json.dumps({
                        "type": "exit",
                        "returncode": session.process.returncode,
                    }))
                except (WebSocketDisconnect, RuntimeError):
                    # benign: peer already gone or asgi raised "Unexpected ASGI message" —
                    # we are about to return anyway, so swallowing keeps shutdown clean.
                    pass
                return
            # queue / exit のどちらか先着で wake up (= F-15)。 タスクは再利用せず毎回作る
            # (= asyncio.Queue.get / Event.wait は cancel 可、 cancel コストは無視できる)。
            queue_task = asyncio.create_task(session.output_queue.get())
            exit_task = asyncio.create_task(session.exit_event.wait())
            done, pending = await asyncio.wait(
                [queue_task, exit_task],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for t in pending:
                t.cancel()
            if queue_task in done:
                try:
                    data = queue_task.result()
                except Exception:
                    continue
                await ws.send_bytes(data)
            # exit_task が先着なら次 iter で exit_event/empty 判定に流す
            queue_task = None
            exit_task = None
    except WebSocketDisconnect:
        return
    except RuntimeError as e:
        if "Unexpected ASGI message" in str(e):
            # 既知の WS 切断後 send race (= 2026-05-28 に 8 回以上ログ噴いた汚染源)。 debug で静かに。
            logger.debug("_pump_to_client: ws closed mid-send session=%s: %s", session.session_id, e)
            return
        # 別 RuntimeError は埋もれさせない (= 黙殺で別 bug を見落とすのを防ぐ、 F-26)
        logger.exception("_pump_to_client unexpected RuntimeError session=%s", session.session_id)
    except Exception:
        logger.exception("_pump_to_client error session=%s", session.session_id)
    finally:
        for t in (queue_task, exit_task):
            if t is not None and not t.done():
                t.cancel()


async def _pump_from_client(
    ws: WebSocket, session: PtySession, resized: asyncio.Future[tuple[int, int]] | None = None,
) -> None:
    """client 入力 → PTY stdin / control。

    `resized` (= 接続直後の写しの待ち合わせ用) には、 最初の resize を tmux へ渡した時点で
    `(rows, cols)` を入れる。
    """
    try:
        while True:
            msg = await ws.receive()
            # FastAPI WebSocket は dict で {"type": "websocket.disconnect" | "websocket.receive", ...}
            if msg.get("type") == "websocket.disconnect":
                return
            data = msg.get("bytes")
            if data:
                write_pty(session, data)
                continue
            text = msg.get("text")
            if text:
                try:
                    ctrl = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if ctrl.get("type") == "resize":
                    rows = int(ctrl.get("rows", 40))
                    cols = int(ctrl.get("cols", 120))
                    resize_pty(session, rows, cols)
                    if resized is not None and not resized.done():
                        resized.set_result((max(1, rows), max(1, cols)))
                elif ctrl.get("type") == "input":
                    # debug / fallback 経路 (= バイナリが使えない client 用)
                    payload = ctrl.get("data", "")
                    if isinstance(payload, str):
                        write_pty(session, payload.encode("utf-8"))
                else:
                    # 純粋 reply 系 (= ping → pong 等) は handle_text_control に集約、 副作用を伴わない
                    # control message を pure 関数で扱えるようにする (= unit test しやすい、 ADR-013)。
                    reply = handle_text_control(ctrl)
                    if reply is not None:
                        await ws.send_text(json.dumps(reply))
    except WebSocketDisconnect:
        return
    except Exception:
        logger.exception("_pump_from_client error session=%s", session.session_id)


def handle_text_control(ctrl: dict) -> dict | None:
    """副作用なし WS text control を解釈し、 send back する dict を返す (= 不要なら None)。

    現状の対応:
        - {"type": "ping", "ts": <int>}  →  {"type": "pong", "ts": <ts>}  (= ADR-013 heartbeat、
          frontend transport/ws-pty.ts が 25s 間隔で送る ping に即返、 60s pong 不在で frontend が
          force reconnect する設計の対の半分)

    resize / input は PTY 副作用を伴うので呼び出し側で扱う、 ここには載せない。
    """
    if not isinstance(ctrl, dict):
        return None
    t = ctrl.get("type")
    if t == "ping":
        return {"type": "pong", "ts": ctrl.get("ts")}
    return None


# e2e で「claude が作業中」 として扱う session (= `set_e2e_working` が出し入れする)。 本物の claude は
# 作業中に入った発話を user 行にせず、 積んだ事だけを記録する。 その違いを scenario から選べるようにする。
_E2E_WORKING: set[str] = set()


def set_e2e_working(session_id: str, working: bool) -> None:
    """e2e の session を「claude が作業中」 にする / 戻す (= debug の口から呼ぶ)。"""
    (_E2E_WORKING.add if working else _E2E_WORKING.discard)(session_id)


def _e2e_inject_user_row(session_id: str, text: str) -> dict:
    """ADR-021 e2e mode helper: synthesize a server-stamped `user` row directly
    into the bound JSONL file. The watcher's tail loop picks it up and the
    unified SSE pump delivers a `user_message` event, exercising the same
    reconcileUserMessage path the real-world tmux send-keys roundtrip would.

    While the session is marked as working (`set_e2e_working`), the row written is the one
    Claude writes for a message typed mid-task: a `queue-operation` enqueue row and no user row.
    The scenario then writes the hand-over itself (the `queued_command` attachment row).
    """
    jsonl_path = jsonl_path_for_session(session_id)
    if jsonl_path is None:
        raise HTTPException(status_code=409, detail="no binding for session (= seed missing?)")
    user_uuid = str(_uuid_mod.uuid4())
    ts = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if session_id in _E2E_WORKING:
        row = {"type": "queue-operation", "operation": "enqueue", "timestamp": ts, "content": text}
        jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        with jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return {"ok": True, "queued": True, "typed_at": ts, "e2e": True}
    row = {
        "type": "user",
        "uuid": user_uuid,
        "origin": {"kind": "human"},
        "message": {"role": "user", "content": text},
        "timestamp": ts,
    }
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"ok": True, "uuid": user_uuid, "e2e": True}


def _require_session(session_id: str) -> None:
    """未知の session_id を弾く (= 任意 sid で新 PTY 起動 / send を許さない)。

    AGENTS の直リンク or sessions_meta 登録のどちらかに居ることを要求。 これがないと
    tailnet 内の誰でも適当な session_id を投げて backend 自身の cwd で zsh を起こせる。
    """
    if session_id in _config.AGENTS:
        return
    if session_id in sessions_meta:
        return
    raise HTTPException(status_code=404, detail="Unknown session")


# 同じ session への本文送信を 1 通ずつ通す (= `_send_body`)。 sid ごとに生えたまま残すが、 1 sid = Lock 1 個。
_send_locks: dict[str, asyncio.Lock] = {}


async def _send_body(session_id: str, text: str, key: str | None = None, *, caller: Caller = Caller.COMMAND,
                     releasing: bool = False, voice: str | None = None) -> dict:
    """本文 1 通を claude の入力欄へ打ち、 届いたかを確かめる (= text 経路 / 添付経路 / タブどうしの連絡の共通部)。

    ⚠ **同じ session への本文は 1 通ずつ通す。** 打つ手順は「入力欄を消す → 貼る → 待つ → Enter」 で、 途中に
    待ちが在る。 並べずに通していた間は、 2 通が重なると、 後の 1 通の「入力欄を消す」 が、 先の 1 通が貼った
    文を Enter の前に消した (= 人が送った発話が、 同じ頃に届いた別のタブからの連絡に消された。 先の 1 通の
    Enter は後の 1 通の文を送り、 後の 1 通の Enter は空振りする)。

    ⚠ **次の 1 通は、 この 1 通の行が書かれるのを見届けてから打つ。** 届いたかは「JSONL に発話の行が増えたか」
    で確かめる。 数え始めの位置をこの lock の中で取り、 確かめ終わるまで lock を持つので、 別の送信の行を自分の
    物と数えない。 turn の実行中 (= was_busy) だけは、 打ち終えた所で lock を放す ― その送信は claude の queue に
    積まれて、 turn が終わるまで行が書かれない (= 持ったまま待つと、 続けて送った発話が 4 秒ずつ詰まる)。

    単発の key (= Escape で停止 / quick-reply) はここを通らない ― 停止を本文の後ろに並ばせない。

    声の会話の発話 (= `voice` が `conversation`) は、 turn の実行中なら先に止めてから、 入力欄を消さずに後ろへ打つ
    (= `_escape_for_voice`。 claude が入力欄へ戻した前の発話と 1 つになって届く)。 止めるかは `voice` だけで決め、
    本文の頭の印は見ない。

    返り値には打つ前の記録の位置 (`pos`) とその記録 (`record`) を載せる (= 記録の無いタブ・打てなかった時は載せない)。

    ⚠ **窓が画面に出ている間は、 1 文字も打たない。** 打つ順の鍵の中で画面を 2 回見る: 入力欄を消す前と、 Enter の直前
    (= `window_answer.check_before_typing`)。 窓なら `caller` が決まりに従う: 預かる呼び手 (人の発話・別のタブの連絡) は
    `{"ok": True, "held": "window"}` (= 預かりは呼び手の `_keep_or_refuse`)、 そのほかは `{"ok": False, "reason":
    "window_open"}`。 窓が出た後の Enter は窓の 1 番を確定し、 本文の 1 文字も選びになりうる。
    """
    _, is_slash = _delivery_counter(text)
    lock = _send_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        # 話している途中に先に止めていたら、 その形で打つ (= もう一度 Escape を打たない。 claude が入力欄へ戻した
        # 文の上で打つと、 その文が消える)。 会話の発話でない本文が来たら、 先に止めた形は捨てる
        early = _voice_escapes.pop(session_id, None)
        if voice == CONVERSATION and early is not None:
            escaped = early
        else:
            escaped = await _escape_for_voice(session_id, voice)
        jsonl_path = jsonl_path_for_session(session_id)
        initial_pos = 0
        if jsonl_path is not None:
            # 送信直前の file size を境界に取り、 確認 wait はそこからの差分行だけ読む
            try:
                initial_pos = jsonl_path.stat().st_size
            except OSError:
                initial_pos = 0
        # 送信直前の busy を capture (= turn 実行中送信なら confirmed:False 時に queue 積みとみなす)。
        _st_send = stream_states.get(session_id)
        was_busy = bool(_st_send and _st_send.busy) and not (escaped and (escaped.stopped or escaped.restored))
        # 2 段送信 protocol (= C-u wipe → paste → Enter、 詳細 = runner.send_text_two_stage docstring)。
        # queue に既に積まれた過去 message には触れない (= C-u は入力欄のみ)。 Escape を打った声の発話は消さずに
        # 後ろへ打つ (= 戻された前の発話とは空白 1 つで区切り、 印は前の発話の頭の物だけにする)。
        check = window_answer.check_before_typing(session_id, caller, releasing=releasing)
        if escaped is None:
            typing = send_text_two_stage(session_id, text, key=key, window_check=check)
        else:
            tail = " " + without_input_marks(text).lstrip() if escaped.restored else text
            typing = send_text_two_stage(session_id, tail, key=key, wipe=False, window_check=check)
        try:
            ok = await _type_to_the_enter(typing)
        except WindowInTheWay as in_the_way:
            return {"in_the_way": in_the_way.action}
        if ok:
            # prompt_detector の tier C grace period 用に「今 user が送信した」 を記録。
            # 直後 tick で末尾が prompt-like でも 1.5s は待機扱いにしない (= 自分の入力を
            # 「prompt が来た」 と誤検知しない)。
            from backend.terminal.prompt_detector_loop import note_user_input
            note_user_input(session_id)
        if not ok or jsonl_path is None:
            return {"ok": ok}
        if not was_busy:
            result = await _confirm_after_send(session_id, text, jsonl_path, initial_pos, is_slash)
            return _with_typing_position(_note_queue_on_unconfirmed(session_id, was_busy, is_slash, result),
                                         jsonl_path, initial_pos)
    result = await _confirm_after_send(session_id, text, jsonl_path, initial_pos, is_slash)
    return _with_typing_position(_note_queue_on_unconfirmed(session_id, was_busy, is_slash, result), jsonl_path,
                                 initial_pos)


def _with_typing_position(result: dict, record: Path, pos: int) -> dict:
    """`result` with where the typing began: `record` (the tab's record then) and `pos` (its length, taken inside the
    lock before the typing). A caller that checks the record afterwards (`receipt.confirm_taken`) reads only what is
    written after it, so that the row of a message sent after this one, or of a person's words, is not taken for this
    one's."""
    return {**result, "record": str(record), "pos": pos}


async def _type_to_the_enter(typing: Coroutine[Any, Any, bool]) -> bool:
    """打ち始めた本文は、 待ち手が取り消されても Enter まで打ってから取り消しを通す (= 貼った文だけが入力欄に残り、
    次の Enter で送られるのを防ぐ。 打つのは 1 秒未満)。"""
    task = asyncio.ensure_future(typing)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.wait({task})
        raise


@dataclass
class _Escaped:
    """Escape を claude が受け終えた形。"""
    stopped: bool    # 中断の行を書いた (= 書き出した後の turn を止めた。 入力欄は空のまま)
    restored: bool   # 入力欄の文が変わった (= 何も書き出す前の turn を取り消し、 送った文を入力欄へ戻した)


@dataclass
class _EscapeSent:
    """打った Escape と、 打つ前の様子 (= 受け終えたかを、 ここからの差で見る)。"""
    jsonl_path: object
    pos: int
    box_before: str | None
    started: float


async def _send_escape(session_id: str, *, guard: bool = False) -> _EscapeSent | None:
    """Escape を打つ (= 打てなければ None)。 打つ前の記録の長さと入力欄の文を控える。

    `guard` は声の道 (= 人の Escape ではない): 窓が画面に出ていれば打たない。 窓への Escape は窓を断つ。"""
    jsonl_path = jsonl_path_for_session(session_id)
    try:
        pos = jsonl_path.stat().st_size if jsonl_path is not None else 0
    except OSError:
        pos = 0
    before = await asyncio.to_thread(read_input_box, session_id)
    started = time.monotonic()
    check = window_answer.check_before_typing(session_id, Caller.COMMAND) if guard else None

    def type_escape() -> bool:
        if check is not None:
            check()
        return tmux_send_keys(session_id, key="Escape")
    try:
        if not await in_typing_order(session_id, type_escape):
            return None
    except WindowInTheWay:
        return None
    return _EscapeSent(jsonl_path=jsonl_path, pos=pos, box_before=before, started=started)


async def _escape_settled(session_id: str, sent: _EscapeSent) -> _Escaped:
    """打った Escape を claude が受け終えるのを見届ける。

    claude (= 2.1.299 で実測) は Escape を 2 通りに受ける。 turn がもう何かを書き出していれば、 止めて中断の行
    (= `[Request interrupted by user]` とその `for tool use`) を書く。 まだ何も書き出していなければ、 turn を
    取り消し、 送った文を入力欄へ戻す (= 0.2 秒ほど。 中断の行は書かない。 待っていた発話も一緒に戻る)。 どちらかを
    見るまで、 上限 VOICE_INTERRUPT_WAIT_SEC まで待つ。
    """
    pos = sent.pos
    stopped = restored = False
    while not (stopped or restored) and time.monotonic() - sent.started < VOICE_INTERRUPT_WAIT_SEC:
        await asyncio.sleep(ESCAPE_POLL_SEC)
        if sent.jsonl_path is not None:
            found, pos = _count_interrupts(sent.jsonl_path, pos)
            stopped = found > 0
        box = await asyncio.to_thread(read_input_box, session_id)
        restored = box is not None and bool(box) and box != sent.box_before
    if stopped or restored:
        # The turn is over and no `Stop` comes: the marks go down now, not at the record's and the screen's next look.
        _note_turn_interrupted(session_id, restored=restored)
    if restored:
        await asyncio.sleep(ESCAPE_SETTLE_SEC)   # 戻した文を描き終えるまで (= 途中に打つと混ざる)
    logger.info("escape: session=%s stopped=%s restored=%s ms=%d", session_id, stopped, restored,
                (time.monotonic() - sent.started) * 1000)
    return _Escaped(stopped=stopped, restored=restored)


def _note_turn_interrupted(session_id: str, *, restored: bool) -> None:
    from backend.terminal.prompt_detector_loop import note_turn_ended   # noqa: PLC0415  (= imported where used, as the module's other uses of the detector are)
    lower_busy_at_interrupt(session_id, restored=restored)
    note_turn_ended(session_id)


async def _escape_for_voice(session_id: str, voice: str | None) -> _Escaped | None:
    """声の会話の発話が turn の実行中に届いたら、 Escape で turn を止める (= 止めなければ None)。

    声で話している間に agent が先へ進み続けないように、 声の発話は turn を止めてから届ける (= 「やっぱりやめよう」
    も会話として読める)。 本文は入力欄を消さずに後ろへ打つ (= `_send_body`): claude が入力欄へ戻した前の発話
    (= 途中の間で「言い終えた」 と判定されて先に送られた区間) と、 1 つの発話になって届く。 停止ボタン (= 止めて、
    入力欄も消す) とは別の動きで、 停止の印 (= user_stopped) は付けない。
    """
    if voice != CONVERSATION:
        return None
    return await _escape_running(session_id)


async def _escape_running(session_id: str) -> _Escaped | None:
    """turn の実行中なら Escape で止め、 claude が受け終えるのを見届ける (= 止めなければ None)。"""
    st = stream_states.get(session_id)
    if st is None or not st.busy or st.user_stopped:
        return None
    sent = await _send_escape(session_id, guard=True)
    return None if sent is None else await _escape_settled(session_id, sent)


async def interrupt_for_voice(session_id: str) -> bool:
    """声の会話で、 話している途中の人の言葉が取れた: turn の実行中なら、 話し終えるのを待たずに止める (= 止めたか)。

    話している間に agent が先へ進まないように、 言葉が取れた時点で止める (= あくびや物音は言葉にならないので止め
    ない)。 発話は話し終えた後に送り、 その時は止めた形 (= claude が入力欄へ戻した文が在るか) のまま後ろへ打つ
    (= `_send_body`)。 送る本文の並びに割り込まないよう、 本文と同じ lock の中で打つ。
    """
    lock = _send_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        escaped = await _escape_running(session_id)
        if escaped is None:
            return False
        _voice_escapes[session_id] = escaped
        return True


async def _stop(session_id: str) -> bool:
    """停止ボタン: Escape で turn を止め、 claude が入力欄へ戻した文 (= 取り消した発話と、 待っていた発話) を消す。

    Escape は本文の送信の後ろに並ばせず、 すぐ打つ (= 停止が遅れる害の方が大きい。 待つのは、 今打っている打鍵の
    列だけ = `pane_order.in_typing_order`)。 消すのは、 claude が受け終える
    のを見届けてから、 本文の送信と順番に (= 送っている途中の本文を、 Enter の前に消さない)。

    ⚠ 作業中の印 (= busy) に関わらず、 毎回見届ける。 送った直後はまだ印が立たず、 印を見て待たずに消した間は、
    Escape のすぐ後に消すキーが届いた。 端末は Escape の直後のキーと 2 つで 1 つのキー (= Alt + キー) と読むので、
    停止が効かずに turn が続いた (= 2026-10-15 の実験用タブ)。
    """
    escape = asyncio.create_task(_send_escape(session_id))
    # 消す番は Escape を打ち終える前に取る (= 打っている間に届いた本文が、 Escape のすぐ後に打たれない)
    _stop_clears[session_id] = asyncio.create_task(_clear_after_stop(session_id, escape))
    return await asyncio.shield(escape) is not None


async def wait_stop_cleared(session_id: str, timeout_sec: float) -> None:
    """Wait, for at most `timeout_sec`, until Claude Code has taken the tab's last Escape (= `_stop`) and the input line is
    cleared; returns at once when none was pressed. The clearing is not cancelled when the wait runs out."""
    clearing = _stop_clears.get(session_id)
    if clearing is not None:
        await asyncio.wait({clearing}, timeout=timeout_sec)


async def _clear_after_stop(session_id: str, escape: asyncio.Task[_EscapeSent | None]) -> None:
    lock = _send_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        sent = await escape
        if sent is None:
            return
        await _escape_settled(session_id, sent)
        await in_typing_order(session_id, lambda: wipe_input_line(session_id))


@router.post("/pty/{session_id}/send")
async def pty_send_from_person(
    session_id: str,
    payload: dict = Body(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    """人が打った / 話した入力の口 (= 画面と app の通話)。 本文の中身と送り方は `pty_send`。

    A message's `voice` says how its words were put in: `conversation` (= a spoken turn of a voice conversation: the
    running turn is stopped before it is typed) or `input` (= a draft filled by voice: nothing is stopped); both get
    `[voice]` at the head. While the tab's replies are read aloud anywhere (`state.is_read_aloud`) the message gets
    `[aloud]`. 別のタブからの連絡と自動の入れ替えは `pty_send` を直に呼ぶので、 印も `voice` も付かない。

    A message (= text + enter that answers nothing) also decides the VS Code window the tab reaches: the one its
    `ide_window` names, or none (`ide/operator_send.py`). One sent from a connected window gets its line at its end.
    """
    text = payload.get("text")
    answers_choice = payload.get("answers_choice") is True
    voice = _voice_of(payload.get("voice"))
    ide_window = operator_send.named_window(payload.get("ide_window"))
    is_message = isinstance(text, str) and bool(text) and bool(payload.get("enter")) and not answers_choice
    added = None
    if is_message:
        # The words that answer a window are judged here and nowhere else (= not in `pty_send`, which another tab's message
        # and the client's own commands come through), on what was said, before the voice mark is put on.
        word = answer_words.answer_of(text)
        if word is not None and await window_answer.answer_with_word(session_id, word):
            return operator_send.with_ide_line({"ok": True, "answered": word, "message": "窓に答えました"}, ide_window, None)
        added = await _ide_line_to_add(session_id, ide_window, text)
        if added is not None:
            text = f"{text.rstrip()} {added}"
        payload = {**payload, "text": _with_input_marks(session_id, text, voice)}
    started_at = time.time()
    was_busy = _is_in_a_turn(session_id)
    result = await pty_send(session_id, payload, idempotency_key, hold=True, answers_choice=answers_choice,
                            voice=voice if is_message else None)
    if payload.get("text") and payload.get("enter"):
        _note_operator_send(session_id, result)
        if not answers_choice and _is_queued_words(payload["text"], result, was_busy or _is_in_a_turn(session_id)):
            _person_queued_at[session_id] = started_at
    if is_message:
        operator_send.note_sent(session_id, ide_window, result)
    return operator_send.with_ide_line(result, ide_window, added)


def _voice_of(value: object) -> str | None:
    """The `voice` field of a send, or None when it names no way of putting words in by voice."""
    return value if isinstance(value, str) and value in VOICE_VALUES else None


def _with_input_marks(session_id: str, text: str, voice: str | None) -> str:
    """The operator's message `text` with the marks the agent reads it by."""
    return mark_voice_input(text, spoken=voice is not None, aloud=is_read_aloud(session_id))


async def _ide_line_to_add(session_id: str, ide_window: str | None, text: str) -> str | None:
    """The line the operator's message `text`, sent from the window `ide_window`, gets at its end; None for none."""
    line = operator_send.line_from_window(ide_window, text)
    if line is None or await _may_open_a_conversation(session_id):
        return None
    return line


async def _may_open_a_conversation(session_id: str) -> bool:
    """Whether a message typed now may be the first message the launcher starts a conversation with. The launcher picks
    the tier from the folder names anywhere in that message, so the path of an added line would choose it. A tier tab,
    a child and a sleeping tab start without reading it (= `first_message.py`)."""
    if not uses_launcher(session_id) or launching(session_id):
        return False
    meta = sessions_meta.get(session_id)
    if meta is not None and (meta.child or meta.tier_tab is not None or meta.sleeping_claude_sid() is not None):
        return False
    return not await asyncio.to_thread(claude_in_pane, session_id)


def person_queued_at(session_id: str) -> float | None:
    """When the operator last sent words into the tab that Claude Code queued in a turn (None = none since the backend
    started). Whether they reached the record since is the reader's to judge, from the record's rows."""
    return _person_queued_at.get(session_id)


def _is_in_a_turn(session_id: str) -> bool:
    state = stream_states.get(session_id)
    return bool(state and state.busy)


def _is_queued_words(text: str, result: dict, in_a_turn: bool) -> bool:
    """Whether a send went into Claude Code's queue as words: typed (not kept, not dropped as a repeat, not held for a
    launch) into a turn and not yet seen in the record. A slash command and a `!` command are not words; neither writes
    a prompt's row."""
    typed = result.get("ok") and not (result.get("deduped") or result.get("held") or result.get("launched"))
    head = text.lstrip()
    return bool(typed and in_a_turn and result.get("confirmed") is False and not head.startswith(("/", "!")))


def _note_operator_send(session_id: str, result: dict) -> None:
    """The operator sent a message to the tab: it has landed for the conversation list. A key (the stop button, a
    choice), a send dropped as a repeat and a send that did not go are none."""
    if result.get("ok") and not result.get("deduped"):
        note_landed(session_id)


async def pty_send(session_id: str, payload: dict, idempotency_key: str | None = None, *, hold: bool = False,
                   sender: str | None = None, answers_choice: bool = False, releasing: bool = False,
                   send_id: str | None = None, hold_id: str | None = None, voice: str | None = None) -> dict:
    """入力を tmux session に送る (= send-keys 経路、 PTY attach 不要)。 人の入力は `pty_send_from_person` から、
    別のタブからの連絡と自動の入れ替えは直に来る。

    窓 (= 承認・問い・計画の承認) が画面に出ている間は、 本文を打たない (= 窓の 1 番を確定して本文が消える)。 `hold` が真の
    呼び手 (= 人の発話・別のタブの連絡) は預かり、 `{"ok": True, "held": "window"}` を返す。 偽 (= 既定) の呼び手 (= 入れ替え・
    口座の移し・client の知らせ・子の最初の発話・`tabs ask`) は預からず `{"ok": False, "reason": "window_open"}` で断り、 呼び手は
    それを「頼んだ」 に数えない。 `answers_choice` (= 問い・計画への人の答え) は人の口 (`pty_send_from_person`) だけが付ける。
    `sender` は預けた別のタブ (= 届かなかった時に知らせる先)、 `releasing` は預かった本文を放す打ち直し (= `window_hold`)。
    `voice` は人の口だけが渡す、 文を声で入れた形 (= `_send_body`)。 預かる本文と一緒に持ち、 放す打ち直しにも付ける。
    `send_id` は画面の送りの id (= 預かった本文が届かなかった時に、 その吹き出しへ知らせる。 既定は idempotency_key)。
    起動待ちの預かり (= `first_message.py`) の答え `launched` は、 預かった本文の `hold_id` を載せる。 起動を諦めた後の送り直しは、
    元の `hold_id` を渡す (= 預かりの中の同じ件として扱う)。

    送信本文 (= text + enter) の場合は、 JSONL に user 行が +1 されるかを最大 2s
    監視して機械的に送信成功を確認する。 +1 されなければ 1 回だけ再送して +1.5s 待つ。
    確認できなければ ok=False で返し、 frontend に「届かなかった」 ことを通知する
    (= メッセージボックスに text を残して再送できるようにする経路)。

    ADR-021 (CPC_E2E=1): bypass tmux send-keys entirely - the e2e harness has
    no real tmux session / claude process, so we synthesize a server-stamped
    `user` JSONL row directly. The watcher's tail loop picks it up and the
    unified SSE delivers a user_message event, matching the real-world shape
    that reconcileUserMessage was written for.

    Idempotency-Key ヘッダは client 発行の send_id (UUID)。 同一 (sid, send_id) の
    2 発目 POST は tmux 打鍵前に drop して `{ok: True, deduped: True}` を返す。
    frontend の連打 / touch race / retry / continuous send 経路二重発火をここで塞ぐ。

    payload:
        text  (str, optional): literal 文字列 (= プロンプト本文)
        key   (str, optional): tmux キー名 (= "Escape" で停止、 "C-c" 等)
        enter (bool, optional): 末尾に Enter (= 確定)
    """
    _require_session(session_id)
    text = payload.get("text")
    key = payload.get("key")
    enter = bool(payload.get("enter", False))

    # 送信本文 (= text + enter) だけを dedup 対象にする。 単発 key 送信 (= Escape で停止 /
    # AskUserQuestion typeNum 等) は「同じ意味を持つ 2 回の別 tap」 が自然に起きるので
    # dedup すると誤動作 (= 停止できない / 選択できない)。 confirm 対象と同じ条件。
    dedup_target = bool(text) and enter
    if idempotency_key and dedup_target:
        if send_dedup.check_and_mark(session_id, idempotency_key):
            return {"ok": True, "deduped": True}

    if os.environ.get("CPC_E2E") == "1" and text and enter:
        return _e2e_inject_user_row(session_id, text)

    # A launch still starting takes the text later, and is not typed a second time (= `first_message.py`).
    launch_send_id = send_id or idempotency_key
    if text and enter and (held := hold_while_launching(
            session_id, text, launch_send_id, sender=sender, hold_id=hold_id)) is not None:
        return held
    # launcher の新しい会話: 最初の本文で claude を起動する (= `first_message.py`)。
    if text and enter and (launched := await launch_with_first_message(
            session_id, text, launch_send_id, sender=sender, hold_id=hold_id)) is not None:
        return launched

    # 本文 (= text + enter) は、 同じ session の他の本文と重ならないように 1 通ずつ打って確かめる。
    if text and enter:
        return await _send_message(session_id, text, key, hold=hold, sender=sender, answers_choice=answers_choice,
                                   releasing=releasing, send_id=send_id or idempotency_key, voice=voice)
    # 停止ボタン (= 本文の無い Escape): 止めて、 入力欄に戻された文も消す。
    if key == "Escape" and not text and not enter:
        return {"ok": await _stop(session_id)}
    # 単発 key 送信 (= Escape で停止 / AskUserQuestion typeNum 等) と、 enter 無しの text (= 自由記述の
    # 1 回目) は wipe も確認もしない (= key の意味を壊さない、 送信完了の概念が無い)。 並びもしない。
    # 数字 1 つ・Enter だけ・Escape と C-c 以外の key (= チップと同じ扱い): 承認の窓へは、 窓の吹き出しの口の外から打たない。
    # Escape と C-c は人の止める手で、 預からず、 見ない。
    watched = bool(text) or enter or key not in ("Escape", "C-c")
    check = window_answer.check_before_typing(session_id, Caller.CHIP) if watched else None

    def type_once() -> bool:
        if check is not None:
            check()
        return tmux_send_keys(session_id, text=text, key=key, enter=enter)
    try:
        ok = await in_typing_order(session_id, type_once)
    except WindowInTheWay:
        return {"ok": False, "reason": "window_open"}
    if ok:
        from backend.terminal.prompt_detector_loop import note_user_input
        note_user_input(session_id)
    return {"ok": ok}


async def _send_message(session_id: str, text: str, key: str | None, *, hold: bool, sender: str | None,
                        answers_choice: bool, releasing: bool, send_id: str | None,
                        voice: str | None = None) -> dict:
    """本文 (= text + enter) 1 通を、 窓の見張りつきで打つ (= `pty_send` と添付つきの送りの共通部)。 預かった本文が在れば
    その後ろ (= 画面が入力欄を 2 回続けて見せていれば、 先に放す)。 窓が出ていれば呼び手の決まりのとおり預かる / 断る。"""
    caller = Caller.CHOICE_ANSWER if answers_choice else Caller.MESSAGE if hold else Caller.COMMAND
    if caller is Caller.MESSAGE and not releasing and window_hold.has_kept(session_id):
        if window_state.input_looks(session_id) < INPUT_LOOKS_TO_RELEASE:
            return _keep(session_id, text, send_id, sender, voice)
        await window_hold.release(session_id)
    # 本文送信は claude が打鍵を受け取れるようになるまで待つ (= restart 直後の
    # 「tmux は在るが claude はまだ端末を読んでいない」 窓に打つと、 本文と Enter が
    # まとめて読まれて Enter が改行になり、 本文が入力欄に取り残される)。 単発 key
    # (= Escape で停止 / quick-reply) は待たせない ― 停止が遅れる害の方が大きい。
    # 詳細 = `backend/terminal/input_ready.py`。
    if not await wait_ready(session_id):
        return {"ok": False, "reason": "not_ready"}
    result = await _send_body(session_id, text, key, caller=caller, releasing=releasing, voice=voice)
    action = result.get("in_the_way")
    if action is None:
        return result
    if action is Action.HOLD:
        if releasing:
            return {"ok": True, "held": window_hold.HELD}
        return _keep(session_id, text, send_id, sender, voice)
    return {"ok": False, "reason": "window_open"}


def _keep(session_id: str, text: str, send_id: str | None, sender: str | None, voice: str | None) -> dict:
    window_hold.keep(session_id, text, send_id, sender, voice)
    return {"ok": True, "held": window_hold.HELD}


@router.post("/pty/{session_id}/send-raw-key")
async def pty_send_raw_key(session_id: str, payload: dict = Body(...)) -> dict:
    """PWA の quick-reply button (= Phase 4a) から raw キー 1 打鍵を tmux に流す。

    通常の chat message 送信経路 (/pty/{sid}/send) は「テキスト → C-u wipe → 本文入力
    → Enter」 の chat 送信フローだが、 quick-reply は「pane 上の dialog / prompt に対して
    1 キー打つ」 用途なので流路を分ける (= chat 送信の副作用を避ける)。

    body:
        {"key": "1", "enter": false}
        {"key": "Y", "enter": true}
        {"key": "Up", "enter": false}   # arrow-mode で ↑ / ↓ / Enter を送る (= Phase 4b)

    key は tmux `send-keys` の literal / key name。 単一文字 (`1`, `Y`) は literal、
    `Up`/`Down`/`Enter`/`Escape` 等の名前は制御キーとして tmux が解釈する。 空文字禁止。

    enter=True の時は key 送信後に Enter を続けて打つ (= shell prompt の [Y/n] / bash
    select は 1 打鍵で確定しない、 Ink dialog は Enter 不要)。
    """
    key = str(payload.get("key") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="key is required")
    enter = bool(payload.get("enter", False))
    # 単一 printable char は literal (`-l`) 経路、 それ以外は key name として扱う。
    # 判別: len==1 かつ ASCII printable なら literal。
    check = window_answer.check_before_typing(session_id, Caller.CHIP)
    literal = len(key) == 1 and 32 <= ord(key) < 127

    def type_key() -> bool:
        check()     # 承認の窓の間は、 チップからは打たない (= 窓の吹き出しの口が、 全文を見せて答える)
        return tmux_send_keys(session_id, text=key if literal else None, key=None if literal else key, enter=enter)
    try:
        ok = await in_typing_order(session_id, type_key)
    except WindowInTheWay:
        return {"ok": False, "reason": "window_open"}
    if ok:
        # tier C grace は文字入力なので発火させる (= 次 tick で誤検知しないよう
        # note_user_input と同じ扱い)
        from backend.terminal.prompt_detector_loop import note_user_input, poke_now
        note_user_input(session_id)
        # Phase 4b: 500ms poll を待たず即 tick して chip の excerpt を最新化する
        # (= arrow picker で ↑/↓ 押した反応が snappy に見える)
        asyncio.create_task(poke_now(session_id))
    return {"ok": ok}


@router.post("/pty/{session_id}/send-with-files")
async def pty_send_with_files(
    session_id: str,
    text: str = Form(default=""),
    files: list[UploadFile] = File(default=[]),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ide_window: str | None = Form(default=None),
    voice: str | None = Form(default=None),
) -> dict:
    """添付ファイル付きで text を tmux session に送る。 file は uploads/tmp に保存して
    保存先 path を本文末尾に追記する形で claude に投入する (= claude が Read tool で
    自分で読む経路、 旧 SDK 経路の base64 image 同梱と違って tmux 打鍵が軽い)。

    Idempotency-Key の扱いは pty_send と同一 (= dedup 対象、 2 発目は tmux 打鍵前に drop)。

    payload (multipart/form-data):
        text  (str):              本文
        files (list[UploadFile]): 添付ファイル群 (画像 / テキスト / その他何でも)
        ide_window (str, optional): the VS Code window it was sent from (= as in `pty_send_from_person`)
        voice (str, optional): how the words were put in (= as in `pty_send_from_person`)
    """
    ide_window = operator_send.named_window(ide_window)
    _require_session(session_id)
    if idempotency_key and send_dedup.check_and_mark(session_id, idempotency_key):
        # 添付経路は必ず本文送信 (= 空 form も含めて enter=True 相当)、 常に dedup 対象。
        return {"ok": True, "deduped": True, "saved_files": []}
    if not launching(session_id) and not await wait_ready(session_id):
        # 添付を保存する前に返す (= 打てないと分かっている送信で uploads/tmp を汚さない)。
        return {"ok": False, "reason": "not_ready", "saved_files": []}
    saved = await save_to_tmp(files, session_id)
    parts: list[str] = []
    if text.strip():
        parts.append(text.strip())
    if saved:
        # 改行込みの本文を tmux send-keys に渡すと claude の入力欄で意図せぬ確定が起きうるので
        # 1 行に押し込む (= 「[添付ファイル: /path/to/a, /path/to/b]」)。 path に空白は入らない
        # 前提 (= chat_content.save_to_tmp が uuid.hex + 元拡張子で命名するので安全)。
        paths = ", ".join(s["path"] for s in saved)
        parts.append(f"[添付ファイル: {paths}]")
    full_text = " ".join(parts)
    if not full_text:
        return {"ok": False, "reason": "empty"}
    added = await _ide_line_to_add(session_id, ide_window, full_text)
    if added is not None:
        full_text = f"{full_text} {added}"
    # 印は、 本文と添付の行を並べた後に付ける (= 写真だけの発話にも付く。 決まりは pty_send_from_person)
    spoken = _voice_of(voice)
    full_text = _with_input_marks(session_id, full_text, spoken)
    result = await _send_with_attachments(session_id, full_text, idempotency_key, voice=spoken)
    operator_send.note_sent(session_id, ide_window, result)
    saved_files = [{"name": s["name"], "path": s["path"]} for s in saved]
    return operator_send.with_ide_line({**result, "saved_files": saved_files}, ide_window, added)


async def _send_with_attachments(session_id: str, text: str, idempotency_key: str | None, *,
                                 voice: str | None) -> dict:
    """Send the text of a message with attachments, the way its tab takes it now."""
    if (held := hold_while_launching(session_id, text, idempotency_key)) is not None:
        return held
    # launcher の新しい会話: 最初の本文で claude を起動する (= `first_message.py`)。
    if (launched := await launch_with_first_message(session_id, text, idempotency_key)) is not None:
        return launched
    # text 経路と同じ共通部 (= 1 通ずつ、 2 段送信、 到達確認、 窓の見張り)。 添付経路は本文が長い (= path 追記で伸びる)
    # ので paste / Enter 競合の懸念はむしろ大きい。
    result = await _send_message(session_id, text, None, hold=True, sender=None, answers_choice=False,
                                 releasing=False, send_id=idempotency_key, voice=voice)
    _note_operator_send(session_id, result)
    return result
