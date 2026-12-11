"""How the backend reads the calendars: how long it keeps the token that reads them, and what it does when Google takes
it back or the key changes (`backend/google_calendar/calendar_reader.py`)."""
from __future__ import annotations

import json

import pytest

from backend.google_calendar.access_tokens import EXPIRY_MARGIN_SEC, AccessTokens
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.google_calendar.calendar_reader import CalendarReader
from backend.tests.async_run import run
from backend.tests.google_calendar.stand_in_google import (KEY, MARK, google, key_file,  # noqa: F401 (fixtures)
                                                         write_key)

SPAN = ("2026-03-01T00:00:00+09:00", "2026-03-15T00:00:00+09:00")


def read(reader, key_file):
    return [event.id for event in run(reader.load(key_file, *SPAN)).events]


def test_a_token_is_bought_once_and_again_shortly_before_it_ends(google, key_file):
    now = [1000.0]
    reader = CalendarReader(AccessTokens(clock=lambda: now[0]))
    assert read(reader, key_file) == ["w1", "w2", "h1"]
    now[0] += 3600 - EXPIRY_MARGIN_SEC - 1
    read(reader, key_file)
    assert len(google.tokens_given) == 1
    now[0] += 1
    read(reader, key_file)
    assert len(google.tokens_given) == 2


def test_a_token_google_takes_back_is_replaced_once(google, key_file):
    reader = CalendarReader()
    read(reader, key_file)
    google.refused_tokens.update(google.tokens_given)
    assert read(reader, key_file) == ["w1", "w2", "h1"]


def test_a_new_key_in_the_file_is_used_without_a_restart(google, key_file):
    reader = CalendarReader()
    read(reader, key_file)
    google.refresh_tokens = {f"{MARK}-second"}
    write_key(key_file, "second")
    read(reader, key_file)
    assert len(google.tokens_given) == 2


def test_each_key_file_keeps_a_token_of_its_own(google, key_file, tmp_path):
    other = write_key(tmp_path / "other-key.json", "second")
    google.refresh_tokens.add(f"{MARK}-second")
    reader = CalendarReader()
    for path in (key_file, other, key_file, other):
        read(reader, path)
    assert len(google.tokens_given) == 2
    assert set(google.keys_read_with) == {f"{MARK}-refresh", f"{MARK}-second"}


@pytest.mark.parametrize("content", ["not json", "[]", json.dumps({**KEY, "refresh_token": ""}),
                                     json.dumps({"client_id": "a"})])
def test_a_file_that_is_no_key_is_never_sent_to_google(google, key_file, content):
    key_file.write_text(content)
    with pytest.raises(CalendarFailure) as failure:
        read(CalendarReader(), key_file)
    assert failure.value.reason == "credentials_invalid"
    assert google.tokens_given == [] and google.asked == []
