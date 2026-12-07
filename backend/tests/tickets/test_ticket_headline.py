"""What the head of a ticket says: where the work is, the open question, and the one line a list and `show` give."""
from __future__ import annotations

from backend.cli import ticket as ticket_command
from backend.tickets import ticket_headline


def _line(kind: str, text: str, **extra: str) -> dict:
    return {"kind": kind, "at": "2026-11-19T09:00:00+00:00", "tab": "ses_a", "tab_title": "work", "tier": "", "text": text,
            **extra}


OPENED = _line("opened", "Fix the title.\nIt is too long.\n\nDetails below.")
ADDED = _line("added", "Fixed; waiting for CI.\n\n- log")
ASKED = _line("asked", "A or B?\n\nWhy it matters.", recommend="A, because.\n\nMore.")


def test_the_head_is_the_first_paragraph_of_the_newest_line_that_opened_or_added():
    assert ticket_headline.head_of([OPENED], "open")["now"] == "Fix the title.\nIt is too long."
    assert ticket_headline.headline([OPENED, ADDED, _line("passed", "", to="ses_b")], "open") == "Fixed; waiting for CI."


def test_a_ticket_waiting_for_the_operator_is_headed_by_its_question_and_recommendation():
    head = ticket_headline.head_of([OPENED, ASKED], "waiting-operator")
    assert head == {"now": "", "now_at": "", "ask": {"text": "A or B?", "recommend": "A, because."}, "tally": None}
    assert ticket_headline.headline([OPENED, ASKED], "waiting-operator") == "A or B?"
    assert ticket_headline.head_of([OPENED, ASKED, ADDED], "waiting-operator")["now"] == "Fixed; waiting for CI."
    assert ticket_headline.head_of([OPENED, ASKED], "open")["ask"] is None


def test_show_prints_the_head_before_the_lines_even_when_it_leaves_them_out(monkeypatch, capsys):
    monkeypatch.setenv("PWA_SID", "ses_a")
    body = {"ok": True, "id": "home-261119-01", "status": "open", "holder": "ses_a", "entries": [OPENED, ADDED]}
    ticket_command.run(["show", "home-261119-01", "--since-mine"], lambda *_args, **_kwargs: (200, body))
    assert capsys.readouterr().out.splitlines()[1] == "今: Fixed; waiting for CI."


def test_a_close_with_words_heads_the_ticket_and_a_close_without_them_does_not():
    closed = _line("closed", "Done: deployed.\n\n- details")
    assert ticket_headline.head_of([OPENED, ADDED, closed], "closed")["now"] == "Done: deployed."
    assert ticket_headline.head_of([OPENED, ADDED, _line("closed", "")], "closed")["now"] == "Fixed; waiting for CI."


def test_the_head_names_the_line_where_the_work_is_by_its_time_so_a_frame_can_stand_for_it():
    later = {**ADDED, "at": "2026-11-19T10:00:00+00:00"}
    assert ticket_headline.head_of([OPENED, later], "open")["now_at"] == later["at"]
    assert ticket_headline.head_of([OPENED, ASKED], "waiting-operator")["now_at"] == ""
