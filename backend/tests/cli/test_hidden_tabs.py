"""`Sight` (`backend/cli/hidden_tabs.py`), the judgement `tabs list`, `tabs capacity` and the load watch share: it asks
the guard once per conversation, several at once, and loads its boundary table once per look. The guard's command and
the load of its table are replaced and counted, so no test calls the real guard."""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend.cli.hidden_tabs as hidden_tabs
from backend.cli.hidden_tabs import GUARD_ASKS_MAX, Place, Sight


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
