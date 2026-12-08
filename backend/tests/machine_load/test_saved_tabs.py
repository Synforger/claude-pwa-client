"""`backend/machine_load/saved_tabs.py`: the tabs' names come from the saved tab list, read only."""
from __future__ import annotations

from backend._common import paths
from backend.machine_load.saved_tabs import SavedTab, read_saved_tabs
from backend.tests.machine_load.load_samples import CHILD, HEAD, write_saved_tabs


def test_the_saved_tabs_are_read_with_their_tier_and_parent(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "SESSION_META_PATH", write_saved_tabs(tmp_path))
    before = paths.SESSION_META_PATH.read_bytes()
    tabs = read_saved_tabs()
    assert tabs[CHILD] == SavedTab(title="load list", tier="projects/AP", parent_id=HEAD, is_child=True)
    assert tabs[HEAD] == SavedTab(title="AP", tier="projects/AP", parent_id=None, is_child=False)
    assert paths.SESSION_META_PATH.read_bytes() == before


def test_a_missing_or_broken_list_names_no_tab(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "none.json")
    assert read_saved_tabs() == {}
    (tmp_path / "broken.json").write_text('{"id": "x"}')
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "broken.json")
    assert read_saved_tabs() == {}


def test_a_tab_without_a_title_is_named_by_its_id(tmp_path, monkeypatch):
    (tmp_path / "meta.json").write_text('[{"id": "ses_x", "title": ""}, {"title": "no id"}]')
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "meta.json")
    assert read_saved_tabs() == {"ses_x": SavedTab(title="ses_x", tier=None, parent_id=None, is_child=False)}
