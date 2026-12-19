"""The description of an event as plain text. Google keeps what the owner typed in the calendar, which may carry a few tags
(`<br>`, `<p>`, `<a href>`, `<b>`, lists); the screen shows text, so the tags are taken out and line breaks are kept. Used by
`calendar_change.py`.
"""
from __future__ import annotations

import html
from html.parser import HTMLParser

#: Tags that begin and end a block of text; a line ends at each, once.
_BLOCK_TAGS = frozenset({"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol"})
#: Where a list item begins, so that a list stays one.
_BULLET = "・"


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br":
            self.parts.append("\n")
        elif tag in _BLOCK_TAGS:
            self._end_line()
        if tag == "li":
            self.parts.append(_BULLET)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self._end_line()

    def _end_line(self) -> None:
        if self.parts and not self.parts[-1].endswith("\n"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text_of(text: str) -> str:
    """`text` with its tags taken out and its entities read, a break where a tag breaks a line; at most one empty line in a row,
    and none at either end. A text with no `<` is returned as it is, apart from the ends and the entities."""
    if "<" in text:
        collector = _TextCollector()
        collector.feed(text)
        collector.close()
        text = "".join(collector.parts)
    else:
        text = html.unescape(text)
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    kept: list[str] = []
    for line in lines:
        if line or (kept and kept[-1]):
            kept.append(line)
    return "\n".join(kept).strip()
