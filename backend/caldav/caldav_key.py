"""The key of one CalDAV account (the address of its door, a user name and an app password) and the reading of its file. Used by
`backend/deck/service/caldav_service.py`.

The file is JSON, `{"url": "...", "username": "...", "password": "..."}`, kept with the owner alone able to read it. The
password is left out of the text of a key, so a log line or a traceback that shows one never shows it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from backend.caldav.caldav_failure import REFUSED, CalDavFailure

#: The hosts a key may reach over plain HTTP (a server on this machine); every other door must be HTTPS.
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")


@dataclass(frozen=True)
class CalDavKey:
    """Where to knock and who knocks."""

    url: str
    username: str
    password: str = field(repr=False)


def read_key(path: Path) -> CalDavKey:
    """Read the key file at `path`. Raises `CalDavFailure` (refused, `key_unreadable` or `key_bad_url`) for a file that cannot be
    read, is not the form above or names a door that is not HTTPS."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CalDavFailure(REFUSED, "key_unreadable") from None
    fields = [raw.get(name) if isinstance(raw, dict) else None for name in ("url", "username", "password")]
    if not all(isinstance(value, str) and value for value in fields):
        raise CalDavFailure(REFUSED, "key_unreadable")
    key = CalDavKey(*fields)
    parts = urlsplit(key.url)
    if not (parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS)) or not parts.hostname:
        raise CalDavFailure(REFUSED, "key_bad_url")
    return key
