"""claude CLI hooks の受信エンドポイント (= Web Push 接続経路)。

claude CLI は `~/.claude/settings.json` の `hooks` 配下に登録された command を、
イベント発生時に shell で起動し、 JSON payload を stdin で渡す
(= https://code.claude.com/docs/en/hooks)。

設定側 (= ユーザ環境) で `Stop` / `Notification` 等の hook に
    curl -sS -X POST http://localhost:8765/hooks/event --data-binary @-
を仕込めば、 本エンドポイントが受け取って Web Push に翻訳する。 PTY 経由で動かしてる
claude でも、 turn 完了 / 通知ダイアログ等の契機を PWA 側に届けられる。

session_id 解決:
    claude payload の `session_id` は claude 内部の uuid であり PWA session
    (= chat タブ識別子) とは別。 PWA session への解決は payload の `cwd` →
    AGENTS[<pwa_id>].cwd の逆引きで行う。 マッチしなければ「default」 (= 最初の
    agent) にフォールバック。
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from backend._common.local_door import from_this_machine
from backend.ask import turn_waiters
from backend.speech.speech import VOICE_INPUT_MARK, VOICE_OPEN_CONTEXT
from backend.push.push import broadcast_push, notification_title_for
import backend.jsonl.jsonl_watcher as jsonl_watcher  # backend-F-40: 旧版は関数内 import で循環回避
from backend.jsonl.session_status import (
    apply_immediate_stop as _apply_immediate_stop,
)
from backend._common.busy_mark import lower_busy_at_stop, raise_busy_at_prompt
from backend._common.prose_language import foreign_prose
from backend._common.tab_landing import note_landed
from backend._common.state import is_voice_open, session_language, sessions_meta
from backend.terminal import input_ready, pty_discover
from backend.terminal.prompt_detector_loop import note_turn_ended
from backend.terminal.pty_discover import runs_inside_another_claude
from backend.cli.claude_sessions import pid_of_conversation
from backend.sleep.sleep_mark import clear_when_awake
from backend.sleep.sleep_sensors import note_woken
import backend.rollover.rollover as rollover
from backend.cache_warm import warm_mark, warm_patrol
from backend.cache_warm.warm_envelope import is_warm_prompt
from backend.permission_window import window_state
from backend.permission_window.window_table import PLAN_TOOL, QUESTION_TOOL

# backend-F-40 注記: jsonl_watcher は hooks を import しない (= confirm_bind → _save_bindings
# のみ、 hook 経路と無関係) ので module-level import で循環しない。 旧版は防御的に関数内
# import していたが、 結果として hot path で毎回 module lookup を払い、 import error の
# 発見も遅らせていた。 module-level に上げて 1 度だけ評価する。

logger = logging.getLogger(__name__)

router = APIRouter()


def _pwa_session_for_claude_sid(claude_sid: str | None) -> str | None:
    """claude が hook payload で渡してくる claude session_id (= JSONL ファイル名と一致)
    を逆引きして、 PWA タブ識別子 (= `ses_xxxx`) を返す。

    逆引き元は `jsonl_watcher` の confirmed bindings。 これは SessionStart hook 経由で
    X-PWA-SID header 付き curl が来た時のみ書き込まれる確定経路で、 Desktop App /
    ターミナル直叩きの claude は PWA_SID env を持たず SessionStart で弾かれるため
    bindings に入らない (= 構造的に紐付け不可)。 旧実装の statusline map 逆引きは
    map ファイルが古い claude_sid を保持していて誤マッチを起こすケースが実機で確認
    された (= 2026-05-28 ログで Desktop App resume の claude_sid が PWA タブに誤紐付け)
    ため廃止する。

    マッチしなければ None (= Web Push 抑制)。
    """
    if not claude_sid:
        return None
    try:
        bindings = jsonl_watcher.list_bindings()
    except Exception:
        logger.exception("_pwa_session_for_claude_sid: list_bindings failed")
        return None
    # backend-F-23: 旧版は per-hook で bindings dict 全件を線形 scan していた。 binding
    # 数は通常 < 30 程度だが、 hook 発火頻度が高い (= 1 turn で Stop / Notification /
    # PreToolUse 等が短時間に並ぶ) のと、 各 entry で stem 計算が要るので一括 reverse 化
    # した方が分かりやすい。 GC コストを払っても hot path 内で 1 dict 作るだけなので軽い。
    for pwa_sid, info in bindings.items():
        if not info or not info.get("confirmed"):
            continue
        jsonl_path = info.get("jsonl_path")
        if not jsonl_path:
            continue
        # claude CLI の JSONL ファイル名は `<claude_session_id>.jsonl` 規約。
        if Path(jsonl_path).stem == claude_sid:
            return pwa_sid
    return None


def _truncate(text: str, limit: int = 140) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


@router.post("/hooks/event", response_model=None)
async def hooks_event(request: Request) -> dict | PlainTextResponse:
    """claude CLI の hook の受け口 (= 中身は `_hooks_event`)。

    query `reply=text` の時は、 agent へ渡す文 (= 結果の `context`。 無ければ空) だけを素の文で返す。 hook の command
    が curl の出力をそのまま流せば、 claude はそれをその turn の文脈に足す (= UserPromptSubmit の hook の stdout)。
    """
    result = await _hooks_event(request)
    if request.query_params.get("reply") == "text":
        return PlainTextResponse(result.get("context", ""))
    return result


def _started_inside_the_tabs_claude(claude_sid: str | None) -> bool:
    """Whether the claude of `claude_sid` runs under another claude. False when its record or process cannot be read
    (= it is bound, as before)."""
    pid = pid_of_conversation(claude_sid) if claude_sid else None
    return pid is not None and runs_inside_another_claude(pid)


async def _hooks_event(request: Request) -> dict:
    """claude CLI が hook で叩いてくる JSON を受けて Web Push に変換する。

    対応イベント (= 初期実装):
        - Stop: turn 完了。 payload.output を通知本文に
        - Notification: 通知ダイアログ系。 payload.message を通知本文に
        - UserPromptSubmit: turn 開始。 自動の入れ替えの見張りを起こす (= `backend/rollover/rollover.py`)。 会話が開いているのに
          頭に声で聞いている印の無い turn (= 別のタブからの連絡・自動の入れ替え・裏の作業の知らせ) には、 そう伝える
          1 行を `context` に返す
    その他のイベントは受信ログだけ残して 200 OK を返す (= claude の hook を
    詰まらせない、 後で対応イベントを増やしていく)。

    セキュリティ: 本 endpoint は claude CLI の `~/.claude/settings.json` hook が
    `http://localhost:8765/hooks/event` を叩く前提。 tailnet 経由で偽 hook を投げると
    JSONL bind を任意ファイルに書き換えられる経路があるため、 この機械の program からだけ受ける
    (= `tailscale serve` が流した要求は断る)。
    """
    # The address alone is not enough: `tailscale serve` hands tailnet requests on from localhost
    # (`_common.local_door`).
    if not from_this_machine(request):
        logger.warning("hooks/event rejected: client=%s forwarded=%s",
                       request.client.host if request.client else None, request.headers.get("x-forwarded-for"))
        raise HTTPException(status_code=403, detail="hooks accepted only from localhost")
    try:
        payload = await request.json()
    except Exception:
        body = await request.body()
        logger.warning("hooks/event: invalid JSON body, len=%d", len(body))
        return {"ok": False, "reason": "invalid_json"}

    event = payload.get("hook_event_name") or "?"
    claude_sid = payload.get("session_id")
    cwd = payload.get("cwd")

    # 確定 binding (= 全イベント共通)。 claude の hook は **どのイベントでも** payload に
    # transcript_path を載せ、 PWA spawn が tmux env に注入した PWA_SID から X-PWA-SID
    # header が全イベントに付く (= PWA タブの claude だけがここを通る、 Desktop / ターミナル
    # 直叩きは header 無し)。 よって「そのタブの claude 自身が報告した transcript」 という
    # 100% 確定の事実だけで pwa_sid → jsonl を毎回確定できる。 backend 再起動後も最初の
    # hook 1 発で正しい jsonl に自己修復するので、 birthtime / cwd による確率紐付けは不要。
    pwa_sid_hdr = request.headers.get("x-pwa-sid", "").strip()
    transcript = payload.get("transcript_path")
    # 二重ロック: (1) X-PWA-SID header は PWA spawn が注入した PWA_SID env からのみ非空に
    # なる (= Desktop App / ターミナル直叩きは `${PWA_SID:-}` が空 or header 自体無し)。
    # (2) さらに header 値が **実在する PWA セッション id** の時だけ bind する。 これで
    # 万一 PWA 由来でない claude が値を送っても、 登録済セッションでなければ弾く
    # (= Desktop App 公式と PWA の取り違えを構造的に不可能にする)。
    bound_path = None
    if pwa_sid_hdr and transcript and pwa_sid_hdr in sessions_meta:
        if await asyncio.to_thread(_started_inside_the_tabs_claude, claude_sid):
            # A claude a tool of the tab's own claude started (= `claude -p` in a Bash call) carries the tab's PWA_SID
            # too. It is not the tab's conversation: binding it would put the tab on that conversation.
            logger.info("hooks/event from a claude inside the tab's claude, not bound: event=%s pwa_sid=%s claude_sid=%s cwd=%s",
                        event, pwa_sid_hdr, claude_sid, cwd)
            return {"ok": True, "ignored": "inside_another_claude"}
        bound_path = jsonl_watcher.confirm_bind(pwa_sid_hdr, claude_sid or "", transcript)

    # SessionStart: PWA タブ起動時に発火する確定 binding 経路。 PWA spawn 時に tmux
    # session env に `PWA_SID=ses_xxx` を注入してるので、 PWA タブで起動した claude が
    # 呼ぶ hook だけ X-PWA-SID header を持つ (= Desktop App / ターミナル直叩きの claude は
    # PWA_SID env が無いので header が空 → ここで弾かれる)。 /clear で source=clear で
    # 再発火するので新 claude_sid に自動追従する。
    # PreToolUse(AskUserQuestion): 質問が表示された瞬間にリアルタイム発火する
    # (= JSONL は回答まで flush されないので tail では検出不可、 実測で確認済み)。

    # PWA 判定は X-PWA-SID header (= statusline map 逆引きに依存しない確定経路、
    # SessionStart と同じ)。 tool_use_id は payload に無いので None で立て、 回答後 flush
    # の JSONL AskUserQuestion tool_use 行から補完する (= jsonl_routes._mutate_agent_status)。
    # backend-F-30 / crosscut-F-15: hook event 分岐は HOOK_HANDLERS registry で dispatch
    # する。 各 handler は HookContext を受け取り、 結果 dict (= 200 OK body) を返す。
    # PWA session 解決が要らない early handler (= PreToolUse / SessionStart) は
    # `needs_pwa_session=False`、 通知系 (= Stop / Notification) は True で登録し、
    # dispatcher 側で pwa_session_id 解決 + 未解決時の non_pwa_session ack を集中処理する。
    ctx = HookContext(
        payload=payload,
        event=event,
        claude_sid=claude_sid,
        cwd=cwd,
        pwa_sid_hdr=pwa_sid_hdr,
        transcript=transcript,
        bound_path=bound_path,
    )
    spec = HOOK_HANDLERS.get(event)
    if spec is not None and not spec.needs_pwa_session:
        return await spec.handler(ctx)

    # PWA 経由で起動した claude セッションだけ通知する。 claude CLI の hook 設定は
    # `~/.claude/settings.json` 経由でグローバルなので、 デスクトップ公式 / ターミナル
    # 直叩きでも curl が飛んでくる。 confirmed binding に登録された claude_sid のみが
    # PWA 経由なので、 ここで厳密判別して除外する。
    pwa_session_id = _pwa_session_for_claude_sid(claude_sid)
    if pwa_session_id is None:
        logger.info(
            "hooks/event ignored (not a PWA session): event=%s claude_sid=%s cwd=%s",
            event, claude_sid, cwd,
        )
        return {"ok": True, "ignored": "non_pwa_session"}

    logger.info(
        "hooks/event recv: event=%s claude_sid=%s cwd=%s -> pwa_sid=%s",
        event, claude_sid, cwd, pwa_session_id,
    )
    ctx.pwa_session_id = pwa_session_id
    ctx.title = notification_title_for(pwa_session_id)

    if spec is not None and spec.needs_pwa_session:
        return await spec.handler(ctx)

    # 未対応イベントは受信ログだけ残して通す
    return {"ok": True, "ignored": event}


# --- backend-F-30 / crosscut-F-15: HOOK_HANDLERS registry ----------------
# 旧版は `if event == "X": ...` の長い if-elif で event 分岐を hooks_event 内に直書きしていた
# (= 新 event 追加で関数本体に手を入れる必要 / event ごとの責務が交じる)。 registry に
# 分離することで「event 名 → handler」 1 行 register で増やせる + handler 単位の test が
# 書きやすい (= context 1 個渡せば良いので fixture 最小)。
#
# 新 hook 追加方法:
#   1. `async def _handle_xxx(ctx: HookContext) -> dict:` を本 file or 別 file で定義
#   2. `HOOK_HANDLERS["XxxEventName"] = _HookSpec(handler=_handle_xxx, needs_pwa_session=...)`
#   3. mutate が必要なら `backend.jsonl.session_status` に apply_* helper を新設してから
#      handler が呼ぶフォーマット (= mutate 経路 1 本化哲学)。


@dataclass
class HookContext:
    """1 hook 呼出ぶんの解析済 context。 handler が直接 payload / header を再読しない
    よう、 dispatcher 側で 1 度だけ抽出する。"""
    payload: dict
    event: str
    claude_sid: str | None
    cwd: str | None
    pwa_sid_hdr: str
    transcript: str | None
    bound_path: Optional[Path]
    # dispatcher が pwa_session 解決後に埋める (= needs_pwa_session=True の handler 専用)
    pwa_session_id: str | None = None
    title: str = ""


@dataclass
class _HookSpec:
    handler: Callable[[HookContext], Awaitable[dict]]
    needs_pwa_session: bool


async def _handle_pre_tool_use(ctx: HookContext) -> dict:
    """PreToolUse: 質問が表示された瞬間にリアルタイム発火する (= JSONL は回答まで flush
    されないので tail では検出不可)。
    """
    payload = ctx.payload
    tool_name = payload.get("tool_name")
    # Phase 2 (= 2026-07-06): PreToolUse での pending_question 先行 set は退役。
    # 質問の frontend 表示は JSONL 由来の SSE `ask_user_question` event が真値で、
    # ライブ回答 UI は prompt detector banner が担う。
    return {"ok": True, "observed": tool_name}


async def _handle_session_start(ctx: HookContext) -> dict:
    """SessionStart: PWA タブ起動時に発火する確定 binding 経路。 PWA spawn が tmux env に
    `PWA_SID=ses_xxx` を注入してるので、 PWA 経由 claude だけ X-PWA-SID header を持つ。
    """
    source = ctx.payload.get("source")
    if not ctx.pwa_sid_hdr:
        logger.info(
            "SessionStart ignored (no PWA_SID): claude_sid=%s source=%s cwd=%s",
            ctx.claude_sid, source, ctx.cwd,
        )
        return {"ok": True, "ignored": "non_pwa_session"}
    if not ctx.transcript:
        logger.warning(
            "SessionStart missing transcript_path: pwa_sid=%s claude_sid=%s",
            ctx.pwa_sid_hdr, ctx.claude_sid,
        )
        return {"ok": False, "reason": "no_transcript_path"}
    # 確定 binding は dispatcher 共通ブロックで実施済 (= header + transcript + 実在 session の時)。
    # backend-F-70: 共通ブロックで bind 失敗 (= sid 未登録 等) ならここで 1 度だけ warn。
    # 旧版は confirm_bind を SessionStart 内でも呼んで二重呼出していたのを集約。
    if not ctx.bound_path:
        logger.warning(
            "SessionStart bind skipped (sid not registered yet?): pwa_sid=%s claude_sid=%s",
            ctx.pwa_sid_hdr, ctx.claude_sid,
        )
    # claude 本体が起動を通知した = このタブへの打鍵を解禁する。 restart 直後の窓で
    # 送信を待たせている側がここで起きる (= `backend/terminal/input_ready.py`)。
    input_ready.mark_ready(ctx.pwa_sid_hdr)
    # A new conversation has none of the windows of the one before it.
    window_state.close_all(ctx.pwa_sid_hdr, "session_start")
    # An ask that cleared, resumed or branched the conversation types its text once the new one is open (`backend/ask/`).
    turn_waiters.conversation_opened(ctx.pwa_sid_hdr, ctx.claude_sid)
    # A conversation was just opened in the tab (= also `/resume` inside a running claude, which starts no process):
    # its quiet time starts over, or an old conversation reopened by hand would be put to sleep within a minute.
    note_woken(ctx.pwa_sid_hdr)
    # The claude that started is awake, so the sleep mark of the tab comes off now and not at the patrol's next look.
    # It is not in `mark_ready`, which a failed start and a re-attach call too.
    await _clear_sleep_mark(ctx)
    # A claude may start after the backend stopped looking for it, or replace the one it saw, so the tier
    # (= what the list and the memo follow) is read again from the claude that just started.
    asyncio.create_task(pty_discover.refresh_tier(ctx.pwa_sid_hdr))
    logger.info(
        "SessionStart bound: pwa_sid=%s source=%s claude_sid=%s -> %s",
        ctx.pwa_sid_hdr, source, ctx.claude_sid,
        ctx.bound_path.name if ctx.bound_path else None,
    )
    return {"ok": ctx.bound_path is not None, "pwa_sid": ctx.pwa_sid_hdr,
            "bound": str(ctx.bound_path) if ctx.bound_path else None}


async def _clear_sleep_mark(ctx: HookContext) -> None:
    """Take the sleep mark off the tab of a SessionStart; a failure is logged and does not break the hook's answer."""
    meta = sessions_meta.get(ctx.pwa_sid_hdr)
    if meta is None:
        return
    try:
        await clear_when_awake(meta, bound_claude_sid=ctx.claude_sid)
    except Exception:
        logger.exception("SessionStart: the sleep mark was not taken off: pwa_sid=%s", ctx.pwa_sid_hdr)


