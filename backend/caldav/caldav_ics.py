"""The text of an iCalendar file (RFC 5545) for one event, and the event read back from the text a server keeps. Used by
`caldav_calendar.py`. Pure: nothing here touches a file or the network.

The text is built by hand: one `VEVENT` with its name, its title, its start and its end, lines folded at 75 octets and text
escaped as the standard says. Reading takes what a server may have changed in the text (other properties, a time zone name in
place of UTC, folded lines in other places) and gives back only what Deck keeps.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from backend.caldav.caldav_event import CalDavEvent

PRODID = "-//claude-pwa-client//Deck//EN"
LINE_END = "\r\n"
#: A content line is folded when it is longer than this many octets (RFC 5545 § 3.1).
FOLD_OCTETS = 75
_UTC_TEXT = "%Y%m%dT%H%M%SZ"
_DATE_TEXT = "%Y%m%d"
_FOLD_BREAK = re.compile(r"\r?\n[ \t]")


def ics_of(event: CalDavEvent, stamp: datetime) -> str:
    """The calendar file of `event`, stamped at `stamp` (a time with its offset)."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
             f"UID:{_escape(event.uid)}", f"DTSTAMP:{stamp.astimezone(timezone.utc).strftime(_UTC_TEXT)}",
             *_time_lines(event), f"SUMMARY:{_escape(event.title)}", "END:VEVENT", "END:VCALENDAR"]
    return "".join(_fold(line) + LINE_END for line in lines)


def event_of(text: str) -> CalDavEvent | None:
    """The first event of the calendar file `text`; None when it holds none that has a name and a start."""
    properties = _event_properties(text)
    if properties is None or "UID" not in properties or "DTSTART" not in properties:
        return None
    start = _moment_of(*properties["DTSTART"])
    if start is None:
        return None
    start_text, all_day = start
    end = _moment_of(*properties["DTEND"]) if "DTEND" in properties else None
    if end is None:
        end_text = (date.fromisoformat(start_text) + timedelta(days=1)).isoformat() if all_day else start_text
    else:
        end_text = end[0]
    title = _unescape(properties["SUMMARY"][1]) if "SUMMARY" in properties else ""
    return CalDavEvent(_unescape(properties["UID"][1]), title, start_text, end_text, all_day)


def _time_lines(event: CalDavEvent) -> list[str]:
    if event.all_day:
        start, end = date.fromisoformat(event.starts_at[:10]), date.fromisoformat(event.ends_at[:10])
        return [f"DTSTART;VALUE=DATE:{start.strftime(_DATE_TEXT)}", f"DTEND;VALUE=DATE:{end.strftime(_DATE_TEXT)}"]
    start, end = datetime.fromisoformat(event.starts_at), datetime.fromisoformat(event.ends_at)
    return [f"DTSTART:{start.astimezone(timezone.utc).strftime(_UTC_TEXT)}", f"DTEND:{end.astimezone(timezone.utc).strftime(_UTC_TEXT)}"]


def _escape(text: str) -> str:
    """Text as a value of a property: backslash, semicolon and comma escaped, any line break as `\\n`."""
    escaped = text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return re.sub(r"\r\n|\r|\n", "\\\\n", escaped)


def _unescape(text: str) -> str:
    return re.sub(r"\\(.)", lambda found: "\n" if found.group(1) in "nN" else found.group(1), text)


def _fold(line: str) -> str:
    """`line` cut into pieces of at most `FOLD_OCTETS` octets, each after the first led by one space (a character is never cut)."""
    pieces: list[str] = []
    piece, octets = "", 0
    for character in line:
        size = len(character.encode("utf-8"))
        limit = FOLD_OCTETS if not pieces else FOLD_OCTETS - 1
        if octets + size > limit:
            pieces.append(piece)
            piece, octets = "", 0
        piece += character
        octets += size
    pieces.append(piece)
    return (LINE_END + " ").join(pieces)


def _event_properties(text: str) -> dict[str, tuple[list[str], str]] | None:
    """The properties of the first `VEVENT` (its own, not those of a component inside it), each as (parameters, value)."""
    properties: dict[str, tuple[list[str], str]] = {}
    inside = False
    depth = 0
    for line in _FOLD_BREAK.sub("", text).splitlines():
        if line.upper() == "BEGIN:VEVENT" and not inside:
            inside = True
        elif not inside:
            continue
        elif line.upper() == "END:VEVENT" and depth == 0:
            return properties
        elif line.upper().startswith("BEGIN:"):
            depth += 1
        elif line.upper().startswith("END:"):
            depth -= 1
        elif depth == 0 and ":" in line:
            head, value = line.split(":", 1)
            name, *parameters = head.split(";")
            properties.setdefault(name.upper(), (parameters, value))
    return None


def _moment_of(parameters: list[str], value: str) -> tuple[str, bool] | None:
    """A date or time value as (ISO 8601 text, whether of a whole day); None for a form that is not read (a time with no zone)."""
    upper = [parameter.upper() for parameter in parameters]
    try:
        if "VALUE=DATE" in upper or len(value) == len("20261221"):
            return datetime.strptime(value, _DATE_TEXT).date().isoformat(), True
        if value.endswith("Z"):
            return datetime.strptime(value, _UTC_TEXT).replace(tzinfo=timezone.utc).isoformat(), False
        zone = next((parameter[len("TZID="):] for parameter in parameters if parameter.upper().startswith("TZID=")), None)
        if zone is None:
            return None
        return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=ZoneInfo(zone)).isoformat(), False
    except (ValueError, ZoneInfoNotFoundError):
        return None
