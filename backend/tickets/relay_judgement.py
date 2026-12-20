"""The names and rules the two machines of a ticket go by: which machine is a ticket's home, how a tab or a machine is
written when the ticket crosses to the other machine, which lines of a ticket never leave the home. Pure: no file, no
network, no configuration (= the caller passes the machine's own name and its peers). Used by `ticket_relay.py` and
`relay_home.py`.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from backend.tickets import ticket_entry
from backend.tickets.ticket_id import machine_part

#: What `home_of` answers for a ticket kept on this machine (= no peer's name is empty)
HERE = ""
#: The lines that carry the operator's own words: they are not given to another machine (= only their kind and time are)
OPERATOR_KINDS = (ticket_entry.OPERATOR, ticket_entry.ANSWERED, ticket_entry.OVERTURNED)

_ID_HEAD = re.compile(r"(?P<machine>.+)-\d{6}-\d{2,}")


def home_of(ticket: str, own_machine: str, peer_names: Iterable[str]) -> str | None:
    """The machine a ticket is kept on, by the machine's name at the head of its id: `HERE` for this machine (`own_machine`),
    the peer's name for a machine in `peer_names`, None when the id names neither (= `ticket_unknown`)."""
    found = _ID_HEAD.fullmatch(ticket)
    if found is None:
        return None
    head = found["machine"]
    if head == machine_part(own_machine):
        return HERE
    return next((name for name in peer_names if machine_part(name) == head), None)


def seen_from(identity: str, own_machine: str, viewer_machine: str) -> str:
    """A tab's name in a ticket (`tab_of`), as the machine `viewer_machine` reads it: a tab of the viewer is written
    bare, a bare id of this machine gets this machine's name in front, and a name of any other machine stays."""
    if identity.startswith(f"{viewer_machine}:"):
        return identity.partition(":")[2]
    if identity and ":" not in identity:
        return f"{own_machine}:{identity}"
    return identity
