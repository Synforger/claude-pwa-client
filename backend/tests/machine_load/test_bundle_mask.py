"""What is hidden of a heavy bundle from its reader, and which bundles are the reader's own kin
(`machine_load/bundle_mask.py`)."""
from __future__ import annotations

from backend.machine_load.bundle_mask import hidden_entry, is_hidden_tab_entry, is_kin, masked_top

TAB_BUNDLE = {"outside": False, "name": "Client work", "tier": "projects/x", "tab": "ses_a", "parent": "ses_p",
              "cwd": "/srv/x", "command": "pytest", "processes": 3, "cpu_percent": 180.0, "rss_mb": 512.0,
              "age_seconds": 900, "orphaned": True}


def test_a_hidden_tab_bundle_keeps_its_id_sizes_age_and_parent_and_loses_its_place():
    assert hidden_entry(TAB_BUNDLE, "(別の境界のタブ)") == {
        **TAB_BUNDLE, "name": "(別の境界のタブ)", "tier": "別の境界", "cwd": None, "command": None}


def test_the_judgement_of_the_caller_decides_which_bundle_is_hidden():
    outside = {**TAB_BUNDLE, "outside": True, "tab": None, "tier": None, "parent": None, "name": "python3"}
    masked = masked_top([TAB_BUNDLE, outside], own_tab=None, hidden_name_of=lambda entry: "role-b",
                        is_folder_hidden=lambda cwd: cwd == "/srv/x")
    assert masked[0]["name"] == "role-b" and masked[0]["tier"] == "別の境界"
    assert masked[1] == {**outside, "cwd": None, "command": None}
    assert masked_top([TAB_BUNDLE], own_tab=None, hidden_name_of=lambda entry: None,
                      is_folder_hidden=lambda cwd: False) == [TAB_BUNDLE]


def test_a_seen_tab_s_bundle_in_an_unknown_boundary_loses_its_place_but_the_reader_s_own_never_does():
    seen_elsewhere = masked_top([TAB_BUNDLE], own_tab="ses_viewer", hidden_name_of=lambda entry: None,
                                is_folder_hidden=lambda cwd: True)
    assert seen_elsewhere == [{**TAB_BUNDLE, "cwd": None, "command": None}]
    own = masked_top([TAB_BUNDLE], own_tab="ses_a", hidden_name_of=lambda entry: "hidden",
                     is_folder_hidden=lambda cwd: True)
    assert own == [TAB_BUNDLE]


def test_a_hidden_tab_bundle_is_told_from_a_shown_one_also_when_read_back_without_keys():
    assert is_hidden_tab_entry(hidden_entry(TAB_BUNDLE, "x")) and not is_hidden_tab_entry(TAB_BUNDLE)
    assert not is_hidden_tab_entry({"tier": "別の境界"}) and not is_hidden_tab_entry({})


def test_the_kin_of_a_tab_are_its_own_bundles_its_children_s_and_its_parent_s():
    assert is_kin(TAB_BUNDLE, "ses_a", None)                          # its own
    assert is_kin(TAB_BUNDLE, "ses_p", None)                          # its child's
    assert is_kin(TAB_BUNDLE, "ses_c", "ses_a")                       # its parent's
    assert not is_kin(TAB_BUNDLE, "ses_c", "ses_q") and not is_kin(TAB_BUNDLE, None, None)
