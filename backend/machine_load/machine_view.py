"""Turns a measured machine and its bundles into the `machine_load` part of `tabs capacity --json` (the shape of the
load watch's state file without `at` and `state`) and into lines for a person or an agent to read. Touches no file
and runs no command.

The `machine_load` part:

    {"cores": 8, "load1": 13.2, "load5": 9.8, "load15": 7.1, "pressure": 1,
     "outside_load": 2.1, "tab_load": 11.1, "tab_heavy_bundles": 1,
     "top": [{"outside": false, "name": "<the tab's title, or the program of a bundle outside the tabs>",
              "tier": "projects/AP", "tab": "ses_…", "parent": "ses_…" or null, "cwd": "…" or null,
              "command": "<the head of the command>", "processes": 3, "cpu_percent": 180.0, "rss_mb": 512.0,
              "age_seconds": 900, "orphaned": false}]}

`pressure` is null when the level is unknown. `top` is `BundleTotals.top`: the bundles at `cpu_percent` or more, most
CPU first, then, at a memory pressure of `pressure_stop` or more, the largest in memory.
"""
from __future__ import annotations

import os
import re

from backend.machine_load.bundles import TOP_COUNT, Bundle, BundleTotals, is_orphaned
from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_sample import MachineSample
from backend.machine_load.saved_tabs import SavedTab
from backend.rollover.tool_shells import command_of, is_tool_shell

#: The memory pressure level of the operating system → its name (the one Activity Monitor shows)
PRESSURE_NAMES = {1: "normal", 2: "warning", 4: "critical"}
#: The name of a pressure level that could not be read
UNKNOWN_PRESSURE = "UNKNOWN"
KB_PER_MB = 1024.0
#: Where the command of a Bash tool's shell starts in its command line
EVAL_START = "eval '"
#: The part of a bundle's line that stands for the working folder and the command hidden from the reader
HIDDEN_PLACE = "working folder and command hidden"


def machine_view(sample: MachineSample, bundle_totals: BundleTotals, tabs: dict[str, SavedTab]) -> dict:
    """The `machine_load` part (see the module docstring) of `sample`, its bundles' totals and the saved tabs."""
    return {
        "cores": sample.cores, "load1": round(sample.load1, 2), "load5": round(sample.load5, 2),
        "load15": round(sample.load15, 2), "pressure": sample.pressure,
        "outside_load": round(bundle_totals.outside_load, 2), "tab_load": round(bundle_totals.tab_load, 2),
        "tab_heavy_bundles": bundle_totals.tab_heavy_bundles,
        "top": [_entry(bundle, tabs) for bundle in bundle_totals.top],
    }


def machine_lines(machine: dict, config: LineConfig, *, is_config_found: bool) -> list[str]:
    """The `machine_load` part, with its `state`, as lines: one `load:` line, then the heavy bundles one a line (or one
    line saying there are none), then, at a memory pressure of `pressure_stop` or more, the largest in memory."""
    cores, pressure = machine["cores"], machine["pressure"]
    machine_load = machine["tab_load"] + machine["outside_load"]
    lines = [
        f"load: {machine['load1']:.2f} / {machine['load5']:.2f} / {machine['load15']:.2f} (1, 5, 15 min) on {cores} "
        f"cores; CPU {machine_load:.2f} (tabs' own {machine['tab_load']:.2f}, outside the tabs "
        f"{machine['outside_load']:.2f}); line {cores * config.tab_ratio:.1f} ({cores} cores x {config.tab_ratio:g}"
        + ("" if is_config_found else ", the defaults: no load-line.toml")
        + "); memory pressure "
        + ("?" if pressure is None else str(pressure)) + f" ({pressure_name(pressure)}); state {machine.get('state')}"]
    top = machine["top"]
    limit = min(len(top), TOP_COUNT)
    heavy_count = next((index for index, entry in enumerate(top[:limit]) if entry["cpu_percent"] < config.cpu_percent),
                       limit)
    if heavy_count:
        lines.append(f"heavy bundles {heavy_count} ({config.cpu_percent:g}% CPU or more, most first):")
    else:
        lines.append(f"heavy bundles 0 (none at {config.cpu_percent:g}% CPU or more)")
    lines += [bundle_line(entry) for entry in top[:heavy_count]]
    if top[heavy_count:]:
        lines.append(f"largest in memory (pressure {pressure} reaches {config.pressure_stop}):")
        lines += [bundle_line(entry) for entry in top[heavy_count:]]
    return lines


