"""Answers what the page behind a link says of itself, keeping the answers in memory. Used by
`backend/routes/link_preview.py`.

An answer is kept for a day, a failure for an hour, up to a fixed number of addresses (the one asked longest ago goes
first). A bounded number of pages are read at a time, and an address already being read is waited for. Each read leaves
one log line that names the host and never the rest of the URL.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import NamedTuple

from backend.link_preview import address_rules
from backend.link_preview.page_fetcher import PageFetcher
from backend.link_preview.preview_failure import PreviewFailure

logger = logging.getLogger(__name__)

KEEP_ANSWER_SEC = 24 * 3600
KEEP_FAILURE_SEC = 3600
MAX_KEPT_ANSWERS = 500
#: How many pages outside are read at the same time.
MAX_READS_AT_ONCE = 4
NO_HOST = "(none)"


class LinkPreview(NamedTuple):
    """The title and the picture of a page; None for what it does not give."""

    title: str | None
    image: str | None


class LinkPreviewReader:
    """The previews of links, read once and kept."""

    def __init__(self, fetcher: PageFetcher | None = None, *, clock: Callable[[], float] = time.monotonic,
                 max_kept: int = MAX_KEPT_ANSWERS, max_reads_at_once: int = MAX_READS_AT_ONCE):
        self._fetcher = fetcher or PageFetcher()
        self._clock = clock
        self._max_kept = max_kept
        self._slots = asyncio.Semaphore(max_reads_at_once)
        self._kept: OrderedDict[str, tuple[float, LinkPreview]] = OrderedDict()   # url → (until, answer)
        self._reading: dict[str, asyncio.Task[LinkPreview]] = {}

    async def load(self, url: str) -> LinkPreview:
        """The preview of `url`: the kept one, else read now."""
        kept = self._kept.get(url)
        if kept is not None and self._clock() < kept[0]:
            self._kept.move_to_end(url)
            return kept[1]
        task = self._reading.get(url)
        if task is None:
            task = self._reading[url] = asyncio.create_task(self._read(url))
        # a caller that goes away leaves the read to the others waiting for it, and its answer is kept
        return await asyncio.shield(task)

    async def _read(self, url: str) -> LinkPreview:
        try:
            async with self._slots:
                started = time.monotonic()
                preview, keep_sec, reason = await asyncio.to_thread(self._fetch, url)
                elapsed_ms = round((time.monotonic() - started) * 1000)
            logger.info("link preview: host=%s image=%s reason=%s ms=%d", address_rules.host_of(url) or NO_HOST,
                        "yes" if preview.image else "no", reason, elapsed_ms)
            self._kept[url] = (self._clock() + keep_sec, preview)
            self._kept.move_to_end(url)
            while len(self._kept) > self._max_kept:
                self._kept.popitem(last=False)
            return preview
        finally:
            self._reading.pop(url, None)

    def _fetch(self, url: str) -> tuple[LinkPreview, int, str]:
        """→ the preview, how long it is kept, and the reason the log names"""
        try:
            page = self._fetcher.fetch(url)
        except PreviewFailure as failure:
            return LinkPreview(None, None), KEEP_FAILURE_SEC, failure.reason
        except Exception as error:
            # the message of an error can hold the URL, so its kind alone is written
            return LinkPreview(None, None), KEEP_FAILURE_SEC, f"error_{type(error).__name__}"
        reason = "ok" if page.image else "image_refused" if page.is_image_refused else "no_image"
        return LinkPreview(page.title, page.image), KEEP_ANSWER_SEC, reason

