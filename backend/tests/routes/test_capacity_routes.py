"""`GET /capacity` (= `backend/routes/capacity.py`): its answer keeps the contract, and only this machine may ask."""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend._generated import http_endpoints as declared
from backend.capacity.capacity_sensors import MemoryNow, TabFacts
from backend.tests.limit_samples import use_accounts


def _client(monkeypatch, address: str | None = None) -> TestClient:
    import backend.routes.capacity as capacity_routes  # noqa: PLC0415
    sensors = capacity_routes.capacity_sensors
    monkeypatch.setattr(sensors, "read_tabs", lambda: [
        TabFacts(id="ses_p", child=False, parent_id=None, asleep=False, account="work", has_claude=True, claude_mb=260.0),
        TabFacts(id="ses_k", child=True, parent_id="ses_p", asleep=False, account="work", has_claude=True, claude_mb=240.0)])
    monkeypatch.setattr(sensors, "read_memory_now", lambda: MemoryNow(total_mb=32768.0, available_mb=5000.0, level=1,
                                                                      swap_used_mb=0.0))
    monkeypatch.setattr(sensors, "read_usage", lambda: {"work": None})
    monkeypatch.setattr(capacity_routes.compact_first, "recent", lambda: [])   # not this machine's file
    app = FastAPI()
    app.include_router(capacity_routes.router)
    return TestClient(app, client=(address, 50000)) if address else TestClient(app)


def test_the_answer_keeps_the_declared_shape_and_counts_the_callers_children(monkeypatch):
    response = _client(monkeypatch).get("/capacity", params={"session": "ses_p"})
    assert response.status_code == 200
    answer = declared.GetCapacityResponse.model_validate(response.json())
    assert answer.children_of_caller == 1 and answer.claudes_fitting_available == 20


def test_only_a_program_on_this_machine_may_ask(monkeypatch):
    response = _client(monkeypatch, "100.64.0.7").get("/capacity")
    assert response.status_code == 403 and response.json()["detail"]["code"] == "capacity_local_only"


def _log_in(folder, account: str, organization: str = "org-1") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".claude.json").write_text(json.dumps({"oauthAccount": {
        "accountUuid": account, "organizationUuid": organization, "emailAddress": "me@example.com"}}), encoding="utf-8")


def _accounts_in(tmp_path, monkeypatch, second_account: str) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    _log_in(tmp_path / "personal-home", "acc-1")
    (tmp_path / ".claude.json").write_text((tmp_path / "personal-home" / ".claude.json").read_text(encoding="utf-8"),
                                           encoding="utf-8")
    _log_in(tmp_path / "work", second_account)
    use_accounts(monkeypatch, {"personal": {"display_name": "Personal", "env": {}},
                               "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": str(tmp_path / "work")}}})


def test_two_accounts_logged_in_to_one_login_are_named_and_nothing_of_the_login_is_answered(tmp_path, monkeypatch):
    _accounts_in(tmp_path, monkeypatch, "acc-1")
    response = _client(monkeypatch).get("/capacity")
    assert response.json()["same_login"] == [["personal", "work"]]
    assert declared.GetCapacityResponse.model_validate(response.json()).same_login == [["personal", "work"]]
    assert "acc-1" not in response.text and "me@example.com" not in response.text


def test_accounts_of_two_logins_are_not_named(tmp_path, monkeypatch):
    _accounts_in(tmp_path, monkeypatch, "acc-2")
    assert _client(monkeypatch).get("/capacity").json()["same_login"] == []


def test_the_compactions_before_the_close_of_the_last_days_are_answered_in_the_declared_shape(monkeypatch):
    import backend.routes.capacity as capacity_routes  # noqa: PLC0415
    rows = [{"at": "2026-12-06T10:00:00+00:00", "session": "ses_a", "uuid": "u-1", "pre_tokens": 367000, "line_pct": 50, "asks": 0},
            {"at": "2026-12-05T10:00:00+00:00", "session": "ses_b", "uuid": "u-2", "pre_tokens": None, "line_pct": None,
             "asks": 1}]
    client = _client(monkeypatch)
    monkeypatch.setattr(capacity_routes.compact_first, "recent", lambda: rows)
    response = client.get("/capacity")
    assert response.json()["compacted_first"] == rows
    declared.GetCapacityResponse.model_validate(response.json())


def test_no_compaction_before_the_close_answers_an_empty_list(monkeypatch):
    assert _client(monkeypatch).get("/capacity").json()["compacted_first"] == []
