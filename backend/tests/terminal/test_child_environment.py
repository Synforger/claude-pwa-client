"""A child tab's terminal carries its parent's id in `PWA_PARENT_SID`, which no agent setting overrides, so that the
processes it starts name their parent after the child's shell is gone; other tabs carry none
(`terminal/runner.tmux_session_env_args`)."""
from __future__ import annotations

from backend._common.state import register_session
from backend.terminal import runner


def _values(args: list[str]) -> dict[str, str]:
    pairs = [args[index + 1] for index in range(0, len(args), 2) if args[index] == "-e"]
    return dict(pair.split("=", 1) for pair in pairs)


def test_a_child_carries_its_parent_id_and_the_mark_of_a_child(isolated_state):
    parent = register_session("agent_a", title="Head")
    child = register_session("agent_a", title="Child", child=True, parent_id=parent.id)
    values = _values(runner.tmux_session_env_args(child.id, {"PWA_PARENT_SID": "ses_spoof"}))
    assert values["PWA_PARENT_SID"] == parent.id and values["AGENT_CHILD"] == "1" and values["PWA_SID"] == child.id


def test_a_tab_that_is_not_a_child_carries_no_parent_id(isolated_state):
    parent = register_session("agent_a", title="Head")
    fork = register_session("agent_a", title="Fork", parent_id=parent.id)
    for tab in (parent, fork):
        values = _values(runner.tmux_session_env_args(tab.id, {"PWA_PARENT_SID": "ses_spoof"}))
        assert "PWA_PARENT_SID" not in values and "AGENT_CHILD" not in values
