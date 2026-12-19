"""`backend/machine_load/bundles.py`: processes are grouped into bundles with the tab that owns each."""
from __future__ import annotations

import pytest

from backend.machine_load import bundles as bundles_module
from backend.machine_load.bundles import bundles_of, cwd_pids, is_orphaned, shown, totals, with_cwd_owners
from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_sample import MachineSample, ProcessFacts
from backend.tests.machine_load.load_samples import CHILD, HEAD, OVERLOAD, SPOTLIGHT, process


def _sample(rows: list[dict], *, load1: float = 14.0, pressure: int | None = 1) -> MachineSample:
    return MachineSample(at=0.0, load1=load1, load5=1.0, load15=1.0, cores=8, pressure=pressure,
                         processes=tuple(ProcessFacts(**row) for row in rows))


def _by_group(sample: MachineSample) -> dict:
    return {bundle.group_id: bundle for bundle in bundles_of(sample)}


def test_claude_and_what_it_keeps_running_are_in_no_bundle():
    groups = _by_group(_sample(OVERLOAD["processes"]))
    assert 100 not in groups
    assert not any(row_pid in (100, 101, 102) for row_pid in (bundle.first.pid for bundle in groups.values()))


def test_a_bundle_sums_its_processes_and_is_named_by_its_leader():
    shell = _by_group(_sample(OVERLOAD["processes"]))[200]
    assert (shell.first.pid, shell.process_count, shell.cpu_percent, shell.age_seconds) == (200, 4, 270.0, 900.0)
    assert (shell.tab, shell.parent_tab, is_orphaned(shell)) == (CHILD, HEAD, False)


def test_a_bundle_whose_shell_is_gone_is_the_tabs_and_orphaned():
    loop = _by_group(_sample(OVERLOAD["processes"]))[299]
    assert (loop.first.pid, loop.tab, is_orphaned(loop), loop.age_seconds) == (300, CHILD, True, 1200.0)


def test_a_bundle_no_tab_started_is_outside_and_never_orphaned():
    machine = _by_group(_sample(OVERLOAD["processes"]))[400]
    assert machine.tab is None and machine.has_lost_parent and not is_orphaned(machine)


def test_a_program_that_shows_no_environment_is_owned_through_its_ancestors():
    rows = [process(10, 10, 1, 1.0, "claude", "claude", tab="ses_a"),
            process(20, 20, 10, 0.0, "bash", "bash -c x"),
            process(21, 20, 20, 0.0, "sleep", "/bin/sleep 600")]
    assert _by_group(_sample(rows))[20].tab == "ses_a"


def test_a_group_whose_first_process_names_no_tab_takes_the_tab_another_names():
    rows = [process(30, 30, 1, 0.0, "sleep", "/bin/sleep 600"),
            process(31, 30, 1, 0.0, "python3", "python3 x.py", tab="ses_b", parent_tab="ses_p")]
    bundle = _by_group(_sample(rows))[30]
    assert (bundle.first.pid, bundle.tab, bundle.parent_tab, is_orphaned(bundle)) == (30, "ses_b", "ses_p", True)


def test_the_heavy_bundles_are_listed_most_cpu_first_and_the_cpu_splits_at_the_tabs():
    sample = _sample(OVERLOAD["processes"], pressure=1)
    summed = totals(bundles_of(sample), sample, LineConfig())
    assert [bundle.group_id for bundle in summed.top] == [200, 400, 299]
    assert summed.outside_load == pytest.approx(1.15) and summed.tab_load == pytest.approx(4.15)
    assert summed.tab_heavy_bundles == 2


def test_the_tabs_own_load_counts_claude_and_its_servers_but_not_the_outside():
    sample = _sample(SPOTLIGHT["processes"], load1=15.4)
    summed = totals(bundles_of(sample), sample, LineConfig())
    assert summed.outside_load == pytest.approx(3.018)
    assert summed.tab_load == pytest.approx(0.037)
    assert [bundle.group_id for bundle in summed.top] == [610, 600]
    assert summed.tab_heavy_bundles == 0


def test_the_tabs_own_load_does_not_follow_the_one_minute_load():
    quiet = _sample(OVERLOAD["processes"], load1=1.0)
    busy = _sample(OVERLOAD["processes"], load1=40.0)
    assert (totals(bundles_of(quiet), quiet, LineConfig()).tab_load
            == totals(bundles_of(busy), busy, LineConfig()).tab_load)


def test_the_tabs_own_load_is_never_under_zero():
    rows = [process(400, 400, 1, 90.0, "QEMULauncher", "/Applications/UTM.app/QEMULauncher")]
    sample = _sample(rows)
    assert totals(bundles_of(sample), sample, LineConfig()).tab_load == 0.0


