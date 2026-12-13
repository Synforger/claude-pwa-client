"""Whether the operator's words go to a fork of the tab: only a tab at work, with a conversation and a cache still there, that is no fork or
child and has no voice conversation open, and only words (not a command)."""
from __future__ import annotations

from dataclasses import replace

from backend.deck.rules.talk_fork_decision import TalkFacts, forks_the_talk

AT_WORK = TalkFacts(text="Look at something else", is_working=True, is_fork_or_child=False, voice_is_open=False,
                    has_conversation=True, cache_is_warm=True)


def test_words_sent_to_a_tab_at_work_go_to_a_fork() -> None:
    assert forks_the_talk(AT_WORK)


def test_a_tab_at_a_break_takes_the_words_itself() -> None:
    assert not forks_the_talk(replace(AT_WORK, is_working=False))


def test_a_command_or_empty_words_are_never_forked() -> None:
    for text in ("/clear", "  /compact", "!ls", "# a note", "", "   "):
        assert not forks_the_talk(replace(AT_WORK, text=text)), text


def test_a_fork_a_child_and_a_tab_with_a_voice_conversation_keep_the_words() -> None:
    assert not forks_the_talk(replace(AT_WORK, is_fork_or_child=True))
    assert not forks_the_talk(replace(AT_WORK, voice_is_open=True))


def test_a_tab_with_no_conversation_or_a_cold_cache_keeps_the_words() -> None:
    assert not forks_the_talk(replace(AT_WORK, has_conversation=False))
    assert not forks_the_talk(replace(AT_WORK, cache_is_warm=False))
