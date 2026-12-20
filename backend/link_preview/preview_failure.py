"""Why a linked page gave no preview. Raised by `address_rules.py` and `page_fetcher.py`, answered by
`link_preview_reader.py`, which writes the reason to the log.
"""
from __future__ import annotations


class PreviewFailure(Exception):
    """`reason` is a short fixed word (`refused_address`, `timeout`, …) that holds nothing of the URL."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
