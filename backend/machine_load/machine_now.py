"""Measures the machine and its heavy bundles once, for `tabs capacity` and the load watch: the `machine_load` part of
`tabs capacity --json` with `at`, the shape of the load watch's state file without `state` (the watch decides the
state; see `line_state.py`). Runs `ps` three times and `lsof` once (for the bundles listed in `top` and the tabs'
claudes only), and reads the saved tab list; asks the backend nothing.
"""
from __future__ import annotations

from datetime import datetime

from backend.machine_load.bundles import Bundle, bundles_of, cwd_pids, shown, totals, with_cwd_owners
from backend.machine_load.line_config import LineConfig
from backend.machine_load.machine_sample import read_cwds, read_sample
from backend.machine_load.machine_view import machine_view
from backend.machine_load.saved_tabs import read_saved_tabs


def read_machine(config: LineConfig) -> dict:
    """The machine now (see the module docstring). Raises `machine_sample.SampleError` when it cannot be measured."""
    return read_machine_with_bundles(config)[0]


def read_machine_with_bundles(config: LineConfig) -> tuple[dict, tuple[Bundle, ...]]:
    """The machine now, with the bundles its `top` lists in the same order (for the load watch, which keeps track of
    a bundle by its process group and first process). Raises `machine_sample.SampleError`."""
    sample = read_sample()
    bundles = bundles_of(sample)
    asked = shown(bundles, config, sample.pressure)
    bundles = with_cwd_owners(bundles, asked, read_cwds(cwd_pids(asked, sample)), sample)
    at = datetime.fromtimestamp(sample.at).astimezone().isoformat(timespec="seconds")
    bundle_totals = totals(bundles, sample, config)
    return {"at": at, **machine_view(sample, bundle_totals, read_saved_tabs())}, bundle_totals.top
