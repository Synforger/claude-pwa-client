"""The names and rules the two machines of a ticket go by."""
from __future__ import annotations

import pytest

from backend.tickets import relay_judgement as judgement


@pytest.mark.parametrize("ticket, own, peers, home", [
    ("home-261119-01", "home", ["company"], judgement.HERE),
    ("company-261119-12", "home", ["company"], "company"),
    ("office-261119-01", "home", ["company"], None),
    ("home-261119-01", "home", [], judgement.HERE),
    ("company-261119-01", "home", [], None),
    ("not-an-id", "home", ["company"], None),
    ("my-mac-261119-01", "my.mac", ["company"], judgement.HERE),
    ("my-mac-261119-01", "home", ["my-mac"], "my-mac"),
])
def test_the_home_is_the_machine_named_at_the_head_of_the_id(ticket, own, peers, home):
    assert judgement.home_of(ticket, own, peers) == home


@pytest.mark.parametrize("identity, seen", [
    ("ses_a", "home:ses_a"),             # a tab of the home, as the other machine reads it
    ("company:ses_x", "ses_x"),          # a tab of the other machine, which is its own to it
    ("office:ses_y", "office:ses_y"),    # a tab of any other machine stays
    ("", ""),
])
def test_a_tab_is_written_as_the_machine_that_reads_it_reads_it(identity, seen):
    assert judgement.seen_from(identity, "home", "company") == seen


def test_the_operators_own_words_are_the_lines_that_stay_on_the_home():
    assert set(judgement.OPERATOR_KINDS) == {"operator", "answered", "overturned"}
