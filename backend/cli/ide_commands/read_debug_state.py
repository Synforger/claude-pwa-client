"""`tabs ide debug <file>`: where the debugger is stopped (without frames in files this tab may not read), and the
variables of the top frame when it is stopped in that file."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.one_line import one_line
from backend.cli.ide_commands.path_rows import dropped_line, readable_rows
from backend.ide.hand_limits import wait_sec_of

#: The kind of the hand this command sends.
KIND = "debug-state"


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    return {"kind": KIND, "args": {"file": absolute(words[0])}}


def _show(_asked: dict, body: dict) -> str:
    result = body.get("result") or {}
    if not result.get("stopped"):
        return "stopped: no"
    frames, refused = readable_rows(result.get("frames") or [])
    shown = ["stopped: yes", "frames:"]
    shown += [f"  {one_line(frame.get('name'))}  {frame['file']}:{frame.get('line')}" for frame in frames]
    variables = result.get("variables") or []
    if variables:
        shown.append("variables:")
        for variable in variables:
            kind = f" ({one_line(variable['type'])})" if variable.get("type") else ""
            shown.append(f"  {one_line(variable.get('name'))} = {one_line(variable.get('value'))}{kind}")
    shown += dropped_line(refused + int(result.get("dropped") or 0))
    return "\n".join(shown)


COMMAND = Command(
    word="debug", usage="tabs ide debug <file>", door="queries", parse=_parse, show=_show, wait_sec=wait_sec_of(KIND))
