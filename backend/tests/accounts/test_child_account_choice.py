"""Which account a child belongs to when its tier forces one (`only.child`): it takes the place of the account `tabs new
--account` names and of the parent's own choice, adds no pin, and names what it replaced. Pure.
"""
from __future__ import annotations

import pytest

from backend.accounts.child_account import ChildAccount, choose_child_account

WITH_FALLBACK = {"work"}


def choose(**given) -> ChildAccount:
    values = dict(named=None, parent_choice=None, tier_choice="personal", parent_home="work", parent_pinned=False,
                  with_fallback=WITH_FALLBACK, forced=None)
    return choose_child_account(**{**values, **given})


@pytest.mark.parametrize("given, expected", [
    ({}, ChildAccount("personal", False, False)),
    ({"named": "work"}, ChildAccount("work", True, True)),                          # a fallback: pinned for what it has
    ({"named": "personal"}, ChildAccount("personal", False, True)),                  # no fallback: not pinned, but named
    ({"parent_choice": "work"}, ChildAccount("work", False, False)),
    ({"named": "personal", "parent_choice": "work"}, ChildAccount("personal", False, True)),
    ({"parent_pinned": True, "tier_choice": "work"}, ChildAccount("work", True, False)),         # the parent's pin carries
    ({"parent_pinned": True, "parent_home": "personal"}, ChildAccount("personal", True, False)),
])
def test_without_a_forced_account_the_choice_is_what_it_was(given, expected):
    assert choose(**given) == expected


@pytest.mark.parametrize("name, given, expected", [
    ("a: named work with a fallback is overridden and not pinned", {"named": "work", "forced": "personal"},
     ChildAccount("personal", False, False, ("work",))),
    ("b: a pinned parent's pin is not carried", {"parent_pinned": True, "parent_home": "personal", "forced": "personal"},
     ChildAccount("personal", False, False)),
    ("c: the parent's own choice is overridden", {"parent_choice": "work", "forced": "personal"},
     ChildAccount("personal", False, False, ("work",))),
    ("both differ from the forced one and from each other",
     {"named": "work", "parent_choice": "personal", "forced": "personal", "tier_choice": "work"},
     ChildAccount("personal", False, False, ("work",))),
    ("the tier's value of the children is not a choice that was overridden", {"forced": "work", "tier_choice": "personal"},
     ChildAccount("work", False, False)),
    ("a named account the tier forces anyway stays named, pinned as naming it was",
     {"named": "work", "forced": "work"}, ChildAccount("work", True, True)),
    ("the same without a fallback", {"named": "personal", "forced": "personal", "tier_choice": "work"},
     ChildAccount("personal", False, True)),
    ("the same, with a parent choice that differs", {"named": "work", "forced": "work", "parent_choice": "personal"},
     ChildAccount("work", True, True, ("personal",))),
    ("the same, pinned by the parent's pin", {"named": "personal", "forced": "personal", "parent_pinned": True,
                                              "parent_home": "personal"}, ChildAccount("personal", True, True)),
    ("two differing choices are both said", {"named": "work", "parent_choice": "personal", "forced": "zzz"},
     ChildAccount("zzz", False, False, ("work", "personal"))),
])
def test_a_forced_account_takes_the_place_of_what_was_named_and_adds_no_pin(name, given, expected):
    assert choose(**given) == expected, name
