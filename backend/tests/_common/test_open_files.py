"""The limit on open files that the backend raises for itself when it starts."""
import resource
import subprocess
import sys
from pathlib import Path

import pytest

from backend._common import open_files

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def limits(monkeypatch):
    """The process's limits as a pair the test sets, so that the limits of the test run stay as they are."""
    held = {"now": (256, resource.RLIM_INFINITY)}
    monkeypatch.setattr(open_files.resource, "getrlimit", lambda _kind: held["now"])
    monkeypatch.setattr(open_files.resource, "setrlimit", lambda _kind, pair: held.update(now=pair))
    return held


def test_raises_the_limit_launchd_gives(limits):
    assert open_files.raise_open_file_limit(4096) == 4096
    assert limits["now"] == (4096, resource.RLIM_INFINITY)


def test_goes_no_higher_than_the_hard_limit(limits):
    limits["now"] = (256, 1024)
    assert open_files.raise_open_file_limit(4096) == 1024
    assert limits["now"] == (1024, 1024)


@pytest.mark.parametrize("soft", [8192, resource.RLIM_INFINITY])
def test_leaves_a_higher_limit_alone(limits, soft):
    limits["now"] = (soft, resource.RLIM_INFINITY)
    assert open_files.raise_open_file_limit(4096) == soft
    assert limits["now"][0] == soft


def test_a_refusal_keeps_the_backend_starting(limits, monkeypatch):
    def refuse(_kind, _pair):
        raise ValueError("not allowed to raise maximum limit")
    monkeypatch.setattr(open_files.resource, "setrlimit", refuse)
    assert open_files.raise_open_file_limit(4096) == 256


def test_a_process_started_at_256_can_hold_more_files_open():
    """The real system: a process of its own, started with the limit launchd gives, opens 600 files after the call."""
    code = (
        "import resource\n"
        "resource.setrlimit(resource.RLIMIT_NOFILE, (256, resource.getrlimit(resource.RLIMIT_NOFILE)[1]))\n"
        "from backend._common.open_files import raise_open_file_limit\n"
        "raise_open_file_limit()\n"
        "held = [open('/dev/null') for _ in range(600)]\n"
        "print(len(held))\n"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=30)
    assert done.stdout.strip() == "600", done.stderr[-500:]
