"""The heavy bundles are hidden from a tab the backend knows as `tabs list` hides their tabs from it, and from the
reader of the state file as from one that has read no boundary (`machine_load/reader_masks.py`). The guard is a fake
one (`guard_world.py`); each tab's conversation and tier folder are set by the test.

The second half is `Sight` (`backend/cli/hidden_tabs.py`), the judgement the masks and `tabs list` share: it asks the
guard once per conversation and loads its boundary table once per look. The guard's command and the load of its table
are replaced there and counted, so no test calls the real guard."""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend.cli.hidden_tabs as hidden_tabs
import backend.machine_load.reader_masks as reader_masks
from backend._common.state import register_session
from backend.cli.hidden_tabs import GUARD_ASKS_MAX, Place, Sight
from backend.machine_load.reader_masks import top_for_nobody, top_for_tab
from backend.tests.machine_load.guard_world import GuardWorld

HIDDEN_FIELDS = {"tier": "別の境界", "name": "(別の境界のタブ)", "cwd": None, "command": None}


@pytest.fixture
def world(tmp_path, monkeypatch, isolated_state):
    """A client boundary `client-x` around the folder `tiers/client-x`, a tab working there (`inside`), a tab of an
    open tier (`open`) and a viewer tab (`viewer`); each tab's conversation is `conv-<tab id>`."""
    guard = GuardWorld(tmp_path / "guard", monkeypatch)
    agent = tmp_path / "agent"
    folders = {"tiers/client-x": guard.boundary("client-x", agent / "tiers/client-x"),
               "tiers/open": agent / "tiers/open", "normal": agent}
    folders["tiers/open"].mkdir(parents=True)
    tabs = {"inside": register_session("agent_a", title="Client work", tier="tiers/client-x"),
            "open": register_session("agent_a", title="Open work", tier="tiers/open"),
            "viewer": register_session("agent_a", title="Viewer", tier="normal")}
    by_id = {tab.id: tab for tab in tabs.values()}
    monkeypatch.setattr(reader_masks, "tier_folder", lambda tab_id: folders[by_id[tab_id].tier])
    monkeypatch.setattr(reader_masks, "jsonl_path_for_session", lambda tab_id: Path(f"/records/conv-{tab_id}.jsonl"))
    return guard, tabs, folders


