"""Asks the backend's `/healthz` once. Called by watch_run."""
from __future__ import annotations

import http.client
import urllib.error
import urllib.request

_ANSWER_STATUS = 200


def is_answering(url: str, *, timeout_sec: float) -> bool:
    """Whether `url` answers 200 within `timeout_sec`; a refused connection, a silence and any other answer are not."""
    try:
        with urllib.request.urlopen(url, timeout=timeout_sec) as response:
            return response.status == _ANSWER_STATUS
    except (OSError, urllib.error.URLError, http.client.HTTPException, ValueError):
        return False
