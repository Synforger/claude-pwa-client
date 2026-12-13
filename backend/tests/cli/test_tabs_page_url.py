"""`tabs page-url` prints the URL the backend makes, and stops with its reason."""
from urllib.parse import parse_qs, urlsplit

from backend.tests.cli.tabs_harness import backend, tabs  # noqa: F401 (= the fixtures)


# --- ページの tailnet の URL -----------------------------------------------------------------------------


def test_page_url_prints_the_url_the_backend_makes_for_the_absolute_path(tabs):
    page = tabs.work / "page.html"
    page.write_text("x", encoding="utf-8")
    assert tabs.run("page-url", str(page)) == 0, tabs.err
    assert tabs.out == "https://mac.tailnet.ts.net:8776/agent/page.html\n"
    [asked] = [call for call in tabs.backend.calls if call["path"].startswith("/page-url?")]
    assert parse_qs(urlsplit(asked["path"]).query) == {"path": [str(page)]}


def test_page_url_stops_with_the_backend_s_reason(tabs):
    tabs.backend.answers["page-url"] = 409
    assert tabs.run("page-url", str(tabs.work / "page.html")) == 1
    assert tabs.out == ""
    assert "[page_not_on_tailnet]: not served" in tabs.err
