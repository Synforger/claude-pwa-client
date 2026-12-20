"""`backend/machine_load/machine_sample.py`: the machine is measured from `ps`, or taken from a sample file."""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from backend.machine_load import machine_now, machine_sample
from backend.machine_load.line_config import LineConfig
from backend.machine_load.line_judge import STOP, next_state, reading_of
from backend.machine_load.machine_sample import SampleError, cwds_of, lsof_name, processes_of, read_cwds, read_sample
from backend.tests.machine_load.load_samples import OVERLOAD, write_sample

TABLE = """\
  100    50   100   5.0 409600    01:10:52 claude
 4242     1  4241  99.5  20480  1-02:03:04 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
 4300   100  4300   0,5   1024       00:07 /bin/sleep
 bad row
"""
COMMANDS = """\
  100 claude --settings {"a": "PWA_SID=ses_fake"}
 4242 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --type=gpu PWA_SID=ses_in_args
 4300 /bin/sleep 600
"""
ENVIRONMENTS = """\
  100 claude --settings {"a": "PWA_SID=ses_fake"} HOME=/srv/home PWA_SID=ses_real PWA_PARENT_SID=ses_parent
 4242 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --type=gpu PWA_SID=ses_in_args LANG=C
 4300 /bin/sleep 600
"""


def test_the_environment_is_what_the_line_has_beyond_the_command():
    claude, chrome = processes_of(TABLE, COMMANDS, ENVIRONMENTS)
    assert (claude.pid, claude.parent_pid, claude.group_id, claude.cpu_percent, claude.rss_kb) == (100, 50, 100, 5.0,
                                                                                                409600)
    assert (claude.name, claude.tab, claude.parent_tab, claude.elapsed_seconds) == ("claude", "ses_real",
                                                                                    "ses_parent", 4252.0)
    assert claude.command == 'claude --settings {"a": "PWA_SID=ses_fake"}'
    assert (chrome.name, chrome.tab, chrome.elapsed_seconds) == ("Google Chrome", None, 93784.0)


def test_a_row_that_cannot_be_read_is_left_out():
    assert [row.pid for row in processes_of(TABLE, COMMANDS, ENVIRONMENTS)] == [100, 4242]


def test_a_sample_file_is_used_instead_of_measuring(tmp_path, monkeypatch):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, OVERLOAD)))
    monkeypatch.setattr(machine_sample.subprocess, "run", _no_command)
    sample = read_sample()
    assert (sample.load1, sample.load5, sample.load15, sample.cores, sample.pressure) == (14.0, 10.0, 7.0, 8, 4)
    assert len(sample.processes) == len(OVERLOAD["processes"])
    assert sample.processes[0].tab == "ses_child00001" and sample.processes[0].parent_tab == "ses_head000001"
    assert read_cwds([200, 300, 999]) == {200: "/work/repo", 300: "/work/repo"}


@pytest.mark.parametrize("pressure", [0, 3, "4", True, None])
def test_a_pressure_other_than_1_2_or_4_is_unknown(tmp_path, monkeypatch, pressure):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, {**OVERLOAD, "pressure": pressure})))
    assert read_sample().pressure is None


@pytest.mark.parametrize("text", ["{", "[]", '{"load": [1, 2], "cores": 8, "processes": []}',
                                  '{"load": [1, 2, 3], "cores": 8, "processes": [{"pid": 1}]}'])
def test_a_sample_file_without_the_shape_of_a_sample_is_refused(tmp_path, monkeypatch, text):
    (tmp_path / "bad.json").write_text(text)
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(tmp_path / "bad.json"))
    with pytest.raises(SampleError):
        read_sample()


def test_a_missing_sample_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(tmp_path / "none.json"))
    with pytest.raises(SampleError, match="could not be read"):
        read_sample()


@pytest.mark.skipif(sys.platform != "darwin", reason="the pressure level and `ps -E` are read on macOS")
def test_the_real_machine_is_measured(monkeypatch):
    monkeypatch.delenv("CPC_LOAD_SAMPLE_FILE", raising=False)
    sample = read_sample()
    me = next(row for row in sample.processes if row.pid == os.getpid())
    assert sample.cores >= 1 and sample.load1 >= 0 and sample.pressure in (1, 2, 4)
    assert me.parent_pid == os.getppid() and me.name.lower().startswith("python")
    assert read_cwds([os.getpid()]) == {os.getpid(): os.getcwd()}



