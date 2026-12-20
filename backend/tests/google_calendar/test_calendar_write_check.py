"""The measuring tool for writing to a company calendar (`scripts/calendar_write_check.py`), with a stand-in for Google
and nothing sent outside. The refused page of `check` keeps the form of one fetched from Google on 2026-12-21 (a made-up
client id: HTTP 200, the title "Sign in - Google Accounts" and the line `Error 401: invalid_client`)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import stat
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.google_calendar import google_transport
from backend.tests.google_calendar.stand_in_google import (  # noqa: F401
    GRANTED_CODE, GRANTED_REFRESH, GRANTED_SCOPE, KEY, MARK, google, key_file, write_key)
from scripts import calendar_write_check as script

ROOM = "room-b2@resource.calendar.example.com"
START = "2026-12-24T10:00:00+09:00"

#: A page Google refuses with, and the sign-in page it leads to. Google answers a refusal with HTTP 200 and the sign-in
#: page's title, so only the `Error NNN:` line tells the two apart (fetched on 2026-12-21 with a made-up client id).
REFUSED_MISMATCH = '<h1 class="x">Error 400: redirect_uri_mismatch</h1><p>You can\'t sign in to this app</p>'
REFUSED_CLIENT = '<title>Sign in - Google Accounts</title><h1 class="x">Error 401: invalid_client</h1>'
SIGN_IN = '<html><title>Sign in - Google Accounts</title><form><input type="email" name="identifier"></form></html>'


@pytest.fixture
def pending_file(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "state" / "calendar-write-check" / "pending.json"
    monkeypatch.setattr(script, "PENDING_FILE", path)
    return path


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def challenge_of(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def consent_url_made(capsys, key: Path) -> dict[str, str]:
    assert script.main(["url", "--key", str(key)]) == 0
    printed = capsys.readouterr().out.strip()
    assert printed.startswith(script.AUTH_URL + "?")
    return {name: values[0] for name, values in parse_qs(urlsplit(printed).query).items()}


def landed(pending_file: Path, **fields: str) -> str:
    pending = json.loads(pending_file.read_text())
    query = "&".join(f"{name}={value}" for name, value in {"state": pending["state"], **fields}.items())
    return f"{pending['redirect_uri']}/?{query}"


# --- check ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("status, body, verdict", [
    (400, REFUSED_MISMATCH, "refused redirect_uri_mismatch"),
    (200, REFUSED_CLIENT, "refused invalid_client"),
    (403, "<p>nothing named</p>", "refused http_403"),
    (200, SIGN_IN, "opens"),
])
def test_the_consent_page_is_told_apart_by_its_error_text_and_status(status, body, verdict) -> None:
    assert script.classify_consent_page(status, body) == verdict


@pytest.mark.parametrize("status, body, line", [
    (400, REFUSED_MISMATCH, "consent_page: refused redirect_uri_mismatch"),
    (200, SIGN_IN, "consent_page: opens"),
])
def test_check_asks_once_with_no_login_and_reads_the_client_id_only(tmp_path, monkeypatch, capsys, status, body, line) -> None:
    key = tmp_path / "client-only.json"
    key.write_text(json.dumps({"client_id": f"{MARK}-client"}))
    asked: list[urllib.request.Request] = []

    def answer(request: urllib.request.Request, timeout_sec: float) -> bytes:
        asked.append(request)
        if status >= 400:
            raise urllib.error.HTTPError(request.full_url, status, "refused", {}, io.BytesIO(body.encode()))  # type: ignore[arg-type]
        return body.encode()

    monkeypatch.setattr(google_transport, "send", answer)
    assert script.main(["check", "--key", str(key)]) == 0
    out = capsys.readouterr()
    assert out.out.strip() == line
    assert MARK not in out.out + out.err
    assert len(asked) == 1 and asked[0].get_method() == "GET" and asked[0].headers.get("Authorization") is None
    query = {name: values[0] for name, values in parse_qs(urlsplit(asked[0].full_url).query).items()}
    assert query["scope"].split() == list(script.SCOPES)
    assert query["code_challenge_method"] == "S256" and query["prompt"] == "consent" and query["access_type"] == "offline"


def test_check_says_a_failure_of_the_network_as_a_word(key_file, monkeypatch, capsys) -> None:
    def broken(request: urllib.request.Request, timeout_sec: float) -> bytes:
        raise OSError(f"{MARK} unreachable")

    monkeypatch.setattr(google_transport, "send", broken)
    assert script.main(["check", "--key", str(key_file)]) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "failed: consent_network" and MARK not in out.out + out.err


# --- url and exchange ----------------------------------------------------------------------------------------------


def test_url_has_both_scopes_and_pkce_and_keeps_the_pending_for_the_owner_only(key_file, pending_file, capsys) -> None:
    query = consent_url_made(capsys, key_file)
    assert query["scope"].split() == [
        "https://www.googleapis.com/auth/calendar.readonly", "https://www.googleapis.com/auth/calendar.events"]
    assert (query["response_type"], query["access_type"], query["prompt"]) == ("code", "offline", "consent")
    assert query["code_challenge_method"] == "S256" and query["client_id"] == KEY["client_id"]
    assert query["redirect_uri"].startswith("http://127.0.0.1:")
    pending = json.loads(pending_file.read_text())
    assert pending["state"] == query["state"] and pending["redirect_uri"] == query["redirect_uri"]
    assert challenge_of(pending["code_verifier"]) == query["code_challenge"]
    assert mode_of(pending_file) == 0o600 and mode_of(pending_file.parent) == 0o700
    assert KEY["client_secret"] not in json.dumps(query) and KEY["refresh_token"] not in json.dumps(query)

    pending_file.chmod(0o644)
    assert consent_url_made(capsys, key_file)["state"] != query["state"]
    assert mode_of(pending_file) == 0o600


def test_exchange_writes_a_new_key_of_three_fields_and_drops_the_pending(google, key_file, pending_file, tmp_path, capsys) -> None:
    query = consent_url_made(capsys, key_file)
    out_file = tmp_path / "calendar-write.json"
    assert script.main(["exchange", "--key", str(key_file), "--out", str(out_file),
                        landed(pending_file, code=GRANTED_CODE)]) == 0
    out = capsys.readouterr()
    assert f"granted_scope: {GRANTED_SCOPE}" in out.out.splitlines()
    assert MARK not in out.out + out.err
    assert json.loads(out_file.read_text()) == {**KEY, "refresh_token": GRANTED_REFRESH}
    assert mode_of(out_file) == 0o600 and not pending_file.exists()
    form = google.exchanged[-1]
    assert form["redirect_uri"] == query["redirect_uri"] and form["grant_type"] == "authorization_code"
    assert challenge_of(form["code_verifier"]) == query["code_challenge"]


def test_exchange_refuses_another_state_and_drops_the_pending(google, key_file, pending_file, tmp_path, capsys) -> None:
    consent_url_made(capsys, key_file)
    out_file = tmp_path / "calendar-write.json"
    other = landed(pending_file, code=GRANTED_CODE).replace("state=", "state=x")
    assert script.main(["exchange", "--key", str(key_file), "--out", str(out_file), other]) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "failed: state_mismatch" and MARK not in out.out + out.err
    assert not out_file.exists() and not pending_file.exists() and google.exchanged == []


def test_exchange_says_the_word_google_refused_with(key_file, pending_file, tmp_path, capsys) -> None:
    consent_url_made(capsys, key_file)
    assert script.main(["exchange", "--key", str(key_file), "--out", str(tmp_path / "new.json"),
                        landed(pending_file, error="access_denied")]) == 0
    assert capsys.readouterr().out.strip() == "consent: refused access_denied"
    assert not pending_file.exists() and not (tmp_path / "new.json").exists()


def test_exchange_refuses_an_out_file_that_is_there_and_keeps_the_pending(key_file, pending_file, tmp_path, capsys) -> None:
    consent_url_made(capsys, key_file)
    out_file = write_key(tmp_path / "there.json", "keep")
    assert script.main(["exchange", "--key", str(key_file), "--out", str(out_file),
                        landed(pending_file, code=GRANTED_CODE)]) == 1
    assert capsys.readouterr().err.strip() == "failed: out_exists"
    assert json.loads(out_file.read_text())["refresh_token"] == f"{MARK}-keep" and pending_file.exists()


def test_exchange_without_a_pending_or_with_a_code_google_refuses_prints_no_secret(google, key_file, pending_file, tmp_path, capsys) -> None:
    out_file = tmp_path / "new.json"
    assert script.main(["exchange", "--key", str(key_file), "--out", str(out_file), "http://127.0.0.1:1/?state=a&code=b"]) == 1
    assert capsys.readouterr().err.strip() == "failed: pending_missing"

    consent_url_made(capsys, key_file)
    assert script.main(["exchange", "--key", str(key_file), "--out", str(out_file), landed(pending_file, code=f"{MARK}-wrong")]) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "failed: token_http_400" and MARK not in out.out + out.err
    assert not out_file.exists() and not pending_file.exists()


# --- probe ---------------------------------------------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def probe(key: Path, *, wait_sec: int = 120) -> bool:
    clock = FakeClock()
    return script.probe_room(key, ROOM, START, 30, wait_sec, clock=clock, sleep=clock.sleep)


def methods(google) -> list[str]:
    return [method for method, _, _ in google.event_requests]


def test_probe_inserts_the_event_with_the_room_alone_watches_its_answer_and_deletes(google, key_file, capsys) -> None:
    assert probe(key_file) is True
    out = capsys.readouterr()
    assert out.out.splitlines()[1:] == ["t=0s needsAction", "t=15s accepted", "final: accepted after 15s", "deleted: yes"]
    assert out.out.splitlines()[0].startswith("insert: ok id=event1 title='calendar write check'")
    assert MARK not in out.out + out.err

    event = google.inserted[0]
    assert event["summary"] == "calendar write check" and event["attendees"] == [{"email": ROOM, "resource": True}]
    assert event["start"] == {"dateTime": START} and event["end"] == {"dateTime": "2026-12-24T10:30:00+09:00"}
    assert methods(google) == ["POST", "GET", "GET", "GET", "DELETE", "GET"]
    assert all(query.get("sendUpdates") == "none" for method, _, query in google.event_requests if method in ("POST", "DELETE"))
    assert all("conferenceDataVersion" not in query for _, _, query in google.event_requests)


def test_probe_stops_when_the_wait_is_over_and_still_deletes(google, key_file, capsys) -> None:
    google.room_answers = ["needsAction"]
    assert probe(key_file, wait_sec=12) is True
    assert capsys.readouterr().out.splitlines()[1:] == ["t=0s needsAction", "final: needsAction after 15s", "deleted: yes"]


def test_probe_deletes_also_when_the_reading_fails_after_the_insert(google, key_file, monkeypatch, capsys) -> None:
    google.fail_reads = 500
    monkeypatch.setattr(script, "POLL_INTERVAL_SEC", 0)
    assert script.main(["probe", "--key", str(key_file), "--room", ROOM, "--start", START]) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "failed: api_http_500" and out.out.splitlines()[-1] == "deleted: yes"
    assert methods(google) == ["POST", "GET", "DELETE", "GET"]


def test_probe_counts_a_deleted_event_that_answers_404_as_gone(google, key_file, capsys) -> None:
    google.deleted_answer = "gone"
    assert probe(key_file) is True
    assert capsys.readouterr().out.splitlines()[-1] == "deleted: yes"


def test_probe_says_when_the_event_is_still_there(google, key_file, capsys) -> None:
    google.refuse_delete = 403
    assert probe(key_file) is False
    lines = capsys.readouterr().out.splitlines()
    assert "delete: failed api_http_403" in lines and lines[-1] == "deleted: no"


def test_probe_that_google_refuses_to_insert_deletes_nothing(google, key_file, monkeypatch, capsys) -> None:
    google.refuse_insert = 403
    assert script.main(["probe", "--key", str(key_file), "--room", ROOM, "--start", START]) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "failed: api_http_403" and out.out.strip() == "deleted: n/a"
    assert methods(google) == ["POST"]


@pytest.mark.parametrize("start, reason", [("2026-12-24T10:00:00", "start_needs_offset"), ("tomorrow", "start_invalid")])
def test_probe_asks_for_a_start_with_an_offset_before_it_touches_google(google, key_file, capsys, start, reason) -> None:
    assert script.main(["probe", "--key", str(key_file), "--room", ROOM, "--start", start]) == 1
    assert capsys.readouterr().err.strip() == f"failed: {reason}"
    assert google.event_requests == [] and google.tokens_given == []
