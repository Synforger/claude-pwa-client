"""The warm settings of an agent, read from its entry in `config.json` (= `agents.<id>.warm`), as the tab's tier
replaces it (`agents.<id>.tiers.<tier>.warm`, read by `session_resolver.agent_setting`).

    "warm": { "minutes": 55, "times": 4, "min_context_pct": 10 }

`minutes` (a whole number from 1 to 59) is how old the cache must be before a warm is typed; `times` (a whole number,
1 or more) is how many warms one quiet spell gets; `min_context_pct` (0 to 100, 0 when left out) is the share of the
context under which a conversation is not warmed. Without the entry, with `minutes` or `times` at 0, or with a value
out of its range, the agent's tabs are not warmed. Used by the warm patrol (`warm_patrol.py`), which names what is
miswritten when it starts (`problems`).
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.terminal.session_resolver import agent_setting

# The lifetime of the prompt cache (= a warm past it would write the whole conversation again).
CACHE_LIFETIME_MINUTES = 60
MINUTES_MAX = CACHE_LIFETIME_MINUTES - 1
CONTEXT_PCT_MAX = 100
# How many minutes the sleep must come after a warm is due (= two looks of the patrols, which run once a minute each).
SLEEP_MARGIN_MINUTES = 2


@dataclass(frozen=True)
class WarmConfig:
    """How a tab is warmed."""
    minutes: int
    times: int
    min_context_pct: float = 0.0


def warm_config(session_id: str) -> WarmConfig | None:
    """How the tab is warmed; None when its agent does not warm."""
    return parse(agent_setting(session_id, "warm"))[0]


def parse(section: object) -> tuple[WarmConfig | None, list[str]]:
    """The settings `section` holds, and what is wrong in it (one line each). None when it warms nothing."""
    if section is None:
        return None, []
    if not isinstance(section, dict):
        return None, ["must be an object"]
    minutes, times = section.get("minutes"), section.get("times")
    pct = section.get("min_context_pct", 0)
    problems = []
    if not _is_whole(minutes) or minutes > MINUTES_MAX:
        problems.append(f"minutes must be a whole number from 0 to {MINUTES_MAX}, got {minutes!r}")
    if not _is_whole(times):
        problems.append(f"times must be a whole number of 0 or more, got {times!r}")
    if not _is_number(pct) or not 0 <= pct <= CONTEXT_PCT_MAX:
        problems.append(f"min_context_pct must be a number from 0 to {CONTEXT_PCT_MAX}, got {pct!r}")
    if problems or not minutes or not times:
        return None, problems
    return WarmConfig(minutes=minutes, times=times, min_context_pct=float(pct)), []


def problems(agents: object, sleep_minutes_of: dict[str, int | None]) -> list[str]:
    """What is miswritten in the agents' `warm` and their tiers', one line each. `sleep_minutes_of` gives the sleep's
    minutes of the same place: a warm that the sleep would come before is named too."""
    found: list[str] = []
    for where, section in _places(agents):
        config, wrong = parse(section)
        found.extend(f"{where}.warm.{problem}" for problem in wrong)
        sleep = sleep_minutes_of.get(where)
        if config is not None and sleep is not None and config.minutes > sleep - SLEEP_MARGIN_MINUTES:
            found.append(f"{where}.warm.minutes: must be {sleep - SLEEP_MARGIN_MINUTES} or less (= the sleep's "
                         f"{sleep} minutes less two looks), or the sleep comes first")
    return found



def _places(agents: object) -> list[tuple[str, object]]:
    places: list[tuple[str, object]] = []
    for agent_id, agent in (agents.items() if isinstance(agents, dict) else ()):
        if not isinstance(agent, dict):
            continue
        if "warm" in agent:
            places.append((f"agents.{agent_id}", agent["warm"]))
        tiers = agent.get("tiers") if isinstance(agent.get("tiers"), dict) else {}
        places.extend((f"agents.{agent_id}.tiers.{tier}", section["warm"]) for tier, section in tiers.items()
                      if isinstance(section, dict) and "warm" in section)
    return places


def _is_whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
