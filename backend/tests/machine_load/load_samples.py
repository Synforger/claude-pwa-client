"""Sample machines for the tests of the load line, written as the files `CPC_LOAD_SAMPLE_FILE` names.

`OVERLOAD` is shaped after an overloaded machine: 8 cores at a 1-minute load of 14 (over the line of 12) and a
critical memory pressure. In it:

- a child tab's claude (pid 100) with an MCP server at 80% CPU and a `caffeinate` in its group: in no bundle
- the child's Bash tool shell (group 200) running `pytest -n 8`, three workers at 90%: the tab's heaviest bundle
- a busy loop the child started whose shell is gone (group 299, its parent is 1): an orphaned bundle of the child
- a virtual machine (group 400) at 110%: outside the tabs
- a window server (group 500) at 5% with a large memory: listed by memory only, as the pressure is critical
"""
from __future__ import annotations

import json
from pathlib import Path

CHILD = "ses_child00001"
HEAD = "ses_head000001"
TOOL_SHELL = ("/opt/homebrew/bin/bash -c source /srv/home/.claude/shell-snapshots/snapshot-bash-1-x.sh 2>/dev/null "
              "|| true && eval 'pytest -n 8 backend/tests' < /dev/null && pwd -P >| /tmp/claude-1-cwd")


def process(pid: int, group_id: int, parent_pid: int, cpu_percent: float, name: str, command: str, *,
            tab: str | None = None, parent_tab: str | None = None, rss_kb: int = 10240,
            elapsed_seconds: float | None = 60.0) -> dict:
    """One process of a sample file."""
    return {"pid": pid, "parent_pid": parent_pid, "group_id": group_id, "cpu_percent": cpu_percent, "rss_kb": rss_kb,
            "elapsed_seconds": elapsed_seconds, "name": name, "command": command, "tab": tab,
            "parent_tab": parent_tab}


OVERLOAD = {
    "load": [14.0, 10.0, 7.0],
    "cores": 8,
    "pressure": 4,
    "processes": [
        process(100, 100, 50, 5.0, "claude", "claude --add-dir /work", tab=CHILD, parent_tab=HEAD, rss_kb=400 * 1024),
        process(101, 100, 100, 80.0, "node", "node /mcp/server.js"),
        process(102, 100, 100, 0.0, "caffeinate", "caffeinate -i -t 300"),
        process(200, 200, 100, 0.0, "bash", TOOL_SHELL, tab=CHILD, parent_tab=HEAD, elapsed_seconds=900.0),
        *(process(pid, 200, 200, 90.0, "python3", "python3 -m pytest worker", tab=CHILD, parent_tab=HEAD)
          for pid in (201, 202, 203)),
        process(300, 299, 1, 60.0, "python3", "python3 -c while True: pass", tab=CHILD, elapsed_seconds=1200.0),
        process(400, 400, 1, 110.0, "QEMULauncher", "/Applications/UTM.app/QEMULauncher", rss_kb=4 * 1024 * 1024,
                elapsed_seconds=7200.0),
        process(500, 500, 1, 5.0, "WindowServer", "/System/WindowServer -daemon", rss_kb=600 * 1024),
    ],
    "cwds": {"100": "/agents/main", "200": "/work/repo", "300": "/work/repo", "400": "/"},
}

#: The saved tab list (`session_meta.json`) that names the tabs of `OVERLOAD`
SAVED_TABS = [
    {"id": CHILD, "title": "load list", "tier": "projects/AP", "parent_id": HEAD, "child": True},
    {"id": HEAD, "title": "AP", "tier": "projects/AP", "parent_id": None, "child": False},
]


def write_sample(folder: Path, sample: dict, name: str = "sample.json") -> Path:
    """`sample` written as a JSON file in `folder`."""
    path = folder / name
    path.write_text(json.dumps(sample), encoding="utf-8")
    return path


def write_saved_tabs(folder: Path) -> Path:
    """`SAVED_TABS` written as a `session_meta.json` in `folder`."""
    path = folder / "session_meta.json"
    path.write_text(json.dumps(SAVED_TABS), encoding="utf-8")
    return path
