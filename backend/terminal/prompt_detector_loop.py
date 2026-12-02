"""prompt_detector を全 tmux session に対して 500ms 周期で走らせる background loop。

Phase 1 で作った pure ``analyze()`` を、 実 tmux session lifecycle と接続する層。

責務:
    - 生きてる tmux session を列挙し、 各 pane で ``alternate_on`` + ``capture-pane``
      snapshot を取る
    - ``analyze()`` に食わせて Verdict を得る
    - 前回状態と比較し、 遷移した時だけ ``jsonl_event_broadcaster`` に
      ``prompt_state`` event を publish (= 連発抑制)
    - 遷移先が「入力待ち」 系 (= TEXT_PROMPT / INLINE_TUI / TUI) なら Web Push 発火
    - session 消滅時に state を掃除

PWA は SSE 経路で ``prompt_state`` event を受けて chip UI を更新する (= Phase 3)。

なぜ既存 ``monitor_all_sessions_loop`` と分離するか:
    - あちらは JSONL tail (= claude の応答) を追う責務、 tmux poll (= 出力画面)
      とは別 subsystem
    - poll 周期が違う (500ms vs 変動 400ms-2s)、 失敗時 quarantine 方針も違う
    - 障害を独立させる (= 片方の bug が両方の subsystem を落とさない)
"""
from __future__ import annotations

import asyncio
import logging

from backend.permission_window import window_hold, window_screen, window_state
from backend.push.push import broadcast_push, notification_title_for
from backend.observability.metrics import metrics
from backend._common.state import (
    jsonl_event_broadcaster,
    sessions_meta,
    sessions_overview,
    stream_states,
)
from backend.terminal.prompt_detector import (
    DetectorConfig,
    DetectorState,
    PromptState,
    TailSnapshot,
    Verdict,
    analyze,
    extract_spinner_elapsed,
    update_pane_working,
)
from backend.terminal.ansi_text import strip_ansi
from backend.terminal.runner import (
    _tmux_session_name,
    capture_pane_ansi_tail,
    get_pane_alternate_on,
    has_tmux_session,
    list_pane_alternate_states,
)

logger = logging.getLogger(__name__)

# poll 周期。 tmux コマンドは軽量、 実測で 10 pane / 200ms 以下想定なので 500ms で
# 余裕を持たせる。 頻度上げれば遷移遅延が減るが、 idle threshold (2s / 5s) 相対で
# 500ms は十分細かい。
POLL_INTERVAL_SEC: float = 0.5

# IDLE 継続中の session の poll 間隔 (= 適応 poll、 2026-07-06 資源監査)。 capture-pane
# subprocess が backend CPU の主成分で、 アイドル session の 500ms 監視は過剰。 IDLE 中は
# 2s に伸ばし、 ユーザ入力 (= note_user_input) / poke_now で即時復帰する。 トレードオフ =
# 「完全アイドルの pane に突然 prompt が湧く」 ケースの検出遅延が最大 2s になるだけ
# (= prompt は直近の活動に随伴するのが大半、 入力送信で即 fast poll に戻る)。
IDLE_POLL_INTERVAL_SEC: float = 2.0

# sid → 次に poll してよい loop 時刻。 無い sid は即 poll 対象。
_next_poll_at: dict[str, float] = {}


def _due_sessions(sids: list[str], next_poll_at: dict[str, float], now: float) -> list[str]:
    """今回 poll する sid (= 次 poll 時刻に達したもの。 時刻の無い sid は即 poll) を、 sids の順で返す (= pure、 test 対象)。"""
    return [sid for sid in sids if now >= next_poll_at.get(sid, 0.0)]


def _poll_interval_for(state: DetectorState | None) -> float:
    """session の現在 state から次 poll までの間隔を返す (= pure、 test 対象)。"""
    if state is not None and state.current_state == PromptState.IDLE:
        return IDLE_POLL_INTERVAL_SEC
    return POLL_INTERVAL_SEC

# Push を発火する遷移先の集合。 IDLE や ACTIVE / TUI 復帰 (= 元に戻っただけ) は push しない。
_PUSH_TRIGGER_STATES: frozenset[PromptState] = frozenset(
    {PromptState.TEXT_PROMPT, PromptState.INLINE_TUI}
)

