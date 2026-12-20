"""How the backend keeps what it read of linked pages, how many it reads at once and what it writes to its log
(`backend/link_preview/link_preview_reader.py`)."""
from __future__ import annotations

import logging
import threading
import time

from backend.link_preview.link_preview_reader import (KEEP_ANSWER_SEC, KEEP_FAILURE_SEC, LinkPreview, LinkPreviewReader,
                                                     MAX_READS_AT_ONCE)
from backend.link_preview.page_fetcher import PageFacts
from backend.link_preview.preview_failure import PreviewFailure
from backend.tests.async_run import run


class Pages:
    """A fetcher that answers from memory and counts what it was asked."""

    def __init__(self, *, hold_sec: float = 0.0):
        self.asked: list[str] = []
        self.at_once = self.most_at_once = 0
        self._hold_sec = hold_sec
        self._lock = threading.Lock()

    def fetch(self, url: str) -> PageFacts:
        with self._lock:
            self.asked.append(url)
            self.at_once += 1
            self.most_at_once = max(self.most_at_once, self.at_once)
        time.sleep(self._hold_sec)
        with self._lock:
            self.at_once -= 1
        if "fails" in url:
            raise PreviewFailure("timeout")
        if "breaks" in url:
            raise RuntimeError(f"broke on {url}")
        if "plain" in url:
            return PageFacts("Plain", None, "refused" in url, 10)
        return PageFacts("Title", "https://news.example/a.png", False, 10)


def test_an_answer_is_kept_a_day_and_a_failure_an_hour():
    pages, now = Pages(), [1000.0]
    reader = LinkPreviewReader(pages, clock=lambda: now[0])
    good, bad = "https://news.example/good", "https://news.example/fails"

    async def ask():
        return [await reader.load(good), await reader.load(bad)]

    first = run(ask())
    assert first == [LinkPreview("Title", "https://news.example/a.png"), LinkPreview(None, None)]
    now[0] += KEEP_FAILURE_SEC - 1
    assert run(ask()) == first
    assert pages.asked == [good, bad]
    now[0] += 2
    run(ask())
    assert pages.asked == [good, bad, bad]
    now[0] += KEEP_ANSWER_SEC
    run(ask())
    assert pages.asked == [good, bad, bad, good, bad]


def test_the_address_asked_longest_ago_is_dropped_first():
    pages = Pages()
    reader = LinkPreviewReader(pages, max_kept=2)

    async def ask(*names):
        for name in names:
            await reader.load(f"https://news.example/{name}")

    run(ask("a", "b", "a", "c", "a", "b"))
    assert [url.rsplit("/", 1)[1] for url in pages.asked] == ["a", "b", "c", "b"]


def test_a_few_pages_are_read_at_once_and_one_address_once():
    import asyncio  # noqa: PLC0415
    pages = Pages(hold_sec=0.05)

    async def ask():
        reader = LinkPreviewReader(pages)
        urls = [f"https://news.example/{n}" for n in range(10)]
        return await asyncio.gather(*(reader.load(url) for url in [*urls, *urls]))

    assert len(run(ask())) == 20
    assert len(pages.asked) == 10
    assert pages.most_at_once == MAX_READS_AT_ONCE


def test_each_read_leaves_one_line_with_the_host_and_nothing_else_of_the_url(caplog):
    reader = LinkPreviewReader(Pages())

    async def ask():
        for path in ("good", "plain", "plain-refused", "fails", "breaks"):
            await reader.load(f"https://News.example/secret-{path}?token=abc")
        await reader.load("https://news.example/secret-good?token=abc")
        await reader.load("https://News.example/secret-good?token=abc")
        await reader.load("not a url /secret")

    with caplog.at_level(logging.INFO, logger="backend.link_preview.link_preview_reader"):
        run(ask())
    lines = [record.getMessage() for record in caplog.records]
    assert [line.rsplit(" ms=", 1)[0] for line in lines] == [
        "link preview: host=news.example image=yes reason=ok",
        "link preview: host=news.example image=no reason=no_image",
        "link preview: host=news.example image=no reason=image_refused",
        "link preview: host=news.example image=no reason=timeout",
        "link preview: host=news.example image=no reason=error_RuntimeError",
        "link preview: host=news.example image=yes reason=ok",
        "link preview: host=(none) image=yes reason=ok",
    ]
    assert all(line.rsplit(" ms=", 1)[1].isdigit() for line in lines)
    assert "secret" not in caplog.text and "token" not in caplog.text
