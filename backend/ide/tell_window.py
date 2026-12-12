"""A tab's hand to its window, for the hands that ask nothing back: the hand goes to the window the tab reaches in the
frame its extension reads. Called by the door of `tabs ide` for the actions (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide import window_table
from backend.ide.hands import Hand


def tell(tab: str, hand: Hand, args: dict) -> None:
    """Hand the checked `args` of `hand` to the window `tab` reaches. An extension of the first protocol gets the three
    hands it knows in their flat frames and no other. Raises `window_table.NoWindow` and `window_table.ExtensionOld`."""
    window = window_table.spoken_window(tab).window
    if window_table.protocol_of(window) >= window_table.CURRENT_PROTOCOL:
        sent = {**args, "tab": tab} if hand.adds_tab else args
        window_table.send_action(tab, {"kind": hand.kind, "args": sent})
    elif hand.flat is not None:
        window_table.send_action(tab, hand.flat(args))
    else:
        raise window_table.ExtensionOld(window)