# 全 loop 共有の per-session detector state。 module 変数にしてるのは
# ``note_user_input`` を route から直呼びできるようにするため (= grace period を
# route 側でその場で反映)。
_detector_states: dict[str, DetectorState] = {}
_config = DetectorConfig()


def is_waiting_input(sid: str) -> bool:
    """sid が「入力待ち」 (= TEXT_PROMPT / INLINE_TUI) か。

    overview payload の waiting_input に載せる (= 2026-07-15)。 統合 transport は
    未購読 sid の chat event を配らないため、 ドロワーの質問待ちバッジが messages
    由来だけだと裏セッションで点かない。 detector は全 sid を常時見ているので、
    ここを overview 経由の軽量フラグとして配る (= 全配信には戻さない)。"""
    st = _detector_states.get(sid)
    return st is not None and st.current_state in _PUSH_TRIGGER_STATES

# per-sid の「最後に組んだ prompt_state event」。 SSE 接続開始時の snapshot 配信用
# (= prompt_state は JSONL に無い ephemeral event なので reconnect replay に乗らない。
# 切断中に「復帰」 遷移を取りこぼした client の banner が stale のまま残る事故への根治)。
# seed tick でも保存する (= publish はしないが snapshot は現実を映す)。
_last_events: dict[str, dict] = {}


def current_prompt_event(session_id: str) -> dict:
    """指定 sid の現在の prompt_state event (= SSE 接続時の初期 snapshot 用)。

    detector が値を持たない sid (= 未 tick / session 消滅で掃除済) は「active」 の合成
    event を返す (= client 側の stale banner を確実に消す)。 返り値は copy (= caller の
    envelope 注入で保持側を汚さない)。
    """
    ev = _last_events.get(session_id)
    if ev is not None:
        return dict(ev)
    return {
        "type": "prompt_state",
        "sid": session_id,
        "state": PromptState.ACTIVE.value,
        "category": None,
        "excerpt": "",
        "bypass_mode_visible": False,
        "reason": "snapshot:no-state",
        "input_mode": "none",
        "options": [],
        "key_requires_enter": False,
    }


def note_user_input(session_id: str) -> None:
    """user が tmux にキー送信した瞬間を記録する (= tier C の grace period 用)。

    ``terminal/routes.py`` の pty_send 系 endpoint が ``tmux_send_keys`` を叩いた
    直後に呼ぶ。 backend の内部再送 (= confirm の Enter 救済) では呼ばない (= あちらは
    「ユーザが入力した」 わけではないので grace を掛けると同じ prompt を隠しかねない)。
    """
    state = _detector_states.get(session_id)
    if state is None:
        # まだ detector が初回 snapshot を撮ってないケース。 loop の次 tick で state
        # が作られるので、 先回りで作っておく (= 直後に来る tick の grace を活かす)。
        state = DetectorState()
        _detector_states[session_id] = state
    loop = asyncio.get_running_loop()
    state.record_input_sent(loop.time())
    # 入力 = 活動。 IDLE で伸びてた poll を即 fast に戻す (= 適応 poll の復帰 trigger)。
    _next_poll_at.pop(session_id, None)


def note_turn_ended(session_id: str) -> None:
    """The tab's turn ended (= its `Stop` hook): forget that the spinner was alive. A spinner line the screen still shows
    for a moment has the same elapsed seconds as at the last look, and would otherwise count as alive for three more seconds
    from the last change; the next turn's spinner counts up, so it is seen at the first look."""
    state = _detector_states.get(session_id)
    if state is not None:
        state.last_spinner_change_at = float("-inf")


def _build_event(sid: str, verdict: Verdict) -> dict:
    # `type` field は既存の processStreamEvent 側と整合させる (= 他 event と同じ規約)。
    return {
        "type": "prompt_state",
        "sid": sid,
        "state": verdict.state.value,
        "category": verdict.category.value if verdict.category else None,
        "excerpt": verdict.excerpt,
        "bypass_mode_visible": verdict.bypass_mode_visible,
        "reason": verdict.reason,
        # PWA quick-reply UI 用 (= Phase 4a)
        "input_mode": verdict.input_mode.value,
        "options": list(verdict.options),
        "key_requires_enter": verdict.key_requires_enter,
    }


