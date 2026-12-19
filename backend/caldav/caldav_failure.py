"""What a call to a CalDAV server fails with: one of two kinds, and the step and cause that made it. Raised by every file of this
package and caught by `backend/deck/service/caldav_service.py`, which keeps the kind in the book.

Neither the kind nor the detail holds an address, a name or a password: an error of `urllib` can hold the address, and the
address of a calendar holds the account's identifier, so only words chosen here are carried.
"""
from __future__ import annotations

#: The server said no (a wrong or withdrawn password, a refused request, a key file that cannot be used).
REFUSED = "caldav_refused"
#: The server could not be reached or did not answer in a form that can be read (the network, a timeout, a server fault).
UNREACHABLE = "caldav_unreachable"


class CalDavFailure(Exception):
    """A CalDAV call that failed. `reason` is `REFUSED` or `UNREACHABLE`; `detail` names the step and the cause
    (`put_http_412`, `propfind_timeout`)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail
