"""A tab its tier keeps on the account it belongs to (`only`) is never moved to the fallback, by the patrol or at a
wake-up, and is brought back when it runs elsewhere: at once to an account without a fallback, once its cache is cold to
one that has one. `keeps_home` is replaced here; its own reading of the table is in `tests/accounts`.
"""
from __future__ import annotations

import pytest

import backend.account_fallback.fallback_patrol as patrol
from backend.account_fallback.fallback_judgement import Move, decide, urgent_move
from backend.account_fallback.fallback_settings import FallbackRule
from backend.tests.account_fallback.conftest import env, usage_row  # noqa: F401  (= the fixture of these tests)
from backend.tests.async_run import run

RULE = FallbackRule(from_account="work", to_account="personal", at_pct=95)


@pytest.fixture
def kept(monkeypatch):
    monkeypatch.setattr(patrol, "keeps_home", lambda meta: True)


@pytest.mark.parametrize("given, expected", [
    ({"current": "work", "home": "work", "rule": RULE, "limited": True}, Move.STAY),             # at its line: not moved
    ({"current": "work", "home": "work", "rule": RULE, "limited": True, "near": True, "cold": True}, Move.STAY),
    ({"current": "work", "home": "work", "rule": None, "limited": None}, Move.STAY),
    ({"current": "personal", "home": "work", "rule": RULE, "limited": True, "cold": True}, Move.RETURN),   # whatever the usage says
    ({"current": "personal", "home": "work", "rule": RULE, "limited": True, "cold": False}, Move.STAY),    # a warm cache waits
    ({"current": "personal", "home": "work", "rule": RULE, "limited": False, "cold": False,
      "target_over_line": True}, Move.RETURN),                          # the account it runs on is at its own line: at once
    ({"current": "personal", "home": "work", "rule": RULE, "limited": True, "cold": False,
      "target_over_line": True}, Move.RETURN),                          # also while its own account is at its line
    ({"current": "personal", "home": "work", "rule": RULE, "limited": False, "cold": False,
      "target_over_line": False}, Move.STAY),
    ({"current": "personal", "home": "work", "rule": RULE, "limited": False, "cold": False,
      "target_over_line": None}, Move.STAY),
    ({"current": "personal", "home": "work", "rule": RULE, "limited": False, "cold": False, "at_break": False,
      "target_over_line": True}, Move.STAY),
    ({"current": "personal", "home": "work", "rule": RULE, "limited": None, "cold": True}, Move.RETURN),
    ({"current": "personal", "home": "work", "rule": RULE, "limited": False, "cold": True, "at_break": False}, Move.STAY),
    ({"current": "work", "home": "personal", "rule": None, "limited": None, "cold": False}, Move.RETURN),   # no fallback: at once
    ({"current": "work", "home": "personal", "rule": None, "limited": None, "at_break": False}, Move.STAY),
])
def test_a_tab_kept_on_its_account_is_never_moved_off_it_and_comes_back_to_it(given, expected):
    assert decide(**{"at_break": True, "keep": True, **given}) is expected


def test_without_keep_the_same_facts_move_the_tab():
    assert decide(current="work", home="work", rule=RULE, limited=True, at_break=True) is Move.MOVE
    assert decide(current="personal", home="work", rule=RULE, limited=True, at_break=True, cold=True) is Move.STAY


def test_a_kept_tab_is_never_asked_to_come_to_a_break_to_move_but_is_to_come_back_off_an_account_at_its_line():
    own = dict(current="work", home="work", rule=RULE, limited=True, target_over_line=None, pinned=False)
    assert urgent_move(**own) is Move.MOVE and urgent_move(**own, keep=True) is Move.STAY
    away = dict(current="personal", home="work", rule=RULE, limited=False, target_over_line=True, pinned=False)
    assert urgent_move(**away) is Move.RETURN and urgent_move(**away, keep=True) is Move.RETURN
    clear = {**away, "target_over_line": False}
    assert urgent_move(**clear) is Move.STAY and urgent_move(**clear, keep=True) is Move.STAY
    assert urgent_move(**{**away, "rule": None}, keep=True) is Move.STAY      # an account without a fallback needs no ask


def test_the_patrol_leaves_a_kept_tab_on_the_account_at_its_line(env, kept):
    env.rows = [usage_row(five=100)]
    assert run(patrol.tick()) == []
    assert (env.tab.account_id, env.tab.fallback_from, env.events, env.sent) == ("work", None, [], [])


def test_the_patrol_does_not_ask_a_kept_tab_that_keeps_answering_to_pause(env, kept):
    env.rows = [usage_row(five=100)]
    env.blocked_by = ("turn_open",)
    assert run(patrol.tick()) == [] and env.tab.pause_asked_at is None and env.sent == []


def test_the_patrol_brings_a_kept_tab_back_when_its_cache_is_cold_though_the_account_is_at_its_line(env, kept):
    env.tab.account_id, env.tab.fallback_from = "personal", "work"
    env.rows = [usage_row(five=100)]
    assert run(patrol.tick()) == []                                     # a warm cache: it waits
    env.cold()
    assert run(patrol.tick()) == [env.tab.id]
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)


def test_the_patrol_brings_a_tab_kept_on_an_account_without_a_fallback_back_at_the_next_break(env, kept):
    env.tab.account_id, env.tab.fallback_from = "work", "personal"
    env.rows = [usage_row(five=10)]
    assert run(patrol.tick()) == [env.tab.id]
    assert (env.tab.account_id, env.tab.fallback_from) == ("personal", None)


