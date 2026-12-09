"""Sample machines for the tests of the load line, written as the files `CPC_LOAD_SAMPLE_FILE` names.

`OVERLOAD` is shaped after an overloaded machine: 8 cores at a 1-minute load of 14 (over the line of 12) and a
critical memory pressure. In it:

- a child tab's claude (pid 100) with an MCP server at 80% CPU and a `caffeinate` in its group: in no bundle
- the child's Bash tool shell (group 200) running `pytest -n 8`, three workers at 90%: the tab's heaviest bundle
- a busy loop the child started whose shell is gone (group 299, its parent is 1): an orphaned bundle of the child
- a virtual machine (group 400) at 110%: outside the tabs
- a window server (group 500) at 5% with a large memory: listed by memory only, as the pressure is critical

`SPOTLIGHT` is shaped after the machine of the operator's report: 8 cores at a 1-minute load of 15.4, with the tabs
nearly idle. In it:

- three tab claudes with their MCP servers (groups 100, 110, 120), 9 processes at 3.7% CPU together: in no bundle
- Spotlight outside the tabs, three bundles at 301.8% CPU together: `mds` (group 600, 108.3%), `mds_stores`
  (group 610, 153.5%) and sixteen `mdworker_shared` (group 620, 2.5% each, 40.0%)

`TODAY` is shaped after the machine of the operator's second report: 8 cores at a 1-minute load of 9.38, no tab running
anything. In it:

- one tab claude with its MCP server (group 100), 1.5% CPU together: in no bundle
- Spotlight outside the tabs: `mds_stores` (group 610) at 194.0%, `mds` (group 600) at 68.0%, and `mdworker_shared`
  (group 620) at 0.2%, 2.62 cores together

`BUSY_OUTSIDE` is a machine whose 1-minute load is low while one program outside the tabs fills 6.5 of its 8 cores. In it:

- one tab claude (group 100) at 1.0% CPU: in no bundle
- a video encoder outside the tabs (group 700) at 650% CPU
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

SPOTLIGHT = {
    "load": [15.4, 12.0, 8.0],
    "cores": 8,
    "pressure": 1,
    "processes": [
        process(100, 100, 50, 1.0, "claude", "claude --add-dir /work", tab=HEAD),
        process(101, 100, 100, 0.9, "node", "node /mcp/server.js"),
        process(102, 100, 100, 0.6, "node", "node /mcp/other.js"),
        process(103, 100, 100, 0.2, "caffeinate", "caffeinate -i -t 300"),
        process(110, 110, 50, 0.5, "claude", "claude --add-dir /work", tab=CHILD, parent_tab=HEAD),
        process(111, 110, 110, 0.3, "node", "node /mcp/server.js"),
        process(120, 120, 50, 0.2, "claude", "claude --add-dir /work", tab="ses_other00001"),
        process(121, 120, 120, 0.0, "node", "node /mcp/server.js"),
        process(122, 120, 120, 0.0, "caffeinate", "caffeinate -i -t 300"),
        process(600, 600, 1, 108.3, "mds", "/System/Library/Frameworks/CoreServices.framework/mds",
                elapsed_seconds=7200.0),
        process(610, 610, 1, 153.5, "mds_stores", "/System/Library/Frameworks/CoreServices.framework/mds_stores",
                elapsed_seconds=7200.0),
        process(620, 620, 1, 2.5, "mdworker_shared", "/System/Library/Frameworks/mdworker_shared -s mdworker",
                elapsed_seconds=300.0),
        *(process(pid, 620, 1, 2.5, "mdworker_shared", "/System/Library/Frameworks/mdworker_shared -s mdworker",
                  elapsed_seconds=300.0) for pid in range(621, 636)),
    ],
    "cwds": {},
}

TODAY = {
    "load": [9.38, 12.32, 13.81],
    "cores": 8,
    "pressure": 1,
    "processes": [
        process(100, 100, 50, 1.0, "claude", "claude --add-dir /work", tab=HEAD),
        process(101, 100, 100, 0.5, "node", "node /mcp/server.js"),
        process(600, 600, 1, 68.0, "mds", "/System/Library/Frameworks/CoreServices.framework/mds",
                elapsed_seconds=7200.0),
        process(610, 610, 1, 194.0, "mds_stores", "/System/Library/Frameworks/CoreServices.framework/mds_stores",
                elapsed_seconds=7200.0),
        process(620, 620, 1, 0.2, "mdworker_shared", "/System/Library/Frameworks/mdworker_shared -s mdworker",
                elapsed_seconds=300.0),
    ],
    "cwds": {},
}

BUSY_OUTSIDE = {
    "load": [3.0, 3.0, 3.0],
    "cores": 8,
    "pressure": 1,
    "processes": [
        process(100, 100, 50, 1.0, "claude", "claude --add-dir /work", tab=HEAD),
        process(700, 700, 1, 650.0, "ffmpeg", "/opt/homebrew/bin/ffmpeg -i in.mov out.mp4", elapsed_seconds=600.0),
    ],
    "cwds": {},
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
