"""Tests of `GET /calendar/events` (= `backend/routes/calendar_events.py`): what the screen is answered, which key a
tab's calendar is read with, who is answered, and that nothing of an event stays behind."""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

import pytest

from backend._common import config as _config
from backend._common.state import SessionDef, sessions_meta
from backend.accounts.tier_account_settings import tier_mark
from backend.google_calendar import google_transport
from backend.google_calendar.calendar_reader import CalendarReader
from backend.tests.google_calendar.stand_in_google import (HOME, MARK, WORK, google, key_file,  # noqa: F401 (fixtures)
                                                          write_key)

SPAN = {"session": "tab", "from": "2026-03-01T00:00:00+09:00", "to": "2026-03-15T00:00:00+09:00"}
#: The client's tabs of these tests, each with the tier its claude was started in (None = not seen yet).
TABS = {"tab": "normal", "company": "tiers/co", "company-child": "tiers/co/tiers/app", "lab": "tiers/co/tiers/lab",
        "under-lab": "tiers/co/tiers/lab/tiers/x", "own": "tiers/own", "beside": "tiers/company", "new": None}


@pytest.fixture(autouse=True)
def tabs(monkeypatch):
    for tab_id in list(sessions_meta):
        monkeypatch.delitem(sessions_meta, tab_id)
    for tab_id, tier in TABS.items():
        monkeypatch.setitem(sessions_meta, tab_id,
                            SessionDef(id=tab_id, agent_id="agent_a", title=tab_id, created_at=0, tier=tier))


def modules():
    """The app and the route, imported when a test runs: the app reads the configuration's agents when it is first
    imported, and the test session puts its own configuration in place only after collection."""
    import backend.routes.calendar_events as routes  # noqa: PLC0415
    from backend.main import app  # noqa: PLC0415
    return app, routes


@pytest.fixture
def configure(monkeypatch, tmp_path):
    """Puts `calendar` into the configuration, with a reader that holds no token yet."""
    import backend._common.config as config_mod  # noqa: PLC0415
    _, routes = modules()
    monkeypatch.setattr(routes, "reader", CalendarReader())

    def write(calendar: dict | None) -> None:
        config = dict(config_mod.get_config())
        config.pop("calendar", None)
        if calendar is not None:
            config["calendar"] = calendar
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
        config_mod.get_config.cache_clear()

    return write


def row(path: Path) -> dict:
    return {"credentials_file": str(path)}


@pytest.fixture
def configured(configure, key_file):
    configure({"default": row(key_file)})


def asked(query=SPAN, *, client="testclient"):
    from fastapi.testclient import TestClient  # noqa: PLC0415
    app, _ = modules()
    return TestClient(app, client=(client, 50000)).get("/calendar/events", params=query)


def test_every_calendar_is_read_and_each_event_is_told_in_six_fields(google, configured):
    response = asked()
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"events": [
        {"id": "w1", "color": "#9fe1e7", "title": f"{MARK} review", "start": "2026-03-02T10:00:00+09:00",
         "end": "2026-03-02T11:00:00+09:00", "all_day": False},
        {"id": "w2", "color": "#9fe1e7", "title": f"{MARK} lunch", "start": "2026-03-03T10:00:00+09:00",
         "end": "2026-03-03T11:00:00+09:00", "all_day": False},
        {"id": "h1", "color": None, "title": f"{MARK} trip", "start": "2026-03-04", "end": "2026-03-06",
         "all_day": True},
    ], "unread_calendars": 0}
    event_queries = [query for path, query in google.asked if path.endswith("/events")]
    assert len(event_queries) == 3
    for query in event_queries:
        assert (query["singleEvents"], query["orderBy"], query["timeMin"], query["timeMax"]) == (
            "true", "startTime", SPAN["from"], SPAN["to"])
        assert query["fields"] == "nextPageToken,items(id,summary,start,end)"


