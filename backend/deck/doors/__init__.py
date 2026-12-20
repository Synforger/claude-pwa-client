"""The mouths of Deck for the backend: what the doors of `routes/deck.py` and `routes/deck_operator.py` and the patrol of
`loops.py` need besides the core. They find who is calling (a tab, its tier, the writer to record), which books a tab may read, the
judgement of the guard on a write, the notices owed to tabs and their delivery, and the screens' pictures (your turn, the
outlook, the channel). The core (`backend/deck/` outside this folder) knows no tab, no guard and no message; the mouths do.
"""
