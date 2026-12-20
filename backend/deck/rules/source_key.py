"""The key of a row of an outside list written as one text, `<source name>:<id>`: it is cut at the first colon, so the id may
hold colons of its own. Pure. Used by the mouths that take the key from a command or a request (`--source`) before they call
`service/item_service.upsert_by_source`.
"""
from __future__ import annotations

from backend.deck.refused import Refused

SEPARATOR = ":"


def split_source_key(text: str) -> tuple[str, str]:
    """`("list", "a:b")` for `"list:a:b"`. Raises `Refused(["source_key_invalid"])` for a text with no colon, or with an
    empty name or an empty id."""
    name, separator, source_id = text.partition(SEPARATOR)
    if not separator or not name.strip() or not source_id.strip():
        raise Refused(["source_key_invalid"])
    return name.strip(), source_id.strip()
