"""`python -m backend.watchdog` as launchd starts it: one run, no output while the backend answers, a state file in the client's data folder by default."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from backend.tests.watchdog.fake_backends import answering_backend, nobody_listening
from backend.tests.watchdog.fake_launchctl import FakeLaunchctl

REPO_ROOT = Path(__file__).resolve().parents[3]
LABEL = "com.example.backend"


def start(tmp_path: Path, url: str, *extra: str) -> subprocess.CompletedProcess[str]:
    port = url.split(":")[2].split("/")[0]
    env = {**os.environ, "CPC_DATA_DIR": str(tmp_path / "data"), "CPC_SECRETS_DIR": str(tmp_path / "secrets"),
           "CPC_LOGS_DIR": str(tmp_path / "logs")}
    env.pop("AGENT_PLATFORM_ROOT", None)
    launchctl = FakeLaunchctl(tmp_path / "bin")
    return subprocess.run(
        [sys.executable, "-m", "backend.watchdog", "--port", port, "--label", LABEL, "--timeout-sec", "0.5",
         "--launchctl", str(launchctl.path), *extra],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=6, check=False,
    )


def test_a_run_against_an_answering_backend_ends_quietly_and_keeps_nothing(tmp_path):
    with answering_backend() as url:
        done = start(tmp_path, url)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert not (tmp_path / "data" / "watchdog").exists()


def test_a_run_against_a_silent_port_says_so_and_keeps_the_start_of_the_silence_in_the_data_folder(tmp_path):
    done = start(tmp_path, nobody_listening())
    assert done.returncode == 0 and done.stderr == ""
    assert done.stdout.count("\n") == 1 and "no answer" in done.stdout
    kept = json.loads((tmp_path / "data" / "watchdog" / f"{LABEL}.json").read_text())
    assert set(kept) == {"stalled_since"}


def test_the_state_file_can_be_named(tmp_path):
    named = tmp_path / "elsewhere" / "state.json"
    done = start(tmp_path, nobody_listening(), "--state-file", str(named))
    assert done.returncode == 0
    assert named.exists() and not (tmp_path / "data" / "watchdog").exists()
