"""Which conversation record an answer is counted in when more than one holds it. A tab that moves to another account,
and a fork, carry a conversation on in a new record that copies the earlier lines, so one answer is in two records or
more, under one account's folder or under two. Pure: no file and no clock (= `account_cost.py` reads both).
"""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

#: How far from an answer a row of the usage-window log may be and still say which account the session was on then.
#: The rows that match are within 5 seconds of their answer (x 12)
ROW_REACH_SEC = 60

#: A session id → the (epoch seconds, records folder) of its rows in the usage-window log, in the order of time. The
#: folder is "" for a row of an account the configuration does not hold
Places = Mapping[str, Sequence[tuple[float, str]]]


@dataclass(frozen=True)
class Record:
    """One conversation record. `folder` is the records folder it is under, which stands for the account: accounts that
    share a folder are one here. `born` is when the file was made, in epoch seconds."""

    path: str
    session: str
    folder: str
    born: float


def counted_in(holders: Sequence[Record], producer: str, at: float, places: Places) -> Record:
    """The one of `holders` that the answer made at `at` by the session `producer` is counted in.

    The original is the record of `producer`, or else the record made first. When the holders are under more than one
    folder, the answer goes to the folder `places` has one of these sessions in at that time, and stays with the
    original when no row says so. Within that folder it is the original, or else the record made first.
    """
    ordered = sorted(holders, key=lambda record: (record.born, record.path))
    original = next((record for record in ordered if record.session == producer), ordered[0])
    folders = {record.folder for record in ordered}
    if len(folders) == 1:
        return original
    there = _folder_at(places, {producer, *(record.session for record in ordered)}, at)
    if there == original.folder or there not in folders:
        return original
    return next(record for record in ordered if record.folder == there)


def _folder_at(places: Places, sessions: set[str], at: float) -> str:
    """The folder of the row nearest to `at` among the rows of `sessions`; "" when none is within `ROW_REACH_SEC`."""
    near: list[tuple[float, str]] = []
    for session in sessions:
        rows = places.get(session, ())
        index = bisect_left(rows, (at, ""))
        near.extend((abs(stamp - at), folder) for stamp, folder in rows[max(index - 1, 0):index + 1])
    distance, folder = min(near, default=(0.0, ""))
    return folder if distance <= ROW_REACH_SEC else ""
