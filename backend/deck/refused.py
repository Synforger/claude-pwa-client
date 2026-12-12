"""The refusal of a write: the codes of what is wrong with it, nothing is written. Raised by `service/`; the mouth that took
the write turns it into its own answer.
"""
from __future__ import annotations


class Refused(Exception):
    """`codes` are stable words (`missing_field:assignee`, `evidence_required`, ...), one per fault."""

    def __init__(self, codes: list[str]) -> None:
        super().__init__("; ".join(codes))
        self.codes = codes