async def _handle_stop(ctx: HookContext) -> dict:
    """Stop: turn 完了。 apply_immediate_stop で agent_status を即時収束、 broadcast_push
    を fire-and-forget。"""
    payload = ctx.payload
    # Stop hook payload は `last_assistant_message` に直近の assistant 発言全文を載せる
    # (= 2026-05-24 実機ダンプで確認、 spec で `output` ではない)。
    body_raw = payload.get("last_assistant_message") or payload.get("output") or ""
    body = _truncate(body_raw) if body_raw else "(turn 完了)"
    # turn 完了の即時化 (= backend-F-12)。 mutate 経路は session_status 1 本に絞る。
    assert ctx.pwa_session_id is not None  # dispatcher が解決済
    _apply_immediate_stop(ctx.pwa_session_id)
    # The tab is not working any more, whether or not the record's watcher and the screen's spinner have caught up: an ask
    # that answers now is followed by the next one at once. Before the ask's wait ends (= below), so the answer finds it so.
    if lower_busy_at_stop(ctx.pwa_session_id):
        note_turn_ended(ctx.pwa_session_id)
    # A turn that ended has no window open.
    window_state.close_all(ctx.pwa_session_id, "stop")
    # An ask waiting on this tab takes the turn's last answer as it is (= before the push's checks).
    turn_waiters.turn_ended(ctx.pwa_session_id, body_raw, ctx.claude_sid)
    rollover.turn_ended(ctx.pwa_session_id)
    # The turn of a warm the client typed rings nothing: it only kept the cache warm (= its cost goes to the log).
    warmed_at = warm_mark.remove(ctx.pwa_session_id)
    if warmed_at is not None:
        asyncio.create_task(warm_patrol.note_answered(ctx.pwa_session_id, warmed_at))
    else:
        # The tab landed (= what the conversation list orders its folder by); a warm's turn is no landing.
        note_landed(ctx.pwa_session_id)
    # 設定した言語でない地の文は、 画面と同じく通知にも出さない (= 言い直させる hook が在れば、
    # 言い直した返事の turn 完了で改めて届く)。
    if warmed_at is not None:
        return {"ok": True, "pushed": None, "held": "cache_warm"}
    if foreign_prose(body_raw, session_language(ctx.pwa_session_id)):
        return {"ok": True, "pushed": None, "held": "foreign_prose"}
    # fire-and-forget: webpush 送信は数百 ms かかる場合があるので hook の curl を待たせない。
    asyncio.create_task(broadcast_push(body, ctx.title, ctx.pwa_session_id))
    return {"ok": True, "pushed": "Stop"}


