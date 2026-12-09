"""Decides the machine's state against the load line from the state before and one measurement, for the load watch
(`load_watch.py`), the one place that decides it. Touches no file and runs no command.

The states (see `line_state.py`) and how each is entered and left:

    stop     entered when the memory pressure is at `pressure_stop` or more, or the tabs' own load (the CPU of all
             processes without the bundles outside the tabs, in cores) is at cores x `tab_ratio` or more; left when
             the tabs' own load is under cores x `tab_exit_ratio` and the pressure is under `pressure_stop`
    narrow   entered when the 1-minute load is at cores x `ratio` or more but the machine is not at `stop`; left when
             the 1-minute load is under cores x `exit_ratio`
    under    any other time

`stop` lies above `narrow`: a machine that leaves `stop` while its 1-minute load is still at cores x `exit_ratio` or
more is at `narrow`. A pressure that could not be read counts as under `pressure_stop`. A machine without a settings
file draws no line (the readers of the state stop nothing there either), so it is always `under`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.machine_load.line_config import LineConfig

UNDER, NARROW, STOP = "under", "narrow", "stop"


@dataclass(frozen=True)
class LineReading:
    """What one measurement says about the load: the core count, the 1-minute load, the tabs' own share of it and the
    memory pressure level (None = unknown)."""
    cores: int
    load1: float
    tab_load: float
    pressure: int | None


def reading_of(machine: dict) -> LineReading:
    """The reading of a `machine_load` part (`machine_view.machine_view`)."""
    return LineReading(cores=machine["cores"], load1=machine["load1"], tab_load=machine["tab_load"],
                       pressure=machine["pressure"])


def next_state(previous: str, reading: LineReading, config: LineConfig, *, is_config_found: bool) -> str:
    """The state after `previous` (any other word than `narrow` or `stop`, such as `unknown`, counts as `under`) for
    `reading` under `config`; `under` when no settings file was read (see the module docstring)."""
    if not is_config_found:
        return UNDER
    line_in = reading.cores * config.ratio
    line_out = reading.cores * config.exit_ratio
    tab_line_in = reading.cores * config.tab_ratio
    tab_line_out = reading.cores * config.tab_exit_ratio
    is_pressed = reading.pressure is not None and reading.pressure >= config.pressure_stop
    if is_pressed or reading.tab_load >= tab_line_in:
        return STOP
    if previous == STOP and reading.tab_load >= tab_line_out:
        return STOP
    if reading.load1 >= line_in:
        return NARROW
    if previous in (STOP, NARROW) and reading.load1 >= line_out:
        return NARROW
    return UNDER


def is_above(state: str) -> bool:
    """Whether `state` is above the line (`narrow` or `stop`)."""
    return state in (NARROW, STOP)
