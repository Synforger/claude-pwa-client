"""Tests of `POST /link-preview` (= `backend/routes/link_preview.py`): what the screen is answered, and who is."""
from __future__ import annotations

import pytest

from backend.link_preview.link_preview_reader import LinkPreview


def modules():
    """The app and the route, imported when a test runs: the app reads the configuration's agents when it is first
    imported, and the test session puts its own configuration in place only after collection."""
    import backend.routes.link_preview as routes  # noqa: PLC0415
    from backend.main import app  # noqa: PLC0415
    return app, routes


class Kept:
    def __init__(self):
        self.asked: list[str] = []

    async def load(self, url: str) -> LinkPreview:
        self.asked.append(url)
        return LinkPreview("Harbour", None)


@pytest.fixture
def reader(monkeypatch):
    _, routes = modules()
    kept = Kept()
    monkeypatch.setattr(routes, "reader", kept)
    return kept


def asked(body, *, client="testclient"):
    from fastapi.testclient import TestClient  # noqa: PLC0415
    app, _ = modules()
    return TestClient(app, client=(client, 50000)).post("/link-preview", json=body)


@pytest.mark.parametrize("client", ["127.0.0.1", "100.101.102.103", "fd7a:115c:a1e0::9"])
def test_this_machine_and_the_operators_screen_are_answered(reader, client):
    response = asked({"url": "https://news.example/story"}, client=client)
    assert response.status_code == 200
    assert response.json() == {"title": "Harbour", "image": None}
    assert reader.asked == ["https://news.example/story"]


@pytest.mark.parametrize("client", ["203.0.113.9", "192.168.1.20"])
def test_anyone_else_is_refused_and_nothing_is_read(reader, client):
    response = asked({"url": "https://news.example/story"}, client=client)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "link_preview_local_only"
    assert reader.asked == []


@pytest.mark.parametrize("body", [{}, {"url": "https://news.example/" + "a" * 2048}, {"url": 3}])
def test_a_body_that_is_no_url_is_refused(reader, body):
    assert asked(body).status_code == 422
    assert reader.asked == []


@pytest.mark.parametrize("url", ["http://127.0.0.1:8765/sessions", "file:///etc/hosts", "https://mac.t1.ts.net/"])
def test_an_inside_url_is_answered_with_nothing(url):
    response = asked({"url": url})
    assert (response.status_code, response.json()) == (200, {"title": None, "image": None})
