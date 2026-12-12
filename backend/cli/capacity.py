"""`tabs capacity`: how much this machine holds now and how much room is left, before starting child tabs.

    tabs capacity [--machine] [--json]
                                the child limit of the settings (none unless the operator wrote one) and this tab's children,
                                the tabs and the claudes that run, the memory a running claude takes and the machine's memory,
                                and each account's usage, with a `warning:` line for accounts that are logged in to one login and one for the
                                compactions that ran before the rollover's close in the last 7 days, as plain numbers.
                                Then the machine's load: a `load:` line (the 1, 5 and 15 minute load averages, the
                                cores, the load line of the settings file `load-line.toml`, the memory pressure and
                                the state the client's load watch decided and wrote to its state file; this command
                                decides no state itself) and the heavy bundles of processes, one a line with the tab
                                that owns each. --json prints the backend's answer with the machine under `machine_load` (the
                                backend's `machine` is the machine's name); --machine prints the machine's part only,
                                without asking the backend, and with --json prints what `machine_load` holds, not
                                wrapped in it

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The door is `GET /capacity`
(`backend/routes/capacity.py`); the tab that asks is `PWA_SID` (= its children are counted). The machine is measured
here, not by the backend (`backend/machine_load/`), so `--machine` answers while the backend is down. A machine that cannot be measured
leaves the backend's part as it is, with `load: UNKNOWN` (and `machine_load` null); only `--machine` then ends with 1.
A failure goes to stderr as `tabs: <reason>` and the command ends with 1.

The heavy bundles are shown to the tab that asks (`PWA_SID`) as `tabs list` shows their tabs to it: a bundle of a tab
the list hides has the list's hidden tier and name cell and no working folder or command, and any other bundle but the
asking tab's own loses its working folder and command when that folder lies in a boundary the asking tab does not know
(`bundle_mask.py`). When the tabs cannot be judged (`--machine`, which asks the backend nothing, or a backend that gives
no list), every tab's bundle is hidden but those of the asking tab, its children and its parent (`PWA_PARENT_SID`).
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from collections.abc import Callable
from pathlib import Path

from backend.cli.hidden_tabs import Sight, hidden_name
from backend.machine_load.bundle_mask import is_kin, masked_top
from backend.machine_load.line_config import read_line_config
from backend.machine_load.line_state import read_line_state
from backend.machine_load.machine_now import read_machine
from backend.machine_load.machine_sample import SampleError
from backend.machine_load.machine_view import PRESSURE_NAMES, machine_lines

USAGE = "tabs capacity [--machine] [--json]"
#: The words `capacity` takes, each at most once and in any order
OPTIONS = {"--json", "--machine"}
#: Where `--json` puts the machine's part in the backend's answer
MACHINE_KEY = "machine_load"
GB = 1024.0


def run(argv: list[str], call: Callable[..., tuple[int, object]],
        hidden_tab_names: Callable[[set[str]], dict[str, str | None] | None],
        viewer_session: Callable[[], str | None]) -> int:
    """Run `tabs capacity` with `argv` (= the words after `capacity`). `hidden_tab_names` and `viewer_session` are the
    judgement of `tabs list` (`tabs.hidden_tab_names`, `tabs.viewer_session`)."""
    if len(set(argv)) != len(argv) or not set(argv) <= OPTIONS:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    as_json = "--json" in argv
    config, is_config_found = read_line_config()
    machine: dict | None = None
    try:
        measured = read_machine(config)
        tab_names = None if "--machine" in argv else hidden_tab_names(
            {entry["tab"] for entry in measured["top"] if not entry["outside"]})
        machine = {**measured, "top": seen_top(measured["top"], tab_names, viewer_session()),
                   "state": read_line_state(config, now=time.time())}
        machine_part = machine_lines(machine, config, is_config_found=is_config_found)
    except SampleError as error:
        print(f"tabs: the machine could not be measured: {error}", file=sys.stderr)
        if "--machine" in argv:
            return 1
        # The backend's part does not depend on the measurement, so it is still printed.
        machine_part = ["load: UNKNOWN (the machine could not be measured)"]
    if "--machine" in argv:
        print(json.dumps(machine, ensure_ascii=False, indent=2) if as_json else "\n".join(machine_part))
        return 0
    session = os.environ.get("PWA_SID")
    status, body = call("/capacity" + (f"?{urllib.parse.urlencode({'session': session})}" if session else ""))
    if status != 200 or not isinstance(body, dict):
        detail = body.get("detail") if isinstance(body, dict) else None
        message = detail.get("message") if isinstance(detail, dict) else detail
        print(f"tabs: the capacity could not be read ({status}): {message}", file=sys.stderr)
        return 1
    print(json.dumps({**body, MACHINE_KEY: machine}, ensure_ascii=False, indent=2) if as_json
          else "\n".join(lines_of(body) + machine_part))
    return 0


def seen_top(top: list[dict], tab_names: dict[str, str | None] | None, viewer: str | None) -> list[dict]:
    """`top` as the asking tab (claude session `viewer`) may read it. `tab_names` is `tabs.hidden_tab_names` of the
    bundles' tabs; None when the tabs cannot be judged, which hides every tab but the asking one's kin."""
    me, my_parent = os.environ.get("PWA_SID"), os.environ.get("PWA_PARENT_SID")
    unjudged = hidden_name({}, None)
    sight = Sight(viewer)

    def hidden_name_of(entry: dict) -> str | None:
        if tab_names is not None and entry["tab"] in tab_names:
            return tab_names[entry["tab"]]
        return None if is_kin(entry, me, my_parent) else unjudged

    return masked_top(top, own_tab=me, hidden_name_of=hidden_name_of,
                      is_folder_hidden=lambda cwd: sight.works_unknown(Path(cwd)))


def lines_of(view: dict) -> list[str]:
    """The answer of `GET /capacity` as lines for a person or an agent to read."""
    limit = view.get("child_sessions_max")
    children = view.get("children_of_caller")
    tabs = view.get("tabs") or {}
    memory = view.get("memory") or {}
    claude = view.get("claude_mb")
    level = memory.get("pressure_level")
    lines = [
        f"machine {view.get('machine')}: child tabs "
        + ("no limit" if limit is None else f"limit {limit} per tab")
        + ("" if children is None else f" (this tab has {children})"),
        f"tabs {tabs.get('total')}: claude running {tabs.get('with_claude')}, asleep {tabs.get('asleep')}, "
        f"no claude {tabs.get('without_claude')} (children {tabs.get('children')})",
        f"memory: {_gb(memory.get('available_mb'))} available of {_gb(memory.get('total_mb'))}, pressure "
        + ("unknown" if level is None else f"{level} ({PRESSURE_NAMES.get(level, '?')})")
        + f", swap {_gb(memory.get('swap_used_mb'))} used",
    ]
    if claude:
        lines.append(f"a running claude takes {claude['median']:.0f} MB (median of {claude['count']}; "
                     f"{claude['min']:.0f}-{claude['max']:.0f} MB), so the available memory holds about "
                     f"{view.get('claudes_fitting_available')} more")
    for account in view.get("accounts") or []:
        used = _used(account.get("usage") or {}, time.time())
        lines.append(f"account {account.get('id')}: {used}; claude running {account.get('tabs_with_claude')}")
    for group in view.get("same_login") or []:
        lines.append(f"warning: accounts {_named(group)} are logged in to the same account (a limit of one is a limit of "
                     "all, and a move between them gains nothing)")
    compacted = view.get("compacted_first") or []
    if compacted:
        latest = compacted[0]
        lines.append(f"warning: {len(compacted)} compaction(s) ran before the rollover's close in 7 days (latest "
                     f"{latest.get('at')} session={latest.get('session')} pre_tokens={latest.get('pre_tokens')} "
                     f"line_pct={latest.get('line_pct')})")
    return lines


def _named(ids: list[str]) -> str:
    """`a`, `a and b`, `a, b and c`."""
    return " and ".join([", ".join(ids[:-1]), ids[-1]] if len(ids) > 1 else ids)


def _used(usage: dict, now: float) -> str:
    """The windows that have a figure and have not reset. A window the account does not have is not named."""
    parts = []
    for name, field in (("5h", "five_hour"), ("7d", "seven_day")):
        pct, resets_at = usage.get(f"{field}_pct"), usage.get(f"{field}_resets_at")
        if not isinstance(pct, (int, float)) or (resets_at and resets_at <= now):
            continue
        parts.append(f"{name} {_pct(pct)} (resets {_at(resets_at or None)})")
    return ", ".join(parts) or "no usage yet"


def _gb(megabytes: float | None) -> str:
    return "?" if megabytes is None else f"{megabytes / GB:.1f} GB"


def _pct(value: float | None) -> str:
    return "?" if value is None else f"{value:.0f}%"


def _at(epoch_sec: float | None) -> str:
    return "?" if not isinstance(epoch_sec, (int, float)) else time.strftime("%m-%d %H:%M", time.localtime(epoch_sec))
