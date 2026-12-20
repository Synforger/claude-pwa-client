"""`tabs remote-run`: the request it sends, how it waits, the exit codes (the command's own, 75, 77 and 70) and the last line of its
output. The backend's answers are scripted; the wait is run on a clock that the test moves."""
from __future__ import annotations

import pytest

from backend.cli import remote_run, tabs

ARGV = ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "unit:one", "--", "task", "test"]
REQUEST = {"repo": "proj", "ref": "abcdef1", "label": "unit:one", "command": ["task", "test"]}
RUN_ID = "a" * 32
RUNNING = (200, {"state": "running", "exit_code": None, "tail": "", "log_path": "/l/x.log"})


def _done(code: int, tail: str = "last line") -> tuple[int, dict]:
    return 200, {"state": "done", "exit_code": code, "tail": tail, "log_path": "/l/x.log"}


class _Backend:
    """The backend's two doors: the start answers `start`, and the reads answer `reads` one by one (the last one again)."""

    def __init__(self, start=(202, {"run_id": RUN_ID}), reads=(RUNNING,)) -> None:
        self.start, self.reads, self.made, self.now, self.slept = start, list(reads), [], 0.0, []

    def __call__(self, path, form=None, method=None, timeout=None, body=None):
        self.made.append((path, method, body))
        if method == "POST":
            return self.start
        return self.reads.pop(0) if len(self.reads) > 1 else self.reads[0]

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def run(self, argv=ARGV) -> int:
        return remote_run.run(argv, self, sleep=self.sleep, monotonic=lambda: self.now)


def test_it_sends_the_request_to_its_own_backend_and_reads_the_run_every_10_seconds(capsys):
    backend = _Backend(reads=[RUNNING, RUNNING, _done(0)])
    assert backend.run() == 0
    assert backend.made[0] == ("/remote-runs/home", "POST", REQUEST)
    assert [path for path, *_ in backend.made[1:]] == [f"/remote-runs/home/{RUN_ID}"] * 3
    assert backend.slept == [10, 10]


def test_a_folder_asked_for_goes_in_the_request_and_none_asked_leaves_the_field_out(capsys):
    backend = _Backend(reads=[_done(0)])
    assert backend.run([*ARGV[:ARGV.index("--")], "--cwd", "frontend", *ARGV[ARGV.index("--"):]]) == 0
    assert backend.made[0][2] == {**REQUEST, "cwd": "frontend"}
    plain = _Backend(reads=[_done(0)])
    plain.run()
    assert plain.made[0][2] == REQUEST and "cwd" not in plain.made[0][2]


@pytest.mark.parametrize("cwd", ["/etc", "..", "a/../..", ""])
def test_a_folder_that_leaves_the_root_is_refused_with_77_before_any_call(cwd, capsys):
    backend = _Backend()
    assert backend.run([*ARGV[:ARGV.index("--")], "--cwd", cwd, *ARGV[ARGV.index("--"):]]) == 77 and backend.made == []
    assert "remote_run_bad_cwd" in capsys.readouterr().err


def test_a_folder_the_commit_lacks_comes_back_as_400_and_ends_with_77(capsys):
    body = {"detail": {"code": "remote_run_bad_cwd", "message": "no such folder"}}
    assert _Backend(start=(400, body)).run() == 77


@pytest.mark.parametrize("code", [0, 3, 1, 124])
def test_it_ends_with_the_exit_code_of_the_command_that_ran_there(code, capsys):
    assert _Backend(reads=[_done(code)]).run() == code


def test_it_prints_the_tail_and_ends_its_output_with_the_line_that_names_the_log_there(capsys):
    _Backend(reads=[_done(3, "one\ntwo")]).run()
    assert capsys.readouterr() == ("one\ntwo\nremote-run log: home:/l/x.log\n", "")


