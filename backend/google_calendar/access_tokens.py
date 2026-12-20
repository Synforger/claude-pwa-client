"""The access tokens that read the calendars, bought with the refresh token of a key file. Used by `calendar_reader.py`.

A key file is Google's OAuth form: `client_id`, `client_secret` and `refresh_token` (scope `calendar.readonly`). Each
file has a token of its own, kept in memory until shortly before it ends and never written anywhere. The file is read
each time, so a new key in it is taken up without a restart.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from backend.google_calendar import google_transport
from backend.google_calendar.calendar_failure import CalendarFailure

KEY_FIELDS = ("client_id", "client_secret", "refresh_token")
#: A token this close to its end is replaced, so that it does not end in the middle of a read.
EXPIRY_MARGIN_SEC = 60


class _Kept(NamedTuple):
    key: dict[str, str]
    token: str
    until: float


class AccessTokens:
    """One token for each key file."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._kept: dict[Path, _Kept] = {}

    def load(self, credentials_file: Path) -> str:
        """A token that works now for the key in `credentials_file`: the kept one, else a new one."""
        key = _load_key(credentials_file)
        with self._lock:
            kept = self._kept.get(credentials_file)
            if kept is None or kept.key != key or self._clock() >= kept.until:
                answer = google_transport.post_form(google_transport.TOKEN_URL, {**key, "grant_type": "refresh_token"})
                token, lifetime_sec = answer.get("access_token"), answer.get("expires_in")
                if not isinstance(token, str) or not token or not isinstance(lifetime_sec, (int, float)):
                    raise CalendarFailure("token_bad_answer")
                until = self._clock() + lifetime_sec - EXPIRY_MARGIN_SEC
                kept = self._kept[credentials_file] = _Kept(key, token, until)
            return kept.token

    def remove(self, credentials_file: Path) -> None:
        """Drop the token of the file (Google refused it before its end)."""
        with self._lock:
            self._kept.pop(credentials_file, None)


def _load_key(path: Path) -> dict[str, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise CalendarFailure("credentials_unreadable") from None
    except ValueError:
        raise CalendarFailure("credentials_invalid") from None
    key = {name: raw.get(name) for name in KEY_FIELDS} if isinstance(raw, dict) else {}
    if not key or not all(isinstance(value, str) and value for value in key.values()):
        raise CalendarFailure("credentials_invalid")
    return key