def test_at_the_pressure_that_stops_the_largest_in_memory_follow():
    sample = _sample(OVERLOAD["processes"], pressure=4)
    assert [bundle.group_id for bundle in shown(bundles_of(sample), LineConfig(), 4)] == [200, 400, 299, 500]
    assert [bundle.group_id for bundle in shown(bundles_of(sample), LineConfig(pressure_stop=5), 4)] == [200, 400, 299]
    assert [bundle.group_id for bundle in shown(bundles_of(sample), LineConfig(), None)] == [200, 400, 299]


def test_the_lists_hold_ten_bundles_each(monkeypatch):
    rows = [process(1000 + index, 1000 + index, 1, 50.0 + index, "busy", "busy", rss_kb=index) for index in range(25)]
    listed = shown(bundles_of(_sample(rows)), LineConfig(cpu_percent=60), 4)
    assert [bundle.group_id for bundle in listed[:10]] == list(range(1024, 1014, -1))
    assert [bundle.group_id for bundle in listed[10:]] == list(range(1014, 1004, -1))
    assert bundles_module.TOP_COUNT == 10


def test_a_bundle_outside_the_tabs_takes_the_one_tab_working_in_its_folder():
    rows = [process(10, 10, 1, 1.0, "claude", "claude", tab="ses_a"),
            process(11, 11, 1, 1.0, "claude", "claude", tab="ses_b"),
            process(40, 40, 1, 90.0, "sleep", "/bin/sleep 600"),
            process(41, 41, 1, 90.0, "sleep", "/bin/sleep 700"),
            process(42, 42, 1, 90.0, "sleep", "/bin/sleep 800")]
    sample = _sample(rows)
    found = bundles_of(sample)
    asked = shown(found, LineConfig(), 1)
    assert sorted(cwd_pids(asked, sample)) == [10, 11, 40, 41, 42]
    cwds = {10: "/agents/main", 11: "/agents/main/tiers/AP", 40: "/agents/main/tiers/AP/work", 41: "/agents/main/x",
            42: "/elsewhere"}
    owners = {bundle.group_id: (bundle.tab, bundle.cwd) for bundle in with_cwd_owners(found, asked, cwds, sample)}
    assert owners == {40: ("ses_b", "/agents/main/tiers/AP/work"), 41: ("ses_a", "/agents/main/x"),
                      42: (None, "/elsewhere")}


def test_a_folder_two_tabs_work_in_names_no_owner():
    rows = [process(10, 10, 1, 1.0, "claude", "claude", tab="ses_a"),
            process(11, 11, 1, 1.0, "claude", "claude", tab="ses_b"),
            process(40, 40, 1, 90.0, "sleep", "/bin/sleep 600")]
    sample = _sample(rows)
    found = bundles_of(sample)
    asked = shown(found, LineConfig(), 1)
    cwds = {10: "/agents/main", 11: "/agents/main", 40: "/agents/main/work"}
    assert [bundle.tab for bundle in with_cwd_owners(found, asked, cwds, sample)] == [None]


_EDITOR = "/Applications/Visual Studio Code.app/Contents/Frameworks/Code Helper (Renderer).app/Contents/MacOS/Code Helper (Renderer)"


def test_the_operators_editor_is_outside_the_tabs_though_a_tab_started_it():
    rows = [process(10, 10, 1, 1.0, "claude", "claude", tab="ses_a"),
            process(50, 50, 20, 160.0, "Code Helper (Renderer)", _EDITOR, tab="ses_a"),
            process(51, 50, 50, 40.0, "node", "node /opt/x/.vscode/extensions/ms-python/server.js")]
    editor = _by_group(_sample(rows))[50]
    assert (editor.is_editor, editor.tab, is_orphaned(editor)) == (True, None, False)
    sample = _sample(rows)
    summed = totals(bundles_of(sample), sample, LineConfig())
    assert (summed.tab_heavy_bundles, summed.outside_load) == (0, 2.0)


def test_the_operators_editor_working_in_a_tabs_folder_has_no_tab_either():
    rows = [process(10, 10, 1, 1.0, "claude", "claude", tab="ses_a"),
            process(50, 50, 1, 90.0, "Code Helper (Renderer)", _EDITOR)]
    sample = _sample(rows)
    found = bundles_of(sample)
    asked = shown(found, LineConfig(), 1)
    owned = with_cwd_owners(found, asked, {10: "/agents/main", 50: "/agents/main/work"}, sample)
    assert [(bundle.tab, bundle.cwd) for bundle in owned] == [(None, "/agents/main/work")]
