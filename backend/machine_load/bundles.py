"""Groups a measured process table into bundles and finds each bundle's owner, for `tabs capacity` and the load watch.
Touches no file and runs no command: the caller measures (`machine_sample.py`) and hands the table in.

A bundle is one process group: what a shell started together, which keeps its group id after the shell that started it
is gone. Its owner is the tab that started it, found in this order:

1. `PWA_SID` in the environment of the bundle's first process (the group's leader, else its oldest process)
2. `PWA_SID` of the nearest ancestor of that process that has one (the claude of a tab has it; programs of the system
   such as `/bin/sleep` show no environment, but their shell or their claude does)
3. `PWA_SID` of any other process of the bundle, then of the nearest ancestor of any of them
4. the working folder: only for the bundles the caller asks about (`with_cwd_owners`, one `lsof` run, so a few), the
   tab whose claude or other bundle works in that folder or the nearest folder above it, when that is one tab only

A bundle no step finds an owner for is outside the tabs (`outside`), named by its program. So is a bundle of the operator's
VS Code, whichever step would find an owner: an editor a tab's shell started (`code .`, which keeps the shell's
`PWA_SID`) or one that works in a tab's folder is the operator's, not the tab's. A tab's bundle whose first
processes have lost their parent (it is 1) is orphaned; for a bundle outside the tabs that says nothing (every
application's parent is 1), so it is never orphaned.

claude and the processes it keeps running are not in any bundle. Measured on macOS: a tab's claude is a process whose
program is named `claude` (its command line starts `claude …`, or the full path of the `claude` program), and it leads a
process group of its own; the MCP servers and the `caffeinate` it keeps running stay in that group. The shells its Bash
tool runs (and what they start) and its hooks each start a group of their own, so they are bundles of the tab.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_sample import MachineSample, ProcessFacts

#: The program name of Claude Code
CLAUDE_NAME = "claude"
#: The pid of the process that adopts a process whose parent is gone
ADOPTER_PID = 1
#: How many bundles a list of `top` holds
TOP_COUNT = 10
#: How far up an ancestor is looked for (a guard against a broken table)
ANCESTOR_DEPTH = 64
#: What a command line of VS Code holds: its application folder on macOS (the main process and every helper run from
#: inside it) and the folder its extensions' own programs (language servers) run from
EDITOR_MARKS = ("Visual Studio Code.app/", "/.vscode/extensions/")


@dataclass(frozen=True)
class Bundle:
    """One process group outside claude.

    group_id:        the process group's id
    first:           the process that stands for it: the group's leader, else its oldest process
    process_count:   how many processes it has
    cpu_percent:     the sum of its processes' CPU%
    rss_kb:          the sum of its processes' resident memory
    age_seconds:     how long its oldest process has run, None when no process's time could be read
    has_lost_parent: whether a process of it whose parent is not in it has lost that parent (the parent is 1)
    is_editor:       whether a process of it is the operator's VS Code or one of its extensions' programs
    tab:             the owning tab's id, None when it is outside the tabs
    parent_tab:      the owner's parent tab, as the environment that named the owner says (None when it says nothing)
    cwd:             the first process's working folder, None until `with_cwd_owners` read it
    """
    group_id: int
    first: ProcessFacts
    process_count: int
    cpu_percent: float
    rss_kb: int
    age_seconds: float | None
    has_lost_parent: bool
    is_editor: bool = False
    tab: str | None = None
    parent_tab: str | None = None
    cwd: str | None = None


@dataclass(frozen=True)
class BundleTotals:
    """What the bundles add up to.

    outside_load:      the CPU% of the bundles outside the tabs, in cores (÷ 100)
    tab_load:          the tabs' own CPU in cores: the CPU% of all processes (÷ 100, claude and its MCP servers
                       included) without `outside_load`, never under 0; the machine's CPU is `tab_load` plus
                       `outside_load`
    tab_heavy_bundles: how many bundles of tabs reach `cpu_percent`
    top:               the bundles that reach `cpu_percent`, most CPU first, `TOP_COUNT` at most; at a memory
                       pressure of `pressure_stop` or more, followed by the `TOP_COUNT` largest in memory not in it yet
    """
    outside_load: float
    tab_load: float
    tab_heavy_bundles: int
    top: tuple[Bundle, ...]


def is_orphaned(bundle: Bundle) -> bool:
    """Whether a tab's bundle has lost the parent of its first processes (never for a bundle outside the tabs)."""
    return bundle.tab is not None and bundle.has_lost_parent


def is_claude(row: ProcessFacts) -> bool:
    """Whether a process is a claude."""
    return row.name == CLAUDE_NAME


def is_editor(row: ProcessFacts) -> bool:
    """Whether a process is the operator's VS Code or a program one of its extensions runs."""
    return any(mark in row.command for mark in EDITOR_MARKS)


def bundles_of(sample: MachineSample) -> list[Bundle]:
    """The bundles of `sample`'s processes, each with the owner the steps 1 to 3 find."""
    by_pid = {row.pid: row for row in sample.processes}
    claude_groups = {row.pid for row in sample.processes if is_claude(row)}
    groups: dict[int, list[ProcessFacts]] = {}
    for row in sample.processes:
        if not is_claude(row) and row.group_id not in claude_groups:
            groups.setdefault(row.group_id, []).append(row)
    bundles = []
    for group_id, rows in groups.items():
        bundle = _bundle_of(group_id, rows)
        owner = None if bundle.is_editor else _owner(bundle.first, rows, by_pid)
        bundles.append(bundle if owner is None else replace(bundle, tab=owner.tab, parent_tab=owner.parent_tab))
    return bundles


