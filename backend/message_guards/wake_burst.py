"""Counts how many different tabs each sender woke within a short window. Memory only, no file, no log.

Used by `wake_watch.py`.
"""
from __future__ import annotations

# The window and the number of tabs of a burst. Measured on 8.3 days of one machine's log (2618 messages): among the
# runs to be found, which set many tabs going at once, the widest one needed 4.8 s to reach three tabs even where it was
# densest, and the window is 1.25 times that. Bursts met in those days: 5 s 62, 6 s 65, 7 s 79, 10 s 94, 60 s 150.
BURST_WINDOW_SEC = 6
BURST_RECEIVER_COUNT = 3


class WakeBurst:
    """The messages of the last `BURST_WINDOW_SEC`, per sender."""

    def __init__(self) -> None:
        # sender -> (time, receiver) of its messages still inside the window, oldest first
        self._recent: dict[str, list[tuple[float, str]]] = {}

    def add(self, sender: str, receiver: str, now: float) -> list[str] | None:
        """Record a message from `sender` that woke `receiver` at `now` (seconds of a monotonic clock). → the receivers
        of the window, oldest first, when this message adds a tab to them and they are `BURST_RECEIVER_COUNT` or more;
        None otherwise (= another message to a tab already counted says nothing new)."""
        since = now - BURST_WINDOW_SEC
        for other in [name for name, messages in self._recent.items() if messages[-1][0] < since]:
            del self._recent[other]
        messages = [(at, tab) for at, tab in self._recent.get(sender, []) if at >= since]
        is_new = all(tab != receiver for _at, tab in messages)
        messages.append((now, receiver))
        self._recent[sender] = messages
        receivers = list(dict.fromkeys(tab for _at, tab in messages))
        return receivers if is_new and len(receivers) >= BURST_RECEIVER_COUNT else None
