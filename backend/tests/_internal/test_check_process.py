"""The check process: what it reads on its standard input and in its environment, and that it is killed when it does not end."""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from backend._internal.check_process import run_check_process
from backend.tests.async_run import run

ECHO_STDIN_AND_VARIABLE = "import os, sys; print(sys.stdin.read() + '|' + os.environ.get('CHECK_PROCESS_TEST', '-'))"


def test_the_process_reads_nothing_and_has_this_environment_unless_it_is_given_either():
    done = run(run_check_process([sys.executable, "-c", ECHO_STDIN_AND_VARIABLE], 10.0))
    assert done.stdout == "|-\n"


def test_the_process_reads_the_text_given_and_the_environment_given():
    environment = {**os.environ, "CHECK_PROCESS_TEST": "set"}
    done = run(run_check_process([sys.executable, "-c", ECHO_STDIN_AND_VARIABLE], 10.0, stdin_text="日本語 text", env=environment))
    assert done.stdout == "日本語 text|set\n"


def test_a_process_that_does_not_read_its_input_ends_without_an_error():
    done = run(run_check_process([sys.executable, "-c", "print('done')"], 10.0, stdin_text="x" * 1_000_000))
    assert (done.returncode, done.stdout) == (0, "done\n")


def test_a_process_that_does_not_end_in_time_is_a_timeout():
    with pytest.raises(subprocess.TimeoutExpired):
        run(run_check_process([sys.executable, "-c", "import time; time.sleep(60)"], 0.3, stdin_text="x"))
