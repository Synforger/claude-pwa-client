"""`backend/machine_load/line_config.py`: the load line's settings, the platform's file with the machine's over it."""
from __future__ import annotations

from backend.machine_load.line_config import LineConfig, read_line_config


def test_without_a_file_the_values_are_the_defaults_of_the_sample(tmp_path):
    config, is_found = read_line_config(tmp_path)
    assert not is_found
    assert config == LineConfig(tab_ratio=0.75, tab_exit_ratio=0.6, pressure_stop=4, cpu_percent=50, age_minutes=10, notify_minutes=15,
                                note_minutes=10, stale_minutes=3, interval_minutes=1)


def test_without_a_platform_root_the_values_are_the_defaults(monkeypatch):
    monkeypatch.delenv("AGENT_PLATFORM_ROOT", raising=False)
    assert read_line_config() == (LineConfig(), False)


def test_the_machines_file_overrides_single_keys_of_the_platforms(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text(
        "[line]\ntab_ratio = 2.0\npressure_stop = 2\n[bundles]\ncpu_percent = 80\n")
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text("[line]\ntab_ratio = 1.0\n[wake]\ninterval_minutes = 2\n")
    config, is_found = read_line_config(tmp_path)
    assert is_found
    assert (config.tab_ratio, config.pressure_stop, config.cpu_percent, config.interval_minutes,
            config.tab_exit_ratio) == (1.0, 2, 80, 2, 0.6)


def test_the_two_lines_are_read_from_their_own_keys(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\ntab_ratio = 0.5\ntab_exit_ratio = 0.4\n")
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text("[line]\ntab_exit_ratio = 0.3\n")
    config, is_found = read_line_config(tmp_path)
    assert is_found
    assert (config.tab_ratio, config.tab_exit_ratio) == (0.5, 0.3)


def test_a_ratio_and_an_exit_ratio_in_the_file_are_not_read(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\nratio = 3.0\nexit_ratio = 2.5\ntab_ratio = 0.5\n")
    config, is_found = read_line_config(tmp_path)
    assert is_found
    assert config == LineConfig(tab_ratio=0.5)
    assert not hasattr(config, "ratio") and not hasattr(config, "exit_ratio")


def test_a_broken_file_and_a_value_that_is_not_a_number_add_nothing(tmp_path, monkeypatch):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\ntab_ratio = true\ncpu = \"x\"\n[hook]\nstale_minutes = 5\n")
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text("[line\ntab_ratio = 9\n")
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(tmp_path))
    config, is_found = read_line_config()
    assert is_found and config.tab_ratio == 0.75 and config.stale_minutes == 5


def test_the_last_tier_to_tell_is_read_as_text_and_the_machines_file_overrides_it(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text('[notify]\nplatform_tier = " projects/platform "\n')
    assert read_line_config(tmp_path)[0].platform_tier == "projects/platform"
    (tmp_path / "config/platform").mkdir(parents=True)
    (tmp_path / "config/platform/load-line.toml").write_text('[notify]\nplatform_tier = "orgs/platform"\n')
    assert read_line_config(tmp_path)[0].platform_tier == "orgs/platform"


def test_without_a_last_tier_or_with_one_that_is_not_text_there_is_none(tmp_path):
    (tmp_path / "manifest").mkdir()
    for written in ("[line]\ntab_ratio = 2.0\n", '[notify]\nplatform_tier = ""\n', "[notify]\nplatform_tier = 4\n",
                    "[notify]\nplatform_tier = true\n", '[line]\nplatform_tier = "projects/platform"\n'):
        (tmp_path / "manifest/load-line.toml").write_text(written)
        assert read_line_config(tmp_path)[0].platform_tier is None, written


def test_a_number_key_is_not_read_from_text(tmp_path):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text('[line]\ntab_ratio = "2.0"\n')
    assert read_line_config(tmp_path)[0].tab_ratio == 0.75