async def _handle_user_prompt_submit(ctx: HookContext) -> dict:
    """UserPromptSubmit: そのタブが推論を始めた (= 人の発話でも、 別のタブからの連絡でも)。 自動の
    入れ替えの見張りを待たずに起こす (= 見回りの間に終わる短い推論でも、 割合を超えていれば頼める)。"""
    assert ctx.pwa_session_id is not None
    rollover.turn_started(ctx.pwa_session_id)
    # The pair of the `Stop` that lowers the mark: the one that arrives last wins.
    raise_busy_at_prompt(ctx.pwa_session_id)
    result = {"ok": True, "observed": "UserPromptSubmit"}
    # 人の発話は、 会話が開いていれば送信口が印を付けている。 印の無い turn は人の発話ではないので、 返事が声で
    # 聞かれる事をここで伝える (= agent は 🔊 も 🎙 も見えない)
    prompt = ctx.payload.get("prompt")
    # A prompt that is not the warm makes the turn the operator's or a message's: it rings and marks as any other.
    if not is_warm_prompt(prompt):
        warm_mark.remove(ctx.pwa_session_id)
    if is_voice_open(ctx.pwa_session_id) and not (isinstance(prompt, str) and prompt.startswith(VOICE_INPUT_MARK)):
        result["context"] = VOICE_OPEN_CONTEXT
    return result


