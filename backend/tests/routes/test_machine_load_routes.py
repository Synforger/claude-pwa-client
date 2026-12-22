"""`GET /machine-load` (= `backend/routes/machine_load.py`): the load watch's file comes back as written with its load
line, a bundle the file hid gets back its tab's name and tier for the operator's screen, and a file that says nothing
about now comes back as `unknown` alone."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend._generated import http_endpoints as declared
from backend.machine_load.line_state import STATE_FILE

BUNDLE = {"outside": False, "name": "load band", "tier": "tiers/AP", "tab": "ses_a", "parent": "ses_p",
          "cwd": "/tmp/work", "command": "pytest", "processes": 3, "cpu_percent": 180.0, "rss_mb": 512.0,
          "age_seconds": 900, "orphaned": False}


def _client(root, monkeypatch) -> TestClient:
    import backend.routes.machine_load as machine_load_routes  # noqa: PLC0415
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(root))
    app = FastAPI()
    app.include_router(machine_load_routes.router)
    return TestClient(app)


def _written(state: str, seconds_ago: float = 30) -> dict:
    at = datetime.fromtimestamp(time.time() - seconds_ago, timezone.utc).astimezone().isoformat()
    return {"at": at, "cores": 8, "load1": 13.2, "load5": 9.8, "load15": 7.1, "pressure": 1, "outside_load": 2.1,
            "tab_load": 11.1, "state": state, "tab_heavy_bundles": 1, "top": [BUNDLE]}


def _write(root, text: str) -> None:
    (root / STATE_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / STATE_FILE).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("state", ["under", "narrow", "stop"])
def test_a_fresh_file_comes_back_as_written_with_the_line(tmp_path, monkeypatch, state):
    written = _written(state)
    _write(tmp_path, json.dumps(written))
    response = _client(tmp_path, monkeypatch).get("/machine-load")
    assert response.status_code == 200
    assert response.json() == {**written, "line": 6.0}
    declared.GetMachineLoadResponse.model_validate(response.json())


def test_the_line_follows_the_settings_tab_ratio(tmp_path, monkeypatch):
    _write(tmp_path, json.dumps(_written("narrow")))
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\ntab_ratio = 2\n", encoding="utf-8")
    assert _client(tmp_path, monkeypatch).get("/machine-load").json()["line"] == 16.0


# The two written files carry the time they were made, so they get fixed ids: parallel workers must collect the same names.
@pytest.mark.parametrize("text", [None, "", "{", "[]", '{"state": "stop"}',
                                  pytest.param(json.dumps(_written("maybe")), id="fresh_maybe"),
                                  pytest.param(json.dumps(_written("stop", seconds_ago=180)), id="old_stop")])
def test_a_missing_broken_or_old_file_is_unknown_alone(tmp_path, monkeypatch, text):
    if text is not None:
        _write(tmp_path, text)
    response = _client(tmp_path, monkeypatch).get("/machine-load")
    assert response.status_code == 200 and response.json() == {"state": "unknown"}
    declared.GetMachineLoadResponse.model_validate(response.json())


def test_a_bundle_the_file_hid_gets_back_its_tab_s_name_and_tier_but_no_place(tmp_path, monkeypatch, isolated_state):
    from backend._common.state import register_session  # noqa: PLC0415
    tab = register_session("agent_a", title="Client work", tier="tiers/client-x")
    hidden = {**BUNDLE, "tab": tab.id, "tier": "別の境界", "name": "(別の境界のタブ)", "cwd": None, "command": None}
    gone = {**hidden, "tab": "ses_gone"}
    outside = {**BUNDLE, "outside": True, "tab": None, "tier": None, "parent": None, "name": "python3", "cwd": None,
               "command": None}
    _write(tmp_path, json.dumps({**_written("stop"), "top": [hidden, gone, outside]}))
    answer = _client(tmp_path, monkeypatch).get("/machine-load").json()
    assert answer["top"] == [{**hidden, "name": "Client work", "tier": "tiers/client-x"}, gone, outside]
    declared.GetMachineLoadResponse.model_validate(answer)
