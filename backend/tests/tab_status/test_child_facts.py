"""`backend/tab_status/child_facts.py`: which records of a child are read, and what is taken from them."""
from __future__ import annotations

import pytest

import backend.tab_status.child_facts as child_facts
from backend._common.state import SleepMark, register_session
from backend.jsonl import history
from backend.tab_status.status_view import ChildFacts
from backend.tests.tab_status.samples import answer_row, write_rows


@pytest.fixture
def child(isolated_state, agent_folder, monkeypatch):
    """A child tab with no conversation yet; `records` is what the watcher knows of each tab's current one."""
    records: dict = {}
    monkeypatch.setattr(child_facts.jsonl_watcher, "get_jsonl_for", records.get)
    parent = register_session("agent_a", title="Parent")
    tab = register_session("agent_a", title="Child", child=True, parent_id=parent.id)
    return tab, records


def test_the_ended_and_the_current_conversations_and_sub_agents_are_counted(child, tmp_path):
    tab, records = child
    ended = write_rows(tmp_path / "ended.jsonl", answer_row("a", 100.0, output_tokens=1))
    # a record copied from the ended one names the same answer again
    current = write_rows(tmp_path / "now.jsonl", answer_row("a", 100.0, output_tokens=1),
                         answer_row("b", 200.0, output_tokens=20))
    write_rows(tmp_path / "now" / "subagents" / "one.jsonl", answer_row("c", 300.0, output_tokens=300))
    history.record_end(tab.id, "ended", str(ended))
    records[tab.id] = current
    assert child_facts.read_child_facts([tab]) == [ChildFacts(last_activity=300.0, tokens=321)]


def test_a_sleeping_child_is_read_from_the_record_it_reopens(child, tmp_path):
    tab, _records = child
    kept = write_rows(tmp_path / "kept.jsonl", answer_row("a", 100.0, output_tokens=5))
    tab.sleep = SleepMark(claude_sid="kept", record=str(kept), slept_at=150)
    assert child_facts.read_child_facts([tab]) == [ChildFacts(last_activity=100.0, tokens=5)]


def test_between_two_conversations_the_last_ended_one_is_read(child, tmp_path):
    tab, _records = child
    ended = write_rows(tmp_path / "ended.jsonl", answer_row("a", 100.0, output_tokens=5))
    history.record_end(tab.id, "ended", str(ended))
    assert child_facts.read_child_facts([tab]) == [ChildFacts(last_activity=100.0, tokens=5)]


def test_a_child_with_no_record_has_no_figures(child, tmp_path):
    tab, records = child
    records[tab.id] = tmp_path / "not-written-yet.jsonl"
    assert child_facts.read_child_facts([tab]) == [ChildFacts(last_activity=None, tokens=None)]
