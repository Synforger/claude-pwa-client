"""Whether a tab that takes messages only from named senders takes one from this sender: no file, no state.

Used by `sender_gate.py`.
"""
from __future__ import annotations

REFUSAL_HEAD = "連絡は届けられませんでした: このタブは、 名指しされた送り主からの連絡だけを受けます"


def is_sender_allowed(rule: dict | None, sender: str, *, is_receiver_s_child: bool) -> bool:
    """Whether the receiver whose rule is `rule` (`agent_message_receivers`; None when it has none) takes a message from
    `sender` (= a tab's id, `<machine>:<id>` for a tab of another machine). A child of the receiver is always taken: its
    report to its parent comes this way."""
    return rule is None or is_receiver_s_child or sender in rule["senders"]


def refusal_message(rule: dict) -> str:
    """What the refused sender is told: the fixed first sentence and, when the rule has one, its own `refusal`."""
    return f"{REFUSAL_HEAD}。 {rule['refusal']}" if rule.get("refusal") else REFUSAL_HEAD
