"""The mark of a typing that may have reached a tab: written before the head of a tab's kept messages is typed, so that
a backend that stops or is killed in the middle of the typing, or a typing whose row did not show in time, leaves a trace
that the next look reads before it types the same message again (`account_hold/hold_resume.py`).

Stored in `session_meta.json` as the tab's `kept_head_typed`; an older version of the client does not know the field and
drops it when it reads the file, which leaves the kept messages themselves alone.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


def text_sha(text: str) -> str:
    """The fingerprint (sha256, hex) of a kept message, which tells whether the head is still the one a mark is of."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class KeptHeadMark:
    """The typing of a tab's first kept message: the fingerprint of the message, the record the tab had and how long it
    was (`path`, `pos`; None and 0 while the tab had no conversation), and when the typing began (epoch seconds)."""
    text_sha: str
    path: str | None
    pos: int
    at: float

    def to_dict(self) -> dict:
        return {"text_sha": self.text_sha, "path": self.path, "pos": self.pos, "at": self.at}

    @classmethod
    def from_dict(cls, raw: object) -> "KeptHeadMark | None":
        """The mark stored in `session_meta.json`, None when the entry holds none or a malformed one."""
        if not isinstance(raw, dict):
            return None
        sha, path, pos, at = raw.get("text_sha"), raw.get("path"), raw.get("pos"), raw.get("at")
        is_number = isinstance(at, (int, float)) and not isinstance(at, bool)
        if not (isinstance(sha, str) and sha and is_number and isinstance(pos, int) and not isinstance(pos, bool)
                and pos >= 0 and (path is None or isinstance(path, str))):
            return None
        return cls(text_sha=sha, path=path, pos=pos, at=float(at))
