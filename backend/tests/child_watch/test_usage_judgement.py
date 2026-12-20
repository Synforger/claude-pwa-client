"""When a child's consumption is told to its parent (`child_watch/usage_judgement.py`): once for the biggest step it passed."""
from __future__ import annotations

import pytest

from backend.child_watch.usage_judgement import step_to_tell

LINE = 0.5


@pytest.mark.parametrize("used", [0.0, 0.2, 0.4999])
def test_a_child_short_of_the_line_is_not_told(used):
    assert step_to_tell(used, LINE, 0) is None


def test_a_child_exactly_at_the_line_is_told_step_one():
    assert step_to_tell(0.5, LINE, 0) == 1


@pytest.mark.parametrize("used, step", [(0.52, 1), (0.99, 1), (1.0, 2), (1.9, 2), (2.0, 3), (4.0, 4), (8.1, 5)])
def test_the_steps_double_from_the_line(used, step):
    assert step_to_tell(used, LINE, 0) == step


def test_a_child_that_passed_two_steps_at_once_is_told_the_second_only():
    assert step_to_tell(1.3, LINE, 0) == 2


def test_a_step_that_was_told_is_not_told_again_and_the_next_one_is():
    assert step_to_tell(0.9, LINE, 1) is None
    assert step_to_tell(1.0, LINE, 1) == 2
    assert step_to_tell(1.0, LINE, 2) is None
    assert step_to_tell(1.0, LINE, 3) is None


@pytest.mark.parametrize("line", [0, 0.0, -1, float("nan")])
def test_a_line_that_is_zero_or_not_a_line_looks_at_nothing(line):
    assert step_to_tell(50.0, line, 0) is None


@pytest.mark.parametrize("used", [float("nan"), float("inf")])
def test_a_consumption_that_is_not_a_number_is_not_told(used):
    assert step_to_tell(used, LINE, 0) is None


def test_a_line_of_another_size_starts_the_doubling_from_itself():
    assert [step_to_tell(used, 0.1, 0) for used in (0.09, 0.1, 0.2, 0.39, 0.4)] == [None, 1, 2, 2, 3]
