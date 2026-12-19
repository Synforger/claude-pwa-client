"""How the backend reads what changed in a calendar: the first full read, the read by sync token, the token Google refuses
(HTTP 410), and the parameters that must never meet in one request. The answers are in the form of the documents of the
Events resource (https://developers.google.com/workspace/calendar/api/v3/reference/events/list)."""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.google_calendar import google_transport
from backend.google_calendar.calendar_change import change_of
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.google_calendar.change_reader import EVENT_FIELDS, ChangeReader

KEY = Path("/keys/calendar.json")
WINDOW = ("2026-11-14T00:00:00+09:00", "2027-06-12T00:00:00+09:00")
#: Parameters Google refuses next to a sync token.
NOT_WITH_TOKEN = {"timeMin", "timeMax", "orderBy", "q", "iCalUID", "updatedMin", "privateExtendedProperty", "sharedExtendedProperty"}

TIMED = {"kind": "calendar#event", "etag": '"3"', "id": "evt1", "status": "confirmed", "updated": "2026-12-10T01:02:03.000Z",
         "summary": "Review", "start": {"dateTime": "2026-12-15T10:00:00+09:00", "timeZone": "Asia/Tokyo"},
         "end": {"dateTime": "2026-12-15T11:00:00+09:00", "timeZone": "Asia/Tokyo"}}
WHOLE_DAY = {"id": "evt2", "status": "confirmed", "updated": "2026-12-10T01:02:03.000Z", "summary": "Trip",
             "start": {"date": "2026-12-17"}, "end": {"date": "2026-12-19"}}
INSTANCE = {**TIMED, "id": "series_20261215T010000Z", "recurringEventId": "series"}
CANCELLED = {"kind": "calendar#event", "id": "evt3", "status": "cancelled"}


class Tokens:
    def load(self, credentials_file: Path) -> str:
        return "access"

    def remove(self, credentials_file: Path) -> None:
        raise AssertionError("no token was refused")


class StandInApi:
    """The calendar API: answers each request with the next queued answer (a dict, or a failure to raise) and notes it."""

    def __init__(self, *answers: dict | CalendarFailure) -> None:
        self.answers = list(answers)
        self.asked: list[tuple[str, dict[str, str]]] = []

    def get_json(self, path: str, query: dict[str, str], access_token: str) -> dict:
        self.asked.append((path, query))
        assert not ({"syncToken"} & set(query) and NOT_WITH_TOKEN & set(query)), query
        answer = self.answers.pop(0)
        if isinstance(answer, CalendarFailure):
            raise answer
        return answer


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    def install(*answers: dict | CalendarFailure) -> StandInApi:
        stand_in = StandInApi(*answers)
        monkeypatch.setattr(google_transport, "get_json", stand_in.get_json)
        return stand_in
    return install


def reader() -> ChangeReader:
    return ChangeReader(Tokens())  # type: ignore[arg-type]


def test_the_first_read_asks_for_the_window_as_single_events_and_gives_the_token_of_the_last_page(api) -> None:
    google = api({"items": [TIMED], "nextPageToken": "p2"}, {"items": [INSTANCE, WHOLE_DAY], "nextSyncToken": "sync-1"})
    result = reader().read_changes(KEY, "me@example.com", None, *WINDOW)
    assert (result.next_sync_token, result.full) == ("sync-1", True)
    assert [(change.id, change.recurring_event_id, change.all_day) for change in result.changes] == [
        ("evt1", None, False), ("series_20261215T010000Z", "series", False), ("evt2", None, True)]
    (path, first), (_, second) = google.asked
    assert path == "/calendars/me%40example.com/events"
    assert first["singleEvents"] == "true" and (first["timeMin"], first["timeMax"]) == WINDOW
    assert "syncToken" not in first and "orderBy" not in first and second["pageToken"] == "p2"
    assert first["fields"] == EVENT_FIELDS


