"""What the stretches of one done add up to, on one machine or on several: each actual (the head's %, the children's %,
the hours), why one could not be counted, and the models that were counted at another's price. The same values cross
between the machines as JSON.

Pure. Made by `doors/actual_fill.py` and carried by `doors/actual_peer.py`.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from backend.deck.item import ACTUAL_FIELDS


def _zeros() -> dict[str, float | None]:
    return dict.fromkeys(ACTUAL_FIELDS, 0.0)


@dataclass
class ActualCounted:
    """A value of `values` is None when it could not be counted, and `why` says why (both by actual field). `substituted`
    is, by actual field, each model that was counted at another's price (`{model: that one}`). `blocked` is a reason that
    nothing at all could be counted (the values then mean nothing)."""

    values: dict[str, float | None] = field(default_factory=_zeros)
    why: dict[str, str] = field(default_factory=dict)
    substituted: dict[str, dict[str, str]] = field(default_factory=dict)
    blocked: str | None = None

    def add(self, other: ActualCounted) -> None:
        """Add what another machine counted: a value either side could not count stays uncounted."""
        self.blocked = self.blocked or other.blocked
        for name in ACTUAL_FIELDS:
            mine, theirs = self.values[name], other.values[name]
            self.values[name] = None if mine is None or theirs is None else mine + theirs
        self.why.update(other.why)
        for name, models in other.substituted.items():
            self.substituted.setdefault(name, {}).update(models)

    def as_json(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_json(cls, body: dict) -> ActualCounted | None:
        """The values `as_json` wrote, or None for a body that is not them."""
        values, why, substituted, blocked = (body.get(name) for name in ("values", "why", "substituted", "blocked"))
        if not (isinstance(values, dict) and isinstance(why, dict) and isinstance(substituted, dict)):
            return None
        if not all(name in values and (values[name] is None or isinstance(values[name], (int, float))) for name in ACTUAL_FIELDS):
            return None
        if not all(isinstance(reason, str) for reason in why.values()) or not all(isinstance(models, dict) for models in substituted.values()):
            return None
        if blocked is not None and not isinstance(blocked, str):
            return None
        return cls({name: values[name] for name in ACTUAL_FIELDS}, dict(why),
                   {name: {str(model): str(other) for model, other in models.items()} for name, models in substituted.items()}, blocked)