def test_a_tab_that_is_not_kept_is_moved_as_before(env):
    env.rows = [usage_row(five=100)]
    assert run(patrol.tick()) == [env.tab.id] and env.tab.account_id == "personal"


def test_waking_a_kept_tab_that_is_on_its_account_moves_it_nowhere_and_reads_no_usage(env, kept):
    def must_not_read():
        raise AssertionError("a kept tab on its own account has nothing to ask the usage")
    decision = patrol.wake_decision(env.tab.id, must_not_read)
    assert (decision.move, decision.target) == (Move.STAY, "work")


def test_waking_a_kept_tab_that_runs_elsewhere_brings_it_home_though_its_account_is_at_the_line(env, kept):
    env.tab.account_id, env.tab.fallback_from = "personal", "work"
    decision = patrol.wake_decision(env.tab.id, lambda: [usage_row(five=100)])
    assert (decision.move, decision.target) == (Move.RETURN, "work")


def test_waking_a_tab_that_is_not_kept_goes_to_the_fallback_at_its_line(env):
    decision = patrol.wake_decision(env.tab.id, lambda: [usage_row(five=100)])
    assert (decision.move, decision.target) == (Move.MOVE, "personal")


# the table is read for real: a child with a tier and a parent's account, under a row that keeps its children on `work`

TIER = "tiers/C/tiers/S"


def keep_children_on_work(monkeypatch, tab, *, rows_only=True, account="work") -> None:
    """Make the tier of `tab` keep the children it opens on `account`, and the tab one of those children (it has a tier,
    a parent's account and a launcher agent). `rows_only` False writes the row without the `only`."""
    import hashlib  # noqa: PLC0415
    import backend._common.config as config  # noqa: PLC0415
    mark = hashlib.sha256(TIER.encode()).hexdigest()[:12]
    row = {"label": "C", "parent": "work", "child": "personal", **({"only": {"child": account}} if rows_only else {})}
    current = config.get_config()
    merged = {**current, "tier_accounts": {"tiers": {mark: row}}}

    def get_config() -> dict:
        return merged
    get_config.cache_clear = lambda: None
    monkeypatch.setattr(config, "get_config", get_config)
    monkeypatch.setattr(config, "AGENTS", {tab.agent_id: {"cwd": "/work/cwd", "launcher": True}}, raising=False)
    tab.tier, tab.child, tab.parent_home = TIER, True, "work"


def test_the_patrol_reads_the_table_and_the_tab_and_leaves_a_child_the_tier_keeps_on_work_at_the_line_of_work(
        env, monkeypatch):
    env.rows = [usage_row(five=100)]
    keep_children_on_work(monkeypatch, env.tab, rows_only=False)
    assert run(patrol.tick()) == [env.tab.id] and env.tab.account_id == "personal"          # without `only` it is moved
    env.tab.account_id, env.tab.fallback_from, env.tab.pause_asked_at = "work", None, None
    keep_children_on_work(monkeypatch, env.tab)
    assert run(patrol.tick()) == [] and (env.tab.account_id, env.tab.fallback_from) == ("work", None)


def test_a_fork_of_a_child_is_kept_as_the_child_is_and_a_tab_of_an_agent_the_table_does_not_speak_for_is_not(
        env, monkeypatch):
    env.rows = [usage_row(five=100)]
    keep_children_on_work(monkeypatch, env.tab)
    env.tab.child = False                                           # a fork: not a child, but it has a parent's account
    assert run(patrol.tick()) == []
    import backend._common.config as config  # noqa: PLC0415
    monkeypatch.setattr(config, "AGENTS", {env.tab.agent_id: {"cwd": "/work/cwd"}}, raising=False)
    assert run(patrol.tick()) == [env.tab.id]                      # the table speaks for no tab of that agent: it moves


def test_the_two_patrols_agree_on_a_kept_child_that_answers_on_a_personal_account_over_its_hold_line(env, monkeypatch):
    """The hold line of personal is crossed and work, the account the child belongs to, is clear. The hold patrol leaves
    it to the fallback, and the fallback asks the answering tab once to come to a break and brings it back there."""
    import time  # noqa: PLC0415
    import backend.account_hold.hold_patrol as hold_patrol  # noqa: PLC0415
    from backend.account_hold.hold_settings import read_rules as read_hold_rules  # noqa: PLC0415
    from backend.tests.account_fallback.conftest import accounts_with_fallback  # noqa: PLC0415
    from backend.tests.limit_samples import use_accounts  # noqa: PLC0415
    use_accounts(monkeypatch, accounts_with_fallback(personal_hold={"five_hour_at_pct": 95}))
    keep_children_on_work(monkeypatch, env.tab)
    env.tab.account_id, env.tab.fallback_from = "personal", "work"
    env.rows = [usage_row("work", five=10), usage_row("personal", five=97)]
    env.blocked_by = ("turn_open",)                                          # it keeps answering
    stopped = lambda: run(hold_patrol._look(env.tab.id, env.rows, read_hold_rules(), time.time()))  # noqa: E731

    assert stopped() is False and env.tab.held_at is None
    assert run(patrol.tick()) == [] and len(env.sent) == 1 and env.tab.pause_asked_at is not None
    assert env.sent[0][0] == env.tab.id and 'to="work"' in env.sent[0][1]     # asked once, to come back to work
    assert run(patrol.tick()) == [] and len(env.sent) == 1

    env.blocked_by = ()                                                      # it came to a break
    assert stopped() is False and env.tab.held_at is None
    assert run(patrol.tick()) == [env.tab.id]
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)
