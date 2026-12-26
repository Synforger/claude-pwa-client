"""What one answer of a model cost in USD, from the token counts a conversation record holds and a table of prices per
million tokens. Pure: no file and no clock (= `record_cost.py` reads both). The table is
`{"cache_write": {<ttl>: <times the input price>}, "models": {<model>: {"input", "output", "cache_read"}}}`.
A model the table has no row for is counted at the price of the newest version of its family that has one (`priced_as`);
whoever shows the result says that a substitute price was used.
"""
from __future__ import annotations

import re

MILLION = 1e6
#: The families of models whose versions stand in for each other when the table lacks one
FAMILIES = ("opus", "sonnet", "haiku", "fable")
#: A number of a model's name with this many digits or more is a release date, not a part of its version
DATE_DIGITS = 8
#: The lifetime a cache write is counted at when the record does not split it (= the API's default)
DEFAULT_CACHE_WRITE = "ephemeral_5m"
#: The field of the usage's `cache_creation` → the lifetime's name in the table
CACHE_WRITE_FIELDS = {"ephemeral_5m_input_tokens": "ephemeral_5m", "ephemeral_1h_input_tokens": "ephemeral_1h"}
TOKEN_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def priced_as(model: str, table: dict) -> str | None:
    """The model whose row of the table counts the answers of `model`: itself when the table has it, else the newest
    version of its family that the table has; None when there is neither."""
    models = table.get("models")
    if not isinstance(models, dict):
        return None
    if model in models:
        return model
    family = _family_of(model)
    if family is None:
        return None
    return max((name for name in models if _family_of(name) == family), key=_version_of, default=None)


def answer_cost(usage: dict, model: str, table: dict) -> float | None:
    """The USD of one answer, at the price of `priced_as(model, table)`. 0.0 for one without tokens, None when the table
    has no usable price for it."""
    if not sum(int(usage.get(field) or 0) for field in TOKEN_FIELDS):
        return 0.0
    try:
        price = table["models"][priced_as(model, table)]
        input_price, output_price, read_price = (float(price[name]) for name in ("input", "output", "cache_read"))
        ratios = {name: float(ratio) for name, ratio in table.get("cache_write", {}).items()}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    written = int(usage.get("cache_creation_input_tokens") or 0)
    split = usage.get("cache_creation") if isinstance(usage.get("cache_creation"), dict) else {}
    write_cost = 0.0
    for field, ttl in CACHE_WRITE_FIELDS.items():
        tokens = int(split.get(field) or 0)
        write_cost += tokens * input_price * ratios.get(ttl, 1.0)
        written -= tokens
    write_cost += max(written, 0) * input_price * ratios.get(DEFAULT_CACHE_WRITE, 1.0)
    return (int(usage.get("input_tokens") or 0) * input_price + int(usage.get("output_tokens") or 0) * output_price
            + int(usage.get("cache_read_input_tokens") or 0) * read_price + write_cost) / MILLION


def _family_of(model: str) -> str | None:
    return next((word for word in re.split(r"[^a-z]+", model.lower()) if word in FAMILIES), None)


def _version_of(model: str) -> tuple[int, ...]:
    return tuple(int(number) for number in re.findall(r"\d+", model) if len(number) < DATE_DIGITS)
