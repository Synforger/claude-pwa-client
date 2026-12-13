"""Closing a tier from the client: the tabs of the tier leave the list, its rows in Deck's books are hidden and its folder goes into the
parent's `_archive/`; a closed tier is reopened in the reverse order. The order lives in `close_sequence` and `reopen_sequence`;
the doors to Deck and to the guard's script are `deck_door` and `guard_door`.
"""
from backend.tier_close.close_sequence import close_tier
from backend.tier_close.reopen_sequence import list_closed, reopen_tier

__all__ = ["close_tier", "list_closed", "reopen_tier"]
