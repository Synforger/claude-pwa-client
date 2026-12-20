"""The messages the load watch sends to tabs, for `load_watch.py` and `child_bundles.py`. Touches no file.

Each starts with the line the client's own notices begin with (`CLIENT_NOTICE_OPENING`), so a reader can tell the
operator did not type it, followed by one block:

    <heavy-bundle …>         a bundle of a tab has run for `age_minutes` or more while the machine is above its load
                             line: the bundle, the machine's load and line, and the three answers to choose from
    <load-line-under>        the machine is back under its line, so the calls a hook stopped in this tab may go on, and
                             what the tab asked to be woken for (`tabs wait-load`) may be done
    <child-bundles-left …>   a child tab was closed or put to sleep and bundles it started still run
"""
from __future__ import annotations

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING
from backend.jsonl.jsonl_predicates import plain_text
from backend.machine_load.blocked_rows import WAIT_KIND
from backend.machine_load.bundles import Bundle
from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_view import bundle_line, pressure_name
from backend.machine_load.notice_routing import OWNER

HEAVY_TAG = "heavy-bundle"
UNDER_TAG = "load-line-under"
LEFT_TAG = "child-bundles-left"
#: How many stopped commands a wake names; the rest are counted
WAKE_COMMAND_COUNT = 5
#: How long the head of a stopped command is kept in a wake
COMMAND_HEAD_CHARS = 120
#: The words for why a tab other than the bundle's own is told
OWNER_ASLEEP, OWNER_GONE, STILL_RUNNING = "owner_asleep", "owner_gone", "still_running"
#: What happened to a child that left bundles
CLOSED, ASLEEP = "closed", "asleep"

_WHY = {
    STILL_RUNNING: "Its tab was told about it {notify:g} minutes ago and it still runs, so you are told too.",
    OWNER_ASLEEP: ("Its tab is asleep, and no sleeping tab is woken while the machine is above the line, so you are "
                   "told instead."),
    OWNER_GONE: "Its tab no longer exists, so you are told instead.",
}


def _attr(value: str) -> str:
    return value.replace('"', "'").replace("\n", " ")


def machine_summary(machine: dict, state: str, config: LineConfig) -> str:
    """The machine's load against its line in one sentence."""
    cores, pressure = machine["cores"], machine["pressure"]
    return (f"The machine is at state {state}: CPU {machine['tab_load'] + machine['outside_load']:.2f} of {cores} "
            f"cores (the tabs' own {machine['tab_load']:.2f}, outside the tabs {machine['outside_load']:.2f}), line "
            f"{cores * config.tab_ratio:.1f} ({cores} cores x {config.tab_ratio:g}); 1-minute load "
            f"{machine['load1']:.2f}; memory pressure {'?' if pressure is None else pressure} "
            f"({pressure_name(pressure)}).")


def heavy_bundle_notice(entry: dict, bundle: Bundle, machine: dict, state: str, config: LineConfig, *, role: str,
                        why: str | None, count: int) -> str:
    """The notice about the heavy bundle `entry` (its `top` entry; `bundle` the bundle itself) to a tab told as
    `role` (`notice_routing.OWNER`, `PARENT` or `PLATFORM`), `why` it is told when it is not the bundle's own tab
    (`STILL_RUNNING`, `OWNER_ASLEEP`, `OWNER_GONE`), as the `count`-th notice about the bundle."""
    whose = "this tab" if role == OWNER else f"tab {entry['name']} ({entry['tab']})"
    lines = [
        f"{OPENING}",
        f'<{HEAVY_TAG} tab="{_attr(entry["tab"] or "")}" name="{_attr(entry["name"])}" state="{state}" '
        f'notice="{count}">',
        f"A bundle of processes of {whose}, process group {bundle.group_id}, has run for {config.age_minutes:g} "
        f"minutes or more while the machine is above its load line.",
    ]
    if why is not None:
        lines.append(_WHY[why].format(notify=config.notify_minutes))
    lines += [
        bundle_line(entry),
        machine_summary(machine, state, config),
        "Choose one: stop it, run it again with fewer processes in parallel, or answer with the reason it has to go "
        f"on. While it runs above the line it is told about again every {config.notify_minutes:g} minutes.",
        'To wait for the load to fall instead, run `tabs wait-load "<what to do then>"` and end your turn: you are woken '
        "when the machine is back under the line.",
        f"</{HEAVY_TAG}>",
    ]
    return "\n".join(lines)


def wake_notice(rows: tuple[dict, ...]) -> str:
    """The wake of a tab whose calls a hook stopped while the machine was above its line, and whose own asks to be woken
    (`WAIT_KIND`) were made, both `rows` of the record C. The asks come first, each in full; the stopped commands are
    cut to `WAKE_COMMAND_COUNT`."""
    asked = [row for row in rows if row.get("kind") == WAIT_KIND]
    stopped = [row for row in rows if row.get("kind") != WAIT_KIND]
    lines = [f"{OPENING}", f"<{UNDER_TAG}>"]
    if asked:
        lines += ["The machine is back under its load line, and you asked to be woken when it was. What you said you "
                  "would do then:", *(f"  - {_asked_sentence(row)}" for row in asked)]
    if stopped:
        lines += ["The machine is back under its load line, so the commands a hook stopped in this tab above the line "
                  "may go on now:", *(f"  - {_command_head(row)}" for row in stopped[:WAKE_COMMAND_COUNT])]
        if len(stopped) > WAKE_COMMAND_COUNT:
            lines.append(f"  - and {len(stopped) - WAKE_COMMAND_COUNT} more")
    lines += ["Run again what still has to run, one heavy run at a time.", f"</{UNDER_TAG}>"]
    return "\n".join(lines)


def left_bundles_notice(child_id: str, title: str, event: str, entries: list[dict], bundles: list[Bundle], *,
                        is_parent: bool) -> str:
    """The list of the heavy bundles (`entries` of `top`, with their `bundles`) a child tab left when it was
    `event` (`CLOSED` or `ASLEEP`), to its parent (`is_parent`) or to the platform's tab."""
    happened = "was closed" if event == CLOSED else "was put to sleep"
    whose = "Your child tab" if is_parent else "The child tab"
    lines = [
        f"{OPENING}",
        f'<{LEFT_TAG} child="{_attr(child_id)}" title="{_attr(title)}" event="{event}">',
        f"{whose} {title} ({child_id}) {happened}, and these bundles of processes it started still run:",
        *(f"{bundle_line(entry)} | process group {bundle.group_id}" for entry, bundle in zip(entries, bundles)),
        "Stop the ones nobody needs any more (`kill -TERM -- -<process group>` ends a whole group).",
        f"</{LEFT_TAG}>",
    ]
    return "\n".join(lines)


def _asked_sentence(row: dict) -> str:
    """What a tab asked to be woken for, as it wrote it, made harmless inside the client's own tag (a tab that wrote
    the sentence of another tab's envelope cannot have it read as one)."""
    return plain_text(str(row.get("command") or "?"))


def _command_head(row: dict) -> str:
    """A stopped call's command, cut to `COMMAND_HEAD_CHARS`, with its working folder."""
    command = " ".join(str(row.get("command") or "?").split())
    if len(command) > COMMAND_HEAD_CHARS:
        command = command[:COMMAND_HEAD_CHARS - 1] + "…"
    cwd = row.get("cwd")
    return f"{command} (in {cwd})" if isinstance(cwd, str) and cwd else command
