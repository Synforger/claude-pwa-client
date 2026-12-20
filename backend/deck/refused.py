"""The refusal of a write: the codes of what is wrong with it, nothing is written. Raised by `service/`; the mouth that took
the write turns it into its own answer.
"""
from __future__ import annotations


class Refused(Exception):
    """`codes` are stable words (`missing_field:assignee`, `evidence_required`, ...), one per fault.

    A write of many rows at once (a decision of a bundle) also says which rows each code is about: `rows` maps a code to the rows it
    was refused for, each as `<book>#<row id> 項目 <entry id>` (`rows_of`), so that one answer shows every fault of the bundle."""

    def __init__(self, codes: list[str], rows: dict[str, list[str]] | None = None) -> None:
        super().__init__("; ".join(codes))
        self.codes = codes
        self.rows = rows or {}

    def said(self) -> list[str]:
        """The codes in words: each followed by the rows it was refused for, `missing_field:purpose (hub#85 項目 43, hub#86 項目 44)`."""
        return [f"{code} ({', '.join(self.rows[code])})" if self.rows.get(code) else code for code in self.codes]