@pytest.mark.parametrize("calendar", [None, {}, {"default": {"credentials_file": ""}}, {"tiers": {}}])
def test_a_machine_without_a_key_has_no_calendar(google, configure, calendar):
    configure(calendar)
    response = asked()
    assert (response.status_code, response.json()["detail"]["code"]) == (404, "calendar_not_configured")
    assert google.tokens_given == [] and google.asked == []


@pytest.fixture
def by_tier(google, configure, tmp_path):
    """A key for the company's tier, one for a tier below it, and a default one."""
    keys = {name: write_key(tmp_path / f"{name}.json", name) for name in ("company", "lab", "default")}
    google.refresh_tokens = {f"{MARK}-{name}" for name in keys}
    rows = {tier_mark("tiers/co"): row(keys["company"]), tier_mark("tiers/co/tiers/lab"): row(keys["lab"])}
    configure({"tiers": rows, "default": row(keys["default"])})
    return {"tiers": rows}


@pytest.mark.parametrize("tab, key", [
    ("company", "company"),
    ("company-child", "company"),
    ("lab", "lab"),
    ("under-lab", "lab"),
    ("own", "default"),
    ("beside", "default"),
    ("tab", "default"),
    ("new", "default"),
])
def test_a_tab_is_read_with_the_key_of_the_nearest_tier_that_has_one(google, by_tier, tab, key):
    assert asked({**SPAN, "session": tab}).status_code == 200
    assert set(google.keys_read_with) == {f"{MARK}-{key}"}


@pytest.mark.parametrize("tab", ["own", "beside", "tab", "new"])
def test_without_a_default_a_tab_whose_tiers_have_no_row_reads_nothing(google, by_tier, configure, tab):
    configure(by_tier)
    response = asked({**SPAN, "session": tab})
    assert (response.status_code, response.json()["detail"]["code"]) == (404, "calendar_not_configured")
    assert google.tokens_given == [] and google.asked == []
    assert asked({**SPAN, "session": "company"}).status_code == 200


def test_a_session_that_is_no_tab_reads_nothing(google, configured):
    response = asked({**SPAN, "session": "ses_gone"})
    assert (response.status_code, response.json()["detail"]["code"]) == (404, "session_not_found")
    assert google.tokens_given == [] and google.asked == []


def test_a_mistake_in_the_setting_is_named_without_a_tier_path_and_the_other_rows_stay(google, configure, key_file,
                                                                                       caplog):
    mark = tier_mark("tiers/co")
    configure({"tiers": {"tiers/secret-unit": row(key_file), mark: {**row(key_file), "colour": "red"},
                         tier_mark("tiers/own"): "a-path"},
               "tiers/misplaced": {}})
    with caplog.at_level(logging.WARNING):
        _config.validate_runtime_paths()
    said = "\n".join(message for message in caplog.messages if "calendar" in message)
    for words in ("config.calendar: it takes `tiers` and `default` only",
                  "config.calendar.tiers: a row is keyed by the mark of its tier",
                  f"config.calendar.tiers.{mark}: unknown field 'colour'",
                  f"config.calendar.tiers.{tier_mark('tiers/own')}: it must be an object"):
        assert words in said
    assert "secret-unit" not in said and "misplaced" not in said
    assert asked({**SPAN, "session": "company"}).status_code == 200


def refuse_the_key(google, key_file, monkeypatch):
    google.refresh_tokens = set()


def lose_the_key_file(google, key_file, monkeypatch):
    key_file.unlink()


def refuse_every_calendar(google, key_file, monkeypatch):
    google.broken[WORK] = google.broken[HOME] = (403, f"{MARK} refused")


def refuse_the_list_of_calendars(google, key_file, monkeypatch):
    google.broken_list = (403, f"{MARK} refused")


def answer_the_list_with_no_json(google, key_file, monkeypatch):
    google.broken_list = (200, f"{MARK} not json")


def answer_nothing(google, key_file, monkeypatch):
    monkeypatch.setattr(google_transport, "TOKEN_URL", "http://127.0.0.1:9/token")


