"""`backend/machine_load/memory_level.py`: the memory pressure level is read with one system call, only 1, 2 and 4 are
taken, and the handle of the C library is made once."""
from __future__ import annotations

import ctypes
import sys

import pytest

from backend.machine_load import memory_level


class _Libc:
    """A C library whose `sysctlbyname` writes `answer` (or fails)."""

    def __init__(self, answer: int | None):
        self.answer, self.calls = answer, 0

    def sysctlbyname(self, _name, value, _size, _new, _new_size) -> int:
        self.calls += 1
        if self.answer is None:
            return -1
        value._obj.value = self.answer
        return 0


@pytest.fixture
def darwin(monkeypatch):
    monkeypatch.setattr(memory_level.sys, "platform", "darwin")
    monkeypatch.setattr(memory_level, "_handle", None)


def _libc_answering(monkeypatch, answer: int | None) -> _Libc:
    libc = _Libc(answer)
    monkeypatch.setattr(memory_level.ctypes, "CDLL", lambda _name: libc)
    return libc


@pytest.mark.parametrize("answer, level", [(1, 1), (2, 2), (4, 4), (0, None), (3, None), (8, None), (-1, None)])
def test_only_1_2_and_4_are_a_level_and_any_other_answer_is_none(darwin, monkeypatch, answer, level):
    _libc_answering(monkeypatch, answer)
    assert memory_level.read_level() == level
    assert memory_level.read_raw() == answer


def test_a_call_that_fails_reads_nothing(darwin, monkeypatch):
    _libc_answering(monkeypatch, None)
    assert memory_level.read_level() is None and memory_level.read_raw() is None


def test_a_library_that_cannot_be_opened_reads_nothing(darwin, monkeypatch):
    def fail(_name):
        raise OSError("no libc")
    monkeypatch.setattr(memory_level.ctypes, "CDLL", fail)
    assert memory_level.read_level() is None


def test_the_handle_is_made_once_however_many_times_the_level_is_read(darwin, monkeypatch):
    made = []
    libc = _Libc(2)
    monkeypatch.setattr(memory_level.ctypes, "CDLL", lambda name: made.append(name) or libc)
    for _ in range(5):
        assert memory_level.read_level() == 2
    assert len(made) == 1 and libc.calls == 5


def test_another_system_reads_nothing_and_opens_no_library(monkeypatch):
    monkeypatch.setattr(memory_level.sys, "platform", "linux")
    monkeypatch.setattr(memory_level, "_handle", None)

    def fail(_name):
        raise AssertionError("the library was opened")
    monkeypatch.setattr(memory_level.ctypes, "CDLL", fail)
    assert memory_level.read_level() is None and memory_level.read_raw() is None


@pytest.mark.skipif(sys.platform != "darwin", reason="the level is read on macOS")
def test_the_real_machine_has_a_level():
    assert memory_level.read_level() in (1, 2, 4)
