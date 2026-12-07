"""Measures the machine once, for `tabs capacity` and the load watch: the load averages, the core count, the memory
pressure level and the table of every process, and, on request, the working folders of a few processes. Reads only;
asks the backend nothing, so it works while the backend is down.

The process table comes from three `ps` runs of about 20 ms each. `ps -E` appends a process's environment to its command
line with nothing that tells where the arguments end, so the environment is what the `-E` line has beyond the line
without it; and the name of the program (`comm`, which may hold spaces, as in `Google Chrome`) can only be read as the
last column of a run. Programs of the system (`/bin/sleep`, say) show no environment at all.

`ps` and `lsof` run with the characters read as UTF-8 and the numbers written the C way (`LC_CTYPE=UTF-8`,
`LC_NUMERIC=C`, without `LC_ALL`, which would override both): under `LC_ALL=C` they write every byte of a name outside
ASCII escaped (`ps` as `M-fM^W…`, `lsof` as `\xe6\x97…`), and under the operator's locale `ps` may write `99,2` for
99.2. `lsof` still escapes a backslash and the control characters (`\\`, `\n`, `\x01`), which `lsof_name` reads back.

The memory pressure level is `sysctl -n kern.memorystatus_vm_pressure_level` (1 normal, 2 warning, 4 critical, the
level Activity Monitor shows); any other answer, or none, is None. The backend's own reader of it
(`sleep/memory_sensor.py`) needs psutil, which the Python that runs `tabs` may not have.

With `CPC_LOAD_SAMPLE_FILE` naming a JSON file, nothing is measured and the file's values are used instead (for tests,
and for trying the load line without loading a real machine):

    {"load": [13.2, 9.8, 7.1],             the 1, 5 and 15 minute load averages
     "cores": 8,
     "pressure": 4,                          optional; anything but 1, 2 or 4 (or no key) is an unknown level
     "processes": [{"pid": 501, "parent_pid": 1, "group_id": 500, "cpu_percent": 99.5, "rss_kb": 20480,
                    "elapsed_seconds": 900, "name": "python3", "command": "python3 -c ...",
                    "tab": "ses_...", "parent_tab": null}],
     "cwds": {"501": "/srv/work"}}            optional: a process's working folder, as `read_cwds` would read it

In a process, `tab` and `parent_tab` are the values of `PWA_SID` and `PWA_PARENT_SID` in its environment (null when
absent); `elapsed_seconds` may be null.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from backend.rollover.tool_shells import seconds_of_elapsed

#: The environment variable that names a sample file to use instead of measuring
SAMPLE_FILE_ENV = "CPC_LOAD_SAMPLE_FILE"
#: The memory pressure levels the system answers
PRESSURE_LEVELS = (1, 2, 4)
PS_TIMEOUT_SEC = 5.0
LSOF_TIMEOUT_SEC = 5.0
SYSCTL_TIMEOUT_SEC = 2.0
#: The locale `ps` and `lsof` run with (see the module docstring); `LC_ALL` is taken out, as it overrides both
LOCALE = {"LC_CTYPE": "UTF-8", "LC_NUMERIC": "C"}
#: The escapes `lsof` writes in a name: a byte in hexadecimal, a backslash and the control characters it names
_LSOF_ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{2}|[\\bfnrt])")
_LSOF_CONTROLS = {"\\": b"\\", "b": b"\b", "f": b"\f", "n": b"\n", "r": b"\r", "t": b"\t"}
_TABLE = ["ps", "-axww", "-o", "pid=,ppid=,pgid=,%cpu=,rss=,etime=,comm="]
_COMMANDS = ["ps", "-axww", "-o", "pid=,command="]
_ENVIRONMENTS = ["ps", "-axEww", "-o", "pid=,command="]
_PRESSURE = ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"]
_TAB = re.compile(r"(?:^|\s)PWA_SID=(\S+)")
_PARENT_TAB = re.compile(r"(?:^|\s)PWA_PARENT_SID=(\S+)")


class SampleError(Exception):
    """The machine could not be measured, or the sample file could not be used."""


@dataclass(frozen=True)
class ProcessFacts:
    """One process as it is now.

    pid, parent_pid, group_id: its id, its parent's id (1 once the parent is gone) and its process group's id
    cpu_percent:     its share of one core (`ps`'s %cpu; 200 = two cores)
    rss_kb:          its resident memory in kilobytes
    elapsed_seconds: how long it has run, None when it could not be read
    name:            the name of its program (the last part of `comm`)
    command:         its command line, without the environment
    tab, parent_tab: `PWA_SID` and `PWA_PARENT_SID` of its environment, None when absent or not readable
    """
    pid: int
    parent_pid: int
    group_id: int
    cpu_percent: float
    rss_kb: int
    elapsed_seconds: float | None
    name: str
    command: str
    tab: str | None = None
    parent_tab: str | None = None


@dataclass(frozen=True)
class MachineSample:
    """The machine at one moment: `at` (epoch seconds), the 1, 5 and 15 minute load averages, the core count, the
    memory pressure level (None = unknown) and every process."""
    at: float
    load1: float
    load5: float
    load15: float
    cores: int
    pressure: int | None
    processes: tuple[ProcessFacts, ...]


def read_sample() -> MachineSample:
    """The machine now, or the sample file's values when `CPC_LOAD_SAMPLE_FILE` names one. Raises `SampleError`."""
    sample_file = os.environ.get(SAMPLE_FILE_ENV)
    if sample_file:
        return _sample_of(_sample_file(sample_file))
    load1, load5, load15 = os.getloadavg()
    return MachineSample(at=time.time(), load1=load1, load5=load5, load15=load15, cores=os.cpu_count() or 1,
                         pressure=_pressure_of(_output(_PRESSURE, SYSCTL_TIMEOUT_SEC, check=False)),
                         processes=processes_of(_output(_TABLE, PS_TIMEOUT_SEC), _output(_COMMANDS, PS_TIMEOUT_SEC),
                                                _output(_ENVIRONMENTS, PS_TIMEOUT_SEC)))


def read_cwds(pids: list[int]) -> dict[int, str]:
    """The working folder of each of `pids` that has one readable (one `lsof` run), or the sample file's `cwds` when
    `CPC_LOAD_SAMPLE_FILE` names one. A folder that cannot be read is left out."""
    if not pids:
        return {}
    sample_file = os.environ.get(SAMPLE_FILE_ENV)
    if sample_file:
        cwds = _sample_file(sample_file).get("cwds") or {}
        return {pid: cwds[str(pid)] for pid in pids if isinstance(cwds.get(str(pid)), str)}
    command = ["lsof", "-a", "-d", "cwd", "-p", ",".join(str(pid) for pid in sorted(set(pids))), "-Fn"]
    try:
        text = _output(command, LSOF_TIMEOUT_SEC, check=False)
    except SampleError:
        return {}
    return cwds_of(text)


def cwds_of(text: str) -> dict[int, str]:
    """The working folder of each process of what `lsof -Fn` printed (`p<pid>` then `n<name>` lines), with the
    names read back from `lsof`'s escapes (`lsof_name`)."""
    cwds: dict[int, str] = {}
    pid = None
    for line in text.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            cwds[pid] = lsof_name(line[1:])
    return cwds


def lsof_name(written: str) -> str:
    """A name as it is, from the way `lsof` wrote it: its escapes (`\\xe6`, `\\\\`, `\\n`) turned back into the
    bytes they stand for, read as UTF-8 (a byte that is not UTF-8 becomes U+FFFD)."""
    parts: list[bytes] = []
    end = 0
    for found in _LSOF_ESCAPE.finditer(written):
        parts.append(written[end:found.start()].encode("utf-8"))
        code = found.group(1)
        parts.append(bytes([int(code[1:], 16)]) if code.startswith("x") else _LSOF_CONTROLS[code])
        end = found.end()
    parts.append(written[end:].encode("utf-8"))
    return b"".join(parts).decode("utf-8", errors="replace")


def processes_of(table: str, commands: str, environments: str) -> tuple[ProcessFacts, ...]:
    """The processes of the three `ps` runs (see the module docstring). A row that cannot be read is left out."""
    command_of = dict(row for row in map(_pid_and_rest, commands.splitlines()) if row)
    environment_of = {}
    for line in environments.splitlines():
        found = _pid_and_rest(line)
        if found and (command := command_of.get(found[0])) is not None and found[1].startswith(command):
            environment_of[found[0]] = found[1][len(command):]
    processes = []
    for line in table.splitlines():
        fields = line.split(None, 6)
        if len(fields) < 7:
            continue
        try:
            pid, parent_pid, group_id, cpu, rss = (int(fields[0]), int(fields[1]), int(fields[2]), float(fields[3]),
                                                   int(fields[4]))
        except ValueError:
            continue
        environment = environment_of.get(pid, "")
        tab, parent_tab = _TAB.search(environment), _PARENT_TAB.search(environment)
        processes.append(ProcessFacts(
            pid=pid, parent_pid=parent_pid, group_id=group_id, cpu_percent=cpu, rss_kb=rss,
            elapsed_seconds=seconds_of_elapsed(fields[5]), name=Path(fields[6].strip()).name or fields[6].strip(),
            command=command_of.get(pid, fields[6].strip()), tab=tab.group(1) if tab else None,
            parent_tab=parent_tab.group(1) if parent_tab else None))
    return tuple(processes)


def _pid_and_rest(line: str) -> tuple[int, str] | None:
    """`(pid, the rest of the line)` of a `pid=,command=` row, None when the row has no pid."""
    fields = line.strip().split(None, 1)
    if not fields or not fields[0].isdigit():
        return None
    return int(fields[0]), fields[1] if len(fields) == 2 else ""


def _pressure_of(text: str) -> int | None:
    """The level `sysctl` printed, None when it is not one of `PRESSURE_LEVELS`."""
    value = text.strip()
    return int(value) if value.isdigit() and int(value) in PRESSURE_LEVELS else None


def _output(command: list[str], timeout_sec: float, *, check: bool = True) -> str:
    """What `command` prints. Raises `SampleError` when it cannot run, takes too long or (with `check`) fails."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout_sec, env=_locale_environment(), check=check)
    except (OSError, subprocess.SubprocessError) as error:
        raise SampleError(f"{command[0]} could not be run: {error}") from error
    return done.stdout


def _locale_environment() -> dict[str, str]:
    """This process's environment with `LOCALE` in place of `LC_ALL`."""
    return {**{name: value for name, value in os.environ.items() if name != "LC_ALL"}, **LOCALE}


def _sample_file(path: str) -> dict:
    """The parsed sample file. Raises `SampleError`."""
    try:
        sample = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise SampleError(f"the sample file {path} could not be read: {error}") from error
    if not isinstance(sample, dict):
        raise SampleError(f"the sample file {path} does not hold an object")
    return sample


def _sample_of(sample: dict) -> MachineSample:
    """The `MachineSample` a sample file describes. Raises `SampleError`."""
    try:
        load1, load5, load15 = (float(value) for value in sample["load"])
        pressure = sample.get("pressure")
        processes = tuple(ProcessFacts(
            pid=int(row["pid"]), parent_pid=int(row["parent_pid"]), group_id=int(row["group_id"]),
            cpu_percent=float(row["cpu_percent"]), rss_kb=int(row["rss_kb"]),
            elapsed_seconds=None if row.get("elapsed_seconds") is None else float(row["elapsed_seconds"]),
            name=str(row["name"]), command=str(row["command"]), tab=row.get("tab"), parent_tab=row.get("parent_tab"))
            for row in sample["processes"])
        return MachineSample(at=time.time(), load1=load1, load5=load5, load15=load15, cores=int(sample["cores"]),
                             pressure=pressure if pressure in PRESSURE_LEVELS and not isinstance(pressure, bool)
                             else None, processes=processes)
    except (KeyError, TypeError, ValueError) as error:
        raise SampleError(f"the sample file does not have the shape of a sample: {error!r}") from error
