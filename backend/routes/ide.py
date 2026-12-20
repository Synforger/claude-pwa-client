"""The doors of the link to VS Code. The editor extension reports where the operator is in each of its windows, takes
the hands meant for it and answers the queries sent to it; `tabs ide` reads the window its tab was spoken to from, sends
it hands and asks it things.

The extension's doors are reached like the screen's. The doors of `tabs ide` take only programs on this machine. The
table of windows is `backend/ide/window_table.py`; the hands a tab can use are the rows of
`backend/ide/hands/hand_table.py`, and the doors do not change when a row is added.

The stream of the window is server-sent events with one flat JSON object on each `data:` line:

    {"type": "ide-action", "kind": ..., "args": {...}}                  a hand that asks nothing back
    {"type": "ide-query", "id": ..., "kind": ..., "args": {...}}        a hand the window answers at its answer door
    {"type": "ide-query-cancel", "id": ...}                             the tab stopped waiting for that query
    {"type": "ping"}                                                    at once, and then every `PING_SEC`

The three hands of the first protocol (`open`, `mark`, `clear`) reach an extension that reports no protocol in their
flat first frame: `{"type": "ide-action", "kind": ..., "file": ..., "start": ..., "end": ..., "color": ...}`.
"""
from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, Body, Request
from fastapi.responses import StreamingResponse

from backend._common import state
from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend.ide import ask_window, query_table, tell_window, window_table
from backend.ide.hands import HANDS, BadArgs, Hand
from backend.ide.query_table import Busy, NoAnswer, QueryFailed, UnknownQuery, Unsupported, WindowLeft
from backend.ide.window_table import ExtensionOld, LastError, LineRange, NoWindow, Place

router = APIRouter()

#: How often a window's stream says it is there.
PING_SEC = 15.0
#: The most a tab's request for a hand may weigh.
MAX_BODY_BYTES = 1024 * 1024
#: The most a window's answer to a query may weigh.
MAX_ANSWER_BYTES = 256 * 1024
#: The most of VS Code's own words about a failed query that goes to the tab.
FAILURE_MESSAGE_CHARS = 200
_REFUSALS = {
    window_table.NOT_FROM_VSCODE: "このタブは VS Code の横の欄から話しかけられていません",
    window_table.WINDOW_GONE: "話しかけられた VS Code の窓が今つながっていません",
}
# Whether the process is stopping (= a stream that opens then ends at once).
_streams_ending = False


def accept_streams() -> None:
    """The app started: streams run until their window leaves."""
    global _streams_ending
    _streams_ending = False


def end_streams() -> None:
    """The process is stopping: each stream ends by itself before the server's timeout cancels it. The extension
    connects again as after any end of the stream."""
    global _streams_ending
    _streams_ending = True
    window_table.end_streams()


@router.put("/ide/windows/{window}/place")
async def put_window_place(window: str, payload: dict = Body(...)) -> dict:
    """Keep where the operator is in the window: `{name, folder, file, selection, visible, preview?, protocol?,
    last_error?}`. An extension that does not send `preview` is one that has no previews to tell of."""
    _require_window_id(window)
    window_table.save_place(window, _place_from(payload))
    return {"ok": True}


