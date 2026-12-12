"""Tests for the extract guard and its rules. Nothing here imports Qt."""

from __future__ import annotations

import pytest

from sciscitor.llm import knowledge
from sciscitor.llm.kits import Kit

KIT = Kit("test", context_window=1000)
INSTRUCTIONS = "Read one passage."


def test_a_text_that_fits_passes_the_guard():
    knowledge.check_length("short", KIT, INSTRUCTIONS)


def test_a_text_too_long_for_the_window_is_refused():
    with pytest.raises(knowledge.InputTooLong, match="context window"):
        knowledge.check_length("字" * 5000, KIT, INSTRUCTIONS)


def test_an_unknown_window_keeps_no_guard():
    # A context window of 0 means "not known", so there is nothing to compare.
    knowledge.check_length("字" * 5000, Kit("test", context_window=0), INSTRUCTIONS)


def test_long_instructions_eat_into_the_budget():
    # The text alone fits the window, and the prompt beside it does not.
    text = "字" * 700
    knowledge.check_length(text, KIT, INSTRUCTIONS)
    with pytest.raises(knowledge.InputTooLong):
        knowledge.check_length(text, KIT, "字" * 200)


def test_points_are_tidied_and_empty_ones_dropped():
    result = knowledge.Extraction(
        points=[
            knowledge.KnowledgePoint(
                question="  机会成本(opportunity cost) ",
                answer=" 机会成本是为了得到某种东西\n所必须放弃的东西。 ",
                source=" 为了得到某种东西所必须放弃的东西 ",
            ),
            knowledge.KnowledgePoint(question="  ", answer="orphan"),
            knowledge.KnowledgePoint(question="no answer", answer="   "),
        ]
    )

    assert knowledge.drafts(result) == [
        knowledge.Draft(
            question="机会成本(opportunity cost)",
            answer="机会成本是为了得到某种东西 所必须放弃的东西。",
            source="为了得到某种东西所必须放弃的东西",
        )
    ]


def test_a_result_without_points_becomes_no_drafts():
    assert knowledge.drafts(None) == []
    assert knowledge.drafts(knowledge.Extraction(points=[])) == []
