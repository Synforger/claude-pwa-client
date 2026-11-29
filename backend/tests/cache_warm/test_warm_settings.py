"""The warm settings (`cache_warm/warm_settings.py`): what turns the warm on, what turns it off, and what is named as
miswritten, the tiers' and the sleep's minutes included."""
from __future__ import annotations

import pytest

import backend._common.config as config_mod
from backend._common.state import SessionDef
from backend.cache_warm import warm_settings
from backend.cache_warm.warm_settings import WarmConfig, parse


@pytest.mark.parametrize("section, expected", [
    ({"minutes": 55, "times": 4, "min_context_pct": 10}, WarmConfig(55, 4, 10.0)),
    ({"minutes": 55, "times": 4}, WarmConfig(55, 4, 0.0)),
    ({"minutes": 0, "times": 4}, None),                  # 0 turns it off
    ({"minutes": 55, "times": 0}, None),
    (None, None),
])
def test_what_turns_the_warm_on_and_off(section, expected):
    assert parse(section) == (expected, [])


@pytest.mark.parametrize("section, word", [
    ({"minutes": 60, "times": 4}, "minutes"),            # past the cache's lifetime
    ({"minutes": 1.5, "times": 4}, "minutes"),
    ({"minutes": True, "times": 4}, "minutes"),
    ({"minutes": 55, "times": -1}, "times"),
    ({"minutes": 55, "times": 4, "min_context_pct": 101}, "min_context_pct"),
    ({"minutes": 55, "times": 4, "min_context_pct": "10"}, "min_context_pct"),
    ("soon", "object"),
])
def test_a_value_out_of_its_range_turns_the_warm_off_and_is_named(section, word):
    config, problems = parse(section)
    assert config is None and len(problems) == 1 and word in problems[0]


def test_the_places_miswritten_are_named_with_the_sleep_that_would_come_first():
    agents = {"agent_b": {"warm": {"minutes": 59, "times": 4}, "tiers": {"normal": {"warm": {"minutes": 70}}}},
              "agent_c": {"warm": {"minutes": 55, "times": 4}}}
    sleep_of = {"agents.agent_b": 60, "agents.agent_b.tiers.normal": 60, "agents.agent_c": 60}
    assert warm_settings.problems(agents, sleep_of) == [
        "agents.agent_b.warm.minutes: must be 58 or less (= the sleep's 60 minutes less two looks), or the sleep "
        "comes first",
        "agents.agent_b.tiers.normal.warm.minutes must be a whole number from 0 to 59, got 70",
        "agents.agent_b.tiers.normal.warm.times must be a whole number of 0 or more, got None",
    ]


def test_a_tier_replaces_the_agent_s_warm(monkeypatch, isolated_state):
    monkeypatch.setattr(config_mod, "AGENTS", {"agent_b": {"cwd": "/b", "warm": {"minutes": 55, "times": 4},
                                                           "tiers": {"normal": {"warm": None}}}})
    for tier, expected in (("normal", None), ("projects/AP", WarmConfig(55, 4, 0.0))):
        sid = f"ses_{tier.replace('/', '_')}"
        isolated_state.sessions_meta[sid] = SessionDef(id=sid, agent_id="agent_b", title=sid, created_at=0, tier=tier)
        assert warm_settings.warm_config(sid) == expected