@router.get("/ide/windows/{window}/actions")
async def stream_window_actions(window: str) -> StreamingResponse:
    """The actions meant for the window, as they come. The window is alive while this is connected."""
    _require_window_id(window)
    return StreamingResponse(
        _actions_stream(window),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/ide/windows/{window}")
async def close_window(window: str) -> dict:
    """The window closed."""
    _require_window_id(window)
    window_table.remove(window)
    return {"ok": True}


@router.get("/sessions/{session_id}/ide")
async def spoken_window_place(session_id: str, request: Request) -> dict:
    """Where the operator is in the window the tab was last spoken to from."""
    require_this_machine(request, "ide_local_only")
    try:
        spoken = window_table.spoken_window(session_id)
    except NoWindow as refused:
        _refuse(refused)
    place = spoken.place or Place(name="", folder="", file=None, selection=None, visible=None)
    seen = {key: value for key, value in asdict(place).items() if key != "protocol"}
    if place.last_error is None:
        del seen["last_error"]
    return {"window": spoken.window, **seen, "at": spoken.placed_at}


@router.post("/sessions/{session_id}/ide/actions")
async def send_window_action(session_id: str, request: Request) -> dict:
    """Tell the window the tab was last spoken to from to do something that asks nothing back: the body is
    `{kind, args}` and `kind` is the kind of an `action` row of the table of hands."""
    require_this_machine(request, "ide_local_only")
    hand, args = _checked_hand(await _read_hand(request), "action")
    try:
        tell_window.tell(session_id, hand, args)
    except NoWindow as refused:
        _refuse(refused)
    except ExtensionOld:
        _refuse_extension_old()
    return {"ok": True}


@router.post("/sessions/{session_id}/ide/queries")
async def ask_window_query(session_id: str, request: Request) -> dict:
    """Ask the window the tab was last spoken to from for something and wait for its answer: the body is
    `{kind, args}` and `kind` is the kind of a `query` row of the table of hands."""
    require_this_machine(request, "ide_local_only")
    hand, args = _checked_hand(await _read_hand(request), "query")
    try:
        result = await ask_window.ask(session_id, hand, args)
    except NoWindow as refused:
        _refuse(refused)
    except ExtensionOld:
        _refuse_extension_old()
    except WindowLeft:
        raise_error(409, window_table.WINDOW_GONE, _REFUSALS[window_table.WINDOW_GONE])
    except Busy:
        raise_error(429, "ide_busy", "VS Code の窓に答え待ちの問いが多すぎます (4 つまで)")
    except NoAnswer:
        raise_error(504, "ide_no_answer", "VS Code の窓が時間内に答えませんでした")
    except Unsupported:
        raise_error(501, "ide_kind_unsupported", "この VS Code の拡張はこの手を受けられません (拡張が古い可能性があります)")
    except QueryFailed as failed:
        raise_error(502, "ide_query_failed", failed.message[:FAILURE_MESSAGE_CHARS] or "VS Code が手を実行できませんでした")
    return {"result": result}


@router.post("/ide/windows/{window}/answers/{query_id}")
async def answer_query(window: str, query_id: str, request: Request) -> dict:
    """The window answers a query: `{result}`, or `{error: "unsupported" | "failed", message}`."""
    _require_window_id(window)
    payload = await _read_json(request, MAX_ANSWER_BYTES, "ide_answer_too_large", "答えが大きすぎます (上限 256KB)", "256KB")
    try:
        query_table.answer(window, query_id, _answer_from(payload))
    except UnknownQuery:
        raise_error(404, "ide_query_unknown", "その問いは待たれていません (答えが遅れたか、もう答えられています)")
    return {"ok": True}


@router.get("/ide/windows/{window}/talker")
async def window_talker(window: str) -> dict:
    """The tab the window was last spoken to from and still reaches: `{sid, name}`, or `{sid: null}`."""
    _require_window_id(window)
    tab = window_table.talking_tab(window)
    if tab is None:
        return {"sid": None}
    meta = state.sessions_meta.get(tab)
    return {"sid": tab, "name": meta.title if meta is not None else ""}


async def _actions_stream(window: str) -> AsyncIterator[str]:
    if _streams_ending:
        return
    actions = window_table.connect(window)
    try:
        yield _frame({"type": "ping"})
        while True:
            try:
                item = await asyncio.wait_for(actions.get(), timeout=PING_SEC)
            except asyncio.TimeoutError:
                yield _frame({"type": "ping"})
                continue
            if item is window_table.END:
                return
            if isinstance(item, window_table.QueryFrame):
                yield _frame({"type": "ide-query", "id": item.id, "kind": item.kind, "args": item.args})
            elif isinstance(item, window_table.QueryCancel):
                yield _frame({"type": "ide-query-cancel", "id": item.id})
            else:
                yield _frame({"type": "ide-action", **item})
    finally:
        window_table.disconnect(window, actions)


def _frame(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


def _refuse_extension_old() -> None:
    raise_error(409, "ide_extension_old", "VS Code の拡張を入れ直してください (この手を受けられない古い版です)")


def _refuse(refused: NoWindow) -> None:
    raise_error(409, refused.code, _REFUSALS[refused.code])


def _require_window_id(window: str) -> None:
    if not window_table.is_window_id(window):
        raise_error(400, "ide_bad_window", "窓の印の形が違います")


def _place_from(payload: dict) -> Place:
    name, folder, file = payload.get("name"), payload.get("folder"), payload.get("file")
    is_file_absolute_or_none = file is None or isinstance(file, str) and os.path.isabs(file)
    if not isinstance(name, str) or not isinstance(folder, str) or not is_file_absolute_or_none:
        _refuse_place()
    return Place(name, folder, file, _line_range(payload.get("selection")), _line_range(payload.get("visible")),
                 _protocol(payload.get("protocol")), _last_error(payload.get("last_error")),
                 _preview(payload.get("preview")))


def _preview(value: object) -> bool:
    if value is None:
        return False
    if type(value) is not bool:
        _refuse_place()
    return value


def _protocol(value: object) -> int | None:
    if value is not None and (type(value) is not int or value < 1):
        _refuse_place()
    return value


def _last_error(value: object) -> LastError | None:
    if value is None:
        return None
    kind, message = (value.get("kind"), value.get("message")) if isinstance(value, dict) else (None, None)
    if not isinstance(kind, str) or not isinstance(message, str):
        _refuse_place()
    return LastError(kind, message)


def _line_range(value: object) -> LineRange | None:
    if value is None:
        return None
    start, end = (value.get("start"), value.get("end")) if isinstance(value, dict) else (None, None)
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        _refuse_place()
    return LineRange(start, end)


def _refuse_place() -> None:
    raise_error(400, "ide_bad_place", "場所の形が違います")


async def _read_json(request: Request, limit: int, code: str, message: str, limit_text: str) -> object:
    """The JSON a request carries. A request of more than `limit` bytes is refused before it is read (when it says its
    size) and after (when it did not); a body that is not JSON is None."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise_error(413, code, message, limit=limit_text)
    body = await request.body()
    if len(body) > limit:
        raise_error(413, code, message, limit=limit_text)
    try:
        return json.loads(body)
    except ValueError:
        return None


async def _read_hand(request: Request) -> tuple[object, object]:
    """The `kind` and `args` a tab's request carries."""
    payload = await _read_json(request, MAX_BODY_BYTES, "ide_too_large", "手が大きすぎます (上限 1MB)", "1MB")
    if not isinstance(payload, dict) or set(payload) - {"kind", "args"}:
        _refuse_hand()
    return payload.get("kind"), payload.get("args", {})


def _checked_hand(asked: tuple[object, object], flow: str) -> tuple[Hand, dict]:
    """The hand a request names, and the fields its window gets. Refused when the kind is not a row of this flow of the
    table (400 `ide_bad_action`) or the args are not the shape of its row (400 `ide_bad_args`)."""
    kind, args = asked
    hand = HANDS.get(kind) if isinstance(kind, str) else None
    if hand is None or hand.flow != flow:
        _refuse_hand()
    try:
        return hand, hand.check(args)
    except BadArgs as refused:
        raise_error(400, "ide_bad_args", f"手の args の形が違います: {refused.message}")


def _answer_from(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise_error(400, "ide_bad_args", "答えの形が違います ({result} か {error: unsupported | failed, message})")
    if "error" not in payload and set(payload) == {"result"}:
        return payload
    message = payload.get("message", "")
    if payload.get("error") in ("unsupported", "failed") and isinstance(message, str) and set(payload) <= {
            "error", "message"}:
        return {"error": payload["error"], "message": message}
    raise_error(400, "ide_bad_args", "答えの形が違います ({result} か {error: unsupported | failed, message})")


def _refuse_hand() -> None:
    raise_error(400, "ide_bad_action", "手の形が違います (kind と args を持つ JSON で、kind は表にある手)")
