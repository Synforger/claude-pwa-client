"""The one calendar of a CalDAV account that is Deck's: finding it (or making it), listing its events, putting one and deleting
one. Used by `calendar_mirror.py`.

The calendar is found from the key's door: the principal of the account, the home of its calendars, and the calendar there whose
name is `CALENDAR_NAME`. When there is none, one is made. Every request after that is for that calendar or an event in it, so
the account's other calendars and events are neither read nor changed. An event is the file `<uid>.ics` in the calendar.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote, unquote, urljoin, urlsplit

from backend.caldav import caldav_ics, caldav_transport, caldav_xml
from backend.caldav.caldav_event import CalDavEvent
from backend.caldav.caldav_failure import REFUSED, UNREACHABLE, CalDavFailure
from backend.caldav.caldav_key import CalDavKey
from backend.caldav.caldav_site import is_same_site
from backend.caldav.caldav_transport import Answer

#: The name of the calendar Deck keeps its events in.
CALENDAR_NAME = "Deck"
#: Where in the account's calendar home the calendar is made when it is not there.
CALENDAR_FOLDER = "deck-calendar"
_EVENT_SUFFIX = ".ics"
_CALENDAR_TYPE = "text/calendar; charset=utf-8"


class CalDavCalendar:
    """Deck's calendar of the account `key` opens. Nothing is asked of the server until a method needs it."""

    def __init__(self, key: CalDavKey, *, timeout_sec: float = caldav_transport.TIMEOUT_SEC) -> None:
        self._key = key
        self._timeout_sec = timeout_sec
        self._url: str | None = None

    def list_events(self) -> dict[str, CalDavEvent | None]:
        """The events the calendar holds, by name (`<uid>`). An event whose text cannot be read is None."""
        answer = self._in_calendar("REPORT", "", caldav_xml.EVENTS_BODY, {"Depth": "1"}, (207,))
        calendar_path = urlsplit(self._calendar_url()).path
        events: dict[str, CalDavEvent | None] = {}
        for reply in self._replies(answer, "report"):
            path = unquote(urlsplit(urljoin(self._calendar_url(), reply.href)).path)
            if path.startswith(calendar_path) and path.endswith(_EVENT_SUFFIX) and path != calendar_path:
                events[path[len(calendar_path):-len(_EVENT_SUFFIX)]] = caldav_ics.event_of(reply.properties.get("calendar-data", ""))
        return events

    def put(self, event: CalDavEvent) -> None:
        """Make the calendar hold `event` as it is: add it, or write over the one of the same name."""
        text = caldav_ics.ics_of(event, datetime.now(timezone.utc))
        self._in_calendar("PUT", _name_of(event.uid), text, {"Content-Type": _CALENDAR_TYPE}, (200, 201, 204))

    def delete(self, uid: str) -> None:
        """Make the calendar hold no event of the name `uid` (an event that is not there is as it should be)."""
        self._in_calendar("DELETE", _name_of(uid), None, {}, (200, 204, 404))

    def _in_calendar(self, method: str, name: str, body: str | None, headers: dict[str, str], accepted: tuple[int, ...]) -> Answer:
        """`method` on the calendar (or on its event `name`), looking for the calendar again once when the server says it is gone."""
        answer = self._send(method, name, body, headers)
        if answer.status not in accepted and (answer.status == 404 or (answer.status == 409 and method == "PUT")):
            self._url = None
            answer = self._send(method, name, body, headers)
        return caldav_transport.expect(answer, method, accepted)

    def _send(self, method: str, name: str, body: str | None, headers: dict[str, str]) -> Answer:
        return caldav_transport.call(self._key, method, self._calendar_url() + name, body=body, headers=headers,
                                     timeout_sec=self._timeout_sec)

    def _calendar_url(self) -> str:
        if self._url is None:
            self._url = self._find_or_make()
        return self._url

    def _find_or_make(self) -> str:
        principal = self._property_of(self._key.url, caldav_xml.PRINCIPAL_BODY, "current-user-principal") or self._key.url
        home = self._property_of(principal, caldav_xml.HOME_BODY, "calendar-home-set")
        if home is None:
            raise CalDavFailure(UNREACHABLE, "propfind_no_home")
        home = self._directory_url(home)
        answer = caldav_transport.expect(caldav_transport.call(self._key, "PROPFIND", home, body=caldav_xml.CALENDARS_BODY,
                                                               headers={"Depth": "1"}, timeout_sec=self._timeout_sec),
                                         "PROPFIND", (207,))
        for reply in self._replies(answer, "propfind"):
            properties = reply.properties
            if properties.get("displayname") == CALENDAR_NAME and "calendar" in properties.get("resourcetype", "").split(","):
                return self._directory_url(self._site_url(urljoin(home, reply.href)))
        return self._make(self._directory_url(urljoin(home, CALENDAR_FOLDER)))

    def _make(self, url: str) -> str:
        answer = caldav_transport.call(self._key, "MKCALENDAR", url, body=caldav_xml.make_calendar_body(CALENDAR_NAME),
                                       timeout_sec=self._timeout_sec)
        caldav_transport.expect(answer, "MKCALENDAR", (201,))
        return url

    def _property_of(self, url: str, body: str, name: str) -> str | None:
        """The address a PROPFIND of `url` gives for the property `name`, as a whole address; None when it gives none."""
        answer = caldav_transport.expect(caldav_transport.call(self._key, "PROPFIND", url, body=body, headers={"Depth": "0"},
                                                               timeout_sec=self._timeout_sec), "PROPFIND", (207,))
        for reply in self._replies(answer, "propfind"):
            if reply.properties.get(name):
                return self._site_url(urljoin(url, reply.properties[name]))
        return None

    def _site_url(self, url: str) -> str:
        """`url` when it is on the key's site; the server must not send the password elsewhere."""
        if not is_same_site(self._key.url, url):
            raise CalDavFailure(REFUSED, "propfind_foreign_site")
        return url

    @staticmethod
    def _directory_url(url: str) -> str:
        return url if url.endswith("/") else url + "/"

    @staticmethod
    def _replies(answer: Answer, step: str) -> list[caldav_xml.Reply]:
        try:
            return caldav_xml.parse_multistatus(answer.body)
        except ValueError:
            raise CalDavFailure(UNREACHABLE, f"{step}_bad_answer") from None


def _name_of(uid: str) -> str:
    return quote(uid, safe="") + _EVENT_SUFFIX
