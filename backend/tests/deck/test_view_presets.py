"""The named views of this machine's screen: kept in a file of the platform's root (`state/deck/view-presets.json`), read back as they were written, refused by the
field when they cannot be kept, and kept by no machine that has no root. The doors are `GET` and `PUT /deck/operator/view-presets`."""
from __future__ import annotations

import json

import pytest

from backend._common import paths
from backend.deck.refused import Refused
from backend.deck.store.view_presets import PRESETS_MAX, ViewPresets
from backend.tests.deck.deck_env import deck_env  # noqa: F401

DOOR = "/deck/operator/view-presets"
BOARD = {"kind": "table", "row_kind": "project", "group": ["theme", "state"], "sort": [{"column": "due", "direction": "asc"}], "columns": ["task", "assignee"]}
PRESET = {"name": "By theme", "screen": "tasks", "view": BOARD}


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A platform root, as the backend of a machine with one has."""
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path / "root")
    return tmp_path / "root"


def refused(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_nothing_is_kept_until_the_operator_keeps_something(deck_env, root) -> None:
    answer = deck_env.screen.get(DOOR)
    assert answer.status_code == 200
    assert answer.json() == {"ok": True, "available": True, "presets": [], "defaults": {}}
    assert not (root / "state" / "deck").exists()


def test_the_presets_and_the_defaults_are_kept_in_the_file_of_the_root_and_read_back(deck_env, root) -> None:
    other = {"name": "Closed too", "screen": "page", "view": {"kind": "kanban"}}
    put = deck_env.screen.put(DOOR, json={"presets": [PRESET, other], "defaults": {"tasks": "By theme"}})
    assert put.status_code == 200 and put.json()["defaults"] == {"tasks": "By theme"}
    kept = json.loads((root / "state" / "deck" / "view-presets.json").read_text(encoding="utf-8"))
    assert kept == {"presets": [PRESET, other], "defaults": {"tasks": "By theme"}}
    assert deck_env.screen.get(DOOR).json() == {"ok": True, "available": True, **kept}


def test_a_keeping_is_put_over_the_one_before_and_a_name_of_another_screen_may_repeat(deck_env, root) -> None:
    deck_env.screen.put(DOOR, json={"presets": [PRESET], "defaults": {"tasks": "By theme"}})
    again = {"presets": [{**PRESET, "screen": "page"}, PRESET], "defaults": {}}
    assert deck_env.screen.put(DOOR, json=again).status_code == 200
    assert deck_env.screen.get(DOOR).json()["presets"] == again["presets"]
    assert deck_env.screen.put(DOOR, json={"presets": [], "defaults": {}}).json()["presets"] == []


@pytest.mark.parametrize("body, wrong", [
    ({"presets": [{**PRESET, "name": " "}]}, "presets"), ({"presets": [{**PRESET, "name": "n" * 81}]}, "presets"), ({"presets": [{**PRESET, "screen": ""}]}, "presets"),
    ({"presets": [PRESET, PRESET]}, "presets"), ({"presets": [{**PRESET, "view": "table"}]}, "presets"), ({"presets": [{**PRESET, "colour": "red"}]}, "presets"),
    ({"presets": [{**PRESET, "view": {"note": "x" * 20_001}}]}, "presets"), ({"presets": [PRESET], "defaults": {"tasks": "Nothing of this name"}}, "defaults"),
    ({"presets": [PRESET], "defaults": {"page": "By theme"}}, "defaults"),
])
def test_what_cannot_be_kept_is_refused_by_the_field_and_the_old_keeping_stays(deck_env, root, body: dict, wrong: str) -> None:
    deck_env.screen.put(DOOR, json={"presets": [PRESET], "defaults": {"tasks": "By theme"}})
    refusal = deck_env.screen.put(DOOR, json=body)
    assert refusal.status_code == 400 and f"invalid_view_presets:{wrong}" in json.dumps(refusal.json())
    assert deck_env.screen.get(DOOR).json()["presets"] == [PRESET]


def test_more_presets_than_the_keeping_holds_are_refused(root) -> None:
    many = [{"name": f"view {number}", "screen": "tasks", "view": {}} for number in range(PRESETS_MAX + 1)]
    assert refused(lambda: ViewPresets(root / "presets.json").replace({"presets": many})) == ["invalid_view_presets:presets"]


def test_a_file_that_is_not_a_keeping_reads_as_nothing_kept(root) -> None:
    file = root / "presets.json"
    file.parent.mkdir(parents=True)
    file.write_text("not json", encoding="utf-8")
    assert ViewPresets(file).read() == {"presets": [], "defaults": {}}
    file.write_text(json.dumps({"presets": [{"name": "x"}], "defaults": {}}), encoding="utf-8")
    assert ViewPresets(file).read() == {"presets": [], "defaults": {}}


def test_a_machine_with_no_root_keeps_none_and_says_so(deck_env, monkeypatch) -> None:
    monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    assert deck_env.screen.get(DOOR).json() == {"ok": True, "available": False, "presets": [], "defaults": {}}
    refusal = deck_env.screen.put(DOOR, json={"presets": [PRESET]})
    assert refusal.status_code == 400 and "view_presets_not_kept" in json.dumps(refusal.json())
