"""`backend/machine_load/machine_sample.py`: the machine is measured from `ps`, or taken from a sample file."""
from __future__ import annotations

import os
import sys

import pytest

from backend.machine_load import machine_sample
from backend.machine_load.machine_sample import SampleError, processes_of, read_cwds, read_sample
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


def _no_command(*args, **kwargs):
    raise AssertionError("a command ran although a sample file was named")
