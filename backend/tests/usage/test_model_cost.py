"""Which row of the price table counts a model: its own, else the newest version of its family, else none."""
from __future__ import annotations

import pytest

from backend.usage.model_cost import answer_cost, priced_as

PRICE = {"input": 1.0, "output": 10.0, "cache_read": 0.1}
TABLE = {"models": {name: PRICE for name in ("claude-opus-5-5", "claude-opus-5-6", "claude-sonnet-5-6", "claude-sonnet-5")}}


@pytest.mark.parametrize("model, counted_as", [
    ("claude-opus-5-5", "claude-opus-5-5"),            # in the table: its own price
    ("claude-opus-4-1-20250805", "claude-opus-5-6"),   # a date is no part of the version
    ("claude-3-5-sonnet-20241022", "claude-sonnet-5-6"),
    ("claude-opus-6", "claude-opus-5-6"),
    ("claude-haiku-5-5", None),                        # its family has no row
    ("model-unknown", None),
    ("<synthetic>", None),
])
def test_a_model_is_counted_at_its_own_price_or_the_newest_of_its_family(model, counted_as):
    assert priced_as(model, TABLE) == counted_as


def test_an_answer_of_a_model_with_no_family_row_has_no_cost():
    assert answer_cost({"output_tokens": 10}, "claude-haiku-5-5", TABLE) is None
    assert answer_cost({"output_tokens": 100_000}, "claude-opus-6", TABLE) == 1.0
