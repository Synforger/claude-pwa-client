"""One change of a calendar's events, taken from an item of Google's answer to a list request. Used by `change_reader.py`."""
from __future__ import annotations

from typing import NamedTuple

from backend.google_calendar.calendar_attachment import CalendarAttachment
from backend.google_calendar.calendar_guest import CalendarGuest
from backend.google_calendar.plain_text import plain_text_of

#: The `status` Google gives an event that was deleted (or one instance of a repeating event that was cancelled).
CANCELLED_STATUS = "cancelled"
#: What an address (of an event's page, a meeting or an attachment) must begin with to be kept.
WEB_ADDRESS_PREFIX = "https://"
#: The kind of entry point of a conference that joins the meeting by video.
VIDEO_ENTRY_POINT = "video"


class CalendarChange(NamedTuple):
    """An event as it stands now, or the news that it is gone (`deleted`; then only `id` is held, since Google may give
    nothing else of a deleted event). `start` and `end` are as Google gives them: a time with its offset, or for an event of
    whole days a date, where `end` is the day after the last one. `location`, `description` (as plain text), `guests` and `html_link`
    (the address of the event in the calendar's own page), `organizer` (a guest with no answer), `meeting_url` (the address that joins the
    video meeting of the event) and `attachments` are None, or empty, where the event has none."""

    id: str
    deleted: bool
    updated: str | None
    title: str
    start: str
    end: str
    all_day: bool
    recurring_event_id: str | None
    location: str | None = None
    description: str | None = None
    guests: tuple[CalendarGuest, ...] = ()
    html_link: str | None = None
    organizer: CalendarGuest | None = None
    meeting_url: str | None = None
    attachments: tuple[CalendarAttachment, ...] = ()


def change_of(item: object) -> CalendarChange | None:
    """The change in `item`; None for an item with no id, or a live event with no start or end."""
    if not isinstance(item, dict):
        return None
    event_id = item.get("id")
    if not isinstance(event_id, str) or not event_id:
        return None
    if item.get("status") == CANCELLED_STATUS:
        return CalendarChange(event_id, True, None, "", "", "", False, None)
    start, end = item.get("start"), item.get("end")
    if not isinstance(start, dict) or not isinstance(end, dict):
        return None
    all_day = "date" in start
    field = "date" if all_day else "dateTime"
    starts_at, ends_at = start.get(field), end.get(field)
    if not all(isinstance(value, str) and value for value in (starts_at, ends_at)):
        return None
    return CalendarChange(event_id, False, _text_or_none(item.get("updated")), _text_or_none(item.get("summary")) or "",
                          starts_at, ends_at, all_day, _text_or_none(item.get("recurringEventId")),
                          _text_or_none(item.get("location")), _description_of(item.get("description")), _guests_of(item.get("attendees")),
                          _link_or_none(item.get("htmlLink")), _organizer_of(item.get("organizer")), _meeting_url_of(item),
                          _attachments_of(item.get("attachments")))


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _description_of(value: object) -> str | None:
    """The description as plain text; None when there is none or it is only tags and blanks."""
    return (plain_text_of(value) or None) if isinstance(value, str) else None


def _guests_of(value: object) -> tuple[CalendarGuest, ...]:
    """The guests in Google's `attendees`; one with neither a name nor an address is left out."""
    if not isinstance(value, list):
        return ()
    guests = [CalendarGuest(_text_or_none(item.get("displayName")), _text_or_none(item.get("email")), _text_or_none(item.get("responseStatus")))
              for item in value if isinstance(item, dict)]
    return tuple(guest for guest in guests if guest.name or guest.email)


def _link_or_none(value: object) -> str | None:
    """The address of the event, kept only when it is a web address (it is opened from the screen)."""
    return value if isinstance(value, str) and value.startswith(WEB_ADDRESS_PREFIX) else None


def _organizer_of(value: object) -> CalendarGuest | None:
    """The organizer in Google's `organizer`; None when it names neither a name nor an address."""
    if not isinstance(value, dict):
        return None
    name, email = _text_or_none(value.get("displayName")), _text_or_none(value.get("email"))
    return CalendarGuest(name, email, None) if name or email else None


def _meeting_url_of(item: dict) -> str | None:
    """The address that joins the video meeting: the video entry point of the conference, else Google Meet's own link."""
    conference = item.get("conferenceData")
    entry_points = conference.get("entryPoints") if isinstance(conference, dict) else None
    for entry_point in entry_points if isinstance(entry_points, list) else []:
        if isinstance(entry_point, dict) and entry_point.get("entryPointType") == VIDEO_ENTRY_POINT:
            if address := _link_or_none(entry_point.get("uri")):
                return address
    return _link_or_none(item.get("hangoutLink"))


def _attachments_of(value: object) -> tuple[CalendarAttachment, ...]:
    """The attachments in Google's `attachments`; one whose address is no web address is left out."""
    if not isinstance(value, list):
        return ()
    attachments = [(item.get("title"), _link_or_none(item.get("fileUrl"))) for item in value if isinstance(item, dict)]
    return tuple(CalendarAttachment(_text_or_none(title) or address, address) for title, address in attachments if address)