@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="`/proc/<pid>/environ` is read on Linux")
def test_the_real_linux_machine_reads_a_tab_from_a_process_s_environment(monkeypatch):
    monkeypatch.delenv("CPC_LOAD_SAMPLE_FILE", raising=False)
    child = subprocess.Popen(["sleep", "30"], env={**os.environ, "PWA_SID": "ses_linux", "PWA_PARENT_SID": "ses_head"})
    try:
        row = next(row for row in read_sample().processes if row.pid == child.pid)
    finally:
        child.kill()
        child.wait()
    assert (row.tab, row.parent_tab, row.command) == ("ses_linux", "ses_head", "sleep 30")


def _proc(tmp_path, environments: dict[int, bytes]):
    for pid, raw in environments.items():
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "environ").write_bytes(raw)
    return tmp_path


def test_linux_s_environments_are_read_from_proc_in_the_shape_ps_e_gives(tmp_path):
    proc = _proc(tmp_path, {100: b"HOME=/srv/home\0PWA_SID=ses_real\0PWA_PARENT_SID=ses_parent\0",
                            4242: b"LANG=C\0NOTE=two\nlines\0"})
    claude, chrome = processes_of(TABLE, COMMANDS, machine_sample.environments_of_proc(COMMANDS, proc))
    assert (claude.tab, claude.parent_tab) == ("ses_real", "ses_parent")
    assert claude.command == 'claude --settings {"a": "PWA_SID=ses_fake"}'      # the arguments are not the environment
    assert chrome.tab is None                                                    # `PWA_SID=` in its arguments is not one
    assert machine_sample.environments_of_proc(COMMANDS, proc).splitlines()[2] == "4300 /bin/sleep 600"   # none to read


def test_linux_reads_proc_and_runs_no_ps_e(mac, monkeypatch, tmp_path):
    monkeypatch.setattr(machine_sample.sys, "platform", "linux")
    monkeypatch.setattr(machine_sample, "PROC_ROOT", _proc(tmp_path, {7: b"PWA_SID=ses_proc\0"}))
    mac.ps = " 7 1 7 1.0 100 00:05 python3\n"
    monkeypatch.setattr(machine_sample, "_output", lambda command, *_a, **_k: (
        mac.ran.append(command) or (" 7 python3 -m x\n" if command[-1] == "pid=,command=" else mac.ps)))
    assert [row.tab for row in read_sample().processes] == ["ses_proc"]
    assert not any("-axEww" in command for command in mac.ran)


# --- the memory pressure level is read by a system call, and `ps` that runs out of time ---

@pytest.fixture
def mac(monkeypatch):
    """A macOS whose level is `levels.raw` and whose `ps` is `levels.ps` (a text, or an exception to raise)."""
    class Machine:
        raw: int | None = 1
        ps: object = ""
        ran: list[list[str]] = []
    machine = Machine()
    machine.ran = []
    monkeypatch.delenv("CPC_LOAD_SAMPLE_FILE", raising=False)
    monkeypatch.setattr(machine_sample.sys, "platform", "darwin")
    monkeypatch.setattr(machine_sample, "read_raw", lambda: machine.raw)
    monkeypatch.setattr(machine_sample, "read_level", lambda: machine.raw if machine.raw in (1, 2, 4) else None)

    def fake_run(command, **kwargs):
        machine.ran.append(command)
        if isinstance(machine.ps, Exception):
            raise machine.ps
        return subprocess.CompletedProcess(command, 0, stdout=machine.ps, stderr="")
    monkeypatch.setattr(machine_sample.subprocess, "run", fake_run)
    return machine


@pytest.mark.parametrize("raw, pressure", [(1, 1), (2, 2), (4, 4), (3, None), (0, None)])
def test_the_pressure_is_the_level_the_system_call_reads_and_unknown_when_it_is_not_1_2_or_4(mac, raw, pressure):
    mac.raw = raw
    assert read_sample().pressure == pressure
    assert not any(command[0] == "sysctl" for command in mac.ran)          # no `sysctl` is forked any more


def test_a_level_macos_cannot_read_is_a_sample_error_as_a_sysctl_that_could_not_run_was(mac):
    mac.raw = None
    with pytest.raises(SampleError, match="memory pressure level"):
        read_sample()


def test_another_system_has_an_unknown_pressure_and_is_still_measured(mac, monkeypatch):
    monkeypatch.setattr(machine_sample.sys, "platform", "linux")
    mac.raw = None
    assert read_sample().pressure is None


