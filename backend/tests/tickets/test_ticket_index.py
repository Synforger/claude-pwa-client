"""The index of the tickets: what it knows of a ticket (and no title or text), how an older row is read, and the id of a machine."""
from __future__ import annotations

import json
import socket

import pytest
from fastapi import HTTPException

import backend._common.config as config_mod
from backend.tests.tickets.samples import make_ticket, ticket_env, write_config  # noqa: F401
from backend.tickets import ticket_index, ticket_places, ticket_service


def test_the_id_of_a_ticket_starts_with_the_machine_name_of_the_configuration(ticket_env):
    assert make_ticket().startswith("home-")
    write_config(ticket_env.guard._monkeypatch, ticket_env.root, machine_name="office")
    assert make_ticket().startswith("office-")


def test_the_machine_name_is_the_host_when_the_configuration_has_none(ticket_env):
    write_config(ticket_env.guard._monkeypatch, ticket_env.root)
    assert config_mod.MACHINE_NAME == socket.gethostname().split(".")[0]


def test_the_index_holds_the_place_the_holder_the_opener_the_state_what_is_wanted_the_origin_and_the_due_day_and_no_title_or_text(
        ticket_env):
    ticket = make_ticket(title="A secret title", text="A secret body")
    raw = (ticket_env.tickets / "index.json").read_text(encoding="utf-8")
    assert "secret" not in raw and str(ticket_env.tickets) not in raw
    assert json.loads(raw) == {ticket: {"place_key": ticket_places.outside_key(), "holder": "ses_a", "opener": "ses_a",
                                        "status": "open", "wants": None, "origin": "self", "due": None}}


def test_a_row_written_before_origin_and_due_existed_is_read_with_their_defaults(ticket_env):
    ticket_env.tickets.mkdir(parents=True)
    (ticket_env.tickets / "index.json").write_text(json.dumps({"home-261101-01": {
        "place_key": "k", "holder": "ses_a", "opener": "ses_a", "status": "open", "wants": None}}), encoding="utf-8")
    assert ticket_index.get("home-261101-01") == ticket_index.IndexRow("k", "ses_a", "ses_a", "open", None, "self", None)


def test_an_origin_or_a_due_day_of_a_form_that_is_not_one_is_read_as_the_default(ticket_env):
    ticket_env.tickets.mkdir(parents=True)
    (ticket_env.tickets / "index.json").write_text(json.dumps({"home-261101-01": {
        "place_key": "k", "holder": "ses_a", "opener": "ses_a", "status": "open", "wants": None, "origin": 7, "due": 20261201}}),
        encoding="utf-8")
    row = ticket_index.get("home-261101-01")
    assert (row.origin, row.due) == ("self", None)


def test_a_ticket_that_is_not_in_the_index_is_unknown(ticket_env):
    with pytest.raises(HTTPException) as refused:
        ticket_service.row_of("home-261119-09")
    assert refused.value.detail["code"] == "ticket_unknown"
