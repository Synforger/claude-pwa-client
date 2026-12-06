"""`backend/accounts/login_identity.py`: two accounts of the settings that are logged in to one login are found from the
`oauthAccount` of each account's `.claude.json`, and the mark that is compared reveals nothing of the login."""
from __future__ import annotations

import json
import logging

import pytest

from backend.accounts import login_identity

PERSONAL = {"display_name": "Personal", "env": {}}


def write_login(folder, *, account: str = "acc-1", organization: str = "org-1", email: str = "me@example.com") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".claude.json").write_text(json.dumps({"numStartups": 3, "oauthAccount": {
        "accountUuid": account, "organizationUuid": organization, "emailAddress": email, "displayName": "Me"}}),
        encoding="utf-8")


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A home folder whose `~/.claude.json` is the personal account's; `work` keeps its own folder."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".claude.json").write_text("{}", encoding="utf-8")
    return tmp_path


def accounts_of(home) -> dict:
    return {"personal": PERSONAL, "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": str(home / "work")}}}


def test_the_same_oauth_account_in_both_files_is_found_as_one_login(home):
    write_login(home / "work")
    (home / ".claude.json").write_text((home / "work" / ".claude.json").read_text(encoding="utf-8"), encoding="utf-8")
    marks = login_identity.read_login_marks(accounts_of(home))
    assert marks["personal"] == marks["work"] and marks["personal"] is not None
    assert login_identity.same_login_groups(marks) == [["personal", "work"]]
    assert login_identity.same_login_partners(marks) == {"personal": ["work"], "work": ["personal"]}


def test_another_account_or_another_organization_is_another_login(home):
    write_login(home / "work", account="acc-2")
    (home / ".claude.json").write_text(json.dumps({"oauthAccount": {"accountUuid": "acc-1",
                                                                    "organizationUuid": "org-1"}}), encoding="utf-8")
    marks = login_identity.read_login_marks(accounts_of(home))
    assert login_identity.same_login_groups(marks) == []
    write_login(home / "work", account="acc-1", organization="org-2")
    marks = login_identity.read_login_marks(accounts_of(home))
    assert marks["personal"] != marks["work"] and login_identity.same_login_groups(marks) == []
    assert login_identity.same_login_partners(marks) == {"personal": [], "work": []}


@pytest.mark.parametrize("content", [None, "not json", "[]", "{}", '{"oauthAccount": null}',
                                     '{"oauthAccount": {"accountUuid": "acc-1"}}'])
def test_an_account_whose_login_cannot_be_read_has_no_mark_and_is_not_compared(home, content):
    write_login(home / "work")
    personal = home / ".claude.json"
    if content is None:
        personal.unlink()
    else:
        personal.write_text(content, encoding="utf-8")
    marks = login_identity.read_login_marks(accounts_of(home))
    assert marks["personal"] is None and marks["work"] is not None
    assert login_identity.same_login_groups(marks) == []
    assert login_identity.same_login_partners(marks) == {"personal": [], "work": []}


def test_two_accounts_that_cannot_be_read_are_not_taken_for_one_login():
    assert login_identity.same_login_groups({"a": None, "b": None}) == []


def test_three_accounts_of_one_login_make_one_group_in_the_order_of_the_settings():
    marks = {"a": "m1", "b": "m2", "c": "m1", "d": "m1"}
    assert login_identity.same_login_groups(marks) == [["a", "c", "d"]]
    assert login_identity.same_login_partners(marks) == {"a": ["c", "d"], "b": [], "c": ["a", "d"], "d": ["a", "c"]}


def test_the_mark_is_twelve_hex_digits_and_holds_none_of_the_login(home, caplog):
    write_login(home / "work", account="acc-secret-uuid", organization="org-secret-uuid", email="who@example.com")
    with caplog.at_level(logging.DEBUG):
        mark = login_identity.read_login_marks(accounts_of(home))["work"]
        login_identity.read_login_marks({"broken": {"env": {"CLAUDE_CONFIG_DIR": str(home / "none")}}})
    assert mark is not None and len(mark) == 12 and int(mark, 16) >= 0
    for secret in ("acc-secret-uuid", "org-secret-uuid", "who@example.com", "Me"):
        assert secret not in mark and secret not in caplog.text


def test_an_account_without_a_config_folder_reads_the_home_file_and_a_folder_with_a_tilde_is_expanded(home):
    write_login(home / "second")
    (home / ".claude.json").write_text((home / "second" / ".claude.json").read_text(encoding="utf-8"), encoding="utf-8")
    accounts = {"personal": PERSONAL, "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": "~/second"}},
                "bare": None}
    marks = login_identity.read_login_marks(accounts)
    assert marks["personal"] == marks["work"] == marks["bare"]


def test_a_changed_file_is_read_again(home):
    write_login(home / "work", account="acc-1")
    first = login_identity.read_login_marks(accounts_of(home))["work"]
    write_login(home / "work", account="acc-2-longer-so-the-size-changes")
    assert login_identity.read_login_marks(accounts_of(home))["work"] != first
