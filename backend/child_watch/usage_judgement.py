"""Whether a child tab has used enough to tell its parent. Pure: it takes what was read and answers; it reads no file and no
state.

The steps double: step k is reached at the line times 2^(k-1) (the line 0.5 → 0.5%, 1%, 2%, 4% …), in % of one 7-day window
of the child's account. The parent is told once for the biggest step the child has passed, when that step is bigger than
the one it was told about. A child that passes two steps at once is told for the second only.

Used by `watch_patrol.py`.
"""
from __future__ import annotations

import math


def step_to_tell(used_pct: float, line_pct: float, told_step: int) -> int | None:
    """The step to tell the parent about now: the biggest step `k` with `used_pct >= line_pct * 2^(k-1)`, when it is bigger
    than `told_step` (the biggest step told before, 0 = none). None when there is nothing to tell: the line is 0 or not a
    number (= the child is not looked at), the child is under the line, or the step it has reached was told already."""
    if not (math.isfinite(used_pct) and math.isfinite(line_pct)) or line_pct <= 0 or used_pct < line_pct:
        return None
    step = 1
    while used_pct >= line_pct * 2 ** step:
        step += 1
    return step if step > told_step else None