def _push_title_for(verdict: Verdict) -> tuple[str, str] | None:
    """Web Push の (title, body) を verdict から作る。 push 対象外なら None。"""
    if verdict.state not in _PUSH_TRIGGER_STATES:
        return None
    if verdict.state == PromptState.INLINE_TUI:
        title = "⌨ Selection prompt"
        body = verdict.excerpt or "TUI is waiting for a choice."
    else:  # TEXT_PROMPT
        cat = verdict.category.value if verdict.category else "prompt"
        title = f"⏸ Waiting: {cat}"
        body = verdict.excerpt or "Terminal is waiting for input."
    return title, body


async def _tick_one(
    sid: str,
    exists: bool | None = None,
    alt: bool | None = None,
) -> None:
    """1 session 分の poll + analyze + event/push 発火。 例外は呼び出し側で catch。

    `exists` / `alt` は main loop が `list_pane_alternate_states` (= 全 session 一括
    1 subprocess) で先に取った値。 None なら per-session fallback (= poke_now / 一括
    取得失敗時) で自前取得する。 tmux subprocess は全部 `asyncio.to_thread` で event
    loop の外に逃がす (= 同期 subprocess.run が loop 全体を止めない)。
    """
    if exists is None:
        exists = await asyncio.to_thread(has_tmux_session, sid)
    if not exists:
        # session 消えてたら detector state も掃除して抜ける
        _detector_states.pop(sid, None)
        _last_events.pop(sid, None)
        _next_poll_at.pop(sid, None)
        window_state.forget_screen(sid)  # no pane: what the last look showed is gone
        await window_hold.patrol(sid)    # no pane, no claude: what is kept for the tab cannot arrive
        return

    if alt is None:
        alt = await asyncio.to_thread(get_pane_alternate_on, sid)
    if alt is None:
        # tmux が返さない (= 一時的に応答遅延) 場合は「不明」 として False 扱い
        alt = False
    metrics.inc("detector.captures")
    # 1 回の capture (-e) から plain / ANSI 両方を導出する (= 2 回 capture の行ズレ race 排除)。
    ansi = await asyncio.to_thread(capture_pane_ansi_tail, sid) or ""
    tail = strip_ansi(ansi)
    now = asyncio.get_running_loop().time()
    snapshot = TailSnapshot(alternate_on=alt, tail_text=tail, now_sec=now, ansi_tail=ansi)

    state = _detector_states.setdefault(sid, DetectorState())

    # 推論中の画面真値: TUI スピナー (= `Thinking… (1m 22s`) が生きて回っているか。
    # JSONL 簿記 (= session_status.update_busy) が拾えない queue 消化中の無言時間や
    # 行遅延を、 画面の実況で埋める (= 「推論中 = claude が考えている時」 の直接判定)。
    working = update_pane_working(state, extract_spinner_elapsed(tail), now)
    st_busy = stream_states.get(sid)
    if st_busy is not None and st_busy.pane_working != working:
        st_busy.pane_working = working
        sessions_overview.notify()

    prev_state = state.current_state
    verdict = analyze(snapshot, state, _config)
    # What the screen shows (a window, the input box, neither) is read once here: the client's knowledge of the window and
    # the messages kept for it follow it (= `window_state.note_screen`, `window_hold.patrol`).
    await window_state.look(sid, window_screen.read_screen(tail))
    if (shown := window_state.take_unpushed(sid)) is not None:
        # One push for each window, when the screen first shows it: no hook decides (a hook can end in no window), and the
        # text is the tool's name, not what it is asked to run.
        asyncio.create_task(broadcast_push(f"承認待ち: {shown.tool_name}", notification_title_for(sid), sid))
    await window_hold.patrol(sid)

    if not state.seeded:
        # 初回 tick: 既に「入力待ち」 状態で backend が起動しただけかもしれないので
        # 「発生 event」 として扱わない。 現状態を追認して押し黙る。 SSE / push
        # とも発火しない。 次 tick 以降が本番。 (= 2026-07-05 hotfix: restart 直後に
        # 全 session ぶんの push が発火する現象への対処)
        state.current_state = verdict.state
        state.last_excerpt = verdict.excerpt
        state.seeded = True
        # publish はしないが snapshot (= SSE 接続時の初期配信) は現実に合わせる
        _last_events[sid] = _build_event(sid, verdict)
        return

    state_transitioned = verdict.state != prev_state
    excerpt_changed = verdict.excerpt != state.last_excerpt

    if not state_transitioned and not excerpt_changed:
        return  # 変化ゼロ = 沈黙 (= 連発 publish 抑制)

    state.current_state = verdict.state
    state.last_excerpt = verdict.excerpt

    # SSE 経路 (= banner UI 用): 全遷移 + excerpt 変化を流す。 excerpt 変化のみでも
    # publish するのは Phase 4b (arrow picker) で ❯ 位置更新を banner に反映するため。
    event = _build_event(sid, verdict)
    _last_events[sid] = event
    metrics.inc("detector.publish")
    jsonl_event_broadcaster.publish(sid, dict(event))

    # 状態遷移は overview 購読者にも伝える (= waiting_input フラグの live 反映。
    # excerpt 変化だけでは打たない = 全接続 wake の頻度を抑える)。
    if state_transitioned:
        sessions_overview.notify()

    # Web Push: 「入力待ち」 系への **遷移** だけ (= excerpt 変化のみでは push しない)。
    # 元に戻る (= ACTIVE) 遷移では push しない。
    if state_transitioned:
        push_pair = _push_title_for(verdict)
        if push_pair is not None and window_state.is_open(sid):
            push_pair = None    # a permission window has its own push (= one per window)
        if push_pair is not None:
            title, body = push_pair
            # broadcast_push は async だが fire-and-forget (= loop を止めない)
            asyncio.create_task(broadcast_push(body, title, sid))


