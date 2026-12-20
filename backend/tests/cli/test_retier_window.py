"""`cpc retier` (= `backend/cli/retier.py`), the window in which the backend is down: it is stopped, the folders are
moved, the state is copied and written, and it is started again on every way out. `launchctl` and the port are fakes;
no real service is touched."""

from __future__ import annotations

import plistlib
import subprocess

import pytest

from backend._common import paths
from backend.cli import retier, retier_changes, retier_service
from backend.tests.cli import retier_sample
from backend.tests.cli.retier_sample import NEW_SUB, OLD_TOP, Sample

LABEL = "com.example.backend"


class FakeLaunchd:
    """launchd with one service. `events` takes each verb, and whatever else the test records, in order."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.is_loaded = True
        self.leaves = True
        self.takes_it_back = True

    def __call__(self, verb: str, *arguments: str) -> int:
        self.events.append(verb)
        if verb == "bootout":
            self.is_loaded = not self.leaves
            return 0
        if verb == "bootstrap":
            if self.is_loaded or not self.takes_it_back:
                return 5
            self.is_loaded = True
            return 0
        return 0 if self.is_loaded else retier_service.NO_SUCH_SERVICE


def write_plist(sample: Sample, label: str, *, folder=None, port: str = "8123", environment: dict | None = None):
    content = {"Label": label, "WorkingDirectory": str(folder or retier_service.REPO_ROOT),
               "ProgramArguments": ["/env/bin/uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", port]}
    if environment:
        content["EnvironmentVariables"] = environment
    (sample.launch_agents / f"{label}.plist").write_bytes(plistlib.dumps(content))


@pytest.fixture
def sample(tmp_path, monkeypatch) -> Sample:
    made = retier_sample.make_sample(tmp_path, monkeypatch)
    write_plist(made, LABEL)
    write_plist(made, "com.example.other-checkout", folder=tmp_path)
    (made.launch_agents / "broken.plist").write_text("not a plist", encoding="utf-8")
    return made


@pytest.fixture
def launchd(monkeypatch) -> FakeLaunchd:
    fake = FakeLaunchd()
    monkeypatch.setattr(retier_service, "launchctl", fake)
    monkeypatch.setattr(retier_service, "STOP_WAIT_SEC", 0.05)
    monkeypatch.setattr(retier_service, "STOP_POLL_SEC", 0.01)
    monkeypatch.setattr(retier_service, "START_PAUSE_SEC", 0)
    return fake


def record_steps(monkeypatch, events: list[str]) -> None:
    """Note in `events` when the folders are moved, the copies taken and the files written, and which port is asked."""
    run, backup, apply = subprocess.run, retier_changes.backup, retier_changes.apply
    monkeypatch.setattr(retier.subprocess, "run", lambda *a, **k: events.append("move") or run(*a, **k))
    monkeypatch.setattr(retier_changes, "backup", lambda *a: events.append("backup") or backup(*a))
    monkeypatch.setattr(retier_changes, "apply", lambda *a: events.append("write") or apply(*a))
    monkeypatch.setattr(retier_service, "answers", lambda port: events.append(f"port {port}") or False)


def tab_tier(sample: Sample) -> str:
    return sample.read(paths.SESSION_META_PATH)[0]["tier"]


def test_it_stops_moves_copies_writes_and_starts_in_that_order(sample, launchd, monkeypatch):
    record_steps(monkeypatch, launchd.events)
    assert sample.run("--", *sample.move_command) == 0
    assert launchd.events == ["bootout", "print", "port 8123", "move", "backup", "write", "bootstrap"]
    assert tab_tier(sample) == NEW_SUB and launchd.is_loaded


def test_a_move_command_that_fails_leaves_the_state_and_starts_the_backend(sample, launchd, capsys):
    before = sample.written_files()
    assert sample.run("--", "/bin/sh", "-c", "exit 3") == 2
    assert "移す命令が失敗しました (exit 3)" in capsys.readouterr().err
    assert sample.written_files() == before
    assert launchd.events[-1] == "bootstrap" and launchd.is_loaded


def test_a_move_command_that_cannot_start_leaves_the_state_and_starts_the_backend(sample, launchd):
    before = sample.written_files()
    assert sample.run("--", "/no/such/command") == 2
    assert sample.written_files() == before and launchd.is_loaded


def test_a_write_that_fails_halfway_is_put_back_and_the_backend_started(sample, launchd, monkeypatch, capsys):
    sample.move_folders()
    before = sample.written_files()
    replace = retier_changes._replace

    def failing(path, content):
        # the configuration is written last, after the other files and the page box have their new form
        if path == paths.CONFIG_PATH:
            raise OSError("disk full")
        replace(path, content)

    monkeypatch.setattr(retier_changes, "_replace", failing)
    assert sample.run() == 1
    assert "控えから戻しました" in capsys.readouterr().out
    assert sample.written_files() == before
    assert launchd.events[-1] == "bootstrap" and launchd.is_loaded


def test_a_port_that_keeps_answering_writes_nothing_moves_nothing_and_starts_the_backend(sample, launchd, monkeypatch,
                                                                                       capsys):
    before = sample.written_files()
    monkeypatch.setattr(retier_service, "answers", lambda port: True)
    assert sample.run("--", *sample.move_command) == 2
    assert "port 8123 が答えます" in capsys.readouterr().err
    assert sample.written_files() == before and (sample.agent / OLD_TOP).is_dir()
    assert launchd.events[-1] == "bootstrap" and launchd.is_loaded


def test_a_service_that_does_not_leave_writes_nothing(sample, launchd, capsys):
    launchd.leaves = False
    before = sample.written_files()
    assert sample.run() == 2
    assert "backend が止まりません" in capsys.readouterr().err
    assert sample.written_files() == before and "bootstrap" in launchd.events


def test_an_interrupt_in_the_window_still_starts_the_backend(sample, launchd, monkeypatch):
    def interrupted(*_a, **_k):
        raise KeyboardInterrupt

    monkeypatch.setattr(retier.subprocess, "run", interrupted)
    with pytest.raises(KeyboardInterrupt):
        sample.run("--", "anything")
    assert launchd.events[-1] == "bootstrap" and launchd.is_loaded


def test_a_backend_that_does_not_come_back_is_said_and_fails(sample, launchd, capsys):
    sample.move_folders()
    launchd.takes_it_back = False
    assert sample.run() == 1
    assert "backend を起こせませんでした" in capsys.readouterr().out
    assert launchd.events.count("bootstrap") == retier_service.START_ATTEMPTS


def test_a_dry_run_never_asks_launchd(sample, launchd):
    assert sample.run("--dry-run", "--", *sample.move_command) == 0
    assert launchd.events == [] and (sample.agent / OLD_TOP).is_dir()


# --- which service ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("count", [0, 2])
def test_none_or_two_services_of_this_checkout_ask_for_a_label_and_touch_nothing(sample, launchd, capsys, count):
    if count == 0:
        (sample.launch_agents / f"{LABEL}.plist").unlink()
    else:
        write_plist(sample, "com.example.second")
    assert sample.run() == 2
    assert f"常駐が {count} 本" in capsys.readouterr().err
    assert launchd.events == []


def test_a_label_names_the_service_among_several(sample, launchd, monkeypatch):
    write_plist(sample, "com.example.second", port="8999")
    record_steps(monkeypatch, launchd.events)
    sample.move_folders()
    assert sample.run("--label", "com.example.second") == 0
    assert "port 8999" in launchd.events


@pytest.mark.parametrize("extra", [[], ["--stopped"]])
def test_a_label_nobody_has_is_refused(sample, launchd, capsys, extra):
    assert sample.run("--label", "com.example.nobody", *extra) == 2
    assert "LaunchAgent がありません" in capsys.readouterr().err
    assert launchd.events == []


def test_a_caller_that_stopped_the_backend_is_checked_on_the_service_s_port_and_left_to_start_it(sample, launchd,
                                                                                                 monkeypatch):
    record_steps(monkeypatch, launchd.events)
    sample.move_folders()
    assert sample.run("--stopped") == 0
    assert launchd.events == ["port 8123", "backup", "write"]


def test_a_service_that_reads_another_state_folder_is_refused(sample, launchd, tmp_path, capsys):
    write_plist(sample, LABEL, environment={"AGENT_PLATFORM_ROOT": str(tmp_path / "elsewhere")})
    assert sample.run() == 2
    assert "AGENT_PLATFORM_ROOT" in capsys.readouterr().err
    assert launchd.events == []
