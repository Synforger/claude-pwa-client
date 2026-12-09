"""The load watch decides the machine's state against the load line from the state before and one measurement
(`machine_load/line_judge.py`): 8 cores at the sample's settings, so both `stop` (the tabs' own CPU) and `narrow` (the
machine's CPU, the tabs' own plus the outside) are entered at 6.0 cores and left under 4.8. The 1-minute load decides
nothing."""
from __future__ import annotations

import pytest

from backend.machine_load.line_config import LineConfig
from backend.machine_load.line_judge import LineReading, next_state

CONFIG = LineConfig()


def _reading(tab_load: float, outside_load: float = 0.0, pressure: int | None = 1) -> LineReading:
    return LineReading(cores=8, tab_load=tab_load, outside_load=outside_load, pressure=pressure)


@pytest.mark.parametrize(("previous", "tab_load", "outside_load", "pressure", "expected"), [
    # entering narrow, from under: the machine's CPU, whoever uses it
    ("under", 0.0, 5.5, 1, "under"),
    ("under", 0.0, 6.0, 1, "narrow"),             # the tabs run nothing, the outside fills the machine
    ("under", 0.5, 6.5, 1, "narrow"),
    ("under", 3.0, 2.75, 1, "under"),             # the two add up: 5.75
    ("under", 3.0, 3.0, 1, "narrow"),             # 6.0, though neither is at the line alone
    ("unknown", 0.5, 6.5, 1, "narrow"),           # a state the reader could not believe counts as under
    # entering stop, from under: the tabs' own CPU, whatever the outside uses
    ("under", 5.5, 0.0, 1, "under"),
    ("under", 6.0, 0.0, 1, "stop"),
    ("under", 6.0, 6.0, 1, "stop"),               # stop lies above narrow
    # memory pressure: only `pressure_stop` (4) stops, whatever the CPU
    ("under", 0.0, 0.0, 4, "stop"),
    ("under", 0.0, 0.0, 2, "under"),
    ("under", 0.0, 0.0, None, "under"),           # an unknown pressure stops nothing
    ("stop", 0.0, 0.0, 4, "stop"),                # and keeps the machine at stop while it lasts
    # leaving stop: the tabs' own CPU under the line out and the pressure under `pressure_stop`
    ("stop", 5.0, 0.0, 1, "stop"),                # 5.0 is under the line in but not under the line out
    ("stop", 4.8, 0.0, 1, "stop"),
    ("stop", 4.75, 0.0, 1, "under"),
    ("stop", 4.0, 1.0, 1, "narrow"),              # stop to narrow: the machine's 5.0 is not under the line out
    ("stop", 4.0, 2.0, 1, "narrow"),
    ("stop", 3.0, 1.5, 1, "under"),               # the machine's 4.5 is under the line out
    # leaving narrow: the machine's CPU under the line out
    ("narrow", 0.5, 5.0, 1, "narrow"),
    ("narrow", 0.5, 4.25, 1, "under"),
    ("narrow", 6.0, 0.5, 1, "stop"),              # narrow to stop: the tabs' own CPU reaches the line
    ("narrow", 0.5, 0.0, 4, "stop"),
])
def test_the_state_follows_the_lines_in_and_out(previous, tab_load, outside_load, pressure, expected):
    assert next_state(previous, _reading(tab_load, outside_load, pressure), CONFIG, is_config_found=True) == expected


@pytest.mark.parametrize("previous", ["under", "narrow", "stop", "unknown"])
def test_a_machine_without_a_settings_file_is_always_under(previous):
    assert next_state(previous, _reading(40.0, 40.0, pressure=4), CONFIG, is_config_found=False) == "under"


def test_both_lines_are_ratios_of_the_settings():
    config = LineConfig(tab_ratio=0.25, tab_exit_ratio=0.125)
    assert next_state("under", _reading(1.9), config, is_config_found=True) == "under"
    assert next_state("under", _reading(2.0), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(1.25), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(0.75), config, is_config_found=True) == "under"
    assert next_state("under", _reading(0.0, 1.9), config, is_config_found=True) == "under"
    assert next_state("under", _reading(0.0, 2.0), config, is_config_found=True) == "narrow"
    assert next_state("narrow", _reading(0.0, 1.25), config, is_config_found=True) == "narrow"
    assert next_state("narrow", _reading(0.0, 0.75), config, is_config_found=True) == "under"
