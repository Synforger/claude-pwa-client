"""When a sender's messages make a burst: three different tabs inside the window."""
from __future__ import annotations

from backend.message_guards.wake_burst import BURST_WINDOW_SEC, WakeBurst


def test_the_third_different_tab_inside_the_window_makes_a_burst_and_each_further_tab_says_so_again():
    burst = WakeBurst()
    assert burst.add("s", "a", 0.0) is None
    assert burst.add("s", "b", 1.0) is None
    assert burst.add("s", "c", 2.0) == ["a", "b", "c"]
    assert burst.add("s", "d", 3.0) == ["a", "b", "c", "d"]


def test_another_message_to_a_tab_already_counted_says_nothing():
    burst = WakeBurst()
    for at, tab in enumerate(("a", "a", "b", "b")):
        assert burst.add("s", tab, float(at)) is None
    assert burst.add("s", "c", 4.0) == ["a", "b", "c"]
    assert burst.add("s", "a", 5.0) is None


def test_a_message_older_than_the_window_is_not_counted_and_one_at_its_edge_is():
    late = WakeBurst()
    late.add("s", "a", 0.0)
    late.add("s", "b", 1.0)
    assert late.add("s", "c", BURST_WINDOW_SEC + 0.1) is None
    edge = WakeBurst()
    edge.add("s", "a", 0.0)
    edge.add("s", "b", 1.0)
    assert edge.add("s", "c", float(BURST_WINDOW_SEC)) == ["a", "b", "c"]


def test_each_sender_is_counted_by_itself():
    burst = WakeBurst()
    burst.add("s", "a", 0.0)
    burst.add("t", "b", 0.0)
    assert burst.add("s", "c", 1.0) is None
    assert burst.add("t", "d", 1.0) is None


def test_a_sender_that_stopped_is_forgotten():
    burst = WakeBurst()
    burst.add("s", "a", 0.0)
    burst.add("t", "b", BURST_WINDOW_SEC + 1.0)
    assert list(burst._recent) == ["t"]
