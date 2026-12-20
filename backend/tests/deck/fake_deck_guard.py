"""A stand-in for the guard's three commands that Deck asks, run by the tests of the doors as a subprocess:
`fake_deck_guard.py <mode> <rules file> <the words the backend passed>`. `mode` is `write` (`--to-place <place> --text <file>`),
`covers` (`--to <session> --covers-place <place> --folder <folder>`) or `roles` (`--folder <folder>`: prints `<name>\t<folder>` for each of
`roles.names` ({outward name: folder}), after `roles.sleep` seconds, and exits with `roles.status`). What it answers comes from the rules file:
`write.refuse_containing` (a text that makes it exit 1, with `write.reason` on stderr), `write.status` (an exit code that
is not 0 or 1 makes the check fail), `covers.unreadable` ({session: [places it may not read]}), `covers.reaches` ({folder: [places it may read]}: the answer for a tier, asked with no session, `--to 00000000-0000-0000-0000-000000000000`, by the folder it works in; a folder not listed reaches none). Every call is logged to
`rules["log"]` as one JSON line.
"""
import json
import sys
import time

NO_SESSION = "00000000-0000-0000-0000-000000000000"
mode, rules_path, *words = sys.argv[1:]
with open(rules_path, encoding="utf-8") as file:
    rules = json.load(file)
flags = dict(zip(words[::2], words[1::2]))
text = ""
if "--text" in flags:
    with open(flags["--text"], encoding="utf-8") as file:
        text = file.read()
with open(rules["log"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"mode": mode, "flags": flags, "text": text}) + "\n")
rule = rules.get(mode, {})
if mode == "roles":
    time.sleep(rule.get("sleep", 0))
    for name, folder in rule.get("names", {}).items():
        print(f"{name}\t{folder}")
    sys.exit(rule.get("status", 0))
if mode == "write":
    needle = rule.get("refuse_containing")
    if needle and needle in text:
        print(f"    {needle}", file=sys.stderr)
        print(rule.get("reason", "refused"), file=sys.stderr)
        sys.exit(1)
    sys.exit(rule.get("status", 0))
if flags.get("--to") == NO_SESSION:
    sys.exit(0 if flags.get("--covers-place") in rule.get("reaches", {}).get(flags.get("--folder"), []) else 1)
sys.exit(1 if flags.get("--covers-place") in rule.get("unreadable", {}).get(flags.get("--to"), []) else 0)
