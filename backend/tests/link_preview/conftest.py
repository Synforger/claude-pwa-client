"""The stand-in site of these tests."""
from __future__ import annotations

import pytest

from backend.tests.link_preview.stand_in_site import PUBLIC, StandInSite


@pytest.fixture
def site():
    stand_in = StandInSite()
    stand_in.names["news.example"] = [PUBLIC]
    stand_in.names["pictures.example"] = [PUBLIC]
    yield stand_in
    stand_in.close()
