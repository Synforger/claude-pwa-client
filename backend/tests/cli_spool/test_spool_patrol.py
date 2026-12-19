"""The patrol delivers what `tabs` kept while the backend did not answer, once, and settles each file by what the delivery
came to (one example for each row of the table of the design); tmux and claude are not started."""
from __future__ import annotations

import ast
import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException

from backend.cli_spool import spool_judgement, spool_patrol, spool_store
from backend.cli_spool.spool_redeliver import Redelivery
from backend.peers import seen_message_ids
from backend.routes import agent_messages as am
from backend.tests.async_run import run
from backend.tests.cli_spool.conftest import CHILD, PARENT, keep_message, report_message


def kept_ids() -> list[str]:
    return [message["message_id"] for message in spool_store.pending()]


def refusal(status: int, code: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": f"words of {code}"})


@pytest.fixture
def delivery(monkeypatch):
    """What `deliver_agent_message` does, which a test sets: `answers` are used in order (an exception is raised, a dict is
    returned), then `default`. `calls` are the (receiver, text, message id) it was asked for."""
    class Delivery:
        answers: list = []
        default: object = {"ok": True, "to": PARENT}
        calls: list = []

    state = Delivery()
    state.answers, state.calls = [], []

    async def fake(to, text, *, message_id, sender=None, hands_work=True, **_):
        state.calls.append((to, text, message_id))
        answer = state.answers.pop(0) if state.answers else state.default
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(am, "deliver_agent_message", fake)
    return state


# --- a message the delivery took ----------------------------------------------------------------------------------


def test_a_message_is_delivered_with_the_line_that_says_it_comes_late_and_its_file_goes(family, typed):
    keep_message(text="please look")
    run(spool_patrol.tick())
    [(tab, text)] = typed
    assert tab == PARENT and "に打たれ、backend が止まっていたため今届きました)" in text and "please look" in text
    assert text.index("今届きました") < text.index("please look")
    assert kept_ids() == []


@pytest.mark.parametrize("answer", [
    {"ok": True, "kept": True},                        # waits in the queue of a tab that no account may run
    {"ok": True, "queued": True},
    {"ok": True, "outbox": True, "to": "home:ses_x"},  # handed to the outbox of another machine
    {"ok": True, "duplicate": True},
])
def test_a_message_the_delivery_kept_for_the_tab_or_passed_on_is_done_with(family, delivery, answer):
    keep_message()
    delivery.default = answer
    run(spool_patrol.tick())
    assert kept_ids() == [] and len(delivery.calls) == 1


def test_a_message_that_may_have_arrived_is_not_delivered_again(family, delivery):
    keep_message()
    delivery.answers = [refusal(500, spool_judgement.UNCONFIRMED_CODE)]
    run(spool_patrol.tick())
    assert kept_ids() == [] and len(delivery.calls) == 1


def test_a_message_the_first_run_delivered_is_not_typed_again_by_the_next_run(family, typed, monkeypatch):
    keep_message()
    remove = spool_store.remove
    monkeypatch.setattr(spool_store, "remove", lambda message_id: None)   # the backend went down before the file was deleted
    run(spool_patrol.tick())
    assert len(typed) == 1 and kept_ids() == ["a" * 32]
    monkeypatch.setattr(spool_store, "remove", remove)
    seen_message_ids.forget_in_flight()                                   # a start
    run(spool_patrol.tick())
    assert len(typed) == 1 and kept_ids() == []


# --- a message whose cause passes ---------------------------------------------------------------------------------


@pytest.mark.parametrize("status, code", [
    (503, "agent_message_check_failed"), (409, "agent_message_receiver_not_running"),
    (409, "agent_message_receiver_not_ready"), (409, "agent_message_not_taken"), (500, am.NOT_SENT_CODE),
    (409, "agent_message_in_flight"),
])
def test_a_message_that_could_not_be_typed_for_now_stays_for_the_next_look(family, delivery, status, code):
    keep_message()
    delivery.answers = [refusal(status, code)]
    run(spool_patrol.tick())
    assert kept_ids() == ["a" * 32]
    run(spool_patrol.tick())
    assert kept_ids() == [] and len(delivery.calls) == 2


def backend_strings() -> set[str]:
    """Every string constant of the backend's own code (not its tests, this package, or the generated tables): a code a
    door answers with is written in one of them, as a constant or in the call that raises it."""
    root = Path(am.__file__).resolve().parents[1]
    found: set[str] = set()
    for path in root.rglob("*.py"):
        parts = path.relative_to(root).parts
        if parts[0] in ("tests", "cli_spool", "_generated", "__pycache__"):
            continue
        found.update(node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                     if isinstance(node, ast.Constant) and isinstance(node.value, str))
    return found


def test_the_codes_of_the_judgement_are_the_codes_the_backend_answers_with():
    # A code spelled one way here and another there would turn a cause that passes into a refusal that drops the message.
    assert spool_judgement.UNCONFIRMED_CODE == am.UNCONFIRMED_CODE and am.NOT_SENT_CODE in spool_judgement.TEMPORARY_CODES
    written = backend_strings()
    assert sorted(code for code in {*spool_judgement.TEMPORARY_CODES, spool_judgement.UNCONFIRMED_CODE}
                  if code not in written) == []
    assert "agent_message_not_a_code_of_the_backend" not in written


def test_the_messages_after_a_kept_one_for_the_same_tab_wait_for_it(family, delivery):
    keep_message(message_id="1" * 32, age_sec=300)
    keep_message(message_id="2" * 32, age_sec=200)
    keep_message(message_id="3" * 32, to=CHILD, sender=PARENT, age_sec=100)
    delivery.answers = [refusal(409, "agent_message_receiver_not_ready")]
    run(spool_patrol.tick())
    assert [call[2] for call in delivery.calls] == ["1" * 32, "3" * 32] and kept_ids() == ["1" * 32, "2" * 32]


def test_only_one_look_runs_at_a_time(family, monkeypatch):
    keep_message()
    started = []

    async def slow(message):
        started.append(message["message_id"])
        await asyncio.sleep(0.05)
        return Redelivery(spool_judgement.DELIVERED)

    monkeypatch.setattr(spool_patrol, "redeliver", slow)

    async def two_looks():
        await asyncio.gather(spool_patrol.tick(), spool_patrol.tick())

    run(two_looks())
    assert started == ["a" * 32]


# --- a message that is refused, or ran out of time ---------------------------------------------------------------


def told(typed, tab) -> list[str]:
    return [text for to, text in typed if to == tab]


def test_a_refused_send_is_dropped_and_its_sender_is_told(family, typed, delivery):
    keep_message("send", sender=CHILD, to=PARENT)
    delivery.answers = [refusal(403, "agent_message_refused")]
    run(spool_patrol.tick())
    assert kept_ids() == []
    [notice] = told(typed, CHILD)
    assert '<cli-spool event="refused" to="ses_parent" code="agent_message_refused">' in notice
    assert "words of agent_message_refused" in notice
    assert told(typed, PARENT) == []


def test_a_refused_report_puts_the_memo_back_and_tells_the_parent_too(family, typed, delivery, memo):
    memo.write_text(memo.read_text(encoding="utf-8").replace("作業中", "完了"), encoding="utf-8")
    report_message()
    delivery.answers = [refusal(404, "agent_message_unknown_receiver")]
    run(spool_patrol.tick())
    assert kept_ids() == [] and "- 状態: 作業中" in memo.read_text(encoding="utf-8")
    assert '<cli-spool event="refused"' in told(typed, CHILD)[0]
    [for_parent] = told(typed, PARENT)
    assert "of the child tab ses_child to you" in for_parent and "<cli-spool event=\"refused\" to=\"ses_parent\"" in for_parent


def test_a_memo_that_changed_since_the_report_is_left_as_it_is(family, typed, delivery, memo):
    memo.write_text(memo.read_text(encoding="utf-8").replace("作業中", "詰まり"), encoding="utf-8")
    report_message()
    delivery.answers = [refusal(403, "agent_message_refused")]
    run(spool_patrol.tick())
    assert "- 状態: 詰まり" in memo.read_text(encoding="utf-8")


def test_a_message_kept_for_more_than_72_hours_is_dropped_as_expired_and_not_delivered(family, typed, delivery):
    keep_message(age_sec=spool_judgement.EXPIRY_SEC + 60)
    run(spool_patrol.tick())
    assert delivery.calls == [] and kept_ids() == []
    [notice] = told(typed, CHILD)
    assert '<cli-spool event="expired" to="ses_parent">' in notice and "72 hours" in notice


def test_an_expired_report_is_answered_as_a_refused_one(family, typed, delivery, memo):
    memo.write_text(memo.read_text(encoding="utf-8").replace("作業中", "完了"), encoding="utf-8")
    report_message(age_sec=spool_judgement.EXPIRY_SEC + 60)
    run(spool_patrol.tick())
    assert "- 状態: 作業中" in memo.read_text(encoding="utf-8") and len(told(typed, PARENT)) == 1


def test_a_message_whose_sender_is_gone_is_dropped_without_a_word(family, typed, delivery):
    keep_message(sender="ses_gone")
    run(spool_patrol.tick())
    assert kept_ids() == [] and delivery.calls == [] and typed == []


def test_a_file_that_is_not_a_message_is_moved_to_broken(family, delivery, spool_folder):
    keep_message()
    (spool_folder / ("b" * 32 + ".json")).write_text("{not json", encoding="utf-8")
    (spool_folder / ("c" * 32 + ".json")).write_text('{"kind": "send"}', encoding="utf-8")
    run(spool_patrol.tick())
    assert sorted(path.name for path in (spool_folder / "_broken").iterdir()) == ["b" * 32 + ".json", "c" * 32 + ".json"]
    assert len(delivery.calls) == 1
