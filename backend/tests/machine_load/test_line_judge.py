"""The load watch decides the machine's state against the load line from the state before and one measurement
(`machine_load/line_judge.py`): 8 cores at the sample's settings, so `stop` is entered at 6.0 tabs' own cores and left
under 4.8, and `narrow` is entered at a 1-minute load of 12 and left under 9.6."""
from __future__ import annotations

import pytest

from backend.machine_load.line_config import LineConfig
from backend.machine_load.line_judge import LineReading, next_state

CONFIG = LineConfig()


def _reading(load1: float, tab_load: float = 0.0, pressure: int | None = 1) -> LineReading:
    return LineReading(cores=8, load1=load1, tab_load=tab_load, pressure=pressure)


@pytest.mark.parametrize(("previous", "load1", "tab_load", "pressure", "expected"), [
    # entering narrow, from under: the 1-minute load, whoever causes it
    ("under", 6.0, 0.0, 1, "under"),
    ("under", 11.9, 0.0, 1, "under"),
    ("under", 12.0, 0.0, 1, "narrow"),            # the tabs run nothing, the outside keeps the machine busy
    ("under", 14.0, 0.5, 1, "narrow"),
    ("unknown", 14.0, 0.5, 1, "narrow"),          # a state the reader could not believe counts as under
    # entering stop, from under: the tabs' own CPU, whatever the 1-minute load
    ("under", 4.0, 5.9, 1, "under"),
    ("under", 4.0, 6.0, 1, "stop"),
    ("under", 14.0, 6.0, 1, "stop"),              # stop lies above narrow
    # memory pressure: only `pressure_stop` (4) stops, whatever the load
    ("under", 2.0, 0.0, 4, "stop"),
    ("under", 2.0, 0.0, 2, "under"),
    ("under", 2.0, 0.0, None, "under"),           # an unknown pressure stops nothing
    ("stop", 2.0, 0.0, 4, "stop"),                # and keeps the machine at stop while it lasts
    # leaving stop: the tabs' own CPU under the line out and the pressure under `pressure_stop`
    ("stop", 2.0, 5.0, 1, "stop"),                # 5.0 is under the line in but not under the line out
    ("stop", 2.0, 4.8, 1, "stop"),
    ("stop", 2.0, 4.7, 1, "under"),
    ("stop", 11.0, 4.0, 1, "narrow"),             # the tabs are under, the machine is still above the line out
    ("stop", 14.0, 4.0, 1, "narrow"),             # stop to narrow: the outside keeps it over the line in
    # leaving narrow: the 1-minute load under the line out
    ("narrow", 10.0, 0.5, 1, "narrow"),
    ("narrow", 9.0, 0.5, 1, "under"),
    ("narrow", 13.0, 6.0, 1, "stop"),             # narrow to stop: the tabs' own CPU reaches the line
    ("narrow", 13.0, 0.5, 4, "stop"),
])
def test_the_state_follows_the_lines_in_and_out(previous, load1, tab_load, pressure, expected):
    assert next_state(previous, _reading(load1, tab_load, pressure), CONFIG, is_config_found=True) == expected


@pytest.mark.parametrize("previous", ["under", "narrow", "stop", "unknown"])
def test_a_machine_without_a_settings_file_is_always_under(previous):
    assert next_state(previous, _reading(40.0, 40.0, pressure=4), CONFIG, is_config_found=False) == "under"


def test_the_narrow_lines_are_ratios_of_the_settings():
    config = LineConfig(ratio=0.5, exit_ratio=0.25)
    assert next_state("under", _reading(3.9), config, is_config_found=True) == "under"
    assert next_state("under", _reading(4.0), config, is_config_found=True) == "narrow"
    assert next_state("narrow", _reading(2.5), config, is_config_found=True) == "narrow"
    assert next_state("narrow", _reading(1.9), config, is_config_found=True) == "under"


def test_the_stop_lines_are_ratios_of_the_settings():
    config = LineConfig(tab_ratio=0.25, tab_exit_ratio=0.125)
    assert next_state("under", _reading(0.0, 1.9), config, is_config_found=True) == "under"
    assert next_state("under", _reading(0.0, 2.0), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(0.0, 1.2), config, is_config_found=True) == "stop"
    assert next_state("stop", _reading(0.0, 0.9), config, is_config_found=True) == "under"


def test_the_stop_lines_do_not_follow_the_narrow_settings():
    config = LineConfig(ratio=0.5, exit_ratio=0.25)
    assert next_state("under", _reading(0.0, 4.0), config, is_config_found=True) == "under"
