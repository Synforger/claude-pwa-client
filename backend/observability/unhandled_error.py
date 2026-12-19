"""Answers a failure nobody handled as a 500 with a code, and writes its traceback to the error log.

Without this, uvicorn prints the traceback on stderr only and answers a text with no code, so the log a reader opens
(`backend.error.log`) shows nothing and `tabs` prints `{}`. Used by `backend/main.py`.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

CODE = "internal_error"


async def answer_unhandled(request: Request, error: Exception) -> JSONResponse:
    """Log `error` with its traceback and answer `{detail: {code, message, params}}` in the shape `raise_error` makes."""
    logger.error("unhandled error: %s %s", request.method, request.url.path, exc_info=error)
    kind = type(error).__name__
    return JSONResponse(status_code=500, content={"detail": {
        "code": CODE, "params": {"type": kind},
        "message": f"backend の中で想定していない失敗が起きました ({kind})。 traceback は backend.error.log にあります"}})


def install(app: FastAPI) -> None:
    """Make `answer_unhandled` the answer to every failure no other handler takes."""
    app.add_exception_handler(Exception, answer_unhandled)