def test_an_event_is_taken_with_its_id_status_updated_title_start_end_whole_day_mark_and_series() -> None:
    timed, whole_day, cancelled = change_of(TIMED), change_of(WHOLE_DAY), change_of(CANCELLED)
    assert (timed.updated, timed.title, timed.start, timed.end, timed.all_day, timed.deleted) == (
        "2026-12-10T01:02:03.000Z", "Review", "2026-12-15T10:00:00+09:00", "2026-12-15T11:00:00+09:00", False, False)
    assert (whole_day.start, whole_day.end, whole_day.all_day) == ("2026-12-17", "2026-12-19", True)
    assert (cancelled.id, cancelled.deleted) == ("evt3", True)
    assert change_of({"id": "x", "start": {"dateTime": "2026-12-15T10:00:00+09:00"}}) is None
    assert change_of({"status": "confirmed", "start": {}, "end": {}}) is None
    assert change_of("not an item") is None
    assert change_of({"id": "no-title", "start": {"date": "2026-12-17"}, "end": {"date": "2026-12-18"}}).title == ""


def test_the_events_are_asked_for_the_fields_the_sheet_shows_and_the_guests_only_by_name_address_and_answer() -> None:
    for field in ("location", "description", "htmlLink", "attendees(displayName,email,responseStatus)", "nextSyncToken", "recurringEventId"):
        assert field in EVENT_FIELDS
    for field in ("organizer(displayName,email)", "hangoutLink", "conferenceData(entryPoints(entryPointType,uri))", "attachments(title,fileUrl)"):
        assert field in EVENT_FIELDS
    assert "recurrence" not in EVENT_FIELDS.replace("recurringEventId", "")


def test_an_event_keeps_its_place_its_description_as_text_its_guests_and_the_address_of_its_page() -> None:
    change = change_of({**TIMED, "location": "Room 4", "description": "Agenda<br>1. budget &amp; plan<br><br><br>2. next", "htmlLink": "https://www.google.com/calendar/event?eid=x",
                        "attendees": [{"displayName": "Aki", "email": "aki@example.com", "responseStatus": "accepted", "self": True},
                                      {"email": "bo@example.com"}, {"responseStatus": "declined"}, "stray"]})
    assert (change.location, change.description) == ("Room 4", "Agenda\n1. budget & plan\n\n2. next")
    assert [tuple(guest) for guest in change.guests] == [("Aki", "aki@example.com", "accepted"), (None, "bo@example.com", None)]
    assert change.html_link == "https://www.google.com/calendar/event?eid=x"


def test_an_event_keeps_its_organizer_the_address_of_its_video_meeting_and_its_attachments() -> None:
    change = change_of({**TIMED, "organizer": {"displayName": "Cy", "email": "cy@example.com", "self": True}, "hangoutLink": "https://meet.google.com/aaa",
                        "conferenceData": {"entryPoints": [{"entryPointType": "phone", "uri": "tel:+8100"},
                                                           {"entryPointType": "video", "uri": "https://zoom.example.com/j/1"}]},
                        "attachments": [{"title": "Slides", "fileUrl": "https://drive.google.com/file/d/1/view"},
                                        {"fileUrl": "https://drive.google.com/file/d/2/view"}, {"title": "Local", "fileUrl": "file:///etc/hosts"}, "stray"]})
    assert tuple(change.organizer) == ("Cy", "cy@example.com", None)
    assert change.meeting_url == "https://zoom.example.com/j/1"
    assert [tuple(item) for item in change.attachments] == [("Slides", "https://drive.google.com/file/d/1/view"),
                                                            ("https://drive.google.com/file/d/2/view", "https://drive.google.com/file/d/2/view")]
    assert change_of({**TIMED, "hangoutLink": "https://meet.google.com/aaa"}).meeting_url == "https://meet.google.com/aaa"
    only_phone = {"entryPoints": [{"entryPointType": "phone", "uri": "tel:+8100"}, {"entryPointType": "video", "uri": "http://not-secure.example.com"}]}
    assert change_of({**TIMED, "conferenceData": only_phone}).meeting_url is None


