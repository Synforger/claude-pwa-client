"""The working mark of a tab (= the state's `busy`), moved by the turn's own hooks and by an Escape that ended the turn.
Called by `routes/hooks.py` and `terminal/routes.py`.

The record's watcher and the screen's spinner both lower the mark a fraction of a second after a turn ended; an ask whose
answer was just handed over and that asks the next question at once would be refused for it. The turn's own hooks say it
sooner: `Stop` lowers the mark, `UserPromptSubmit` raises it again, and the one that arrives last wins.
"""
from __future__ import annotations

import time

from backend._common.state import sessions_overview, stream_states


def lower_busy_at_stop(session_id: str) -> bool:
    """The `Stop` hook came: the tab's turn is over, so its working mark (= the state's `busy` and the screen's
    `pane_working`) goes down at once, and the overview is told when a mark changed. Not while sends are queued in Claude
    Code's own queue (= the next turn begins by itself). `user_stopped` is left as it is, and so is a tab without a state.
    Kept apart from `apply_immediate_stop`, which the hook and the record may call any number of times.
    → whether the turn counts as over (= the state is there and its queue is empty), changed or not."""
    st = stream_states.get(session_id)
    if st is None or st.queued_sends > 0:
        return False
    changed = st.busy or st.pane_working
    st.busy = False
    st.pane_working = False
    if changed:
        sessions_overview.notify()
    return True


def raise_busy_at_prompt(session_id: str) -> bool:
    """The `UserPromptSubmit` hook came: the tab's turn begins, so its `busy` goes up as the first row of the turn would
    raise it (= `user_stopped` is taken back, the queue's count is not touched). → whether the mark changed."""
    st = stream_states.get(session_id)
    if st is None:
        return False
    changed = not st.busy or st.user_stopped
    st.busy = True
    st.user_stopped = False
    if changed:
        sessions_overview.notify()
    return changed


def lower_busy_at_interrupt(session_id: str, *, restored: bool = False) -> bool:
    """An Escape ended the turn: Claude Code wrote its interruption (= `stopped`), or cancelled the turn before it wrote
    anything and put the text back in the input box (= `restored`; no row starts or ends that turn, and the prompt's hook
    has raised the mark). Neither has a `Stop`, so the working mark (= `busy` and `pane_working`) goes down here, and
    the sends queued in Claude Code's own queue are dropped, as the record's interruption row drops them. The overview is
    told when a mark changed. A `restored` turn also notes the time: the record's watcher may read the taken-back prompt's
    row after this and must not raise the mark for it (`jsonl/session_status.update_busy`). → whether a mark or the queue
    changed."""
    st = stream_states.get(session_id)
    if st is None:
        return False
    if restored:
        st.restored_at = time.time()
    changed = st.busy or st.pane_working or st.queued_sends > 0
    st.busy = False
    st.pane_working = False
    st.queued_sends = 0
    if changed:
        sessions_overview.notify()
    return changed
