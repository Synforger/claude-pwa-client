"""A backend that is not the platform's own cannot reach the real books: the default folder of the declarations is for a backend
that runs at the platform root with its own configuration and data folder, and no folder is guessed from the home folder. A
test that placed tabs under a configuration of its own once wrote the standing rows of its tiers into the operator's book
through `~/agent-platform`; placing a tab writes no row now, and the check stays so that none is ever written there again.
"""
from __future__ import annotations

import json

import pytest

from backend._common import config as _config
from backend._common import paths
from backend.deck.store.book_declarations import (
    declaration_folder, default_declaration_folder, read_declarations, runs_at_platform_root)
from backend.deck.store.default_declaration import place_default_declaration
from backend.tests.deck.deck_env import AGENT, deck_env  # noqa: F401
from backend.tier_tabs import record, tier_tabs

NEW_TIER = "tiers/AP/tiers/New"


@pytest.fixture
def placing(deck_env, monkeypatch, tmp_path):  # noqa: F811
    """`place_tab` of the agent that runs the tabs of the test (`place`)."""
    configuration = json.loads(_config.CONFIG_PATH.read_text())
    configuration["agents"] = {AGENT: {"cwd": str(tmp_path / "agents" / "agent_a"), "display_name": "A", "launch_alias": "a",
                                       "launcher": True, "tier_tabs": True}}
    _config.CONFIG_PATH.write_text(json.dumps(configuration))
    _config.get_config.cache_clear()
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "tier_tabs.json")
    deck_env.place = lambda tier=NEW_TIER: tier_tabs.place_tab(AGENT, tier).id
    return deck_env


def fake_config(values: dict):
    def get_config() -> dict:
        return values
    get_config.cache_clear = lambda: None  # type: ignore[attr-defined]
    return get_config


@pytest.fixture
def at_root(tmp_path, monkeypatch):
    """A platform root whose own configuration and data folder this backend uses."""
    root = tmp_path / "root"
    monkeypatch.setattr(paths, "PLATFORM_ROOT", root)
    monkeypatch.setattr(_config, "CONFIG_PATH", root / "config" / paths.TOOL_NAME / "config.json")
    monkeypatch.setattr(paths, "DATA_DIR", root / "state" / paths.TOOL_NAME / "data")
    monkeypatch.setattr(_config, "get_config", fake_config({}))
    return root


def test_the_configured_folder_wins(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(_config, "get_config", fake_config({"deck_books_dir": str(tmp_path / "configured")}))
    assert declaration_folder() == tmp_path / "configured"


def test_a_backend_at_the_root_reads_the_folder_under_the_root(at_root) -> None:
    assert runs_at_platform_root()
    assert declaration_folder() == default_declaration_folder() == at_root / "config" / "deck" / "books"


@pytest.mark.parametrize("moved", ["config", "data", "root"])
def test_a_backend_moved_off_the_root_declares_no_book(at_root, tmp_path, monkeypatch, moved) -> None:
    if moved == "config":
        monkeypatch.setattr(_config, "CONFIG_PATH", tmp_path / "elsewhere.json")
    elif moved == "data":
        monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "elsewhere-data")
    else:
        monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    declarations = at_root / "config" / "deck" / "books"
    declarations.mkdir(parents=True)
    (declarations / "personal.txt").write_text(f"personal {at_root}/state/deck/p.sqlite {at_root}/state/deck -\n", encoding="utf-8")
    assert not runs_at_platform_root() and declaration_folder() is None
    assert read_declarations().books == ()
    assert place_default_declaration() is None


def test_no_folder_is_guessed_under_the_home_folder(tmp_path, monkeypatch) -> None:
    home = tmp_path / "home"
    folder = home / "agent-platform" / "config" / "deck" / "books"
    folder.mkdir(parents=True)
    (folder / "personal.txt").write_text(f"personal {home}/p.sqlite {home} -\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    monkeypatch.setattr(_config, "get_config", fake_config({}))
    assert declaration_folder() is None and read_declarations().books == ()


def test_a_tab_placed_under_a_configuration_with_no_books_folder_writes_no_row_into_the_home_book(placing, tmp_path, monkeypatch) -> None:  # noqa: F811
    """The leak itself: a configuration of the test's own, with no `deck_books_dir`, and a book declared under the home folder."""
    home = tmp_path / "home"
    folder = home / "agent-platform" / "config" / "deck" / "books"
    database = home / "agent-platform" / "state" / "deck" / "personal.sqlite"
    folder.mkdir(parents=True)
    (folder / "personal.txt").write_text(f"personal {database} {database.parent} -\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    configuration = json.loads(_config.CONFIG_PATH.read_text())
    configuration.pop("deck_books_dir")
    _config.CONFIG_PATH.write_text(json.dumps(configuration))
    _config.get_config.cache_clear()
    placing.place(NEW_TIER)
    assert not database.exists() and not database.parent.exists()
