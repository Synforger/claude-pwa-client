"""The shape of a tab's id: `ses_` and 12 lowercase hex digits. This is the one place it is written.

It imports only the standard library on purpose: `backend/cli_spool/spool_keep.py` reads it from the `tabs` command, which
runs without the backend's dependencies (see `backend/cli_spool/__init__.py`).
"""
from __future__ import annotations

import re
import uuid

TAB_ID_PREFIX = "ses_"
TAB_ID_HEX_DIGITS = 12
#: A whole tab id and nothing else.
TAB_ID = re.compile(rf"^{TAB_ID_PREFIX}[0-9a-f]{{{TAB_ID_HEX_DIGITS}}}$")


def new_tab_id() -> str:
    """A new tab id, of the shape `TAB_ID` matches."""
    return f"{TAB_ID_PREFIX}{uuid.uuid4().hex[:TAB_ID_HEX_DIGITS]}"


def is_tab_id(text: str) -> bool:
    """Whether `text` is a whole tab id."""
    return bool(TAB_ID.match(text))
