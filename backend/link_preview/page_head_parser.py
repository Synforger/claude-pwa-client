"""Takes the title and the picture of a page from the bytes of its head. Only computes; `page_fetcher.py` feeds it
what it reads and stops once the head is over.
"""
from __future__ import annotations

import codecs
import re
from html.parser import HTMLParser

#: A title longer than this is cut.
MAX_TITLE_LENGTH = 300
#: HTML names the charset within the first bytes of a page; the parser waits for this many before it picks one.
CHARSET_SNIFF_BYTES = 1024
#: The charsets a web page is read in (by the name Python's codec has).
PAGE_CHARSETS = frozenset({
    "ascii", "big5", "cp1250", "cp1251", "cp1252", "cp1253", "cp1254", "cp1255", "cp1256", "cp1257", "cp1258", "cp874",
    "cp932", "cp949", "euc_jp", "euc_kr", "gb18030", "gb2312", "gbk", "iso2022_jp", "iso8859-1", "iso8859-2",
    "iso8859-5", "iso8859-7", "iso8859-9", "iso8859-15", "koi8-r", "koi8-u", "shift_jis", "utf-8", "utf-16",
})
# Pages that say one charset and are written in its larger successor (browsers read them as the successor).
_WIDER_CHARSETS = {"shift_jis": "cp932", "ascii": "cp1252", "iso8859-1": "cp1252", "gb2312": "gb18030",
                   "gbk": "gb18030", "euc_kr": "cp949"}
# Names pages use that Python does not know.
_PAGE_CHARSET_NAMES = {"x-sjis": "cp932", "windows-31j": "cp932", "x-euc-jp": "euc_jp"}
_META_CHARSET_RE = re.compile(rb"""<meta[^>]{0,200}?charset\s*=\s*["']?\s*([A-Za-z0-9_\-:]+)""", re.IGNORECASE)


class PageHeadParser(HTMLParser):
    """The title and the picture a page names in its head. Give it the bytes in order with `add`, then `finish`."""

    def __init__(self, header_charset: str | None = None):
        """header_charset: the charset the answer's Content-Type names, if any"""
        super().__init__(convert_charrefs=True)
        self.is_done = False
        self._header_charset = header_charset
        self._decoder: codecs.IncrementalDecoder | None = None
        self._waiting = b""
        self._meta: dict[str, str] = {}
        self._title_parts: list[str] = []
        self._is_in_title = False
        self._has_title = False

    def add(self, chunk: bytes) -> None:
        """Take the next bytes of the page. `is_done` turns true once the head is over."""
        if self._decoder is None:
            self._waiting += chunk
            if len(self._waiting) < CHARSET_SNIFF_BYTES:
                return
            chunk = self._start_decoding()
        self.feed(self._decoder.decode(chunk))

    def finish(self) -> None:
        """No more bytes come: read what is still waiting."""
        if self._decoder is None:
            waiting = self._start_decoding()
            self.feed(self._decoder.decode(waiting, final=True))

    @property
    def title(self) -> str | None:
        """`og:title`, else `<title>`; None when the page names neither."""
        return _one_line(self._meta.get("og:title", "")) or _one_line("".join(self._title_parts))

    @property
    def image(self) -> str | None:
        """`og:image`, else `twitter:image`, as written (it can be relative); None when the page names neither."""
        return self._meta.get("og:image") or self._meta.get("twitter:image")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.is_done:
            return
        if tag == "body":
            self.is_done = True
        elif tag == "title":
            self._is_in_title = not self._has_title
        elif tag == "meta":
            values = dict(attrs)
            key = (values.get("property") or values.get("name") or "").lower()
            content = (values.get("content") or "").strip()
            if key and content:
                self._meta.setdefault(key, content)

    def handle_endtag(self, tag: str) -> None:
        if tag == "head":
            self.is_done = True
        elif tag == "title" and self._is_in_title:
            self._is_in_title = False
            self._has_title = True

    def handle_data(self, data: str) -> None:
        if self._is_in_title and not self.is_done:
            self._title_parts.append(data)

    def _start_decoding(self) -> bytes:
        """Pick the charset from what is waiting, and hand the waiting bytes back."""
        waiting, self._waiting = self._waiting, b""
        named = _META_CHARSET_RE.search(waiting)
        charset = (_page_charset(self._header_charset)
                   or _page_charset(named.group(1).decode("ascii") if named else None) or "utf-8")
        self._decoder = codecs.getincrementaldecoder(charset)(errors="replace")
        return waiting


def _page_charset(name: str | None) -> str | None:
    """The codec to read a page that names the charset `name` with; None for a name that is no web charset."""
    if not name:
        return None
    try:
        found = codecs.lookup(_PAGE_CHARSET_NAMES.get(name.lower(), name)).name
    except (LookupError, ValueError):
        return None
    return _WIDER_CHARSETS.get(found, found) if found in PAGE_CHARSETS else None


def _one_line(text: str) -> str | None:
    """`text` on one line and not past the limit; None when nothing is left."""
    line = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return line[:MAX_TITLE_LENGTH] or None