async def _handle_notification(ctx: HookContext) -> dict:
    """Notification: 通知ダイアログ系。 generic な「待ち」 通知は skip。"""
    message = ctx.payload.get("message") or ""
    if not message:
        return {"ok": True, "ignored": "empty_message"}
    msg_lower = message.lower()
    if "is waiting" in msg_lower or "needs your input" in msg_lower:
        return {"ok": True, "ignored": "generic_waiting"}
    body = _truncate(message)
    assert ctx.pwa_session_id is not None
    if window_state.is_open(ctx.pwa_session_id):
        # The window has its own push (= one per window, from its `PermissionRequest`): this one would be a second.
        return {"ok": True, "ignored": "permission_window"}
    asyncio.create_task(broadcast_push(body, ctx.title, ctx.pwa_session_id))
    return {"ok": True, "pushed": "Notification"}


async def _handle_permission_request(ctx: HookContext) -> dict:
    """PermissionRequest: Claude Code is about to show a permission window (or a question, or a plan to approve). The hook
    answers nothing, so the window stays Claude's own: this keeps the tool's whole input for the screen to show
    (`permission_window/window_state.py`). It is no evidence that a window is open (a hook can end in no window at all: the
    screen says that, and the push is sent when the screen first shows the window) and is taken only from the tab whose
    conversation the claude is in (the tab's id in the header is the one the conversation is bound to). A question and a
    plan approval have a screen of their own: they are noted, not shown, so that the window of one is known for what it is
    before the record holds its call."""
    assert ctx.pwa_session_id is not None
    tool_name = ctx.payload.get("tool_name") or ""
    if ctx.pwa_sid_hdr != ctx.pwa_session_id:
        logger.warning("PermissionRequest ignored: the tab in the header is not the one the conversation is bound to "
                       "header=%s bound=%s", ctx.pwa_sid_hdr, ctx.pwa_session_id)
        return {"ok": True, "ignored": "not_this_tabs_conversation"}
    if tool_name in CHOICE_TOOLS:
        window_state.note_choice_hook(ctx.pwa_session_id, tool_name)
        return {"ok": True, "observed": tool_name}
    await window_state.prepare(ctx.pwa_session_id)
    tool_input = ctx.payload.get("tool_input")
    window = window_state.open_window(ctx.pwa_session_id, tool_name, tool_input if isinstance(tool_input, dict) else {},
                                      ctx.payload.get("prompt_id"))
    if window is None:
        return {"ok": True, "ignored": "already_resolved"}
    return {"ok": True, "kept": "PermissionRequest", "window": window.number}


# The tools whose window is the screen's own (a plan to approve, a question to answer): recorded, never shown as a permission.
CHOICE_TOOLS = frozenset({QUESTION_TOOL, PLAN_TOOL})

HOOK_HANDLERS: dict[str, _HookSpec] = {
    "PreToolUse": _HookSpec(handler=_handle_pre_tool_use, needs_pwa_session=False),
    "SessionStart": _HookSpec(handler=_handle_session_start, needs_pwa_session=False),
    "Stop": _HookSpec(handler=_handle_stop, needs_pwa_session=True),
    "UserPromptSubmit": _HookSpec(handler=_handle_user_prompt_submit, needs_pwa_session=True),
    "Notification": _HookSpec(handler=_handle_notification, needs_pwa_session=True),
    "PermissionRequest": _HookSpec(handler=_handle_permission_request, needs_pwa_session=True),
}
