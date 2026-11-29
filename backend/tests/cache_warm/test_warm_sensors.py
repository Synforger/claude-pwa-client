"""What the warm reads about a tab (`cache_warm/warm_sensors.py`): each fact reaches its field of the judgement, and
the cost of the warm's own answer is read from the end of the record."""
from __future__ import annotations

import json
import time

import pytest

import backend.cache_warm.warm_sensors as sensors
from backend._common.state import register_session
from backend.cache_warm import warm_judgement as j
from backend.cache_warm.warm_settings import WarmConfig
from backend.sleep.record_facts import RecordFacts
from backend.sleep.sleep_judgement import SleepFacts

CONFIG = WarmConfig(minutes=55, times=4, min_context_pct=10)
NOW = time.time()


@pytest.fixture
def reads(monkeypatch, isolated_state, tmp_path):
    """Every read of `read_facts` replaced; change an answer by assigning to the returned dict."""
    answers = {"sleep": SleepFacts(claude_running=True, starting=False, turn_open=False, record_found=True,
                                   quiet_minutes=56, context_pct=25, foreign_processes=(), on_voice_call=False,
                                   rollover_asks=0, answered_since_start=True, record=RecordFacts()),
               "clear": True, "short": False, "voice": False, "box": "", "held": False, "answer": False,
               "settings": {"working": {"context_pct": 40}}, "agent": {}, "sleep_minutes": 60}
    monkeypatch.setattr(sensors, "gather", lambda sid, minutes, read_all=False: answers["sleep"])
    monkeypatch.setattr(sensors, "account_is_clear", lambda *args: answers["clear"])
    monkeypatch.setattr(sensors, "read_all_rate_limits_tail", lambda: [])
    monkeypatch.setattr(sensors.sleep_patrol, "machine_is_short_of_memory", lambda: answers["short"])
    monkeypatch.setattr(sensors, "is_voice_open", lambda sid: answers["voice"])
    monkeypatch.setattr(sensors, "read_input_box", lambda sid: answers["box"])
    monkeypatch.setattr(sensors.first_message, "holds_messages", lambda sid: answers["held"])
    monkeypatch.setattr(sensors.answer_delivery, "waits_for", lambda sid: answers["answer"])
    monkeypatch.setattr(sensors.rollover, "settings_for", lambda sid: answers["settings"])
    monkeypatch.setattr(sensors, "resolve_agent_cfg", lambda sid: answers["agent"])
    monkeypatch.setattr(sensors, "sleep_minutes", lambda sid: answers["sleep_minutes"])
    answers["meta"] = register_session("agent_a", title="T")
    answers["record"] = tmp_path / "r.jsonl"
    return answers


def _read(reads, facts: RecordFacts | None = None):
    facts = facts or RecordFacts(last_answer_at=NOW - 56 * 60, last_turn_clean=True)
    return sensors.read_facts(reads["meta"], CONFIG, reads["record"], facts, warms=0, minutes_since_typed=None, now=NOW)


def test_a_quiet_tab_at_a_break_reads_as_one_to_warm(reads):
    facts = _read(reads)
    assert j.is_due(facts) and j.reasons(facts) == ()
    assert (facts.context_pct, facts.working_line_pct, round(facts.cache_age_minutes)) == (25, 40, 56)


@pytest.mark.parametrize("key, value, reason", [
    ("clear", False, j.ACCOUNT_NOT_CLEAR),
    ("short", True, j.SHORT_OF_MEMORY),
    ("voice", True, j.VOICE_OPEN),
    ("box", "draft", j.TYPING),
    ("box", None, j.TYPING),
    ("held", True, j.MAIL_WAITING),
    ("answer", True, j.MAIL_WAITING),
    ("agent", {"ask": True}, j.ASK_TAB),
    ("sleep_minutes", 30, j.SLEEPS_FIRST),
])
def test_each_read_reaches_its_reason(reads, key, value, reason):
    reads[key] = value
    assert j.reasons(_read(reads)) == (reason,)


def test_the_sleep_s_break_and_the_tab_s_own_state_are_read(reads):
    reads["sleep"] = SleepFacts(claude_running=True, foreign_processes=("zsh",), rollover_asks=1,
                                answered_since_start=False, context_pct=25)
    held = j.reasons(_read(reads))
    assert {j.CLOSE_ASKED, j.NOT_ANSWERED_SINCE_WAKE, "processes_running"} <= set(held)
    reads["meta"].kept_messages.append("a message")
    reads["meta"].account_pinned = True
    reads["meta"].child = True
    assert {j.MAIL_WAITING, j.PINNED, j.CHILD} <= set(j.reasons(_read(reads)))


def test_a_tab_without_its_claude_reads_as_asleep(reads):
    reads["sleep"] = SleepFacts(claude_running=False)
    assert j.ASLEEP in j.reasons(_read(reads))


def test_the_usage_of_the_last_answer_is_read_from_the_end(tmp_path):
    record = tmp_path / "r.jsonl"
    rows = [{"type": "assistant", "message": {"usage": {"cache_read_input_tokens": 1}}},
            {"type": "user", "message": {"content": "warm"}},
            {"type": "assistant", "message": {"usage": {"cache_read_input_tokens": 90_000, "output_tokens": 4}}},
            {"type": "system", "subtype": "turn_duration"}]
    record.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert sensors.last_answer_usage(record) == {"cache_read_input_tokens": 90_000, "output_tokens": 4}
