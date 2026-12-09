"""`backend/machine_load/machine_view.py`: the machine as the `machine_load` part of `tabs capacity --json`, and as
lines."""
from __future__ import annotations

from backend.machine_load.bundles import bundles_of, totals
from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_sample import MachineSample, ProcessFacts
from backend.machine_load.machine_view import machine_lines, machine_view, pressure_name
from backend.machine_load.saved_tabs import SavedTab
from backend.tests.machine_load.load_samples import CHILD, HEAD, OVERLOAD, SPOTLIGHT, TOOL_SHELL, process

TABS = {CHILD: SavedTab(title="load list", tier="projects/AP", parent_id=HEAD, is_child=True)}


def _view(rows: list[dict], *, pressure: int | None = 4, tabs: dict | None = None, config=LineConfig()) -> dict:
    sample = MachineSample(at=0.0, load1=14.0, load5=10.0, load15=7.0, cores=8, pressure=pressure,
                           processes=tuple(ProcessFacts(**row) for row in rows))
    return machine_view(sample, totals(bundles_of(sample), sample, config), TABS if tabs is None else tabs)


def test_the_machine_part_has_the_shape_of_the_state_file_without_at_and_state():
    view = _view(OVERLOAD["processes"])
    assert {key: view[key] for key in view if key != "top"} == {
        "cores": 8, "load1": 14.0, "load5": 10.0, "load15": 7.0, "pressure": 4, "outside_load": 1.15,
        "tab_load": 4.15, "tab_heavy_bundles": 2}
    assert view["top"][0] == {
        "outside": False, "name": "load list", "tier": "projects/AP", "tab": CHILD, "parent": HEAD, "cwd": None,
        "command": "pytest -n 8 backend/tests", "processes": 4, "cpu_percent": 270.0, "rss_mb": 40.0,
        "age_seconds": 900, "orphaned": False}
    assert view["top"][1]["outside"] and view["top"][1]["name"] == "QEMULauncher" and view["top"][1]["tab"] is None


def test_an_idle_tab_beside_a_busy_outside_has_a_tab_load_under_one_whatever_the_one_minute_load_is():
    sample = MachineSample(at=0.0, load1=15.4, load5=12.0, load15=8.0, cores=8, pressure=1,
                           processes=tuple(ProcessFacts(**row) for row in SPOTLIGHT["processes"]))
    view = machine_view(sample, totals(bundles_of(sample), sample, LineConfig()), TABS)
    assert (view["load1"], view["tab_load"], view["outside_load"]) == (15.4, 0.04, 3.02)
    assert [entry["name"] for entry in view["top"]] == ["mds_stores", "mds"]
    assert all(entry["outside"] for entry in view["top"])


def test_a_childs_parent_comes_from_the_saved_list_when_the_environment_names_none():
    rows = [process(300, 299, 1, 60.0, "python3", "python3 -c loop", tab=CHILD)]
    assert _view(rows)["top"][0]["parent"] == HEAD
    unsaved = _view(rows, tabs={})["top"][0]
    assert (unsaved["name"], unsaved["tier"], unsaved["parent"]) == (CHILD, None, None)


def test_the_lines_name_the_load_the_cpu_the_line_the_pressure_the_state_and_each_bundle(monkeypatch):
    monkeypatch.setenv("HOME", "/srv/home")
    machine = {**_view(OVERLOAD["processes"]), "state": "stop"}
    machine["top"][0]["cwd"] = "/srv/home"
    lines = machine_lines(machine, LineConfig(), is_config_found=True)
    assert lines[0] == ("load: 14.00 / 10.00 / 7.00 (1, 5, 15 min) on 8 cores; CPU 5.30 (tabs' own "
                        "4.15, outside the tabs 1.15); line 6.0 (8 cores x 0.75); memory pressure 4 (critical); state "
                        "stop")
    assert lines[1] == "heavy bundles 3 (50% CPU or more, most first):"
    assert lines[2] == ("  - tab load list (projects/AP, ses_child00001, child of ses_head000001) | ~ | "
                        "pytest -n 8 backend/tests | 4 processes, 270% CPU, 40 MB | 15m00s | parent running")
    assert lines[3] == "  - outside the tabs: QEMULauncher | cwd ? | QEMULauncher | 1 process, 110% CPU, 4096 MB | 2h00m"
    assert lines[4].endswith(
        "| python3 -c while True: pass | 1 process, 60% CPU, 10 MB | 20m00s | orphaned (no parent)")
    assert lines[5] == "largest in memory (pressure 4 reaches 4):"
    assert lines[6].startswith("  - outside the tabs: WindowServer |") and len(lines) == 7


def test_without_heavy_bundles_one_line_says_so_and_the_defaults_are_named():
    machine = {**_view([], pressure=None), "state": "unknown"}
    lines = machine_lines(machine, LineConfig(), is_config_found=False)
    assert lines[0].endswith("CPU 0.00 (tabs' own 0.00, outside the tabs 0.00); line 6.0 (8 cores x 0.75, the "
                             "defaults: no load-line.toml); memory pressure ? (UNKNOWN); state unknown")
    assert lines[1:] == ["heavy bundles 0 (none at 50% CPU or more)"]


def test_a_tool_shell_whose_line_stops_early_shows_its_command_from_the_start():
    cut = TOOL_SHELL[:TOOL_SHELL.index("< /dev/null")]
    rows = [process(200, 200, 1, 90.0, "bash", cut, tab=CHILD)]
    assert _view(rows)["top"][0]["command"] == "pytest -n 8 backend/tests'"


def test_a_programs_full_path_is_written_by_its_name():
    rows = [process(1, 1, 1, 90.0, "Python", "/opt/homebrew/Frameworks/Python.app/Contents/MacOS/Python -c import time",
                    tab=CHILD),
            process(2, 2, 1, 80.0, "Google Chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome --gpu"),
            process(3, 3, 1, 70.0, "python3", "/usr/bin/python3.11 x.py")]
    assert [entry["command"] for entry in _view(rows)["top"]] == [
        "Python -c import time", "Google Chrome --gpu", "/usr/bin/python3.11 x.py"]


def test_the_pressure_names():
    assert [pressure_name(level) for level in (1, 2, 4, 3, None)] == ["normal", "warning", "critical", "UNKNOWN",
                                                                      "UNKNOWN"]


def test_a_bundle_whose_place_was_hidden_says_so_in_its_place():
    machine = {**_view(OVERLOAD["processes"]), "state": "stop"}
    hidden = {**machine["top"][0], "tier": "別の境界", "name": "(別の境界のタブ)", "cwd": None, "command": None}
    line = machine_lines({**machine, "top": [hidden]}, LineConfig(), is_config_found=True)[2]
    assert line == ("  - tab (別の境界のタブ) (別の境界, ses_child00001, child of ses_head000001) | working folder and "
                    "command hidden | 4 processes, 270% CPU, 40 MB | 15m00s | parent running")
