"""The watchdog's one look: quiet while the backend answers, counts a silence, wakes the job once after the stall, lets a started job be, forgets when it answers."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from backend.tests.watchdog.fake_backends import answering_backend, nobody_listening, silent_backend
from backend.tests.watchdog.fake_launchctl import FakeLaunchctl
from backend.watchdog.watch_config import WatchConfig
from backend.watchdog.watch_judgement import Transition
from backend.watchdog.watch_run import run_once

LABEL = "com.example.backend"
START = 1_800_000_000.0
STALL_SEC = 180.0
MINUTE = 60.0
TEST_TIMEOUT_SEC = 0.15


@pytest.fixture
def launchctl(tmp_path: Path) -> FakeLaunchctl:
    return FakeLaunchctl(tmp_path / "bin")


@pytest.fixture
def state_file(tmp_path: Path) -> Path:
    return tmp_path / "state" / "watchdog" / f"{LABEL}.json"


def look(url: str, launchctl: FakeLaunchctl, state_file: Path, at: float) -> Transition:
    config = WatchConfig(url=url, label=LABEL, state_file=state_file, launchctl=str(launchctl.path),
                         stall_sec=STALL_SEC, timeout_sec=TEST_TIMEOUT_SEC)
    return run_once(config, now=at)


def test_nothing_is_done_or_said_while_the_backend_answers(launchctl, state_file, capsys):
    with answering_backend() as url:
        transitions = [look(url, launchctl, state_file, START + n * MINUTE) for n in range(5)]
    assert transitions == [Transition.NONE] * 5
    assert launchctl.calls() == []
    assert not state_file.exists()
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("url_kind", ["silent", "refused"])
def test_a_silence_shorter_than_the_stall_wakes_nothing(launchctl, state_file, capsys, url_kind):
    with silent_backend() as silent_url:
        url = silent_url if url_kind == "silent" else nobody_listening()
        transitions = [look(url, launchctl, state_file, START + seconds) for seconds in (0, 60, 120, 179)]
    assert transitions == [Transition.STOPPED, Transition.NONE, Transition.NONE, Transition.NONE]
    assert launchctl.calls() == []
    assert json.loads(state_file.read_text())["stalled_since"] == START
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1 and "no answer" in lines[0] and LABEL in lines[0]


def test_a_silence_of_the_stall_wakes_the_job_once(launchctl, state_file, capsys):
    uid = os.getuid()
    with silent_backend() as url:
        transitions = [look(url, launchctl, state_file, START + seconds) for seconds in (0, 60, 120, 180)]
    assert transitions[-1] is Transition.KICK
    assert launchctl.calls() == [["print", f"gui/{uid}/{LABEL}"], ["kickstart", "-k", f"gui/{uid}/{LABEL}"]]
    assert json.loads(state_file.read_text()) == {"kicked_at": START + 180}
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 2 and "no answer for 180s" in out[1] and "kickstart -k" in out[1]


def test_a_job_launchd_does_not_know_is_loaded_again(launchctl, state_file, capsys):
    uid = os.getuid()
    launchctl.set_loaded(False)
    plist = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    with silent_backend() as url:
        for seconds in (0, 180):
            look(url, launchctl, state_file, START + seconds)
    assert launchctl.calls() == [["print", f"gui/{uid}/{LABEL}"], ["bootstrap", f"gui/{uid}", str(plist)]]
    assert "bootstrap" in capsys.readouterr().out


def test_a_woken_job_is_let_alone_for_the_stall_and_then_counted_afresh(launchctl, state_file):
    with silent_backend() as url:
        look(url, launchctl, state_file, START)
        look(url, launchctl, state_file, START + STALL_SEC)
        woken = len(launchctl.calls())
        quiet = [look(url, launchctl, state_file, START + STALL_SEC + seconds) for seconds in (60, 120, 179)]
        assert quiet == [Transition.NONE] * 3
        assert len(launchctl.calls()) == woken
        assert "stalled_since" not in json.loads(state_file.read_text())

        counted = [look(url, launchctl, state_file, START + 2 * STALL_SEC + seconds) for seconds in (0, 120, 179)]
        assert counted == [Transition.STOPPED, Transition.NONE, Transition.NONE]
        assert len(launchctl.calls()) == woken
        assert look(url, launchctl, state_file, START + 3 * STALL_SEC) is Transition.KICK
    assert len(launchctl.calls()) == 2 * woken


def test_an_answer_after_a_silence_forgets_it(launchctl, state_file, capsys):
    with silent_backend() as silent_url, answering_backend() as answering_url:
        look(silent_url, launchctl, state_file, START)
        look(silent_url, launchctl, state_file, START + 60)
        assert state_file.exists()
        assert look(answering_url, launchctl, state_file, START + 120) is Transition.RECOVERED
        assert not state_file.exists()
        look(answering_url, launchctl, state_file, START + 180)
    assert launchctl.calls() == []
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2 and "answering again after 120s" in lines[1]


def test_an_answer_after_a_wake_forgets_the_wake_so_a_new_silence_counts_from_its_start(launchctl, state_file, capsys):
    with silent_backend() as silent_url, answering_backend() as answering_url:
        look(silent_url, launchctl, state_file, START)
        look(silent_url, launchctl, state_file, START + STALL_SEC)
        assert look(answering_url, launchctl, state_file, START + STALL_SEC + 60) is Transition.RECOVERED_AFTER_KICK
        assert not state_file.exists()
        assert look(silent_url, launchctl, state_file, START + STALL_SEC + 120) is Transition.STOPPED
    assert "answering again 60s after the wake" in capsys.readouterr().out
