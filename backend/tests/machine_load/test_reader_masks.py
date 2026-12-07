"""The heavy bundles are hidden from a tab the backend knows as `tabs list` hides their tabs from it, and from the
reader of the state file as from one that has read no boundary (`machine_load/reader_masks.py`). The guard is a fake
one (`guard_world.py`); each tab's conversation and tier folder are set by the test."""
from __future__ import annotations

from pathlib import Path

import pytest

import backend.machine_load.reader_masks as reader_masks
from backend._common.state import register_session
from backend.machine_load.reader_masks import top_for_nobody, top_for_tab
from backend.tests.machine_load.guard_world import GuardWorld

HIDDEN_FIELDS = {"tier": "別の境界", "name": "(別の境界のタブ)", "cwd": None, "command": None}


@pytest.fixture
def world(tmp_path, monkeypatch, isolated_state):
    """A client boundary `client-x` around the folder `projects/client-x`, a tab working there (`inside`), a tab of an
    open tier (`open`) and a viewer tab (`viewer`); each tab's conversation is `conv-<tab id>`."""
    guard = GuardWorld(tmp_path / "guard", monkeypatch)
    agent = tmp_path / "agent"
    folders = {"projects/client-x": guard.boundary("client-x", agent / "projects/client-x"),
               "projects/open": agent / "projects/open", "normal": agent}
    folders["projects/open"].mkdir(parents=True)
    tabs = {"inside": register_session("agent_a", title="Client work", tier="projects/client-x"),
            "open": register_session("agent_a", title="Open work", tier="projects/open"),
            "viewer": register_session("agent_a", title="Viewer", tier="normal")}
    by_id = {tab.id: tab for tab in tabs.values()}
    monkeypatch.setattr(reader_masks, "tier_folder", lambda tab_id: folders[by_id[tab_id].tier])
    monkeypatch.setattr(reader_masks, "jsonl_path_for_session", lambda tab_id: Path(f"/records/conv-{tab_id}.jsonl"))
    return guard, tabs, folders


def _entry(tab: str | None, *, cwd: str | None = "/srv/work", name: str = "Client work") -> dict:
    return {"outside": tab is None, "name": name, "tier": None if tab is None else "projects/x", "tab": tab,
            "parent": None, "cwd": cwd, "command": "pytest -n 8", "processes": 3, "cpu_percent": 180.0,
            "rss_mb": 512.0, "age_seconds": 900, "orphaned": False}


def test_a_tab_in_a_boundary_the_reader_does_not_know_is_hidden_and_one_it_knows_is_not(world):
    guard, tabs, _ = world
    inside, open_tab = _entry(tabs["inside"].id), _entry(tabs["open"].id, name="Open work")
    hidden, shown = top_for_tab([inside, open_tab], tabs["viewer"].id)
    assert {key: hidden[key] for key in HIDDEN_FIELDS} == HIDDEN_FIELDS
    assert {key: hidden[key] for key in ("tab", "processes", "cpu_percent", "rss_mb", "age_seconds", "orphaned")} == {
        "tab": tabs["inside"].id, "processes": 3, "cpu_percent": 180.0, "rss_mb": 512.0, "age_seconds": 900,
        "orphaned": False}
    assert shown == open_tab
    guard.read(f"conv-{tabs['viewer'].id}", "client-x")
    assert top_for_tab([inside], tabs["viewer"].id) == [inside]


def test_a_tab_that_has_read_a_boundary_the_reader_has_not_is_hidden_even_in_an_open_tier(world):
    guard, tabs, _ = world
    guard.read(f"conv-{tabs['open'].id}", "client-x")
    [hidden] = top_for_tab([_entry(tabs["open"].id)], tabs["viewer"].id)
    assert hidden["tier"] == "別の境界" and hidden["command"] is None


def test_a_hidden_tab_whose_folder_has_an_outward_name_is_named_by_it(world):
    guard, tabs, folders = world
    guard.outward("client-role", folders["projects/client-x"])
    [hidden] = top_for_tab([_entry(tabs["inside"].id)], tabs["viewer"].id)
    assert hidden["name"] == "client-role" and hidden["tier"] == "別の境界" and hidden["cwd"] is None


def test_a_seen_tab_s_bundle_working_in_a_boundary_the_reader_does_not_know_loses_its_place(world):
    _, tabs, folders = world
    open_tab = _entry(tabs["open"].id, cwd=str(folders["projects/client-x"]), name="Open work")
    [seen] = top_for_tab([open_tab], tabs["viewer"].id)
    assert (seen["name"], seen["tier"], seen["cwd"], seen["command"]) == ("Open work", "projects/x", None, None)


def test_a_reader_sees_its_own_tab_and_a_tab_no_longer_listed_is_hidden(world):
    _, tabs, _ = world
    own = _entry(tabs["inside"].id)
    assert top_for_tab([own], tabs["inside"].id) == [own]
    [gone] = top_for_tab([_entry("ses_gone")], tabs["viewer"].id)
    assert {key: gone[key] for key in HIDDEN_FIELDS} == HIDDEN_FIELDS


def test_the_state_file_s_reader_sees_only_the_tabs_outside_every_boundary(world):
    guard, tabs, _ = world
    guard.read(f"conv-{tabs['viewer'].id}", "client-x")          # what a tab has read does not matter to it
    inside, open_tab = _entry(tabs["inside"].id), _entry(tabs["open"].id)
    hidden, shown = top_for_nobody([inside, open_tab])
    assert hidden["tier"] == "別の境界" and shown == open_tab
    [read] = top_for_nobody([_entry(tabs["viewer"].id)])
    assert read["tier"] == "別の境界"


def test_a_bundle_outside_the_tabs_loses_its_folder_and_command_in_a_boundary_or_unread(world):
    _, tabs, folders = world
    in_boundary = _entry(None, cwd=str(folders["projects/client-x"] / "build"), name="python3")
    at_root, unread = _entry(None, cwd="/", name="QEMULauncher"), _entry(None, cwd=None, name="WindowServer")
    hidden, shown, no_folder = top_for_nobody([in_boundary, at_root, unread])
    assert (hidden["name"], hidden["cwd"], hidden["command"], hidden["tier"]) == ("python3", None, None, None)
    assert shown == at_root
    assert (no_folder["name"], no_folder["command"]) == ("WindowServer", None)
    assert top_for_tab([in_boundary], tabs["viewer"].id)[0]["command"] is None