def test_an_event_with_none_of_them_has_nothing_and_an_address_that_is_no_web_address_is_not_kept() -> None:
    bare = change_of(TIMED)
    assert (bare.location, bare.description, bare.guests, bare.html_link, bare.organizer, bare.meeting_url, bare.attachments) == (None, None, (), None, None, None, ())
    odd = change_of({**TIMED, "location": "", "description": "   ", "attendees": "none", "htmlLink": "javascript:alert(1)", "organizer": {},
                     "hangoutLink": "javascript:alert(2)", "conferenceData": "x", "attachments": [{"fileUrl": "javascript:alert(3)"}]})
    assert (odd.location, odd.description, odd.guests, odd.html_link, odd.organizer, odd.meeting_url, odd.attachments) == (None, None, (), None, None, None, ())


def test_a_read_by_token_sends_the_token_with_no_window_and_gets_deleted_events_too(api) -> None:
    google = api({"items": [TIMED, CANCELLED], "nextSyncToken": "sync-2"})
    result = reader().read_changes(KEY, "me@example.com", "sync-1", *WINDOW)
    assert (result.next_sync_token, result.full) == ("sync-2", False)
    assert [(change.id, change.deleted) for change in result.changes] == [("evt1", False), ("evt3", True)]
    (_, query), = google.asked
    assert query["syncToken"] == "sync-1" and query["singleEvents"] == "true"
    assert not NOT_WITH_TOKEN & set(query)


def test_a_token_google_refuses_with_410_is_dropped_and_the_calendar_is_read_in_full(api) -> None:
    google = api(CalendarFailure("api_http_410", 410), {"items": [TIMED], "nextSyncToken": "sync-9"})
    result = reader().read_changes(KEY, "me@example.com", "old", *WINDOW)
    assert (result.next_sync_token, result.full, len(result.changes)) == ("sync-9", True, 1)
    (_, refused), (_, again) = google.asked
    assert refused["syncToken"] == "old" and "syncToken" not in again and again["timeMin"] == WINDOW[0]


def test_any_other_failure_of_a_read_by_token_is_not_taken_for_a_dead_token(api) -> None:
    google = api(CalendarFailure("api_http_500", 500))
    with pytest.raises(CalendarFailure) as raised:
        reader().read_changes(KEY, "me@example.com", "sync-1", *WINDOW)
    assert raised.value.reason == "api_http_500" and len(google.asked) == 1


def test_a_list_that_ends_with_no_token_is_a_failure_and_one_that_never_ends_is_too(api) -> None:
    api({"items": [TIMED]})
    with pytest.raises(CalendarFailure) as raised:
        reader().read_changes(KEY, "me@example.com", None, *WINDOW)
    assert raised.value.reason == "api_no_sync_token"
    api(*({"items": [], "nextPageToken": "more"} for _ in range(30)))
    with pytest.raises(CalendarFailure) as endless:
        reader().read_changes(KEY, "me@example.com", None, *WINDOW)
    assert endless.value.reason == "api_too_many_pages"


def test_the_calendars_of_a_key_come_with_their_colors_over_every_page(api) -> None:
    google = api({"items": [{"id": "a@example.com", "backgroundColor": "#9fe1e7", "summary": "Work", "summaryOverride": "My work"}],
                  "nextPageToken": "p2"},
                 {"items": [{"id": "b@example.com", "summary": "Home"}, {"backgroundColor": "#000000"}, {"id": "c@example.com"}]})
    assert [(calendar.id, calendar.color, calendar.name) for calendar in reader().list_calendars(KEY)] == [
        ("a@example.com", "#9fe1e7", "My work"), ("b@example.com", None, "Home"), ("c@example.com", None, None)]
    assert google.asked[0][0] == "/users/me/calendarList"
    assert "summary" in google.asked[0][1]["fields"] and "summaryOverride" in google.asked[0][1]["fields"]