def _entry(tab: str | None, *, cwd: str | None = "/srv/work", name: str = "Client work") -> dict:
    return {"outside": tab is None, "name": name, "tier": None if tab is None else "tiers/x", "tab": tab,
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
    guard.outward("client-role", folders["tiers/client-x"])
    [hidden] = top_for_tab([_entry(tabs["inside"].id)], tabs["viewer"].id)
    assert hidden["name"] == "client-role" and hidden["tier"] == "別の境界" and hidden["cwd"] is None


def test_a_seen_tab_s_bundle_working_in_a_boundary_the_reader_does_not_know_loses_its_place(world):
    _, tabs, folders = world
    open_tab = _entry(tabs["open"].id, cwd=str(folders["tiers/client-x"]), name="Open work")
    [seen] = top_for_tab([open_tab], tabs["viewer"].id)
    assert (seen["name"], seen["tier"], seen["cwd"], seen["command"]) == ("Open work", "tiers/x", None, None)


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
    in_boundary = _entry(None, cwd=str(folders["tiers/client-x"] / "build"), name="python3")
    at_root, unread = _entry(None, cwd="/", name="QEMULauncher"), _entry(None, cwd=None, name="WindowServer")
    hidden, shown, no_folder = top_for_nobody([in_boundary, at_root, unread])
    assert (hidden["name"], hidden["cwd"], hidden["command"], hidden["tier"]) == ("python3", None, None, None)
    assert shown == at_root
    assert (no_folder["name"], no_folder["command"]) == ("WindowServer", None)
    assert top_for_tab([in_boundary], tabs["viewer"].id)[0]["command"] is None


class FakeGuard:
    """Counts the guard's `--covers` commands (and how many ran at once); answers by the exit code set per
    conversation (0 = covered)."""

    def __init__(self, monkeypatch, tmp_path: Path) -> None:
        peers = tmp_path / "peers.py"
        peers.write_text("", encoding="utf-8")
        monkeypatch.setattr(hidden_tabs, "PEERS", peers)
        monkeypatch.setattr(hidden_tabs.subprocess, "run", self._run)
        self.asked: list[str] = []
        self.exit_codes: dict[str, int] = {}
        self.peak = 0
        self._running = 0
        self._lock = threading.Lock()
        self._overlap = threading.Event()

    def _run(self, command: list[str], **_: object) -> subprocess.CompletedProcess:
        conversation = command[command.index("--covers") + 1]
        with self._lock:
            self.asked.append(conversation)
            self._running += 1
            self.peak = max(self.peak, self._running)
        self._overlap.wait(0.05)
        with self._lock:
            self._running -= 1
        return subprocess.CompletedProcess(command, self.exit_codes.get(conversation, 0))


class FakeScan:
    """Counts how many times the guard's boundary table is loaded; one boundary `secret` at `root`."""

    def __init__(self, monkeypatch, root: Path) -> None:
        self.loads = 0
        self.root = root
        monkeypatch.setattr(hidden_tabs, "load_corpus_scan", self._load)

    def _load(self) -> SimpleNamespace:
        self.loads += 1
        return SimpleNamespace(load_areas=lambda: {"secret": [self.root]},
                               unknown_areas=lambda read, areas: [name for name in areas if name not in read])


@pytest.fixture
def guard(monkeypatch, tmp_path) -> FakeGuard:
    return FakeGuard(monkeypatch, tmp_path)


@pytest.fixture
def scan(monkeypatch, tmp_path) -> FakeScan:
    (tmp_path / "secret/work").mkdir(parents=True)
    return FakeScan(monkeypatch, tmp_path / "secret")


def test_the_same_conversation_asked_twice_is_asked_of_the_guard_once(guard):
    sight = Sight("viewer")
    assert sight.known("other") is True and sight.known("other") is True
    assert guard.asked == ["other"]


def test_known_after_prefetch_does_not_ask_the_guard(guard):
    guard.exit_codes["b"] = 1
    sight = Sight("viewer")
    sight.prefetch(["a", "b", "a"])
    assert sorted(guard.asked) == ["a", "b"]
    assert (sight.known("a"), sight.known("b")) == (True, False)
    sight.prefetch(["a", "b"])
    assert sorted(guard.asked) == ["a", "b"]


def test_prefetch_asks_several_at_once_but_not_more_than_the_limit(guard):
    Sight("viewer").prefetch([f"c{number}" for number in range(GUARD_ASKS_MAX * 3)])
    assert 1 < guard.peak <= GUARD_ASKS_MAX


@pytest.mark.parametrize("failure", ["missing", "nonzero", "timeout", "cannot-run"])
def test_a_guard_that_cannot_answer_hides_the_tab_as_before(guard, monkeypatch, failure):
    if failure == "missing":
        monkeypatch.setattr(hidden_tabs, "PEERS", Path("/nonexistent/peers.py"))
    elif failure == "nonzero":
        guard.exit_codes["other"] = 3
    else:
        error = subprocess.TimeoutExpired("peers", 1) if failure == "timeout" else OSError("no such command")

        def fail(*_: object, **__: object) -> None:
            raise error
        monkeypatch.setattr(hidden_tabs.subprocess, "run", fail)
    sight = Sight("viewer")
    sight.prefetch(["other"])
    assert sight.known("other") is False
    assert sight.is_seen(Place("tiers/x", None, "other", 1), is_self=False) is False


def test_a_viewer_without_a_session_asks_the_guard_nothing(guard):
    sight = Sight(None)
    assert sight.known("other") is False
    assert guard.asked == []


def test_the_boundary_table_is_loaded_once_however_often_works_unknown_is_asked(scan, tmp_path):
    sight = Sight("viewer")
    assert [sight.works_unknown(tmp_path / "secret/work") for _ in range(5)] == [True] * 5
    assert sight.works_unknown(tmp_path) is False
    assert sight.works_unknown(None) is False
    assert scan.loads == 1


def test_a_table_that_cannot_be_loaded_hides_and_is_tried_once(monkeypatch, tmp_path):
    attempts: list[int] = []

    def broken() -> None:
        attempts.append(1)
        raise OSError("no guard")
    monkeypatch.setattr(hidden_tabs, "load_corpus_scan", broken)
    sight = Sight("viewer")
    assert sight.works_unknown(tmp_path) is True and sight.works_unknown(tmp_path) is True
    assert len(attempts) == 1


def test_a_viewer_without_a_session_hides_every_folder_without_loading_the_table(scan, tmp_path):
    assert Sight(None).works_unknown(tmp_path) is True
    assert scan.loads == 0


def test_another_sight_shares_no_memo(guard, scan, tmp_path):
    first, second = Sight("viewer"), Sight("viewer")
    first.known("other")
    first.works_unknown(tmp_path)
    second.known("other")
    second.works_unknown(tmp_path)
    assert guard.asked == ["other", "other"]
    assert scan.loads == 2


def test_the_functions_of_the_module_answer_through_a_new_sight_each_time(guard, scan, tmp_path):
    place = Place("tiers/x", tmp_path, "other", 1)
    assert hidden_tabs.known_to("viewer", "other") is True
    assert hidden_tabs.visible("viewer", place) is True
    assert hidden_tabs.is_seen(place, is_self=False, mine="viewer") is True
    assert hidden_tabs.works_unknown("viewer", tmp_path / "secret/work") is True
    assert guard.asked == ["other"] * 3
    assert scan.loads == 3


def test_only_a_tab_that_is_not_the_viewer_and_has_read_a_boundary_asks_the_guard(scan, tmp_path):
    sight = Sight("viewer")
    assert sight.asks_guard(Place("tiers/x", tmp_path, "c", 2), is_self=False) is True
    assert sight.asks_guard(Place("tiers/x", tmp_path, "c", 2), is_self=True) is False
    assert sight.asks_guard(Place("tiers/x", tmp_path, "c", 0), is_self=False) is False
    assert sight.asks_guard(Place(None, tmp_path, "c", 2), is_self=False) is False


def test_a_tab_in_a_boundary_the_viewer_does_not_know_is_hidden_without_asking_the_guard(guard, scan, tmp_path):
    sight = Sight("viewer")
    place = Place("tiers/x", tmp_path / "secret/work", "other", 2)
    assert sight.asks_guard(place, is_self=False) is False
    assert sight.is_seen(place, is_self=False) is False
    assert guard.asked == []
