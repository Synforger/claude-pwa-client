"""統合 stream (= 1 client 1 SSE 接続に全 channel を多重化、 2026-07-14 電力効率工事)。

旧構成はクライアント 1 台あたり SSE/WS を 4-5 本 (= /jsonl/stream/all +
/sessions/status/stream + /sessions/overview/stream + per-sid subagents + /views/ws)
常時張っていた。 本 endpoint はこれを 1 本の SSE + 制御 POST に畳む:

- GET  /stream/unified                : 多重化 SSE 本体 (= channel envelope で配信)
- POST /stream/unified/{conn}/control : 上り制御 (= jsonl 購読差替 / view 申告 / stop / subagents)

設計の柱:

1. **見ている sid だけ配る** (= 電力主犯だった全配信 fan-out の遮断)。 jsonl channel は
   接続時 query / control op で購読宣言された sid のみ流す。 タブ切替は再接続でなく
   「同一接続上で購読差替 + 差分 replay」。
2. **warmup も購読 sid だけ** (= 旧 /jsonl/stream/all は接続時に全 sid の PTY spawn を
   sweep していた。 未購読 sid は購読された時に ensure する)。
3. **views/ws の吸収**: 接続 = 生存。 SSE 切断で views 登録が自動消滅する性質は
   WS の TCP FIN と等価 (= stale 永久抑制バグが構造的に起きない)。
4. wire 契約: jsonl channel の `ev` は既存 sse-events.yaml の event をそのまま包む
   (= 中身の schema 変更なし)。 envelope 仕様は contracts/schema/unified-stream.yaml。

frame 形式 (= data 行 JSON、 SSE id 行は使わない。 offset は frame 内 pos が真値):

    {"ch":"sys","type":"hello","conn":"<id>"}
    {"ch":"sys","_hb":1}
    {"ch":"jsonl","pos":<int|null>,"ev":{...sse-event...}}
    {"ch":"jsonl","pos":null,"ev":{"type":"history_refetch","sid":"<sid>",...}}   # 流し直しが画面の位置まで届かなかった印
    {"ch":"status","data":{<sid>: {...}}}
    {"ch":"overview","data":{<sid>: {...}}}
    {"ch":"subagents","sid":"<sid>","data":{"subagents":[...],"workflows":[...]}}
    {"ch":"tickets","data":{"tickets":[...],"peers":{<machine>: {"waiting":N} | {"unreadable":true}}}}   # 頼みの票 (backend/tickets/ticket_feed.py)
    {"ch":"deck","data":{"revisions":{<book>: N},"your_turn":N}}   # Deck の帳面ごとの版と「あなたの番」の数 (backend/deck/doors/deck_feed.py)
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from backend import api_tabs
from backend.jsonl import chain, message_window
from backend.jsonl.routes import (
    HISTORY_WINDOW_MAX_ROWS,
    HISTORY_WINDOW_MESSAGES,
    _inject_envelope,
    _latest_jsonl,
    _parse_all_from,
    _shrink_tool_results,
)
from backend.observability.metrics import metrics
from backend.deck.doors import deck_feed, deck_wake
from backend.tickets import ticket_feed, ticket_wake
from backend._internal.stop_signal import BackendStopping
from backend.routes.overview import (
    _build_all_status,
    _build_sessions_overview,
    _mark_user_stopped,
)
from backend.routes.subagents import (
    _awatch_with_heartbeat,
    _build_subagents_payload,
    _dir_signature,
    _payload_has_running,
    _session_base,
)
from backend._common.state import (
    ALL_SUBSCRIBER_KEY,
    jsonl_event_broadcaster,
    session_language,
    sessions_meta,
    sessions_overview,
    views_by_conn,
    voices_by_conn,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# SSE keep-alive 間隔秒 (= jsonl/routes._SSE_KEEPALIVE_SEC と同方針。 client 側の黙死
# watchdog 65s に対して十分速い心拍。 test は monkeypatch で短縮する)。
KEEPALIVE_SEC = 25.0

# subagents watcher の fallback polling 間隔 (= watchfiles 不在環境)。
_SUBAGENTS_POLL_SEC = 1.0


@dataclass
class UnifiedConn:
    """1 client 接続分の状態 (= 購読 sid set + 配信 queue + 付随 task)。"""
    conn_id: str
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    jsonl_sids: set[str] = field(default_factory=set)
    # 接続時 query で宣言された購読の replay 開始 offset (= generator が live pump 起動後に
    # file を読む。 GET handler 時点で読むと「構築〜pump 購読」 の隙間の publish が恒久欠落する)
    initial_offsets: dict[str, int | None] = field(default_factory=dict)
    subagents_sid: str | None = None
    subagents_task: asyncio.Task | None = None


# conn_id → UnifiedConn。 接続 generator が register / cleanup する (= 制御 POST は
# ここを引いて対象接続の queue / 購読 set を触る)。
_conns: dict[str, UnifiedConn] = {}

# The item that ends a connection's stream, and whether the process is stopping (= a stream that opens then ends too).
_END = object()
_streams_ending = False


def accept_streams() -> None:
    """The app started: streams run until their client leaves."""
    global _streams_ending
    _streams_ending = False


def end_streams() -> None:
    """The process is stopping: each open stream ends by itself after what is queued, before the server's timeout
    cancels it. The client connects again as after any end of the stream."""
    global _streams_ending
    _streams_ending = True
    for conn in list(_conns.values()):
        conn.queue.put_nowait(_END)


def put_in_streams(sid: str, event: dict) -> int:
    """Put `event` of tab `sid` straight into the queue of each open stream that follows the tab, as the stream's own
    pump would (`jsonl` channel, no offset). Used at a stop, where what goes through `jsonl_event_broadcaster` reaches the
    queue after the end of the stream (= `end_streams`, which queues `_END` after what is put here). → how many streams."""
    count = 0
    for conn in list(_conns.values()):
        if sid in conn.jsonl_sids:
            conn.queue.put_nowait({"ch": "jsonl", "pos": None, "ev": event})
            count += 1
    return count


def _frame(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def _ensure_pty(sid: str) -> None:
    """購読 sid の claude 起動を保証 (= best-effort、 失敗は他 sid を巻き込まない)。"""
    from backend.terminal.routes import ensure_pty_session_for  # noqa: PLC0415
    try:
        await ensure_pty_session_for(sid)
    except Exception:
        # benign: PTY spawn is best-effort during subscribe; the tab still renders
        # from replayed history even if the spawn fails here.
        pass


# 走っている「端末の起動の保証」 (= 完了まで参照を持つ。 持たないと途中で回収され得る)。
_warmups: set[asyncio.Task] = set()


def _warm_ptys(sids: list[str]) -> None:
    """購読 sid の claude 起動を、 背景で保証する (= 呼んだ側を待たせない)。

    旧実装は「起動を保証 → 流し直し」 の順に待っていた。 保証は、 端末の記録が無い時
    (= backend 再起動の直後) に数秒かかる事が在り、 その間は会話が 1 行も届かなかった
    (= 2026-10-06 実機: 接続から流し直しまで 8 秒)。 流し直しは記録の file を読むだけで、
    端末の起動には依らない。 起動が要るのは「これから書かれる行」 の方で、 そちらは live の
    購読 (= 先に始めて在る) が拾う。 接続が切れても起動は最後まで走らせる (= タブを開いた
    事実は変わらない)。
    """
    # Only a Claude tab has a terminal to start: an API tab's id (= subscribed like any other) has none, and
    # `ensure_pty_session_for` would otherwise start one in the backend's own folder.
    sids = [sid for sid in sids if sid in sessions_meta]
    if not sids:
        return

    async def _run() -> None:
        for sid in sids:
            await _ensure_pty(sid)

    task = asyncio.create_task(_run())
    _warmups.add(task)
    task.add_done_callback(_warmups.discard)


def _replay_frames(sid: str, start: int | None) -> list[dict]:
    """1 sid の記録を start (= client offset、 無ければ直近の窓) から event frame 化。 Blocking (= the records are
    read from disk): callers run it in a thread, so that a slow disk on a loaded machine stalls only the screen that
    connects, not the event loop every tab's screen and terminal run on.

    読むのはタブの記録を古い順につないだ物で、 pos はその通しの位置 (= backend/jsonl/chain.py)。 画面を
    閉じている間に会話が入れ替わっても、 前の会話の残り (= 締めの作業と、 入れ替えの発話) から流れる。
    per-line の位置を pos に載せる (= client は frame ごとに offset を前進できる)。
    過去の行なので、 履歴 GET と同じに tool_result を縮める (= 画像の本体と長い本文を運ばない。 live は縮めない)。
    prompt_state snapshot も末尾に付ける (= 切断中の遷移取りこぼしを接続時に収束、
    旧 per-sid / all SSE と同じ規約)。

    窓は履歴 GET と同じ直近 HISTORY_WINDOW_MESSAGES 件で、 start が古くても広げない。 流すのは窓のうち start より
    後ろの行だけ (= 手前は画面が描き終えている。 start が今の終わりより先を指す時は窓をそのまま流す)。 start の
    直後の行が窓より前に在る時は、 画面が cache を捨てて履歴を取り直すための印 (= history_refetch) を先頭に
    1 つ載せる (= 窓より前は、 画面が上へ遡って読む)。 start が無い購読は窓が届いたかを測れないので印を載せない。
    """
    frames: list[dict] = []
    segments = api_tabs.record_segments(sid)
    if segments is None:
        segments = chain.segments(sid, _latest_jsonl(sid))
    window = message_window.read_window(
        segments, message_count=HISTORY_WINDOW_MESSAGES, max_rows=HISTORY_WINDOW_MAX_ROWS,
        language=session_language(sid))
    if start is not None and not window.reaches(start):
        frames.append({"ch": "jsonl", "pos": None, "ev": _inject_envelope({"type": "history_refetch"}, sid)})
    for row in window.after(start):
        for event in row.events:
            _inject_envelope(event, sid)
            _shrink_tool_results(event)
            frames.append({"ch": "jsonl", "pos": row.end, "ev": event})
    from backend.terminal.prompt_detector_loop import current_prompt_event  # noqa: PLC0415
    snap = _inject_envelope(current_prompt_event(sid), sid)
    frames.append({"ch": "jsonl", "pos": None, "ev": snap})
    return frames


async def _subagents_watcher(conn: UnifiedConn, sid: str) -> None:
    """subagents channel: sid の subagents/workflows 変化を watch して conn.queue へ push。

    実装は routes/subagents.py の per-sid SSE と同じ機構 (= watchfiles + signature 比較、
    ImportError 時は 1s polling fallback)。 初回 payload は即 push。
    """
    base = _session_base(sid)
    if base is None:
        return
    last_sig = await asyncio.to_thread(_dir_signature, base)
    last_payload = await asyncio.to_thread(_build_subagents_payload, base, sid)
    await conn.queue.put({"ch": "subagents", "sid": sid, "data": last_payload})
    watch_targets = [d for d in (base / "subagents", base / "workflows") if d.is_dir()]
    try:
        from watchfiles import awatch  # noqa: PLC0415
    except ImportError:
        awatch = None

    async def _maybe_push() -> None:
        nonlocal last_sig, last_payload
        sig = await asyncio.to_thread(_dir_signature, base)
        if sig != last_sig or _payload_has_running(last_payload):
            payload = await asyncio.to_thread(_build_subagents_payload, base, sid)
            if sig != last_sig or payload != last_payload:
                last_sig = sig
                last_payload = payload
                await conn.queue.put({"ch": "subagents", "sid": sid, "data": payload})

    if awatch is None or not watch_targets:
        while True:
            await asyncio.sleep(_SUBAGENTS_POLL_SEC)
            await _maybe_push()
    else:
        async for _ in _awatch_with_heartbeat(awatch, watch_targets, 5.0):
            await _maybe_push()


def _log_watcher_crash(task: asyncio.Task) -> None:
    """subagents watcher が例外死したら error log に残す (= cancel は正常経路なので除外)。"""
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("subagents watcher crashed", exc_info=exc)


def _stop_subagents_watcher(conn: UnifiedConn) -> None:
    if conn.subagents_task is not None:
        conn.subagents_task.cancel()
        conn.subagents_task = None
    conn.subagents_sid = None


async def _status_pump(
    conn: UnifiedConn,
    ev: asyncio.Event,
    last_status: str | None,
    last_overview: str | None,
) -> None:
    """status / overview channel: sessions_overview broadcaster で起きて diff 配信。

    旧 /sessions/status/stream + /sessions/overview/stream の接続毎 diff (= F-09) と
    同じ規約を 1 task に統合 (= 変化が無い channel は流さない)。 ev は generator 側が
    初期 snapshot 構築**前**に subscribe 済み (= 構築と購読の隙間の notify 取りこぼしなし)、
    last_* は初期 snapshot の serialized 形 (= 初回 notify での重複配信を抑止)。
    """
    try:
        while True:
            await ev.wait()
            ev.clear()
            status_payload = json.dumps(_build_all_status())
            if status_payload != last_status:
                last_status = status_payload
                await conn.queue.put({"ch": "status", "data": json.loads(status_payload)})
            overview_payload = json.dumps(_build_sessions_overview())
            if overview_payload != last_overview:
                last_overview = overview_payload
                await conn.queue.put({"ch": "overview", "data": json.loads(overview_payload)})
    finally:
        sessions_overview.unsubscribe(ev)


async def _tickets_pump(conn: UnifiedConn, ev: asyncio.Event, last: str) -> None:
    """tickets channel: 票の file / 索引の変化と、 もう 1 台の数の変化 (= `ticket_wake.wake`) で起きて、 変わった時だけ
    票の全体の絵を流す。 ev は generator 側が初期 snapshot 構築**前**に購読済みで、 解除も generator が持つ
    (= _status_pump と同じ形)。 last は初期 snapshot の serialized 形。"""
    while True:
        await ev.wait()
        ev.clear()
        try:
            payload = json.dumps(await ticket_feed.snapshot(), ensure_ascii=False)
        except BackendStopping:
            return
        if payload != last:
            last = payload
            await conn.queue.put({"ch": "tickets", "data": json.loads(payload)})


async def _deck_pump(conn: UnifiedConn, ev: asyncio.Event, last: str) -> None:
    """deck channel: 帳面への書き (= `deck_wake.changed`) で起きて、 変わった時だけ帳面ごとの版と「あなたの番」の数を流す。
    ev は generator 側が初期 snapshot 構築**前**に購読済みで、 解除も generator が持つ (= _tickets_pump と同じ形)。"""
    while True:
        await ev.wait()
        ev.clear()
        payload = json.dumps(await deck_feed.snapshot(), ensure_ascii=False)
        if payload != last:
            last = payload
            await conn.queue.put({"ch": "deck", "data": json.loads(payload)})


async def _jsonl_pump(conn: UnifiedConn, q: asyncio.Queue) -> None:
    """jsonl channel: broadcaster "all" の購読 q から、 conn の購読 sid だけ通す (= fan-out 遮断)。

    in-process の Queue 消費は sid フィルタ 1 発なので全 sid 分受けても負荷は無視できる。
    wire に乗るのは購読 sid のみ (= 未購読 sid の巨大 tool_result はネットワークにも
    client CPU にも一切届かない)。

    q は generator 側が replay の file 読みより**前に**購読した物で、 解除も generator が持つ
    (= _status_pump の ev と同じ形)。 ここで購読すると、 購読が始まるのは task が最初に走った時
    (= loop が次に回った時) になり、 それまでに publish された行は replay にも live にも乗らない。
    """
    while True:
        event, pos = await q.get()
        if (event.get("sid") or "") not in conn.jsonl_sids:
            continue
        await conn.queue.put({"ch": "jsonl", "pos": pos, "ev": event})


async def _unified_gen(conn: UnifiedConn, initial_view: str | None):
    """統合 SSE generator 本体。 接続 = conn 登録、 切断 = 全 cleanup。"""
    _conns[conn.conn_id] = conn
    if _streams_ending:
        conn.queue.put_nowait(_END)
    if initial_view:
        views_by_conn[conn.conn_id] = initial_view
    metrics.inc("sse.unified.connect")
    pumps: list[asyncio.Task] = []
    status_ev: asyncio.Event | None = None
    status_pump_started = False
    jsonl_q: asyncio.Queue | None = None
    tickets_ev: asyncio.Event | None = None
    deck_ev: asyncio.Event | None = None
    try:
        yield _frame({"ch": "sys", "type": "hello", "conn": conn.conn_id})

        # 1) live の購読を replay より**先に**済ませる (= 2026-07-15 修正: replay の file 読みと
        #    購読の隙間に monitor が publish した行が恒久欠落していた。 購読が先なら
        #    隙間の event は q に積まれ、 replay 後の live loop で配信される。
        #    replay と重複し得るが client の uuid dedup + offset 単調ガードが吸収する)。
        #    購読はここで同期に行う (= pump の task を作っただけでは、 まだ購読されていない)
        status_ev = sessions_overview.subscribe()
        jsonl_q = jsonl_event_broadcaster.subscribe(ALL_SUBSCRIBER_KEY)
        pumps.append(asyncio.create_task(_jsonl_pump(conn, jsonl_q)))
        tickets_ev = ticket_wake.subscribe()
        deck_ev = deck_wake.subscribe()

        # 2) warmup + replay は購読 sid のみ (= 旧 /all の全 sid sweep を廃止)。
        #    warmup (= 端末の起動の保証) は背景で走らせ、 replay を待たせない
        _warm_ptys(sorted(conn.jsonl_sids))
        for sid in sorted(conn.jsonl_sids):
            for f in await asyncio.to_thread(_replay_frames, sid, conn.initial_offsets.get(sid)):
                yield _frame(f)
        conn.initial_offsets = {}

        # 3) 初期 snapshot (= status / overview。 旧 stream の接続直後 snapshot と同じ)。
        #    broadcaster の subscribe は上で済ませてある (= 隙間の notify 取りこぼしなし)
        initial_status = json.dumps(_build_all_status())
        initial_overview = json.dumps(_build_sessions_overview())
        yield _frame({"ch": "status", "data": json.loads(initial_status)})
        yield _frame({"ch": "overview", "data": json.loads(initial_overview)})

        # 4) status/overview diff pump 起動
        pumps.append(
            asyncio.create_task(_status_pump(conn, status_ev, initial_status, initial_overview)))
        status_pump_started = True

        # 3b) 票の絵: 接続した時に今の 1 枚、 その後は変化の時だけ (= 購読は上で済み、 隙間の変化は ev に残る)
        try:
            initial_tickets = json.dumps(await ticket_feed.snapshot(), ensure_ascii=False)
        except BackendStopping:
            return
        yield _frame({"ch": "tickets", "data": json.loads(initial_tickets)})
        pumps.append(asyncio.create_task(_tickets_pump(conn, tickets_ev, initial_tickets)))

        # 3c) Deck の絵: 接続した時に今の 1 枚、 その後は帳面に書きが入った時だけ (= 購読は上で済み、 隙間の変化は ev に残る)
        initial_deck = json.dumps(await deck_feed.snapshot(), ensure_ascii=False)
        yield _frame({"ch": "deck", "data": json.loads(initial_deck)})
        pumps.append(asyncio.create_task(_deck_pump(conn, deck_ev, initial_deck)))

        # 4) 配信 loop (= queue 排出 + keep-alive + pump 死活監視)
        while True:
            try:
                item = await asyncio.wait_for(conn.queue.get(), timeout=KEEPALIVE_SEC)
            except asyncio.TimeoutError:
                # pump が例外死していないか確認してから心拍を打つ。 pump だけ死んで
                # 心拍が生き続けると、 client の生存監視 (= 65s watchdog) からは健康な
                # 接続に見えたまま chat 配信だけ止まる「新種の silent-dead」 になる。
                # 接続を切って client の自動再接続 (= 全 pump 作り直し) に回復させる。
                dead = [t for t in pumps if t.done()]
                if dead:
                    for t in dead:
                        exc = t.exception() if not t.cancelled() else None
                        if exc is not None:
                            logger.error("unified pump died: %r", exc)
                    metrics.inc("sse.unified.pump_dead_close")
                    return
                metrics.inc("sse.unified.keepalive")
                yield _frame({"ch": "sys", "_hb": 1})
                continue
            if item is _END:
                metrics.inc("sse.unified.shutdown_close")
                return
            metrics.inc("sse.unified.frames")
            yield _frame(item)
    finally:
        metrics.inc("sse.unified.disconnect")
        for t in pumps:
            t.cancel()
        # replay 中の切断等で _status_pump 未起動のまま抜けた場合の購読 leak 掃除
        # (= 起動済みなら task 側 finally が unsubscribe する)
        if status_ev is not None and not status_pump_started:
            sessions_overview.unsubscribe(status_ev)
        if jsonl_q is not None:
            jsonl_event_broadcaster.unsubscribe(ALL_SUBSCRIBER_KEY, jsonl_q)
        if tickets_ev is not None:
            ticket_wake.unsubscribe(tickets_ev)
        if deck_ev is not None:
            deck_wake.unsubscribe(deck_ev)
        _stop_subagents_watcher(conn)
        # 再接続で同 conn_id が新 generator に置き換わっている場合は一切消さない
        # (= 旧接続の遅れた後始末が新接続の view 登録を消すと、 「見てるのに通知が鳴る」
        # 逆方向バグになる。 views は conn 登録と同じ identity 判定で守る)
        if _conns.get(conn.conn_id) is conn:
            views_by_conn.pop(conn.conn_id, None)
            voices_by_conn.pop(conn.conn_id, None)
            _conns.pop(conn.conn_id, None)


@router.get("/stream/unified")
async def stream_unified(request: Request):
    """多重化 SSE 本体。

    query:
      - conn  : client 生成の接続 id (= 制御 POST の宛先。 再接続時は同じ id を使い回す)
      - jsonl : `sid:off,sid:off,...` (= 初期購読 + replay 開始 offset。 offset 省略 sid は
                直近の窓)
      - view  : 今見ている sid (= 通知抑制判定へ即反映)
    """
    conn_id = (request.query_params.get("conn") or "").strip()
    if not conn_id:
        raise HTTPException(status_code=422, detail="conn query param required")
    offsets = _parse_all_from(request.query_params.get("jsonl"))
    # offset 無し購読 (= `sid:` 形式でなく素の sid 列挙) も受ける: `jsonl=sid_a,sid_b:123`
    raw = request.query_params.get("jsonl") or ""
    for entry in raw.split(","):
        entry = entry.strip()
        if entry and ":" not in entry:
            offsets.setdefault(entry, None)  # type: ignore[arg-type]
    view = (request.query_params.get("view") or "").strip() or None

    conn = UnifiedConn(conn_id=conn_id)
    known = set(sessions_meta.keys()) | set(api_tabs.current_table().ids())
    conn.jsonl_sids = {sid for sid in offsets if sid in known}
    conn.initial_offsets = {sid: offsets.get(sid) for sid in conn.jsonl_sids}
    return StreamingResponse(
        _unified_gen(conn, view),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/stream/unified/{conn_id}/control")
async def stream_unified_control(conn_id: str, body: dict):
    """統合 stream の上り制御。 op:

    - {"op":"jsonl","sids":[{"sid":..,"from":<int|null>},..]} : 購読 set 差替。
      新規追加 sid は from からの差分 replay を同一接続へ流す (= PTY ensure は背景で)。
    - {"op":"view","sid":<sid|null>}   : 視認中 sid 申告 (= 通知抑制判定)
    - {"op":"voice","sids":[<sid>,..]} : この画面で会話 (= 🔊 か 🎙) を開いている sid の差替 (= 声で聞いている印)
    - {"op":"stop","sid":<sid>}        : Stop 意思の権威記録 (= busy 強制 false)
    - {"op":"subagents","sid":<sid|null>} : subagents channel の対象 sid 切替 (null = 停止)
    """
    conn = _conns.get(conn_id)
    if conn is None:
        raise HTTPException(status_code=404, detail="unknown conn")
    op = body.get("op")

    if op == "jsonl":
        entries = body.get("sids") or []
        known = set(sessions_meta.keys()) | set(api_tabs.current_table().ids())
        new_set: set[str] = set()
        froms: dict[str, int | None] = {}
        for e in entries:
            sid = (e or {}).get("sid")
            if isinstance(sid, str) and sid in known:
                new_set.add(sid)
                f = (e or {}).get("from")
                froms[sid] = f if isinstance(f, int) and f >= 0 else None
        added = new_set - conn.jsonl_sids
        # 順序: 先に live set へ加えてから replay (= 隙間ゼロ。 重複は client の uuid
        # dedup + offset 単調性が吸収する、 再接続 replay と同じ規約)
        conn.jsonl_sids = new_set
        # 端末の起動の保証は背景で (= replay と応答を待たせない)
        _warm_ptys(sorted(added))
        for sid in sorted(added):
            for f in await asyncio.to_thread(_replay_frames, sid, froms.get(sid)):
                await conn.queue.put(f)
        return {"ok": True, "subscribed": sorted(new_set)}

    if op == "view":
        sid = body.get("sid")
        if isinstance(sid, str) and sid:
            views_by_conn[conn_id] = sid
        else:
            views_by_conn.pop(conn_id, None)
        return {"ok": True}

    if op == "voice":
        sids = {sid for sid in (body.get("sids") or []) if isinstance(sid, str) and sid}
        if sids:
            voices_by_conn[conn_id] = sids
        else:
            voices_by_conn.pop(conn_id, None)
        return {"ok": True, "voice": sorted(sids)}

    if op == "stop":
        sid = body.get("sid")
        if not (isinstance(sid, str) and sid):
            raise HTTPException(status_code=422, detail="sid required")
        return {"ok": _mark_user_stopped(sid)}

    if op == "subagents":
        sid = body.get("sid")
        _stop_subagents_watcher(conn)
        if isinstance(sid, str) and sid:
            conn.subagents_sid = sid
            task = asyncio.create_task(_subagents_watcher(conn, sid))
            # fire-and-forget の例外は誰にも報告されず task に握られたまま沈む
            # (= 2026-07-27: watcher が引数不整合で即死していたのにログ 0 件だった)。
            # cancel 以外の例外は必ず error log に出す。
            task.add_done_callback(_log_watcher_crash)
            conn.subagents_task = task
        return {"ok": True}

    raise HTTPException(status_code=422, detail=f"unknown op: {op}")