def pressure_name(level: int | None) -> str:
    """The name of a memory pressure level: `normal`, `warning`, `critical`, or `UNKNOWN`."""
    return PRESSURE_NAMES.get(level, UNKNOWN_PRESSURE) if level is not None else UNKNOWN_PRESSURE


def _entry(bundle: Bundle, tabs: dict[str, SavedTab]) -> dict:
    """One bundle of `top` as the `machine_load` part writes it."""
    saved = tabs.get(bundle.tab) if bundle.tab else None
    parent = bundle.parent_tab or (saved.parent_id if saved and saved.is_child else None)
    return {
        "outside": bundle.tab is None,
        "name": bundle.first.name if bundle.tab is None else (saved.title if saved else bundle.tab),
        "tier": saved.tier if saved else None, "tab": bundle.tab, "parent": parent, "cwd": bundle.cwd,
        "command": _command_head(bundle.first.command, bundle.first.name), "processes": bundle.process_count,
        "cpu_percent": round(bundle.cpu_percent, 1), "rss_mb": round(bundle.rss_kb / KB_PER_MB, 1),
        "age_seconds": None if bundle.age_seconds is None else int(bundle.age_seconds),
        "orphaned": is_orphaned(bundle),
    }


def _command_head(command: str, name: str) -> str:
    """The head of a bundle's command, whose program `name` stands for the program's full path: for a Bash tool's
    shell, the command the tool runs, also when the line `ps` gave stops before the command's end (then `command_of`
    finds no command and gives the shell's own line)."""
    start = command.find(EVAL_START)
    if is_tool_shell(command) and start >= 0 and command_of(command).startswith(command.split(None, 1)[0]):
        return command_of(command[start + len(EVAL_START):])
    found = re.search(f"/{re.escape(name)}(?= |$)", command) if command.startswith("/") and name else None
    return command_of(command[found.start() + 1:] if found else command)


def bundle_line(entry: dict) -> str:
    """One bundle as a line: owner | working folder | command | size | age | parent. A bundle whose working folder and
    command were hidden from the reader (`bundle_mask.py`) has one part saying so in their place."""
    if entry["outside"]:
        owner = f"outside the tabs: {entry['name']}"
    else:
        owner = (f"tab {entry['name']} ({entry['tier'] or 'tier ?'}, {entry['tab']}"
                 + (f", child of {entry['parent']}" if entry["parent"] else "") + ")")
    place = [HIDDEN_PLACE] if entry["command"] is None else [_home_short(entry["cwd"]), entry["command"]]
    parts = [owner, *place,
             f"{entry['processes']} process{'' if entry['processes'] == 1 else 'es'}, "
             f"{entry['cpu_percent']:.0f}% CPU, {entry['rss_mb']:.0f} MB", _age(entry["age_seconds"])]
    if not entry["outside"]:
        parts.append("orphaned (no parent)" if entry["orphaned"] else "parent running")
    return "  - " + " | ".join(parts)


def _home_short(cwd: str | None) -> str:
    """A working folder with the home folder written `~`; `cwd ?` when unknown."""
    if cwd is None:
        return "cwd ?"
    home = os.path.expanduser("~")
    return "~" + cwd[len(home):] if cwd == home or cwd.startswith(home + "/") else cwd


def _age(seconds: int | None) -> str:
    """How long a bundle has run: `2h05m`, `12m30s`, `40s`, or `age ?`."""
    if seconds is None:
        return "age ?"
    minutes, secs = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    return f"{minutes}m{secs:02d}s" if minutes else f"{secs}s"
