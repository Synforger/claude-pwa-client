"""Reads the settings of the machine's load line (when the machine counts as overloaded, which bundles of processes are
listed, how often a watch looks), for `tabs capacity` and the load watch.

The settings live in the platform's `manifest/load-line.toml`; a machine may override single keys in
`config/platform/load-line.toml`, read on top of it (the way the platform's other toml files are layered). Both paths
are under `$AGENT_PLATFORM_ROOT`. The values are ratios of the core count and minutes, never a machine's numbers:

    [line]
    ratio = 1.5            # the line in of `narrow`: the 1-minute load >= cores x ratio
    exit_ratio = 1.2       # the line out of `narrow`: back under when the 1-minute load < cores x exit_ratio
    tab_ratio = 0.75       # the line in of `stop`: the tabs' own CPU in cores >= cores x tab_ratio
    tab_exit_ratio = 0.6   # the line out of `stop`: back under when the tabs' own CPU < cores x tab_exit_ratio
    pressure_stop = 4      # the memory pressure level (1 normal, 2 warning, 4 critical) that stops new heavy runs
    [bundles]
    cpu_percent = 50       # the CPU% sum from which a bundle is listed
    age_minutes = 10       # the age from which a watch wakes a bundle's owner
    notify_minutes = 15    # the time between two notices about one bundle
    [hook]
    note_minutes = 10      # the time between two `[load]` notes in one conversation above the line
    stale_minutes = 3      # a state file older than this is not believed
    [wake]
    interval_minutes = 1   # the time between two wakes of tabs that were stopped
    [notify]
    platform_tier = "projects/platform"   # the tier whose tab hears what no other tab can be told (none: nobody)

A missing file, or one that cannot be read or parsed, adds nothing; a key that is missing or is not a number keeps the
value below it (`platform_tier` is read only as a string that is not empty, and has no value below it: without it the
load watch has no last tab to tell). With neither file read, the values are the defaults of `LineConfig`, which are those of the sample.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

#: The platform's settings file, from the platform root
MANIFEST_FILE = Path("manifest/load-line.toml")
#: This machine's overrides, from the platform root
OVERRIDE_FILE = Path("config/platform/load-line.toml")
#: The table of the file → the keys it holds (each key is a field of `LineConfig`)
SECTIONS = {
    "line": ("ratio", "exit_ratio", "tab_ratio", "tab_exit_ratio", "pressure_stop"),
    "bundles": ("cpu_percent", "age_minutes", "notify_minutes"),
    "hook": ("note_minutes", "stale_minutes"),
    "wake": ("interval_minutes",),
    "notify": ("platform_tier",),
}
#: The keys read as text; every other key is read as a number
TEXT_KEYS = frozenset({"platform_tier"})


@dataclass(frozen=True)
class LineConfig:
    """The settings of the load line. See the module docstring for what each value means."""
    ratio: float = 1.5
    exit_ratio: float = 1.2
    tab_ratio: float = 0.75
    tab_exit_ratio: float = 0.6
    pressure_stop: int = 4
    cpu_percent: float = 50.0
    age_minutes: float = 10.0
    notify_minutes: float = 15.0
    note_minutes: float = 10.0
    stale_minutes: float = 3.0
    interval_minutes: float = 1.0
    platform_tier: str | None = None


def platform_root() -> Path | None:
    """The platform root (`$AGENT_PLATFORM_ROOT`), read at each call; None when it is not set."""
    raw = os.environ.get("AGENT_PLATFORM_ROOT")
    return Path(raw).expanduser() if raw else None


def read_line_config(root: Path | None = None) -> tuple[LineConfig, bool]:
    """The settings, with whether a settings file was read (False = the defaults, since neither file was read).
    `root` is the platform root, `$AGENT_PLATFORM_ROOT` when it is not given."""
    root = root if root is not None else platform_root()
    config, is_found = LineConfig(), False
    if root is None:
        return config, is_found
    for relative in (MANIFEST_FILE, OVERRIDE_FILE):
        table = _table_of(root / relative)
        if table is None:
            continue
        is_found = True
        config = replace(config, **_values_of(table))
    return config, is_found


def _table_of(path: Path) -> dict | None:
    """The parsed file, or None when it is missing or cannot be read or parsed."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None


def _values_of(table: dict) -> dict[str, float | int | str]:
    """The keys of `SECTIONS` that `table` sets to a value of their kind: a number (`true` and `false` are not
    numbers), or for `TEXT_KEYS` a string that is not empty."""
    values: dict[str, float | int | str] = {}
    for section, keys in SECTIONS.items():
        part = table.get(section)
        if not isinstance(part, dict):
            continue
        for key in keys:
            value = part.get(key)
            if key in TEXT_KEYS:
                if isinstance(value, str) and value.strip():
                    values[key] = value.strip()
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                values[key] = value
    return values
