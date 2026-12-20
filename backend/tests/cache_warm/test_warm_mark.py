"""The mark of a warm's turn (`cache_warm/warm_mark.py`): set when typed, taken off once, and run out after its time."""
from __future__ import annotations

import time

from backend.cache_warm import warm_mark


def test_a_mark_is_taken_off_once():
    warm_mark.add("ses_a")
    assert warm_mark.is_marked("ses_a")
    assert warm_mark.remove("ses_a") is not None
    assert warm_mark.remove("ses_a") is None and not warm_mark.is_marked("ses_a")


def test_a_mark_runs_out():
    warm_mark.add("ses_b", now=time.time() - warm_mark.MARK_SECONDS - 1)
    assert not warm_mark.is_marked("ses_b")
    assert warm_mark.remove("ses_b") is None