@pytest.mark.parametrize("break_it, reason", [
    (refuse_the_key, "token_http_400"),
    (lose_the_key_file, "credentials_unreadable"),
    (refuse_every_calendar, "api_http_403"),
    (refuse_the_list_of_calendars, "api_http_403"),
    (answer_the_list_with_no_json, "api_bad_answer"),
    (answer_nothing, "token_network"),
])
def test_a_calendar_that_cannot_be_read_is_a_502_whose_kind_alone_is_logged(google, configured, key_file, monkeypatch,
                                                                            caplog, break_it, reason):
    break_it(google, key_file, monkeypatch)
    with caplog.at_level(logging.DEBUG):
        response = asked()
    assert (response.status_code, response.json()["detail"]["code"]) == (502, "calendar_unreachable")
    assert f"calendar: unreachable reason={reason}" in caplog.messages
    assert MARK not in caplog.text


@pytest.mark.parametrize("calendar, answer, reason, left", [
    (HOME, (403, f"{MARK} refused"), "api_http_403", ["w1", "w2"]),
    (HOME, (500, f"{MARK} broke"), "api_http_500", ["w1", "w2"]),
    (WORK, (200, f"{MARK} not json"), "api_bad_answer", ["h1"]),
])
def test_a_calendar_that_alone_cannot_be_read_is_left_out_and_counted(google, configured, caplog, calendar, answer,
                                                                      reason, left):
    google.broken[calendar] = answer
    with caplog.at_level(logging.DEBUG):
        response = asked()
    assert response.status_code == 200
    assert [event["id"] for event in response.json()["events"]] == left
    assert response.json()["unread_calendars"] == 1
    line = next(message for message in caplog.messages if message.startswith("calendar: calendars="))
    assert line.startswith(f"calendar: calendars=2 events={len(left)} unread=1 ms=")
    assert line.endswith(f" unread_reasons={reason}:1")
    assert MARK not in caplog.text


#: What the running process opens to write, while a test collects it. An audit hook cannot be taken off, so there is
#: one for the whole run and it collects only while a list is here.
_written: list[list[str]] = []


def _note_writes(event: str, args: tuple) -> None:
    if _written and event == "open" and isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR):
        _written[-1].append(str(args[0]))


sys.addaudithook(_note_writes)


def test_nothing_of_an_event_a_calendar_or_the_key_reaches_a_log_or_a_file(google, configured, caplog):
    opened: list[str] = []
    asked({**SPAN, "from": "x"})  # the app is built before the writes are counted
    with caplog.at_level(logging.DEBUG):
        _written.append(opened)
        try:
            assert MARK in asked().text
            google.broken[HOME] = (500, f"{MARK} broke")
            asked()
            google.broken[WORK] = (500, f"{MARK} broke")
            asked()
        finally:
            _written.pop()
    assert opened == []
    assert "calendar: calendars=2 events=3" in caplog.text
    assert MARK not in caplog.text
    logs = [path for path in Path(os.environ["CPC_LOGS_DIR"]).rglob("*") if path.is_file()]
    assert logs and not [path.name for path in logs if MARK.encode() in path.read_bytes()]


@pytest.mark.parametrize("client", ["127.0.0.1", "100.101.102.103"])
def test_this_machine_and_the_operators_screen_are_answered(google, configured, client):
    assert asked(client=client).status_code == 200


@pytest.mark.parametrize("client", ["203.0.113.9", "192.168.1.20"])
def test_anyone_else_is_refused_and_nothing_is_read(google, configured, client):
    response = asked(client=client)
    assert (response.status_code, response.json()["detail"]["code"]) == (403, "calendar_local_only")
    assert google.asked == []


@pytest.mark.parametrize("span", [
    {"from": "today"},
    {"from": "2026-03-01T00:00:00"},
    {"from": SPAN["to"], "to": SPAN["from"]},
    {"to": "2027-03-01T00:00:00+09:00"},
])
def test_a_range_that_is_no_range_is_refused_and_nothing_is_read(google, configured, span):
    response = asked({**SPAN, **span})
    assert (response.status_code, response.json()["detail"]["code"]) == (400, "calendar_bad_range")
    assert google.asked == []
