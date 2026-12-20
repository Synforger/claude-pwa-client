"""Make Deck's CalDAV calendar hold exactly the events given: what is missing or different is put, what is not wanted is
deleted. Used by `backend/deck/service/caldav_service.py`.
"""
from __future__ import annotations

from typing import NamedTuple, Sequence

from backend.caldav.caldav_calendar import CalDavCalendar
from backend.caldav.caldav_event import CalDavEvent
from backend.caldav.caldav_failure import CalDavFailure


class MirrorReport(NamedTuple):
    """What one mirror did: how many events it put, how many it deleted and how many were already as wanted."""

    put_count: int
    deleted_count: int
    kept_count: int


def mirror(calendar: CalDavCalendar, wanted: Sequence[CalDavEvent]) -> MirrorReport:
    """Make `calendar` hold `wanted` and nothing else. An event that cannot be written or deleted does not stop the others; the
    first such failure is raised after all were tried, so that one broken event hides none of the rest."""
    held = calendar.list_events()
    wanted_by_uid = {event.uid: event for event in wanted}
    put_count = deleted_count = kept_count = 0
    first_failure: CalDavFailure | None = None
    for event in wanted:
        current = held.get(event.uid)
        if current is not None and current.same_as(event):
            kept_count += 1
            continue
        try:
            calendar.put(event)
            put_count += 1
        except CalDavFailure as failure:
            first_failure = first_failure or failure
    for uid in held:
        if uid in wanted_by_uid:
            continue
        try:
            calendar.delete(uid)
            deleted_count += 1
        except CalDavFailure as failure:
            first_failure = first_failure or failure
    if first_failure is not None:
        raise first_failure
    return MirrorReport(put_count, deleted_count, kept_count)
