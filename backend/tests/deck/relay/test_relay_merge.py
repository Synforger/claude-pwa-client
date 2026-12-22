"""The answer of a door that reads several books with the other machine's answer put in (`backend/deck/relay/relay_merge.py`). Pure."""
from __future__ import annotations

from backend.deck.relay import relay_merge

AMOUNTS = {"head_pct": 1.0, "children_pct": 2.0, "hours": 3.0, "pct": 3.0}


def test_the_other_machines_rows_come_after_this_machines_and_the_counts_add():
    local = {"ok": True, "tier": "t", "books": ["company"], "items": [{"id": 1}], "provisional_count": 1, "back_marked": [], "missing_summary": [], "off_rule": [{"id": 1}], "changes": [{"id": "c"}]}
    remote = {"ok": True, "tier": "t", "books": ["personal"], "items": [{"id": 7}], "provisional_count": 2, "back_marked": [{"id": 8}], "missing_summary": [], "off_rule": [], "changes": [{"id": "other"}]}
    merged = relay_merge.merge_mine(local, [remote])
    assert merged["books"] == ["company", "personal"] and [row["id"] for row in merged["items"]] == [1, 7]
    assert merged["provisional_count"] == 3 and merged["back_marked"] == [{"id": 8}] and merged["off_rule"] == [{"id": 1}]
    assert merged["changes"] == [{"id": "c"}], "the changes of Deck are told by this machine, once"
    assert relay_merge.merge_missing_summary_count({"count": 1}, [{"count": 2}, {"count": 4}]) == {"count": 7}
    assert relay_merge.merge_marks({"marks": []}, [{"marks": [1]}]) == {"marks": [1]}
    assert relay_merge.merge_proposals({"proposals": [1]}, [{"proposals": [2]}])["proposals"] == [1, 2]


def test_the_changes_of_both_machines_stand_newest_first_and_the_labels_once_by_name():
    local = {"changes": [{"at": "2026-12-02", "event_id": 1}]}
    merged = relay_merge.merge_changes(local, [{"changes": [{"at": "2026-12-03", "event_id": 5}, {"at": "2026-12-01", "event_id": 9}]}])
    assert [change["event_id"] for change in merged["changes"]] == [5, 1, 9]
    labels = relay_merge.merge_labels({"ok": True, "labels": [{"name": "b", "note": "here"}]}, [{"labels": [{"name": "a", "note": "x"}, {"name": "b", "note": "there"}]}])
    assert labels["labels"] == [{"name": "a", "note": "x"}, {"name": "b", "note": "there"}]


def test_the_outlook_adds_the_other_machines_rows_to_the_same_account_and_says_again_whether_it_is_over():
    entry = {"account": "personal", "remaining_pct": 5.0, "planned": AMOUNTS, "planned_open": {**AMOUNTS, "pct": 4.0}, "actual": AMOUNTS, "rows": 2, "over": False}
    part = {"account": "personal", "planned": AMOUNTS, "planned_open": {**AMOUNTS, "pct": 3.0}, "actual": AMOUNTS, "rows": 1}
    stranger = {"account": "other", "planned": AMOUNTS, "planned_open": AMOUNTS, "actual": AMOUNTS, "rows": 9}
    merged = relay_merge.merge_outlook({"ok": True, "accounts": [entry]}, [{"accounts": [part, stranger]}])["accounts"]
    assert len(merged) == 1 and merged[0]["rows"] == 3 and merged[0]["planned"]["pct"] == 6.0 and merged[0]["planned_open"]["pct"] == 7.0 and merged[0]["over"] is True
    unknown = relay_merge.merge_outlook({"accounts": [{**entry, "remaining_pct": None}]}, [{"accounts": [part]}])["accounts"][0]
    assert unknown["over"] is None
