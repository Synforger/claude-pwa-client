"""`GET /accounts` (= `backend/routes/accounts.py`): each account names the other accounts that are logged in to the same
login, so the screen can warn where a new conversation or a move is offered."""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routes.accounts as accounts_routes
from backend._generated import http_endpoints as declared
from backend.tests.limit_samples import use_accounts


def _log_in(path, account: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"oauthAccount": {"accountUuid": account, "organizationUuid": "org-1",
                                                 "emailAddress": "me@example.com"}}), encoding="utf-8")


def _answer(tmp_path, monkeypatch, work_account: str):
    monkeypatch.setenv("HOME", str(tmp_path))
    _log_in(tmp_path / ".claude.json", "acc-1")
    _log_in(tmp_path / "work" / ".claude.json", work_account)
    use_accounts(monkeypatch, {"personal": {"display_name": "Personal", "env": {}},
                               "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": str(tmp_path / "work")}}})
    app = FastAPI()
    app.include_router(accounts_routes.router)
    return TestClient(app).get("/accounts")


def test_accounts_logged_in_to_one_login_name_each_other_and_reveal_nothing_of_it(tmp_path, monkeypatch):
    response = _answer(tmp_path, monkeypatch, "acc-1")
    assert [(a["id"], a["same_login_as"]) for a in response.json()] == [("personal", ["work"]), ("work", ["personal"])]
    assert "acc-1" not in response.text and "me@example.com" not in response.text
    for row in response.json():
        declared.GetAccountsResponseItem.model_validate(row)


def test_accounts_of_two_logins_name_nobody(tmp_path, monkeypatch):
    response = _answer(tmp_path, monkeypatch, "acc-2")
    assert [a["same_login_as"] for a in response.json()] == [[], []]
