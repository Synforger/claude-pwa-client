"""The doors of the link to VS Code. The editor extension reports where the operator is in each of its windows and
takes the actions meant for it; `tabs ide` reads the window its tab was spoken to from and sends it actions.

The extension's doors are reached like the screen's. The doors of `tabs ide` take only programs on this machine. The
table of windows is `backend/ide/window_table.py`.

The stream of actions is server-sent events with one flat JSON object on each `data:` line:

    {"type": "ide-action", "kind": "open" | "mark" | "clear", "file": ..., "start": ..., "end": ..., "color": ...}
    {"type": "ping"}                                       at once, and then every `PING_SEC`
"""
from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, Body, Form, Request
from fastapi.responses import StreamingResponse

from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend.ide import window_table
from backend.ide.window_table import LineRange, NoWindow, Place

router = APIRouter()

#: How often a window's stream says it is there.
PING_SEC = 15.0
COLORS = ("info", "warn", "ok")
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
    """Keep where the operator is in the window: `{name, folder, file, selection, visible}`."""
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
    return {"window": spoken.window, **asdict(place), "at": spoken.placed_at}


@router.post("/sessions/{session_id}/ide/actions")
async def send_window_action(
    session_id: str,
    request: Request,
    kind: str = Form(...),
    file: str = Form(...),
    start: int | None = Form(default=None),
    end: int | None = Form(default=None),
    color: str | None = Form(default=None),
) -> dict:
    """Open a file at a line, mark lines or clear the marks of a file in the window the tab was last spoken to
    from."""
    require_this_machine(request, "ide_local_only")
    action = _action(kind, file, start, end, color)
    try:
        window_table.send_action(session_id, action)
    except NoWindow as refused:
        _refuse(refused)
    return {"ok": True}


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
            yield _frame({"type": "ide-action", **item})
    finally:
        window_table.disconnect(window, actions)


def _frame(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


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
    return Place(name, folder, file, _line_range(payload.get("selection")), _line_range(payload.get("visible")))


def _line_range(value: object) -> LineRange | None:
    if value is None:
        return None
    start, end = (value.get("start"), value.get("end")) if isinstance(value, dict) else (None, None)
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        _refuse_place()
    return LineRange(start, end)


def _refuse_place() -> None:
    raise_error(400, "ide_bad_place", "場所の形が違います")


def _action(kind: str, file: str, start: int | None, end: int | None, color: str | None) -> dict:
    """The action as the window takes it: `clear` has no lines, `open` ends where it starts unless told, and only
    `mark` has a colour."""
    if kind not in ("open", "mark", "clear") or not os.path.isabs(file):
        _refuse_action()
    if kind == "clear":
        return {"kind": kind, "file": file, "start": None, "end": None, "color": None}
    if kind == "open" and end is None:
        end = start
    if start is None or end is None or not 1 <= start <= end:
        _refuse_action()
    color = (color or COLORS[0]) if kind == "mark" else None
    if color is not None and color not in COLORS:
        _refuse_action()
    return {"kind": kind, "file": file, "start": start, "end": end, "color": color}


def _refuse_action() -> None:
    raise_error(400, "ide_bad_action", "手の形が違います (kind・絶対 path の file・行・色)")
