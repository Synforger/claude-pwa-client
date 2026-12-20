"""A failure nobody handled is answered as a 500 with a code (so `tabs` does not print `{}`) and its traceback is in the error log."""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from starlette.testclient import TestClient

from backend._internal.stop_signal import BackendStopping
from backend.observability.unhandled_error import STOPPING_RETRY_AFTER_SECONDS, install


def _app() -> FastAPI:
    app = FastAPI()
    install(app)

    @app.get("/boom")
    async def boom() -> dict:
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "surrogates not allowed")

    @app.get("/refused")
    async def refused() -> dict:
        raise HTTPException(status_code=403, detail={"code": "deck_refused", "message": "no"})

    @app.get("/stopping")
    async def stopping() -> dict:
        raise BackendStopping

    return app


def test_an_unhandled_failure_is_a_500_with_a_code_and_a_traceback_in_the_log(caplog):
    with caplog.at_level(logging.ERROR), TestClient(_app(), raise_server_exceptions=False) as client:
        answer = client.get("/boom")
    detail = answer.json()["detail"]
    assert (answer.status_code, detail["code"], detail["params"]["type"]) == (500, "internal_error", "UnicodeEncodeError")
    logged = [record for record in caplog.records if record.exc_info and "/boom" in record.getMessage()]
    assert logged and logged[0].exc_info[0] is UnicodeEncodeError


def test_a_refusal_the_door_makes_is_not_taken_by_it(caplog):
    with caplog.at_level(logging.ERROR), TestClient(_app(), raise_server_exceptions=False) as client:
        answer = client.get("/refused")
    assert (answer.status_code, answer.json()["detail"]["code"]) == (403, "deck_refused")
    assert not [record for record in caplog.records if record.exc_info]


def test_a_request_the_stopping_backend_could_not_finish_is_a_503_to_send_again_and_no_error(caplog):
    with caplog.at_level(logging.DEBUG), TestClient(_app(), raise_server_exceptions=False) as client:
        answer = client.get("/stopping")
    assert (answer.status_code, answer.json()["detail"]["code"]) == (503, "backend_stopping")
    assert answer.headers["Retry-After"] == str(STOPPING_RETRY_AFTER_SECONDS)
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]
    assert [record for record in caplog.records if record.levelno == logging.WARNING and "/stopping" in record.getMessage()]
