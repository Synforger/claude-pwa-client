"""Which tabs a closing tier takes: the tier and the tiers below it by whole folders, and what grew out of those tabs."""
from backend.tier_close.tier_scope import TabPlace, closed_below, is_closable_tier, tabs_in_scope

ROOT = "tiers/AP/tiers/Deck"


def test_the_tier_and_below_go_and_a_lookalike_stays():
    places = [TabPlace("a", "x", ROOT, None), TabPlace("b", "x", f"{ROOT}/tiers/Sub", None),
              TabPlace("c", "x", "tiers/AP/tiers/Deck2", None), TabPlace("d", "y", ROOT, None),
              TabPlace("e", "x", None, None)]
    assert tabs_in_scope(places, "x", ROOT) == ["a", "b"]


def test_a_fork_and_a_child_of_a_tab_in_it_go_with_it_through_any_depth():
    places = [TabPlace("a", "x", ROOT, None), TabPlace("f", "x", None, "a"), TabPlace("g", "x", None, "f"),
              TabPlace("o", "x", None, "other")]
    assert tabs_in_scope(places, "x", ROOT) == ["a", "f", "g"]


def test_only_a_folder_below_the_agents_own_is_a_tier_to_close():
    assert is_closable_tier(ROOT) and not is_closable_tier("normal") and not is_closable_tier(None)


def test_closed_tiers_below_are_counted_by_whole_folders():
    closed = ["x:tiers/AP/tiers/Deck/tiers/Sub", "x:tiers/AP/tiers/Deck/tiers/Sub/tiers/Deeper", "x:tiers/AP/tiers/Deck2", "x:tiers/AP/tiers/Deck"]
    assert closed_below(closed, "x:tiers/AP/tiers/Deck") == 2
