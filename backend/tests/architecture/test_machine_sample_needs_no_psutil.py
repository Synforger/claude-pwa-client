"""`tabs` runs with a Python that has no psutil, and `machine_sample.py` is what `tabs capacity` measures the machine with.
So a process that cannot import psutil must still import it, with the memory level it reads. Run in a process of its own,
since psutil is already loaded in this one."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
# `None` in `sys.modules` makes `import psutil` fail the way a Python without it does.
PROGRAM = """
import sys
sys.path.insert(0, sys.argv[1])
sys.modules["psutil"] = None
import backend.machine_load.machine_sample as sample
import backend.machine_load.memory_level as level
assert "psutil" not in {name.split(".")[0] for name, module in sys.modules.items() if module is not None}
print(sample.SampleError.__name__, level.read_level() in (1, 2, 4, None))
"""


def test_machine_sample_and_the_memory_level_import_in_a_python_without_psutil():
    done = subprocess.run([sys.executable, "-c", PROGRAM, str(REPO_ROOT)], capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["SampleError", "True"]
