"""A Google that stands in on this machine: the token's door and the calendar API's list of calendars and their events.
Used by the tests of the calendar; nothing is asked outside.

Every word a test must never find in a log or a file holds `MARK`.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from backend.google_calendar import google_transport

MARK = "zzprivate"
WORK = f"{MARK}-work@example.com"
HOME = f"{MARK}-home@example.com"
KEY = {"client_id": f"{MARK}-client", "client_secret": f"{MARK}-secret", "refresh_token": f"{MARK}-refresh"}


def timed(event_id: str, title: str, day: str) -> dict:
    return {"id": event_id, "summary": f"{MARK} {title}", "location": f"{MARK} room", "description": f"{MARK} notes",
            "start": {"dateTime": f"{day}T10:00:00+09:00"}, "end": {"dateTime": f"{day}T11:00:00+09:00"}}


def whole_day(event_id: str, title: str, day: str, day_after: str) -> dict:
    return {"id": event_id, "summary": f"{MARK} {title}", "start": {"date": day}, "end": {"date": day_after}}


class StandInGoogle:
    """Two calendars; the list of calendars and the events of the first come in two pages each."""

    def __init__(self) -> None:
        self.calendar_pages = [[{"id": WORK, "backgroundColor": "#9fe1e7"}], [{"id": HOME}]]
        self.event_pages = {
            WORK: [[timed("w1", "review", "2026-03-02")], [timed("w2", "lunch", "2026-03-03")]],
            HOME: [[whole_day("h1", "trip", "2026-03-04", "2026-03-06")]],
        }
        #: The keys the token's door accepts.
        self.refresh_tokens = {KEY["refresh_token"]}
        self.tokens_given: list[str] = []
        #: The key (its refresh token) each request of the calendar API was made with.
        self.keys_read_with: list[str] = []
        self._key_of_token: dict[str, str] = {}
        self.refused_tokens: set[str] = set()
        #: calendar id → the answer its events give instead: (status, body)
        self.broken: dict[str, tuple[int, str]] = {}
        #: The answer the list of calendars gives instead: (status, body)
        self.broken_list: tuple[int, str] | None = None
        #: (path, query) of every request of the calendar API
        self.asked: list[tuple[str, dict[str, str]]] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self))
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def give_token(self, form: dict[str, str]) -> tuple[int, str]:
        if form.get("grant_type") != "refresh_token" or form.get("refresh_token") not in self.refresh_tokens:
            return 400, json.dumps({"error": "invalid_grant", "error_description": f"{MARK} refused"})
        token = f"{MARK}-access-{len(self.tokens_given) + 1}"
        self.tokens_given.append(token)
        self._key_of_token[token] = form["refresh_token"]
        return 200, json.dumps({"access_token": token, "expires_in": 3600})

    def answer(self, path: str, query: dict[str, str], token: str) -> tuple[int, str]:
        self.asked.append((path, query))
        if token not in self.tokens_given or token in self.refused_tokens:
            return 401, "{}"
        self.keys_read_with.append(self._key_of_token[token])
        if path == "/calendar/v3/users/me/calendarList":
            if self.broken_list:
                return self.broken_list
            pages = self.calendar_pages
        else:
            calendar = unquote(path.removeprefix("/calendar/v3/calendars/").removesuffix("/events"))
            if calendar in self.broken:
                return self.broken[calendar]
            pages = self.event_pages[calendar]
        number = int(query.get("pageToken", "0"))
        body: dict = {"items": pages[number]}
        if number + 1 < len(pages):
            body["nextPageToken"] = str(number + 1)
        return 200, json.dumps(body)


def _handler(google: StandInGoogle) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked = urlsplit(self.path)
            query = {name: values[0] for name, values in parse_qs(asked.query).items()}
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            self._reply(*google.answer(asked.path, query, token))

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            self._reply(*google.give_token({name: values[0] for name, values in parse_qs(body).items()}))

        def _reply(self, status: int, body: str) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            """The stand-in writes no log of its own."""

    return Handler


@pytest.fixture
def google(monkeypatch):
    stand_in = StandInGoogle()
    monkeypatch.setattr(google_transport, "TOKEN_URL", f"{stand_in.url}/token")
    monkeypatch.setattr(google_transport, "API_URL", f"{stand_in.url}/calendar/v3")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    yield stand_in
    stand_in.close()


def write_key(path: Path, name: str = "refresh") -> Path:
    """A key file whose refresh token is `MARK-name`."""
    path.write_text(json.dumps({**KEY, "refresh_token": f"{MARK}-{name}"}))
    return path


@pytest.fixture
def key_file(tmp_path) -> Path:
    return write_key(tmp_path / "calendar-key.json")
