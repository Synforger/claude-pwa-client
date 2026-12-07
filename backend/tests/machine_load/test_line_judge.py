"""The load watch decides the machine's state against the load line from the state before and one measurement
(`machine_load/line_judge.py`): 8 cores at the sample's settings, so the line in is 12 and the line out 9.6."""
from __future__ import annotations

import pytest

from backend.machine_load.line_config import LineConfig
from backend.machine_load.line_judge import LineReading, next_state

CONFIG = LineConfig()


def _reading(load1: float, tab_load: float | None = None, pressure: int | None = 1) -> LineReading:
    return LineReading(cores=8, load1=load1, tab_load=load1 if tab_load is None else tab_load, pressure=pressure)


@pytest.mark.parametrize(("previous", "load1", "tab_load", "pressure", "expected"), [
    # entering, from under
    ("under", 6.0, None, 1, "under"),
    ("under", 11.9, None, 1, "under"),
    ("under", 12.0, None, 1, "stop"),             # the tabs' own load reaches the line
    ("under", 14.0, 4.0, 1, "narrow"),            # over the line, but most of it is outside the tabs
    ("under", 14.0, 12.0, 1, "stop"),
    ("unknown", 14.0, 4.0, 1, "narrow"),          # a state the reader could not believe counts as under
    # memory pressure: only `pressure_stop` (4) stops, whatever the load
    ("under", 2.0, None, 4, "stop"),
    ("under", 2.0, None, 2, "under"),
    ("under", 2.0, None, None, "under"),          # an unknown pressure stops nothing
    ("stop", 2.0, None, 4, "stop"),               # and keeps the machine at stop while it lasts
    # leaving stop: the tabs' own load under the line out and the pressure under `pressure_stop`
    ("stop", 10.0, None, 1, "stop"),              # 10 is under the line in but not under the line out
    ("stop", 9.0, None, 1, "under"),
    ("stop", 11.0, 9.0, 1, "narrow"),             # the tabs are under, the machine is still above the line out
    ("stop", 14.0, 9.0, 1, "narrow"),             # stop to narrow: the outside keeps it over the line in
    # leaving narrow: the 1-minute load under the line out
    ("narrow", 10.0, 4.0, 1, "narrow"),
    ("narrow", 9.0, 4.0, 1, "under"),
    ("narrow", 13.0, 12.5, 1, "stop"),            # narrow to stop: the tabs' own load reaches the line
    ("narrow", 13.0, 4.0, 4, "stop"),
])
def test_the_state_follows_the_lines_in_and_out(previous, load1, tab_load, pressure, expected):
    assert next_state(previous, _reading(load1, tab_load, pressure), CONFIG, is_config_found=True) == expected


@pytest.mark.parametrize("previous", ["under", "narrow", "stop", "unknown"])
def test_a_machine_without_a_settings_file_is_always_under(previous):
    assert next_state(previous, _reading(40.0, pressure=4), CONFIG, is_config_found=False) == "under"


def test_the_lines_are_ratios_of_the_settings():
    config = LineConfig(ratio=0.5, exit_ratio=0.25)
    assert next_state("under", _reading(4.0), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(2.5), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(1.9), config, is_config_found=True) == "under"
