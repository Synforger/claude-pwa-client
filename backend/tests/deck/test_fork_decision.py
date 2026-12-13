"""When a question of the operator's goes to a fork of its tab's conversation: only when the tab has something else on hand
(child tabs at work, another row its conversation took up, another question it holds), and with nothing it only waits."""
from __future__ import annotations

from backend.deck.rules.fork_decision import ForkReason, TabHands, cache_is_warm, fork_reason


def test_a_tab_with_nothing_else_on_hand_waits_and_is_not_forked() -> None:
    assert fork_reason(TabHands()) is None


def test_each_thing_on_hand_names_its_reason() -> None:
    assert fork_reason(TabHands(working_children=2)) is ForkReason.PARALLEL_WORK
    assert fork_reason(TabHands(open_errands=1)) is ForkReason.OTHER_ERRAND
    assert fork_reason(TabHands(open_questions=1)) is ForkReason.OTHER_TALK


def test_the_reasons_go_in_the_order_parallel_work_errand_talk() -> None:
    assert fork_reason(TabHands(working_children=1, open_errands=1, open_questions=1)) is ForkReason.PARALLEL_WORK
    assert fork_reason(TabHands(open_errands=1, open_questions=1)) is ForkReason.OTHER_ERRAND


def test_a_tab_whose_cache_has_run_out_is_not_forked_whatever_it_has_on_hand() -> None:
    assert fork_reason(TabHands(working_children=1, cache_is_warm=False)) is None


def test_the_cache_is_warm_while_the_last_answer_is_younger_than_its_lifetime() -> None:
    assert cache_is_warm(None, 60) and cache_is_warm(0, 60) and cache_is_warm(59.9, 60)
    assert not cache_is_warm(60, 60) and not cache_is_warm(2 * 24 * 60, 60)
