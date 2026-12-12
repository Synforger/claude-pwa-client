"""`tabs ide diff` (`cli/ide_commands/diff_proposal.py`): the proposal file is read by the command, and a proposal the
backend would refuse for its size is refused here first, in one line."""
from __future__ import annotations

import json

import pytest

from backend.cli import tabs
from backend.cli.ide_commands import diff_proposal
from backend.routes import ide as door


@pytest.fixture
def asked(monkeypatch, tmp_path) -> list[tuple]:
    """The calls the command made, from a folder that holds the proposal files."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.chdir(tmp_path)
    calls: list[tuple] = []

    def call(path, form=None, method=None, timeout=None, body=None):
        calls.append((path, body))
        return 200, {"ok": True}

    monkeypatch.setattr(tabs, "call", call)
    return calls


def _run(*argv: str) -> int:
    return tabs.main(["ide", "diff", *argv])


def test_the_command_sends_the_file_made_absolute_with_the_text_of_the_proposal_file(asked, tmp_path, capsys):
    (tmp_path / "plan.txt").write_text("x = 2\n")

    assert _run("src/a.py", "plan.txt") == 0

    file = str(tmp_path.resolve() / "src" / "a.py")
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": "diff", "args": {"file": file, "proposal": "x = 2\n"}})]
    assert capsys.readouterr().out == f"proposed: {file}\n"


def test_a_title_is_sent_and_printed(asked, tmp_path, capsys):
    (tmp_path / "plan.txt").write_text("x")

    assert _run("a.py", "plan.txt", "--title", "rename x") == 0

    assert asked[0][1]["args"]["title"] == "rename x"
    assert capsys.readouterr().out.endswith("a.py (rename x)\n")


def test_the_text_is_sent_as_it_is_in_the_file_line_ends_and_all(asked, tmp_path):
    (tmp_path / "plan.txt").write_bytes("日本語\r\nnext".encode())

    assert _run("a.py", "plan.txt") == 0

    assert asked[0][1]["args"]["proposal"] == "日本語\r\nnext"


@pytest.mark.parametrize("argv", [[], ["a.py"], ["a.py", "p.txt", "x"], ["a.py", "p.txt", "--title"],
                                  ["a.py", "p.txt", "--name", "x"]])
def test_a_form_the_command_does_not_have_prints_the_usage_and_asks_nothing(asked, tmp_path, capsys, argv):
    (tmp_path / "p.txt").write_text("x")

    assert _run(*argv) == 2

    assert asked == [] and capsys.readouterr().err.startswith("usage: tabs ide ")


def test_the_usage_names_the_form_of_the_command(asked, capsys):
    assert _run() == 2
    assert "tabs ide diff <file> <proposal file> [--title <title>]" in capsys.readouterr().err


def test_a_proposal_file_that_cannot_be_read_is_one_line_and_asks_nothing(asked, capsys):
    with pytest.raises(SystemExit) as refused:
        _run("a.py", "missing.txt")

    assert refused.value.code == "tabs: cannot read the proposal file missing.txt: No such file or directory"
    assert asked == []


def test_a_proposal_file_that_is_not_text_is_one_line_and_asks_nothing(asked, tmp_path):
    (tmp_path / "pic.bin").write_bytes(b"\xff\xfe\x00")

    with pytest.raises(SystemExit) as refused:
        _run("a.py", "pic.bin")

    assert refused.value.code == "tabs: the proposal file pic.bin is not UTF-8 text"
    assert asked == []


def _body_of_size(size: int, file: str) -> str:
    """The proposal that makes the JSON the call sends `size` bytes."""
    plain = len(json.dumps({"kind": "diff", "args": {"file": file, "proposal": ""}}).encode())
    return "a" * (size - plain)


def test_the_command_says_the_size_the_backend_takes_before_the_backend_has_to(asked, tmp_path):
    assert diff_proposal.MAX_BODY_BYTES == door.MAX_BODY_BYTES
    file = str(tmp_path.resolve() / "a.py")

    (tmp_path / "fits.txt").write_text(_body_of_size(door.MAX_BODY_BYTES, file))
    assert _run("a.py", "fits.txt") == 0
    assert len(json.dumps(asked[0][1]).encode()) == door.MAX_BODY_BYTES

    (tmp_path / "over.txt").write_text(_body_of_size(door.MAX_BODY_BYTES + 1, file))
    with pytest.raises(SystemExit) as refused:
        _run("a.py", "over.txt")
    assert refused.value.code == "tabs: the proposal in over.txt is too large to show: the window takes at most 1 MB"
    assert len(asked) == 1


def test_a_proposal_that_is_small_as_text_but_large_as_json_is_refused_too(asked, tmp_path):
    # Every quote becomes two bytes in the JSON, so 600 KB of them are over the limit as the backend reads it.
    (tmp_path / "quotes.txt").write_text('"' * 600_000)

    with pytest.raises(SystemExit):
        _run("a.py", "quotes.txt")

    assert asked == []


def test_a_proposal_file_far_over_the_limit_is_not_read_whole(asked, tmp_path, monkeypatch):
    (tmp_path / "huge.txt").write_text("a" * (3 * door.MAX_BODY_BYTES))
    read_sizes: list[int] = []
    real_open = open

    def watching_open(*args, **kwargs):
        handle = real_open(*args, **kwargs)
        read = handle.read
        handle.read = lambda size=-1: (read_sizes.append(size), read(size))[1]
        return handle

    monkeypatch.setattr("builtins.open", watching_open)
    with pytest.raises(SystemExit):
        _run("a.py", "huge.txt")

    assert read_sizes == [door.MAX_BODY_BYTES + 1]
