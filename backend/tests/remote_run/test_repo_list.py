"""Which repositories a machine runs commands in: the platform's shared list, and nothing else."""
from __future__ import annotations

from backend._common import paths
from backend.remote_run import repo_list


def test_the_clone_of_each_listed_name_is_found_under_the_root(tmp_path, monkeypatch):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest" / "repos.toml").write_text(
        '[[repo]]\nname = "a"\npath = "tools/a"\n[[repo]]\nname = "b"\npath = "tools/b"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path)
    assert repo_list.known_repos() == {"a": (tmp_path / "tools/a").resolve(), "b": (tmp_path / "tools/b").resolve()}


def test_a_person_s_own_list_of_a_machine_is_not_read(tmp_path, monkeypatch):
    (tmp_path / "config" / "platform").mkdir(parents=True)
    (tmp_path / "config" / "platform" / "repos.toml").write_text('[[repo]]\nname = "private"\npath = "p"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path)
    assert repo_list.known_repos() == {}


def test_a_row_whose_path_leaves_the_root_or_is_not_of_the_form_is_left_out(tmp_path, monkeypatch):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest" / "repos.toml").write_text(
        '[[repo]]\nname = "out"\npath = "../elsewhere"\n[[repo]]\nname = "bare"\n[[repo]]\nname = "ok"\npath = "x"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path)
    assert list(repo_list.known_repos()) == ["ok"]


def test_without_a_root_or_with_a_list_that_cannot_be_read_there_is_no_repository(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    assert repo_list.known_repos() == {}
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest" / "repos.toml").write_text("[[repo", encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", tmp_path)
    assert repo_list.known_repos() == {}
