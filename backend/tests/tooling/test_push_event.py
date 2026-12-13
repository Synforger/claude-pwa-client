"""The commit a push started from (`scripts/ci/push_event.py`), read from the push's event file."""
from __future__ import annotations

import json

from scripts.ci.push_event import NO_COMMIT, read_before


def test_the_commit_before_a_push_is_read_from_the_event_file(tmp_path):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"before": "a" * 40, "after": "b" * 40}), encoding="utf-8")
    assert read_before(str(event)) == "a" * 40


def test_a_file_that_is_missing_unreadable_or_names_no_commit_gives_none(tmp_path):
    event = tmp_path / "event.json"
    assert read_before(None) is None and read_before(str(event)) is None
    event.write_text("not json", encoding="utf-8")
    assert read_before(str(event)) is None
    event.write_text(json.dumps({"before": NO_COMMIT}), encoding="utf-8")
    assert read_before(str(event)) is None
    event.write_text(json.dumps({"after": "b" * 40}), encoding="utf-8")
    assert read_before(str(event)) is None
