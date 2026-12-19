"""A small CalDAV server that stands in for iCloud in the tests of `backend/caldav/` and of Deck's mirror: it answers over real HTTP
on this machine, keeps the calendars of one account in memory (the account's own calendar `Personal` with an event that must never
be touched, and `Deck` once something makes it), and notes every request it gets. A test sets a status or a delay for a method to
make the server fail. Used by the tests of `backend/caldav/` and `backend/deck/test_caldav_*.py`.
"""
from __future__ import annotations

import base64
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import NamedTuple
from xml.sax.saxutils import escape

USER = "owner-user"
PASSWORD = "zzprivate-app-password"
HOME = "/calendars/owner/"
PERSONAL = f"{HOME}personal/"
DECK = f"{HOME}deck-calendar/"
PRIVATE_EVENT = "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:private\r\nSUMMARY:zzprivate dentist\r\nDTSTART:20261221T010000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
_PRINCIPAL = "/principals/owner/"


class Seen(NamedTuple):
    """One request the server got."""

    method: str
    path: str
    depth: str | None


class StandInCalDav:
    """Start it with `with StandInCalDav() as server`; `server.url` is its door."""

    def __init__(self, *, with_deck_calendar: bool = False) -> None:
        self.calendars: dict[str, tuple[str, dict[str, str]]] = {PERSONAL: ("Personal", {"private.ics": PRIVATE_EVENT})}
        if with_deck_calendar:
            self.calendars[DECK] = ("Deck", {})
        self.seen: list[Seen] = []
        self.status_for: dict[str, int] = {}
        self.delay_sec: dict[str, float] = {}
        self.redirect_for: set[str] = set()
        self.principal_host: str | None = None
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}/"

    def __enter__(self) -> StandInCalDav:
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    def events_of(self, calendar: str) -> dict[str, str]:
        return self.calendars[calendar][1]

    def touched(self, calendar: str, *methods: str) -> list[Seen]:
        """The requests of the given methods that named the calendar or an event in it."""
        return [seen for seen in self.seen if seen.method in methods and seen.path.startswith(calendar)]

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_arguments: object) -> None:
                return

            def do_PROPFIND(self) -> None:
                self._serve()

            def do_REPORT(self) -> None:
                self._serve()

            def do_MKCALENDAR(self) -> None:
                self._serve()

            def do_PUT(self) -> None:
                self._serve()

            def do_DELETE(self) -> None:
                self._serve()

            def _serve(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length).decode("utf-8") if length else ""
                path = self.path
                server.seen.append(Seen(self.command, path, self.headers.get("Depth")))
                time.sleep(server.delay_sec.get(self.command, 0))
                token = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
                if self.headers.get("Authorization") != f"Basic {token}":
                    return self._reply(401, "")
                if self.command in server.redirect_for:
                    self.send_response(302)
                    self.send_header("Location", "http://127.0.0.1:1/elsewhere")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.command in server.status_for:
                    return self._reply(server.status_for[self.command], "")
                answer = getattr(server, f"_answer_{self.command.lower()}")(path, body)
                self._reply(*answer)

            def _reply(self, status: int, text: str) -> None:
                data = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/xml; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        return Handler

    def _answer_propfind(self, path: str, _body: str) -> tuple[int, str]:
        if path == "/":
            principal = f"{self.principal_host}{_PRINCIPAL}" if self.principal_host else _PRINCIPAL
            return 207, _multistatus([(path, "<d:current-user-principal><d:href>" + principal + "</d:href></d:current-user-principal>")])
        if path == _PRINCIPAL:
            return 207, _multistatus([(path, f"<c:calendar-home-set><d:href>{HOME}</d:href></c:calendar-home-set>")])
        if path == HOME:
            members = [(HOME, "<d:displayname>owner</d:displayname><d:resourcetype><d:collection/></d:resourcetype>")]
            members += [(address, f"<d:displayname>{escape(name)}</d:displayname><d:resourcetype><d:collection/><c:calendar/></d:resourcetype>")
                        for address, (name, _) in self.calendars.items()]
            return 207, _multistatus(members)
        return 404, ""

    def _answer_mkcalendar(self, path: str, body: str) -> tuple[int, str]:
        if path in self.calendars or not path.startswith(HOME):
            return 405, ""
        name = re.search(r"<d:displayname>(.*?)</d:displayname>", body)
        self.calendars[path] = (name.group(1) if name else "", {})
        return 201, ""

    def _answer_report(self, path: str, _body: str) -> tuple[int, str]:
        if path not in self.calendars:
            return 404, ""
        events = self.calendars[path][1]
        return 207, _multistatus([(f"{path}{name}", f'<d:getetag>"{hash(text)}"</d:getetag><c:calendar-data>{escape(text)}</c:calendar-data>')
                                  for name, text in events.items()])

    def _answer_put(self, path: str, body: str) -> tuple[int, str]:
        calendar, name = path.rsplit("/", 1)
        if f"{calendar}/" not in self.calendars:
            return 409, ""
        events = self.events_of(f"{calendar}/")
        status = 204 if name in events else 201
        events[name] = body
        return status, ""

    def _answer_delete(self, path: str, _body: str) -> tuple[int, str]:
        calendar, name = path.rsplit("/", 1)
        events = self.calendars.get(f"{calendar}/", ("", {}))[1]
        return (204, "") if events.pop(name, None) is not None else (404, "")


def _multistatus(resources: list[tuple[str, str]]) -> str:
    responses = "".join(f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>{props}</d:prop>"
                        "<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>" for href, props in resources)
    return f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">{responses}</d:multistatus>'
