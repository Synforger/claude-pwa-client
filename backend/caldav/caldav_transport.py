"""The requests to a CalDAV server, over the standard library, with the key's name and password sent as HTTP Basic. The one place
of this package that reaches the network. Used by `caldav_calendar.py`.

A reply that is no 2xx comes back as an `Answer`, and `expect` turns the ones a step cannot go on with into a `CalDavFailure` that
names the step and the kind only, with the original error cut off (an error of `urllib` can hold the address, and the address of
a calendar holds the account's identifier). A redirect is not followed: a password goes only where a step meant it to go.
"""
from __future__ import annotations

import base64
import http.client
import urllib.error
import urllib.request
from typing import NamedTuple, Sequence

from backend.caldav.caldav_failure import REFUSED, UNREACHABLE, CalDavFailure
from backend.caldav.caldav_key import CalDavKey
from backend.caldav.caldav_site import is_same_site

#: How long one request waits for the server to answer.
TIMEOUT_SEC = 10.0
#: The most of an answer that is read; a longer one is no calendar's answer.
MAX_ANSWER_BYTES = 16 * 1024 * 1024
_UNAUTHORIZED_OR_FORBIDDEN = (401, 403)


class Answer(NamedTuple):
    status: int
    body: bytes


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_arguments: object, **_keywords: object) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def call(key: CalDavKey, method: str, url: str, *, body: str | None = None, headers: dict[str, str] | None = None,
         timeout_sec: float = TIMEOUT_SEC) -> Answer:
    """Send `method` to `url` as the owner of `key` and read the whole answer, whatever its status. Raises `CalDavFailure` when
    `url` is not on the key's site (refused, `<method>_foreign_site`) or no answer came (unreachable, `<method>_timeout`,
    `<method>_network`, `<method>_too_big`)."""
    step = method.lower()
    if not is_same_site(key.url, url):
        raise CalDavFailure(REFUSED, f"{step}_foreign_site")
    token = base64.b64encode(f"{key.username}:{key.password}".encode()).decode()
    request = urllib.request.Request(url, data=None if body is None else body.encode("utf-8"), method=method,
                                     headers={"Authorization": f"Basic {token}", "Content-Type": "application/xml; charset=utf-8",
                                              **(headers or {})})
    try:
        with _opener.open(request, timeout=timeout_sec) as response:
            return _read(response, response.status, step)
    except urllib.error.HTTPError as error:
        with error:
            return _read(error, error.code, step)
    except TimeoutError:
        raise CalDavFailure(UNREACHABLE, f"{step}_timeout") from None
    except (OSError, http.client.HTTPException):
        raise CalDavFailure(UNREACHABLE, f"{step}_network") from None


def expect(answer: Answer, method: str, accepted: Sequence[int]) -> Answer:
    """`answer` when its status is one of `accepted`; otherwise the failure it stands for: refused for a 4xx (a wrong password is
    401), unreachable for anything else (a server fault, a redirect)."""
    if answer.status in accepted:
        return answer
    reason = REFUSED if 400 <= answer.status < 500 else UNREACHABLE
    raise CalDavFailure(reason, f"{method.lower()}_http_{answer.status}")


def _read(source: http.client.HTTPResponse | urllib.error.HTTPError, status: int, step: str) -> Answer:
    body = source.read(MAX_ANSWER_BYTES + 1)
    if len(body) > MAX_ANSWER_BYTES:
        raise CalDavFailure(UNREACHABLE, f"{step}_too_big")
    return Answer(status, body)
