"""The setting `deck_merge_from`: which book of which machine is moved into which book of this machine, how the agents' ids are written
after the move, and whether the run only counts (`dry`) or writes (`apply`). Read from the configuration, checked once here; a setting that is
not sound is a refusal the run records, never a half-read request. Used by `doors/merge_on_start.py`, `merge_run.py` and the test of both.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Mapping

CONFIG_KEY = "deck_merge_from"
DRY = "dry"
APPLY = "apply"
RUNS = (DRY, APPLY)


class MergeRefused(Exception):
    """A move that cannot run, with the code the record keeps (`merge_*`)."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class MergeRequest:
    """`machine` is the key of `agent_message_peers` the rows come from, `book` the book there, `into` the book of this machine they go into. `agent_ids` writes the id of an
    agent as the other machine knew it (`old`) in the id it has here (`new`), at the head of every tier id (`old:tiers/X` → `new:tiers/X`). `key` names this exact
    setting: a run is made once for each key."""

    machine: str
    book: str
    into: str
    agent_ids: Mapping[str, str]
    run: str
    key: str

    @classmethod
    def from_config(cls, raw: Any) -> MergeRequest | None:
        """The request the setting says; `None` when the setting is absent. Raises `MergeRefused` (`merge_request_invalid`) for one that is not sound."""
        if raw is None:
            return None
        if not isinstance(raw, dict):
            raise MergeRefused("merge_request_invalid", "the setting is not an object")
        texts = {name: raw.get(name) for name in ("machine", "book", "into")}
        bad = [name for name, text in texts.items() if not isinstance(text, str) or not text.strip()]
        agent_ids = raw.get("agent_ids", {})
        if not isinstance(agent_ids, dict) or any(not isinstance(old, str) or not old or not isinstance(new, str) or not new for old, new in agent_ids.items()):
            bad.append("agent_ids")
        if isinstance(agent_ids, dict) and set(agent_ids.values()) & set(agent_ids):
            bad.append("agent_ids_chain")
        if raw.get("run") not in RUNS:
            bad.append("run")
        if bad:
            raise MergeRefused("merge_request_invalid", ", ".join(bad))
        canonical = json.dumps(raw, ensure_ascii=False, sort_keys=True)
        return cls(machine=texts["machine"].strip(), book=texts["book"].strip(), into=texts["into"].strip(),  # type: ignore[union-attr]
                   agent_ids=dict(agent_ids), run=raw["run"], key=hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16])

    @property
    def is_apply(self) -> bool:
        return self.run == APPLY

    def as_json(self) -> dict[str, Any]:
        return {"machine": self.machine, "book": self.book, "into": self.into, "agent_ids": dict(self.agent_ids), "run": self.run, "key": self.key}
