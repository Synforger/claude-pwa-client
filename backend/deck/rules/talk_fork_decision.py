"""Whether what the operator sends to a tab goes to a fork of the tab's conversation. A tab at work (in the middle of an answer or
of a job it started, so not at a break) is not cut across by an unrelated talk: the words go to a fork made from the tab's latest
finished turn, and the tab goes on. A tab at a break takes the words in its own conversation, as it always did. What is left as it
was: the commands (`/`, `!`, `#`) and every key, a fork or a child (the talk of a fork is the fork's; the operator steers a child by
talking to it), a tab the voice call speaks to, and a tab whose prompt cache has run out (the fork would write the whole
conversation again). Pure over the facts the door reads. Used by `doors/talk_fork_door.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

COMMAND_HEADS = ("/", "!", "#")


@dataclass(frozen=True, slots=True)
class TalkFacts:
    """What decides it: the words and what is known of the tab."""

    text: str
    is_working: bool
    is_fork_or_child: bool
    voice_is_open: bool
    has_conversation: bool
    cache_is_warm: bool


def forks_the_talk(facts: TalkFacts) -> bool:
    """Whether the words go to a fork of the tab."""
    if not facts.text.strip() or facts.text.lstrip().startswith(COMMAND_HEADS):
        return False
    return (facts.is_working and facts.has_conversation and facts.cache_is_warm
            and not facts.is_fork_or_child and not facts.voice_is_open)
