"""Making Deck's CalDAV calendar hold what Deck holds: what is missing or different is put, what Deck does not have is deleted, what
is already right is left alone, and one event that cannot be written does not stop the rest."""
from __future__ import annotations

import pytest

from backend.caldav.caldav_calendar import CalDavCalendar
from backend.caldav.caldav_event import CalDavEvent
from backend.caldav.caldav_failure import CalDavFailure
from backend.caldav.caldav_key import CalDavKey
from backend.caldav.calendar_mirror import MirrorReport, mirror
from backend.tests.caldav.stand_in_caldav import DECK, PASSWORD, USER, StandInCalDav

FIRST = CalDavEvent("deck-1", "Review", "2026-12-21T10:00:00+09:00", "2026-12-21T11:30:00+09:00", False)
SECOND = CalDavEvent("deck-2", "Trip", "2026-12-24", "2026-12-27", True)


def calendar_of(server: StandInCalDav) -> CalDavCalendar:
    return CalDavCalendar(CalDavKey(server.url, USER, PASSWORD), timeout_sec=5.0)


def test_the_calendar_comes_to_hold_exactly_the_events_given_and_a_second_pass_changes_nothing() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        server.events_of(DECK)["stale.ics"] = "BEGIN:VEVENT\r\nUID:stale\r\nSUMMARY:old\r\nDTSTART:20261201T010000Z\r\nEND:VEVENT\r\n"
        assert mirror(calendar_of(server), [FIRST, SECOND]) == MirrorReport(put_count=2, deleted_count=1, kept_count=0)
        assert sorted(server.events_of(DECK)) == ["deck-1.ics", "deck-2.ics"]
        server.seen.clear()
        assert mirror(calendar_of(server), [FIRST, SECOND]) == MirrorReport(0, 0, 2)
        assert [seen.method for seen in server.seen if seen.method in ("PUT", "DELETE")] == []


def test_an_event_that_differs_on_the_server_is_put_again_and_one_deck_dropped_is_deleted() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        mirror(calendar_of(server), [FIRST, SECOND])
        moved = FIRST._replace(title="Moved")
        assert mirror(calendar_of(server), [moved]) == MirrorReport(put_count=1, deleted_count=1, kept_count=0)
        assert calendar_of(server).list_events().keys() == {"deck-1"}
        assert calendar_of(server).list_events()["deck-1"].title == "Moved"


def test_an_event_edited_on_the_server_by_hand_is_put_back_as_deck_has_it() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        mirror(calendar_of(server), [FIRST])
        server.events_of(DECK)["deck-1.ics"] = server.events_of(DECK)["deck-1.ics"].replace("SUMMARY:Review", "SUMMARY:Edited")
        assert mirror(calendar_of(server), [FIRST]).put_count == 1
        assert calendar_of(server).list_events()["deck-1"].title == "Review"


def test_one_event_that_cannot_be_written_does_not_stop_the_others_and_its_failure_is_raised_after_all_were_tried() -> None:
    with StandInCalDav(with_deck_calendar=True) as server:
        server.status_for["PUT"] = 500
        with pytest.raises(CalDavFailure) as raised:
            mirror(calendar_of(server), [FIRST, SECOND])
        assert raised.value.detail == "put_http_500"
        assert [seen.method for seen in server.seen].count("PUT") == 2