@pytest.mark.parametrize("status, body, code", [
    (400, {"detail": {"code": "remote_run_unknown_repo", "message": "no such repo"}}, 77),
    (400, {"detail": {"code": "remote_run_unknown_machine", "message": "no such machine"}}, 77),
    (403, {"detail": {"code": "agent_message_unknown_peer", "message": "not a peer"}}, 77),
    (403, {"detail": {"code": "remote_run_not_accepted", "message": "no guard command"}}, 77),
    (403, {"detail": {"code": "remote_run_guard_refused", "message": "the guard said no"}}, 77),
    (503, {"detail": {"code": "remote_run_guard_failed", "message": "the guard gave no answer"}}, 75),
    (409, {"detail": {"code": "remote_run_duplicate", "message": "running"}}, 75),
    (502, {"detail": {"code": "remote_run_not_started", "message": "fetch failed"}}, 75),
    (503, {"detail": {"code": "remote_run_peer_down", "message": "down"}}, 75),
    (504, {"detail": {"code": "remote_run_unconfirmed", "message": "no answer"}}, 75),
    (404, {"detail": "Not Found"}, 75),                       # a backend without the door
    (0, {"detail": {"message": "backend に繋がりません"}}, 75),
    (202, {}, 75),                                            # an answer with no run id
])
def test_a_run_that_could_not_begin_is_75_or_77_with_one_line_on_stderr(status, body, code, capsys):
    backend = _Backend(start=(status, body))
    assert backend.run() == code
    out, err = capsys.readouterr()
    assert out == "" and err.startswith(f"remote-run: {code}: ") and err.count("\n") == 1
    assert [method for _, method, _ in backend.made] == ["POST"]


@pytest.mark.parametrize("changes", [{"repo": ""}, {"ref": "main"}, {"label": "Bad Label"}])
def test_a_request_not_of_the_form_is_refused_before_any_call(changes, capsys):
    argv = ["home", "--repo", changes.get("repo", "proj"), "--ref", changes.get("ref", "abcdef1"), "--label",
            changes.get("label", "unit"), "--", "task"]
    backend = _Backend()
    assert backend.run(argv) == 77 and backend.made == []
    assert capsys.readouterr().err.startswith("remote-run: 77: ")


def test_an_empty_command_is_77(capsys):
    backend = _Backend()
    assert backend.run(ARGV[:ARGV.index("--") + 1]) == 77 and backend.made == []


def test_a_run_the_other_backend_lost_is_70_and_its_tail_is_still_given(capsys):
    lost = (200, {"state": "lost", "exit_code": None, "tail": "half", "log_path": "/l/x.log"})
    assert _Backend(reads=[RUNNING, lost]).run() == 70
    out, err = capsys.readouterr()
    assert out == "half\nremote-run log: home:/l/x.log\n" and err.startswith("remote-run: 70: ")


def test_a_run_the_other_machine_no_longer_knows_is_70(capsys):
    assert _Backend(reads=[(404, {"detail": {"code": "remote_run_unknown", "message": "no run"}})]).run() == 70


def test_a_machine_that_stops_answering_for_two_minutes_is_70_but_a_short_silence_is_waited_out(capsys):
    silent = (503, {"detail": {"code": "remote_run_peer_down", "message": "down"}})
    backend = _Backend(reads=[RUNNING, silent, silent, RUNNING, _done(0)])
    assert backend.run() == 0
    backend = _Backend(reads=[silent])
    assert backend.run() == 70 and len(backend.slept) == remote_run.SILENT_READ_LIMIT - 1
    assert "has not answered" in capsys.readouterr().err


def test_the_wait_ends_with_70_after_the_minutes_asked_and_says_the_run_was_not_stopped(capsys):
    backend = _Backend()
    assert backend.run([*ARGV[:ARGV.index("--")], "--timeout-minutes", "2", *ARGV[ARGV.index("--"):]]) == 70
    assert backend.now == 120 and "not stopped" in capsys.readouterr().err


def test_the_wait_is_120_minutes_unless_it_is_asked_otherwise():
    backend = _Backend()
    assert backend.run() == 70 and backend.now == 120 * 60


@pytest.mark.parametrize("argv", [
    [], ["--repo", "proj"], ["home"], ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u"],        # no `--`
    ["home", "--repo", "proj", "--label", "u", "--", "x"],                                                   # no --ref
    ["home", "--repo", "proj", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--", "x"],
    ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--bogus", "1", "--", "x"],
    ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--cwd", "a", "--cwd", "b", "--", "x"],
    ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--timeout-minutes", "0", "--", "x"],
    ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--timeout-minutes", "x", "--", "x"],
    ["home", "--repo", "proj", "--ref", "abcdef1", "--label", "u", "--timeout-minutes", "--", "x"],
])
def test_words_not_of_the_form_print_the_usage_and_send_nothing(argv, capsys):
    backend = _Backend()
    assert backend.run(argv) == 2 and backend.made == []
    assert capsys.readouterr().err.startswith("usage: tabs remote-run ")


def test_the_command_word_is_read_by_tabs(monkeypatch, capsys):
    backend = _Backend(reads=[_done(5)])
    monkeypatch.setattr(tabs, "call", backend)
    assert tabs.main(["remote-run", *ARGV]) == 5
