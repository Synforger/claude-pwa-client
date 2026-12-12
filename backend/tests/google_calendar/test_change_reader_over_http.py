"""The whole way of a read by change, with nothing replaced but Google itself: the real requests (the address of a calendar
with an `@` in it, the pages, the sync token, the answer 410) go to a stand-in on this machine, and what comes back is kept in
a Deck file and answered by the calendar door."""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import Response

from backend._common import config as _config
from backend.deck import calendar_door
from backend.deck.service import calendar_sync_service
from backend.deck.store.deck_database import DeckDatabase
from backend.google_calendar.access_tokens import AccessTokens
from backend.google_calendar.change_reader import ChangeReader
from backend.tests.async_run import run
from backend.tests.deck.calendar_builders import MovingClock
from backend.tests.deck.test_book_backup_loops import fake_config
from backend.tests.google_calendar.stand_in_google import HOME, MARK, WORK, StandInGoogle, google, key_file, timed  # noqa: F401

FROM, TO = "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00"


class SyncingGoogle:
    """The events of the stand-in answered the way Google answers a list that has a sync token: the token of the last page, the
    changes since a token (deleted events too), 410 for a token it dropped, 400 for a token beside `timeMin`."""

    def __init__(self, stand_in: StandInGoogle) -> None:
        self.stand_in = stand_in
        self.changes_after: dict[str, list[dict]] = {}
        self.dropped_tokens: set[str] = set()
        self.next_token = "sync-1"
        self._events_answer = stand_in.answer
        stand_in.answer = self.answer  # type: ignore[method-assign]

    def answer(self, path: str, query: dict[str, str], token: str) -> tuple[int, str]:
        if not path.endswith("/events"):
            return self._events_answer(path, query, token)
        status, body = self._events_answer(path, {k: v for k, v in query.items() if k in ("pageToken",)}, token)
        self.stand_in.asked[-1] = (path, query)
        if status != 200:
            return status, body
        page = json.loads(body)
        if "syncToken" in query:
            if {"timeMin", "timeMax", "orderBy"} & set(query):
                return 400, "{}"
            if query["syncToken"] in self.dropped_tokens:
                return 410, "{}"
            return 200, json.dumps({"items": self.changes_after.pop(query["syncToken"], []), "nextSyncToken": self.next_token})
        if "nextPageToken" not in page:
            page["nextSyncToken"] = self.next_token
        return 200, json.dumps(page)


@pytest.fixture
def syncing(google) -> SyncingGoogle:  # noqa: F811
    return SyncingGoogle(google)


def test_a_book_is_read_in_full_then_by_change_then_in_full_again_when_google_drops_the_token(
        syncing: SyncingGoogle, key_file: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    clock = MovingClock()
    reader = ChangeReader(AccessTokens())
    cancelled = {"id": "w2", "status": "cancelled"}
    moved = {**timed("w1", "review", "2026-12-18"), "status": "confirmed", "updated": "2026-12-12T00:00:00.000Z"}
    with DeckDatabase.open(tmp_path / "personal.sqlite", clock=clock) as book, caplog.at_level(logging.DEBUG):
        def titles() -> list[str]:
            answer = run(calendar_door.read_calendar(Response(), "personal", book, FROM, TO, reader=reader, now=clock.now))
            return [event["id"] for event in answer["events"]]

        def times_asked() -> list[dict]:
            return [query for path, query in syncing.stand_in.asked if path.endswith("/events")]

        syncing.stand_in.event_pages = {
            WORK: [[{**timed("w1", "review", "2026-12-15"), "status": "confirmed"}], [{**timed("w2", "lunch", "2026-12-16"), "status": "confirmed"}]],
            HOME: [[{"id": "h1", "status": "confirmed", "summary": f"{MARK} trip", "start": {"date": "2026-12-17"}, "end": {"date": "2026-12-19"}}]],
        }
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(_config, "get_config", fake_config({"deck_calendars": {"personal": {"credentials_file": str(key_file)}}}))
            assert titles() == ["w1", "w2", "h1"]
            first = times_asked()
            assert all("syncToken" not in query and "timeMin" in query and "timeMax" in query for query in first)
            assert all(query["singleEvents"] == "true" and "orderBy" not in query for query in first)

            syncing.changes_after = {"sync-1": [moved, cancelled]}
            syncing.next_token = "sync-2"
            clock.pass_time(timedelta(minutes=11))
            assert titles() == ["h1", "w1"]
            by_token = [query for query in times_asked() if "syncToken" in query]
            assert len(by_token) == 2 and all(not {"timeMin", "timeMax", "orderBy"} & set(query) for query in by_token)

            syncing.dropped_tokens = {"sync-2"}
            syncing.next_token = "sync-3"
            clock.pass_time(timedelta(minutes=11))
            assert titles() == ["w1", "w2", "h1"]
    log = "\n".join(record.getMessage() for record in caplog.records)
    assert MARK not in log and WORK not in log and "deck calendar: calendars=2 unread=0 full=2 changes=3" in log


def test_a_key_google_refuses_is_a_failure_of_the_key_and_stops_the_read(syncing: SyncingGoogle, key_file: Path, tmp_path: Path) -> None:
    syncing.stand_in.refresh_tokens.clear()
    with DeckDatabase.open(tmp_path / "personal.sqlite") as book:
        with pytest.raises(Exception) as raised:
            calendar_sync_service.sync_book(book, key_file, ChangeReader(AccessTokens()))
    assert getattr(raised.value, "reason", "") == "token_http_400"
