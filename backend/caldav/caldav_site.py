"""Whether an address is on the same site as a key's door. Used by `caldav_calendar.py` and `caldav_transport.py` before a
password is sent anywhere.

A server names places by what it answers (the principal and the calendar home of iCloud live on hosts like `p12-caldav.icloud.com`
while the door is `caldav.icloud.com`). Those answers are followed only to the same host or to a host under the same parent domain,
so a server cannot send the password to a stranger.
"""
from __future__ import annotations

from urllib.parse import urlsplit

#: A host needs at least this many labels to give a parent domain (`caldav.icloud.com` → `icloud.com`).
PARENT_DOMAIN_MIN_LABELS = 3


def is_same_site(door_url: str, url: str) -> bool:
    """Whether `url` has the door's scheme and the door's host or a host under the door's parent domain."""
    door, other = urlsplit(door_url), urlsplit(url)
    if door.scheme != other.scheme or not door.hostname or not other.hostname:
        return False
    if door.hostname == other.hostname:
        return True
    labels = door.hostname.split(".")
    if len(labels) < PARENT_DOMAIN_MIN_LABELS:
        return False
    return other.hostname.endswith("." + ".".join(labels[1:]))
