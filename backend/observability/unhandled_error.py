"""Answers a failure nobody handled as a 500 with a code, and writes its traceback to the error log.

Without this, uvicorn prints the traceback on stderr only and answers a text with no code, so the log a reader opens
(`backend.error.log`) shows nothing and `tabs` prints `{}`. A request that meets the backend while it stops (an update
restarts it) is no failure: it is answered 503 with `Retry-After` and written as a warning, so it is not counted among
the errors. Used by `backend/main.py`.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend._internal.stop_signal import BackendStopping

logger = logging.getLogger(__name__)

CODE = "internal_error"
STOPPING_CODE = "backend_stopping"
# How long a refused request waits before it is sent again: the new backend took 3.4 s to start after the old one began
# to stop (the update of 2026-12-21 00:48), with room for a slower start.
STOPPING_RETRY_AFTER_SECONDS = 5


async def answer_unhandled(request: Request, error: Exception) -> JSONResponse:
    """Log `error` with its traceback and answer `{detail: {code, message, params}}` in the shape `raise_error` makes."""
    logger.error("unhandled error: %s %s", request.method, request.url.path, exc_info=error)
    kind = type(error).__name__
    return JSONResponse(status_code=500, content={"detail": {
        "code": CODE, "params": {"type": kind},
        "message": f"backend の中で想定していない失敗が起きました ({kind})。 traceback は backend.error.log にあります"}})


async def answer_stopping(request: Request, error: BackendStopping) -> JSONResponse:
    """Answer a request the stopping backend could not finish as a 503 to send again, logged as a warning."""
    logger.warning("answered while stopping: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=503, headers={"Retry-After": str(STOPPING_RETRY_AFTER_SECONDS)},
        content={"detail": {"code": STOPPING_CODE, "params": {"retry_after": STOPPING_RETRY_AFTER_SECONDS},
                            "message": "backend が止まる途中でした。 少し待ってから送り直してください"}})


def install(app: FastAPI) -> None:
    """Make `answer_stopping` the answer to a request the stopping backend could not finish, and `answer_unhandled` the
    answer to every other failure no other handler takes."""
    app.add_exception_handler(BackendStopping, answer_stopping)
    app.add_exception_handler(Exception, answer_unhandled)
