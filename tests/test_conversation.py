"""Transcript tests. Nothing here imports Qt."""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from sciscitor.llm.conversation import ASSISTANT, ERROR, USER, Conversation


def test_rows_keep_the_order_of_the_exchange():
    conversation = Conversation()
    asked = conversation.append(USER, "what is it")
    reply = conversation.append(ASSISTANT)
    conversation.append_text(reply, "an ")
    conversation.append_text(reply, "answer")

    assert (asked, reply) == (0, 1)
    assert len(conversation) == 2
    assert conversation[asked].text == "what is it"
    assert conversation[reply].text == "an answer"


def test_history_maps_roles_to_endpoint_messages():
    conversation = Conversation()
    conversation.append(USER, "first")
    conversation.append_text(conversation.append(ASSISTANT), "one")
    conversation.append(USER, "second")

    assert conversation.history() == [
        HumanMessage(content="first"),
        AIMessage(content="one"),
        HumanMessage(content="second"),
    ]


def test_error_rows_are_shown_but_not_replayed():
    conversation = Conversation()
    conversation.append(USER, "hello")
    conversation.append(ASSISTANT)
    conversation.append(ERROR, "connection refused")

    assert len(conversation) == 3
    assert [message.content for message in conversation.history()] == ["hello"]


def test_interrupted_reply_is_replayed():
    conversation = Conversation()
    conversation.append(USER, "hello")
    conversation.append_text(conversation.append(ASSISTANT), "half an ans")

    assert conversation.history()[1] == AIMessage(content="half an ans")


def test_empty_reply_is_not_replayed():
    conversation = Conversation()
    conversation.append(USER, "hello")
    conversation.append(ASSISTANT)

    assert len(conversation) == 2
    assert conversation.history() == [HumanMessage(content="hello")]


def test_append_to_a_missing_row_is_ignored():
    conversation = Conversation()

    assert conversation.append_text(0, "late chunk") is False
    assert conversation.append_reasoning(0, "late thought") is False
    assert len(conversation) == 0


def test_reasoning_is_kept_but_never_replayed():
    conversation = Conversation()
    conversation.append(USER, "hello")
    reply = conversation.append(ASSISTANT)
    conversation.append_reasoning(reply, "let me ")
    conversation.append_reasoning(reply, "think")
    conversation.append_text(reply, "answer")

    assert conversation[reply].reasoning == "let me think"
    assert conversation[reply].text == "answer"
    assert [message.content for message in conversation.history()] == ["hello", "answer"]


def test_stopped_thinking_still_marks_the_row_as_live():
    conversation = Conversation()
    conversation.append(USER, "hello")
    reply = conversation.append(ASSISTANT)
    conversation.append_reasoning(reply, "half a thought")

    assert conversation[reply].reasoning == "half a thought"
    assert conversation.history() == [HumanMessage(content="hello")]


def test_remove_drops_one_row_and_shifts_the_rest():
    conversation = Conversation()
    conversation.append(USER, "hello")
    conversation.append(ASSISTANT)
    conversation.append(ERROR, "endpoint refused")

    assert conversation.remove(1) is True
    assert conversation.remove(5) is False
    assert [(row.role, row.text) for row in conversation._rows] == [
        (USER, "hello"),
        (ERROR, "endpoint refused"),
    ]
    assert conversation.history() == [HumanMessage(content="hello")]


def test_clear_drops_everything():
    conversation = Conversation()
    conversation.append(USER, "hello")
    conversation.append(ASSISTANT)

    conversation.clear()

    assert len(conversation) == 0
    assert conversation.history() == []
