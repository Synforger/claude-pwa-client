"""The key file of a CalDAV account: what is read, what is refused, that the password never shows in a text of the key, and which
addresses a password may be sent to."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.caldav.caldav_failure import REFUSED, CalDavFailure
from backend.caldav.caldav_key import read_key
from backend.caldav.caldav_site import is_same_site


def write(path: Path, content: object) -> Path:
    path.write_text(json.dumps(content) if not isinstance(content, str) else content, encoding="utf-8")
    return path


def test_a_key_file_is_read_and_its_text_does_not_show_the_password(tmp_path: Path) -> None:
    key = read_key(write(tmp_path / "k.json", {"url": "https://caldav.icloud.com/", "username": "me@example.com", "password": "zzsecret"}))
    assert (key.url, key.username, key.password) == ("https://caldav.icloud.com/", "me@example.com", "zzsecret")
    assert "zzsecret" not in repr(key) and "zzsecret" not in str(key)


@pytest.mark.parametrize("content", ["not json", "[]", {"url": "https://x.example/", "username": "u"},
                                     {"url": "https://x.example/", "username": "", "password": "p"}])
def test_a_file_that_is_not_the_form_is_refused_by_a_kind_that_shows_nothing_of_it(tmp_path: Path, content: object) -> None:
    with pytest.raises(CalDavFailure) as raised:
        read_key(write(tmp_path / "k.json", content))
    assert raised.value.reason == REFUSED and raised.value.detail == "key_unreadable"


def test_a_missing_file_and_a_door_that_is_not_https_are_refused(tmp_path: Path) -> None:
    with pytest.raises(CalDavFailure):
        read_key(tmp_path / "nothing.json")
    with pytest.raises(CalDavFailure) as raised:
        read_key(write(tmp_path / "k.json", {"url": "http://caldav.example.com/", "username": "u", "password": "p"}))
    assert raised.value.detail == "key_bad_url"
    assert read_key(write(tmp_path / "local.json", {"url": "http://127.0.0.1:8080/", "username": "u", "password": "p"})).username == "u"


def test_a_password_goes_to_the_door_and_to_hosts_under_its_parent_domain_only() -> None:
    door = "https://caldav.icloud.com/"
    assert is_same_site(door, "https://caldav.icloud.com/123/principal/")
    assert is_same_site(door, "https://p12-caldav.icloud.com/123/calendars/")
    assert not is_same_site(door, "https://icloud.com.evil.example/123/")
    assert not is_same_site(door, "https://evil.example/123/")
    assert not is_same_site(door, "http://p12-caldav.icloud.com/123/")
    assert not is_same_site("https://example.com/", "https://other.com/")
