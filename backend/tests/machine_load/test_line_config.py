"""`backend/machine_load/line_config.py`: the load line's settings, the platform's file with the machine's over it."""
from __future__ import annotations

from backend.machine_load.line_config import LineConfig, read_line_config


def test_without_a_file_the_values_are_the_defaults_of_the_sample(tmp_path):
    config, is_found = read_line_config(tmp_path)
    assert not is_found
    assert config == LineConfig(ratio=1.5, exit_ratio=1.2, pressure_stop=4, cpu_percent=50, age_minutes=10,
                                notify_minutes=15, note_minutes=10, stale_minutes=3, interval_minutes=1)


def test_without_a_platform_root_the_values_are_the_defaults(monkeypatch):
    monkeypatch.delenv("AGENT_PLATFORM_ROOT", raising=False)
    assert read_line_config() == (LineConfig(), False)


def test_the_machines_file_overrides_single_keys_of_the_platforms(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text(
        "[line]\nratio = 2.0\npressure_stop = 2\n[bundles]\ncpu_percent = 80\n")
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text("[line]\nratio = 1.0\n[wake]\ninterval_minutes = 2\n")
    config, is_found = read_line_config(tmp_path)
    assert is_found
    assert (config.ratio, config.pressure_stop, config.cpu_percent, config.interval_minutes, config.exit_ratio) == (
        1.0, 2, 80, 2, 1.2)


def test_a_broken_file_and_a_value_that_is_not_a_number_add_nothing(tmp_path, monkeypatch):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\nratio = true\ncpu = \"x\"\n[hook]\nstale_minutes = 5\n")
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text("[line\nratio = 9\n")
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(tmp_path))
    config, is_found = read_line_config()
    assert is_found and config.ratio == 1.5 and config.stale_minutes == 5