def shown(bundles: list[Bundle], config: LineConfig, pressure: int | None) -> tuple[Bundle, ...]:
    """The bundles `top` lists (see `BundleTotals.top`)."""
    heavy = sorted((bundle for bundle in bundles if bundle.cpu_percent >= config.cpu_percent),
                   key=lambda bundle: bundle.cpu_percent, reverse=True)[:TOP_COUNT]
    if pressure is None or pressure < config.pressure_stop:
        return tuple(heavy)
    listed = {bundle.group_id for bundle in heavy}
    largest = sorted((bundle for bundle in bundles if bundle.group_id not in listed),
                     key=lambda bundle: bundle.rss_kb, reverse=True)[:TOP_COUNT]
    return (*heavy, *largest)


def cwd_pids(bundles: tuple[Bundle, ...], sample: MachineSample) -> list[int]:
    """The processes whose working folders `with_cwd_owners` needs: the first process of each of `bundles` and every
    claude of a tab."""
    return [bundle.first.pid for bundle in bundles] + [row.pid for row in sample.processes
                                                         if is_claude(row) and row.tab]


def with_cwd_owners(bundles: list[Bundle], asked: tuple[Bundle, ...], cwds: dict[int, str],
                    sample: MachineSample) -> list[Bundle]:
    """`bundles` with the working folder of each of `asked` set, and an owner (step 4) for those of them outside the
    tabs. `cwds` is the working folder of each pid of `cwd_pids`."""
    asked_ids = {bundle.group_id for bundle in asked}
    places = [(cwds[row.pid], row.tab) for row in sample.processes if is_claude(row) and row.tab and row.pid in cwds]
    places += [(cwds[bundle.first.pid], bundle.tab) for bundle in asked
               if bundle.tab and bundle.first.pid in cwds]
    result = []
    for bundle in bundles:
        cwd = cwds.get(bundle.first.pid) if bundle.group_id in asked_ids else None
        if cwd is None:
            result.append(bundle)
            continue
        tab = bundle.tab or (None if bundle.is_editor else _tab_working_in(cwd, places))
        result.append(replace(bundle, cwd=cwd, tab=tab))
    return result


def totals(bundles: list[Bundle], sample: MachineSample, config: LineConfig) -> BundleTotals:
    """What `bundles` add up to in `sample`."""
    outside_load = sum(bundle.cpu_percent for bundle in bundles if bundle.tab is None) / 100
    all_load = sum(row.cpu_percent for row in sample.processes) / 100
    return BundleTotals(
        outside_load=outside_load, tab_load=max(all_load - outside_load, 0.0),
        tab_heavy_bundles=sum(1 for bundle in bundles if bundle.tab is not None
                              and bundle.cpu_percent >= config.cpu_percent),
        top=shown(bundles, config, sample.pressure))


def _bundle_of(group_id: int, rows: list[ProcessFacts]) -> Bundle:
    """The bundle of the processes `rows` of one group, with no owner yet."""
    pids = {row.pid for row in rows}
    ages = [row.elapsed_seconds for row in rows if row.elapsed_seconds is not None]
    leader = next((row for row in rows if row.pid == group_id), None)
    return Bundle(
        group_id=group_id, first=leader or max(rows, key=lambda row: row.elapsed_seconds or 0.0),
        process_count=len(rows), cpu_percent=sum(row.cpu_percent for row in rows),
        rss_kb=sum(row.rss_kb for row in rows), age_seconds=max(ages) if ages else None,
        has_lost_parent=any(row.parent_pid == ADOPTER_PID for row in rows if row.parent_pid not in pids),
        is_editor=any(is_editor(row) for row in rows))


def _owner(first: ProcessFacts, rows: list[ProcessFacts], by_pid: dict[int, ProcessFacts]) -> ProcessFacts | None:
    """The process whose environment names the owner of the bundle of `rows` (steps 1 to 3), None when none does."""
    if first.tab:
        return first
    found = _ancestor_with_tab(first, by_pid)
    if found is not None:
        return found
    others = [row for row in rows if row.pid != first.pid]
    found = next((row for row in others if row.tab), None)
    if found is not None:
        return found
    return next((ancestor for row in others if (ancestor := _ancestor_with_tab(row, by_pid)) is not None), None)


def _ancestor_with_tab(row: ProcessFacts, by_pid: dict[int, ProcessFacts]) -> ProcessFacts | None:
    """The nearest ancestor of `row` whose environment holds `PWA_SID`, None when there is none."""
    current = row
    for _ in range(ANCESTOR_DEPTH):
        parent = by_pid.get(current.parent_pid)
        if parent is None or parent.pid == current.pid:
            return None
        if parent.tab:
            return parent
        current = parent
    return None


def _tab_working_in(cwd: str, places: list[tuple[str, str]]) -> str | None:
    """The one tab of `places` (folder, tab) whose folder is `cwd` or the nearest folder above it; None when no
    folder holds `cwd` or the nearest ones belong to more than one tab."""
    path = PurePosixPath(cwd)
    holding = [(len(PurePosixPath(folder).parts), tab) for folder, tab in places
               if path == PurePosixPath(folder) or PurePosixPath(folder) in path.parents]
    if not holding:
        return None
    nearest = max(depth for depth, _ in holding)
    tabs = {tab for depth, tab in holding if depth == nearest}
    return tabs.pop() if len(tabs) == 1 else None
