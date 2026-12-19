"""The bodies of the WebDAV and CalDAV requests, and the reading of the answer a server gives to them (a 207 Multi-Status).
Used by `caldav_calendar.py`. Pure: nothing here touches a file or the network.
"""
from __future__ import annotations

import re
from typing import NamedTuple
from xml.etree import ElementTree
from xml.sax.saxutils import escape

DAV_NAMESPACE = "DAV:"
CALDAV_NAMESPACE = "urn:ietf:params:xml:ns:caldav"
_HEAD = '<?xml version="1.0" encoding="utf-8"?>'
_NAMESPACES = f'xmlns:d="{DAV_NAMESPACE}" xmlns:c="{CALDAV_NAMESPACE}"'

#: Ask where the account's principal is.
PRINCIPAL_BODY = f"{_HEAD}<d:propfind {_NAMESPACES}><d:prop><d:current-user-principal/></d:prop></d:propfind>"
#: Ask where the principal keeps its calendars.
HOME_BODY = f"{_HEAD}<d:propfind {_NAMESPACES}><d:prop><c:calendar-home-set/></d:prop></d:propfind>"
#: Ask what the calendars of a home are called and which of its members are calendars.
CALENDARS_BODY = f"{_HEAD}<d:propfind {_NAMESPACES}><d:prop><d:displayname/><d:resourcetype/></d:prop></d:propfind>"
#: Ask for every event of a calendar with its text.
EVENTS_BODY = (f"{_HEAD}<c:calendar-query {_NAMESPACES}><d:prop><d:getetag/><c:calendar-data/></d:prop><c:filter>"
               '<c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"/></c:comp-filter></c:filter></c:calendar-query>')


class Reply(NamedTuple):
    """One answered resource of a Multi-Status: its address as the server wrote it, and the properties it gave (by the local name
    of the property). A property that holds an address gives the address, `resourcetype` gives the names of its members joined
    by commas, any other gives its text."""

    href: str
    properties: dict[str, str]


def make_calendar_body(name: str) -> str:
    """The body that makes a calendar called `name` that holds events."""
    return (f"{_HEAD}<c:mkcalendar {_NAMESPACES}><d:set><d:prop><d:displayname>{escape(name)}</d:displayname>"
            '<c:supported-calendar-component-set><c:comp name="VEVENT"/></c:supported-calendar-component-set>'
            "</d:prop></d:set></c:mkcalendar>")


def parse_multistatus(body: bytes) -> list[Reply]:
    """The resources a Multi-Status answers, with the properties that came with a good status. Raises `ValueError` for a body that
    is not XML or not a Multi-Status."""
    try:
        root = ElementTree.fromstring(body)
    except ElementTree.ParseError:
        raise ValueError("not xml") from None
    if root.tag != f"{{{DAV_NAMESPACE}}}multistatus":
        raise ValueError("not a multistatus")
    replies: list[Reply] = []
    for response in root.findall(f"{{{DAV_NAMESPACE}}}response"):
        href = response.findtext(f"{{{DAV_NAMESPACE}}}href", default="").strip()
        properties: dict[str, str] = {}
        for propstat in response.findall(f"{{{DAV_NAMESPACE}}}propstat"):
            if _is_good(propstat.findtext(f"{{{DAV_NAMESPACE}}}status", default="")):
                for element in propstat.findall(f"{{{DAV_NAMESPACE}}}prop/*"):
                    properties[_local_name(element.tag)] = _value_of(element)
        if href:
            replies.append(Reply(href, properties))
    return replies


def _is_good(status_line: str) -> bool:
    """Whether a status line (`HTTP/1.1 200 OK`) is a 2xx; a propstat with no status line counts as good."""
    found = re.search(r"\s(\d{3})\b", status_line)
    return found is None or found.group(1).startswith("2")


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _value_of(element: ElementTree.Element) -> str:
    address = element.find(f"{{{DAV_NAMESPACE}}}href")
    if address is not None:
        return (address.text or "").strip()
    members = [_local_name(member.tag) for member in element]
    if members:
        return ",".join(members)
    return (element.text or "").strip()