async def poke_now(sid: str) -> None:
    """指定 session の detector を今すぐ 1 回走らせる (= Phase 4b の re-poll)。

    quick-reply button を押した直後、 pane が即再描画されるはずだが、 poll cycle
    (500ms) を待つと ↑/↓ の反応がラグく感じる。 route 側から呼んで即 tick、 その場で
    SSE が新 excerpt を配信する。 短い遅延 (= 50-100ms) を先に置くのは pane の
    redraw を待つため (= send-keys 直後は反映されていない)。 例外は握りつぶす
    (= 通常 poll に任せる、 UX 上のノイズを避ける)。
    """
    try:
        await asyncio.sleep(0.08)
        await _tick_one(sid)
    except Exception:
        logger.debug("prompt_detector.poke_now failed sid=%s", sid, exc_info=True)


async def prompt_detector_loop() -> None:
    """全 session を巡回する main loop。 ``main.py`` の startup で create_task で起動。

    起動失敗 (= tmux 不在 / helper が None) は次 tick で復帰試行。 個別 session の
    例外は log だけして他 session を継続 (= 1 pane の misbehavior が全体を止めない)。
    """
    logger.info("prompt_detector_loop started (interval=%.2fs)", POLL_INTERVAL_SEC)
    try:
        while True:
            try:
                await asyncio.sleep(POLL_INTERVAL_SEC)
                # sessions_meta 側で消えた sid の detector state を掃除
                for stale in [s for s in _detector_states if s not in sessions_meta]:
                    _detector_states.pop(stale, None)
                    _last_events.pop(stale, None)
                    _next_poll_at.pop(stale, None)
                # 適応 poll: IDLE 継続中の sid は次 poll 時刻まで skip (= capture-pane subprocess を
                # 撃たない)。 全 session が待ちの tick は、 下の一括取得も撃たない。
                now = asyncio.get_running_loop().time()
                due = _due_sessions(list(sessions_meta.keys()), _next_poll_at, now)
                if not due:
                    continue
                # 存在 + alternate_on は全 session 一括 1 subprocess で先取り
                # (= per-session の has-session + display-message を tick から消す)。
                # None (= tmux 不在 / 失敗) は _tick_one の per-session fallback。
                alt_map = await list_pane_alternate_states()
                for sid in due:
                    try:
                        if alt_map is None:
                            await _tick_one(sid)
                        else:
                            name = _tmux_session_name(sid)
                            await _tick_one(
                                sid,
                                exists=name in alt_map,
                                alt=alt_map.get(name),
                            )
                        _next_poll_at[sid] = now + _poll_interval_for(
                            _detector_states.get(sid)
                        )
                    except Exception:
                        logger.exception("prompt_detector: tick failed sid=%s", sid)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("prompt_detector_loop outer iteration failed")
    except asyncio.CancelledError:
        logger.info("prompt_detector_loop cancelled")
        raise