def test_ps_that_runs_out_of_time_at_the_line_that_stops_heavy_runs_leaves_a_sample_without_processes(mac):
    mac.raw, mac.ps = 4, subprocess.TimeoutExpired("ps", 5.0)
    sample = read_sample()
    assert (sample.pressure, sample.processes) == (4, ())


def test_ps_that_runs_out_of_time_under_the_line_is_still_a_sample_error(mac):
    mac.raw, mac.ps = 2, subprocess.TimeoutExpired("ps", 5.0)
    with pytest.raises(SampleError, match="ps could not be run"):
        read_sample()
    mac.raw = 3                                                           # an unknown level is not a stop either
    with pytest.raises(SampleError):
        read_sample()


def test_the_load_watch_reads_stop_from_a_sample_that_ps_left_without_processes(mac, monkeypatch):
    mac.raw, mac.ps = 4, subprocess.TimeoutExpired("ps", 5.0)
    monkeypatch.setattr(machine_now, "read_saved_tabs", lambda: {})
    monkeypatch.setattr(machine_now, "read_cwds", lambda _pids: {})
    config = LineConfig()
    machine, bundles = machine_now.read_machine_with_bundles(config)
    assert bundles == () and machine["pressure"] == 4
    assert next_state("under", reading_of(machine), config, is_config_found=True) == STOP


def _no_command(*args, **kwargs):
    raise AssertionError("a command ran although a sample file was named")


# --- names outside ASCII (`ps` and `lsof` run with UTF-8 characters and C numbers) ---

def test_a_process_with_a_japanese_path_is_read_as_written():
    table = " 4400  4300  4400  99.2  2048       12:00 /opt/python/bin/python3\n"
    commands = " 4400 python3 /srv/tiers/client-x/tiers/三番/回す.py\n"
    environments = " 4400 python3 /srv/tiers/client-x/tiers/三番/回す.py PWD=/srv/作業 PWA_SID=ses_日本\n"
    [row] = processes_of(table, commands, environments)
    assert row.command == "python3 /srv/tiers/client-x/tiers/三番/回す.py" and row.cpu_percent == 99.2
    assert row.tab == "ses_日本" and row.name == "python3"


def test_lsof_s_names_are_read_with_its_escapes_turned_back():
    text = ("p4400\nfcwd\nn/srv/tiers/アプリ/tiers/三番\n"
            "p4401\nfcwd\nn/srv/\\xe6\\x97\\xa5\\xe6\\x9c\\xac/back\\\\slash\\ttab\n"
            "p4402\nfcwd\nn/srv/broken\\xff\n")
    assert cwds_of(text) == {4400: "/srv/tiers/アプリ/tiers/三番", 4401: "/srv/日本/back\\slash\ttab",
                             4402: "/srv/broken\ufffd"}
    assert lsof_name("/plain/path") == "/plain/path"


def test_ps_and_lsof_run_with_utf_8_characters_and_c_numbers(monkeypatch):
    monkeypatch.setenv("LC_ALL", "fr_FR.UTF-8")
    seen = []

    def fake_run(command, **kwargs):
        seen.append(kwargs)
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    monkeypatch.setattr(machine_sample.subprocess, "run", fake_run)
    machine_sample._output(["ps"], 1.0)
    environment = seen[0]["env"]
    assert "LC_ALL" not in environment and environment["LC_CTYPE"] == "UTF-8" and environment["LC_NUMERIC"] == "C"
    assert seen[0]["encoding"] == "utf-8"


@pytest.mark.skipif(sys.platform != "darwin", reason="the escapes are those of macOS's `ps` and `lsof`")
def test_a_real_process_in_a_japanese_folder_is_read_with_its_name(tmp_path):
    folder = tmp_path / "日本語の作業" / "back\\slash"
    folder.mkdir(parents=True)
    script = folder / "回す.py"
    script.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    process = subprocess.Popen([sys.executable, str(script)], cwd=folder)
    try:
        for _ in range(50):
            row = next((row for row in read_sample().processes if row.pid == process.pid), None)
            if row is not None and str(script) in row.command:
                break
            time.sleep(0.1)
        assert row is not None and str(script) in row.command
        assert read_cwds([process.pid]) == {process.pid: os.path.realpath(folder)}
    finally:
        process.kill()
        process.wait()
