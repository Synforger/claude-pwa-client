"""The warm patrol (`cache_warm/warm_patrol.py`): which due tabs it types into, under the tab's claim and after one
more judgement, how a warm typed that the record does not show yet counts, and what it logs."""
from __future__ import annotations

import dataclasses
import logging
import time
from pathlib import Path

import pytest

import backend.cache_warm.warm_patrol as patrol
from backend._common.state import register_session
from backend.accounts.tab_claim import claimed
from backend.cache_warm import warm_mark
from backend.cache_warm.warm_judgement import WarmFacts
from backend.cache_warm.warm_settings import WarmConfig
from backend.sleep.record_facts import RecordFacts
from backend.tests.async_run import run

CONFIG = WarmConfig(minutes=55, times=4, min_context_pct=10)


class Tab:
    """One tab with fakes for what the patrol reads and types."""

    def __init__(self, monkeypatch, isolated_state, tmp_path: Path) -> None:
        self.meta = register_session("agent_a", title="T")
        self.record = tmp_path / "rec.jsonl"
        self.record.write_text("")
        self.facts = RecordFacts(last_answer_at=time.time() - 56 * 60, last_row_at=time.time() - 56 * 60,
                                 last_turn_clean=True)
        self.held: tuple[str, ...] = ()
        self.sent: list[str] = []
        self.ok = True
        self.claude = True
        self.judged: list[int] = []
        monkeypatch.setattr(patrol, "warm_config", lambda sid: CONFIG if sid == self.meta.id else None)
        monkeypatch.setattr(patrol, "read_record", lambda meta: (self.record, self.facts))
        monkeypatch.setattr(patrol, "read_facts", self._read_facts)
        real = patrol.reasons
        monkeypatch.setattr(patrol, "reasons", lambda facts: self.held or real(facts))
        monkeypatch.setattr(patrol, "claude_in_pane", lambda sid: self.claude)
        monkeypatch.setattr(patrol, "pty_send", self._send)
        patrol._typed.clear()
        patrol._spent.clear()
        patrol._last_reasons.clear()

    def _read_facts(self, meta, config, record, facts, *, warms, minutes_since_typed, now=None) -> WarmFacts:
        self.judged.append(warms)
        age = None if facts.last_answer_at is None else (time.time() - facts.last_answer_at) / 60
        return WarmFacts(config=config, sleep_minutes=60, answered_since_wake=True, record=facts, warms=warms,
                         cache_age_minutes=age, minutes_since_typed=minutes_since_typed, context_pct=25,
                         working_line_pct=40, account_clear=True, input_box="")

    async def _send(self, sid, payload, key):
        self.sent.append(payload["text"])
        return {"ok": self.ok}


@pytest.fixture
def tab(monkeypatch, isolated_state, tmp_path) -> Tab:
    made = Tab(monkeypatch, isolated_state, tmp_path)
    yield made
    warm_mark.remove(made.meta.id)


def test_a_due_tab_is_warmed_with_its_count_and_marked(tab):
    assert run(patrol.tick()) == [tab.meta.id]
    (text,) = tab.sent
    assert '<cache-warm n="1" of="4">' in text
    assert warm_mark.is_marked(tab.meta.id)
    assert tab.judged == [0, 0]                       # judged on the look, and once more under the claim


def test_the_warm_sent_is_logged_with_the_age_of_the_cache_and_the_context(tab, caplog):
    with caplog.at_level(logging.INFO, logger=patrol.logger.name):
        run(patrol.tick())
    assert f"warm: sent session={tab.meta.id} n=1 of=4 cache_age_minutes=56 context_pct=25 ok=True" in caplog.text


def test_a_tab_whose_cache_is_too_young_is_not_judged(tab):
    tab.facts = dataclasses.replace(tab.facts, last_answer_at=time.time() - 30 * 60)
    assert run(patrol.tick()) == [] and tab.judged == [] and tab.sent == []


def test_a_held_tab_is_not_typed_into_and_its_reasons_are_logged_once(tab, caplog):
    tab.held = ("typing",)
    with caplog.at_level(logging.INFO, logger=patrol.logger.name):
        run(patrol.tick())
        run(patrol.tick())
    assert tab.sent == [] and caplog.text.count("warm: not sent session=") == 1


def test_warms_that_ran_out_are_logged_once_per_quiet_spell(tab, caplog):
    tab.held = ("spent",)
    with caplog.at_level(logging.INFO, logger=patrol.logger.name):
        run(patrol.tick())
        run(patrol.tick())
    assert caplog.text.count("warm: spent session=") == 1 and "not sent" not in caplog.text


def test_a_tab_claimed_by_another_patrol_or_without_a_claude_is_left(tab):
    with claimed(tab.meta.id):
        assert run(patrol.tick()) == []
    tab.claude = False
    assert run(patrol.tick()) == [] and tab.sent == []


def test_a_warm_typed_that_the_record_does_not_show_yet_counts_and_holds_the_next(tab):
    run(patrol.tick())
    tab.judged.clear()
    assert run(patrol.tick()) == []                      # the record does not show it: counted, typed recently
    assert tab.judged[0] == 1 and len(tab.sent) == 1
    warms, since = patrol._warms(str(tab.record), tab.facts, time.time())
    assert warms == 1 and since is not None and since < 1


def test_a_warm_the_record_shows_is_forgotten(tab):
    run(patrol.tick())
    shown = dataclasses.replace(tab.facts, warm_count=1, last_row_at=time.time())
    assert patrol._warms(str(tab.record), shown, time.time()) == (1, None)
    assert str(tab.record) not in patrol._typed


def test_a_warm_not_typed_counts_nothing_and_unmarks(tab):
    tab.ok = False
    assert run(patrol.tick()) == []
    assert not warm_mark.is_marked(tab.meta.id) and patrol._typed == {}


def test_the_settings_miswritten_are_named_with_the_sleep_of_their_place(monkeypatch):
    import backend._common.config as config_mod
    monkeypatch.setattr(config_mod, "AGENTS", {"agent_b": {"sleep": {"minutes": 30}, "warm": {"minutes": 55, "times": 4}}})
    assert patrol.setting_problems() == ["agents.agent_b.warm.minutes: must be 28 or less (= the sleep's 30 minutes "
                                         "less two looks), or the sleep comes first"]
