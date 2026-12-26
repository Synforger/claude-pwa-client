"""Where a notice goes when a row of this machine's book may be held by a tab of the other machine: a tab written `<machine>:<tab id>` goes to that machine, a tier goes to the machine of the tab that wrote the row last,
and anything else stays on this machine."""
from __future__ import annotations

from backend.deck.doors.notice_relay.notice_route import NoticeRoute, last_tab_writer, remote_tab_of, route_of
from backend.deck.event import Event
from backend.deck.vocabulary import EventKind, WriterKind
from backend.deck.writer import CHECK_WRITER_ID

MACHINES = {"company"}
TIER = "agent_a:tiers/AP/tiers/Deck"


def written(writer_id: str, kind: WriterKind = WriterKind.TAB, line: EventKind = EventKind.NOTED) -> Event:
    return Event(1, 7, "2026-12-23T00:00:00+00:00", kind, writer_id, line)


def test_a_tab_written_with_a_machine_of_the_settings_is_that_machines_tab_and_nothing_else_is() -> None:
    assert remote_tab_of("company:ses_a", MACHINES) == ("company", "ses_a")
    assert remote_tab_of("ses_a", MACHINES) is None
    assert remote_tab_of("elsewhere:ses_a", MACHINES) is None
    assert remote_tab_of("company:", MACHINES) is None


def test_a_tier_id_is_no_tab_even_when_its_agent_is_named_like_a_machine() -> None:
    assert remote_tab_of("company:tiers/AP", MACHINES) is None
    assert remote_tab_of("company:normal", MACHINES) is None
    assert route_of("company:tiers/AP", "company:ses_a", MACHINES) == NoticeRoute("company", tier="company:tiers/AP")


def test_a_notice_owed_to_a_tab_of_the_other_machine_goes_there_whoever_wrote_last() -> None:
    assert route_of("company:ses_a", None, MACHINES) == NoticeRoute("company", tab="ses_a")
    assert route_of("company:ses_a", "ses_local", MACHINES) == NoticeRoute("company", tab="ses_a")


def test_a_notice_owed_to_a_tier_goes_to_the_machine_of_the_tab_that_wrote_the_row_last() -> None:
    assert route_of(TIER, "company:ses_a", MACHINES) == NoticeRoute("company", tier=TIER)
    assert route_of(TIER, "ses_local", MACHINES) == NoticeRoute()
    assert route_of(TIER, None, MACHINES) == NoticeRoute()


def test_a_notice_for_a_tab_of_this_machine_or_for_nobody_stays_here() -> None:
    assert route_of("ses_local", "company:ses_a", MACHINES) == NoticeRoute()
    assert route_of("operator", "company:ses_a", MACHINES) == NoticeRoute()
    assert route_of(TIER, "company:ses_a", set()) == NoticeRoute()


def test_the_last_tab_that_wrote_is_the_one_found_and_the_operator_and_the_look_of_deck_are_not_tabs() -> None:
    assert last_tab_writer([written("company:ses_a"), written("ses_b")]) == "ses_b"
    assert last_tab_writer([written("ses_b"), written("operator", WriterKind.HUMAN), written(CHECK_WRITER_ID)]) == "ses_b"
    assert last_tab_writer([written("operator", WriterKind.HUMAN)]) is None
    assert last_tab_writer([]) is None


def test_the_tab_that_ended_a_wait_is_not_the_one_that_holds_the_row() -> None:
    assert last_tab_writer([written("company:ses_a"), written("ses_b", line=EventKind.DEPENDENCY_RESOLVED)]) == "company:ses_a"


def test_a_tier_of_the_other_machine_written_with_its_machine_goes_there_as_a_tier_and_is_no_tab() -> None:
    assert remote_tab_of(f"company:{TIER}", MACHINES) is None
    assert route_of(f"company:{TIER}", None, MACHINES) == NoticeRoute("company", tier=TIER)
    assert route_of(f"company:{TIER}", "ses_local", MACHINES) == NoticeRoute("company", tier=TIER)
