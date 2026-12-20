"""Deck's calendar on a CalDAV server, tried against a server on this machine that answers like iCloud: the calendar is found or
made, events are listed, put and deleted, the account's other calendars are never touched, and a server that fails or lies gives
a failure of the right kind that shows nothing of the account."""
from __future__ import annotations

import pytest

from backend.caldav.caldav_calendar import CALENDAR_NAME, CalDavCalendar
from backend.caldav.caldav_event import CalDavEvent
from backend.caldav.caldav_failure import REFUSED, UNREACHABLE, CalDavFailure
from backend.caldav.caldav_key import CalDavKey
from backend.tests.caldav.stand_in_caldav import DECK, HOME, PASSWORD, PERSONAL, PRIVATE_EVENT, USER, StandInCalDav

REVIEW = CalDavEvent("deck-1", "Review", "2026-12-21T10:00:00+09:00", "2026-12-21T11:30:00+09:00", False)


def calendar_of(server: StandInCalDav, *, password: str = PASSWORD, timeout_sec: float = 5.0) -> CalDavCalendar:
    return CalDavCalendar(CalDavKey(server.url, USER, password), timeout_sec=timeout_sec)


def test_a_calendar_that_is_not_there_is_made_once_with_the_name_deck_and_then_found() -> None:
    with StandInCalDav() as server:
        calendar_of(server).put(REVIEW)
        assert server.calendars[DECK][0] == CALENDAR_NAME and "deck-1.ics" in server.events_of(DECK)
        calendar_of(server).put(REVIEW._replace(uid="deck-2"))
        assert [seen.method for seen in server.seen].count("MKCALENDAR") == 1


def test_an_event_is_put_listed_overwritten_and_deleted_in_the_deck_calendar() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        calendar = calendar_of(server)
        calendar.put(REVIEW)
        assert {uid: event.same_as(REVIEW) for uid, event in calendar.list_events().items()} == {"deck-1": True}
        calendar.put(REVIEW._replace(title="Moved"))
        assert calendar.list_events()["deck-1"].title == "Moved"
        calendar.delete("deck-1")
        calendar.delete("deck-1")
        assert calendar.list_events() == {}


def test_the_accounts_other_calendars_and_their_events_are_never_read_changed_or_deleted() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        calendar = calendar_of(server)
        calendar.put(REVIEW)
        calendar.list_events()
        calendar.delete("deck-1")
        assert server.touched(PERSONAL, "REPORT", "PUT", "DELETE", "MKCALENDAR") == []
        assert server.events_of(PERSONAL) == {"private.ics": PRIVATE_EVENT}
        assert {seen.path for seen in server.seen if seen.path.startswith(PERSONAL)} == set()


def test_an_event_that_cannot_be_read_is_listed_as_none() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        server.events_of(DECK)["junk.ics"] = "not a calendar"
        assert calendar_of(server).list_events() == {"junk": None}


def test_a_calendar_the_owner_deleted_meanwhile_is_made_again_and_the_event_goes_in() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        calendar = calendar_of(server)
        calendar.list_events()
        del server.calendars[DECK]
        calendar.put(REVIEW)
        assert "deck-1.ics" in server.events_of(DECK)


def test_a_wrong_password_is_refused_and_a_server_fault_or_a_redirect_is_unreachable_and_the_failure_shows_nothing_of_the_account() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        with pytest.raises(CalDavFailure) as wrong:
            calendar_of(server, password="wrong").list_events()
        assert wrong.value.reason == REFUSED and wrong.value.detail == "propfind_http_401"
        server.status_for["PUT"] = 503
        with pytest.raises(CalDavFailure) as fault:
            calendar_of(server).put(REVIEW)
        assert fault.value.reason == UNREACHABLE and fault.value.detail == "put_http_503"
        server.status_for["PUT"] = 412
        with pytest.raises(CalDavFailure) as refused:
            calendar_of(server).put(REVIEW)
        assert refused.value.reason == REFUSED
        server.status_for.clear()
        server.redirect_for.add("REPORT")
        with pytest.raises(CalDavFailure) as redirected:
            calendar_of(server).list_events()
        assert redirected.value.reason == UNREACHABLE and redirected.value.detail == "report_http_302"
        for failure in (wrong.value, fault.value, refused.value, redirected.value):
            assert PASSWORD not in str(failure) and server.url not in str(failure) and USER not in str(failure)


def test_a_server_that_does_not_answer_in_time_or_not_in_xml_is_unreachable() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        server.delay_sec["PROPFIND"] = 0.6
        with pytest.raises(CalDavFailure) as slow:
            calendar_of(server, timeout_sec=0.2).list_events()
        assert slow.value.reason == UNREACHABLE and slow.value.detail == "propfind_timeout"
    with StandInCalDav(with_deck_calendar=True) as server:
        server.status_for["PROPFIND"] = 200
        with pytest.raises(CalDavFailure) as unexpected:
            calendar_of(server).list_events()
        assert unexpected.value.reason == UNREACHABLE


def test_a_server_that_sends_the_account_to_another_site_never_gets_the_password() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        server.principal_host = "http://localhost:1"
        with pytest.raises(CalDavFailure) as raised:
            calendar_of(server).list_events()
        assert raised.value.reason == REFUSED and raised.value.detail.endswith("foreign_site")
        assert [seen.path for seen in server.seen] == ["/"]


def test_the_address_of_a_calendar_home_is_only_asked_under_its_own_door() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        calendar_of(server).list_events()
        assert [(seen.method, seen.path, seen.depth) for seen in server.seen] == [
            ("PROPFIND", "/", "0"), ("PROPFIND", "/principals/owner/", "0"), ("PROPFIND", HOME, "1"), ("REPORT", DECK, "1")]
