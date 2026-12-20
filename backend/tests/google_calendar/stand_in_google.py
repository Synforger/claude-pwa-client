"""A Google that stands in on this machine: the token's door and the calendar API's list of calendars and their events, and
the writing of one event into the primary calendar (insert, read, delete) with a room that answers as a script says.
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
#: What the token's door gives for the code `GRANTED_CODE`. Every one holds `MARK` but the scope, which a run prints.
GRANTED_CODE = f"{MARK}-code"
GRANTED_REFRESH = f"{MARK}-granted-refresh"
GRANTED_SCOPE = "https://www.googleapis.com/auth/calendar.readonly https://www.googleapis.com/auth/calendar.events"
EVENTS_PATH = "/calendar/v3/calendars/primary/events"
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
        self.refresh_tokens = {KEY["refresh_token"], GRANTED_REFRESH}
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
        #: The codes the token's door swaps for a key, and the forms it was asked with.
        self.codes = {GRANTED_CODE}
        self.exchanged: list[dict[str, str]] = []
        #: What the room answers on each read of the event, one after the other; the last answer is kept.
        self.room_answers = ["needsAction", "needsAction", "accepted"]
        #: (method, path, query) of every request of the primary calendar's events, and the bodies that were inserted.
        self.event_requests: list[tuple[str, str, dict[str, str]]] = []
        self.inserted: list[dict] = []
        #: The status the insert, the read or the delete is refused with instead (None: they work).
        self.refuse_insert: int | None = None
        self.fail_reads: int | None = None
        self.refuse_delete: int | None = None
        #: How a deleted event answers a read: cancelled (200), or gone (404).
        self.deleted_answer = "cancelled"
        self.deleted: set[str] = set()
        self._reads = 0
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self))
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def give_token(self, form: dict[str, str]) -> tuple[int, str]:
        if form.get("grant_type") == "authorization_code":
            self.exchanged.append(form)
            if form.get("code") not in self.codes:
                return 400, json.dumps({"error": "invalid_grant", "error_description": f"{MARK} refused"})
            self.tokens_given.append(f"{MARK}-access-{len(self.tokens_given) + 1}")
            return 200, json.dumps({"access_token": self.tokens_given[-1], "expires_in": 3600, "scope": GRANTED_SCOPE,
                                    "refresh_token": GRANTED_REFRESH})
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
        if path.startswith(EVENTS_PATH):
            return self.read_event(path, query)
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


    def insert_event(self, query: dict[str, str], event: dict) -> tuple[int, str]:
        self.event_requests.append(("POST", EVENTS_PATH, query))
        if self.refuse_insert:
            return self.refuse_insert, "{}"
        self.inserted.append(event)
        event_id = f"event{len(self.inserted)}"
        guests = [{**guest, "responseStatus": "needsAction"} for guest in event.get("attendees", [])]
        return 200, json.dumps({**event, "id": event_id, "attendees": guests})

    def read_event(self, path: str, query: dict[str, str]) -> tuple[int, str]:
        self.event_requests.append(("GET", path, query))
        event_id = path.removeprefix(f"{EVENTS_PATH}/")
        if event_id in self.deleted:
            return (200, json.dumps({"id": event_id, "status": "cancelled"})) if self.deleted_answer == "cancelled" else (404, "{}")
        if self.fail_reads:
            return self.fail_reads, "{}"
        answer = self.room_answers[min(self._reads, len(self.room_answers) - 1)]
        self._reads += 1
        guests = [{**guest, "responseStatus": answer} for guest in self.inserted[-1].get("attendees", [])]
        return 200, json.dumps({**self.inserted[-1], "id": event_id, "attendees": guests})

    def delete_event(self, path: str, query: dict[str, str]) -> tuple[int, str]:
        self.event_requests.append(("DELETE", path, query))
        if self.refuse_delete:
            return self.refuse_delete, "{}"
        self.deleted.add(path.removeprefix(f"{EVENTS_PATH}/"))
        return 204, ""


def _handler(google: StandInGoogle) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked = urlsplit(self.path)
            query = {name: values[0] for name, values in parse_qs(asked.query).items()}
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            self._reply(*google.answer(asked.path, query, token))

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            asked = urlsplit(self.path)
            if asked.path == EVENTS_PATH:
                query = {name: values[0] for name, values in parse_qs(asked.query).items()}
                self._reply(*google.insert_event(query, json.loads(body)))
                return
            self._reply(*google.give_token({name: values[0] for name, values in parse_qs(body).items()}))

        def do_DELETE(self) -> None:
            asked = urlsplit(self.path)
            self._reply(*google.delete_event(asked.path, {name: values[0] for name, values in parse_qs(asked.query).items()}))

        def _reply(self, status: int, body: str) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if status != 204:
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
