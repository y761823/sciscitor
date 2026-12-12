"""Smoke tests for the streaming layer. Nothing here imports Qt."""

from __future__ import annotations

import asyncio
import inspect

import pytest
from langchain_core.messages import AIMessageChunk, HumanMessage
from langchain_openai import ChatOpenAI

from sciscitor.llm import client
from sciscitor.llm.kits import Kit
from sciscitor.llm.usage import Usage

HELLO = [HumanMessage(content="hello")]


class FakeChunk:
    def __init__(
        self,
        content: object,
        usage_metadata: object = None,
        additional_kwargs: dict | None = None,
    ) -> None:
        self.content = content
        self.usage_metadata = usage_metadata
        self.additional_kwargs = additional_kwargs or {}


class FakeChat:
    def __init__(self, pieces: list[object], delay: float = 0.0) -> None:
        self._pieces = pieces
        self._delay = delay

    async def astream(self, messages: list[object]):
        for piece in self._pieces:
            if self._delay:
                await asyncio.sleep(self._delay)
            yield FakeChunk(piece)


KIT = Kit(name="test", base_url="http://127.0.0.1:1/v1", api_key="test", model="fake")


def factory(pieces: list[object], delay: float = 0.0) -> client.ChatFactory:
    def build(kit: Kit) -> FakeChat:
        return FakeChat(pieces, delay)

    return build


def chunk_factory(chunks: list[FakeChunk]) -> client.ChatFactory:
    """A chat that yields ready-made chunks, usage metadata included."""

    class FakeChunkChat:
        async def astream(self, messages: list[object]):
            for chunk in chunks:
                yield chunk

    return lambda kit: FakeChunkChat()


async def test_stream_answer_collects_pieces():
    seen: list[str] = []

    answer = await client.stream_answer(
        KIT, HELLO, seen.append, chat_factory=factory(["Hel", "", "lo"])
    )

    assert answer == "Hello"
    assert seen == ["Hel", "lo"]


async def test_content_blocks_are_flattened():
    blocks = [{"type": "text", "text": "Hi"}, " there"]

    answer = await client.stream_answer(
        KIT, HELLO, lambda piece: None, chat_factory=factory([blocks])
    )

    assert answer == "Hi there"


async def test_null_content_is_skipped():
    answer = await client.stream_answer(
        KIT, HELLO, lambda piece: None, chat_factory=factory([None, "ok"])
    )

    assert answer == "ok"


async def test_single_block_outside_a_list_is_read():
    block = {"type": "text", "text": "Hi"}

    answer = await client.stream_answer(
        KIT, HELLO, lambda piece: None, chat_factory=factory([block])
    )

    assert answer == "Hi"


async def test_cancelled_request_keeps_partial_output():
    seen: list[str] = []
    task = asyncio.create_task(
        client.stream_answer(
            KIT,
            HELLO,
            seen.append,
            chat_factory=factory(["a", "b", "c"], delay=0.1),
        )
    )

    while not seen:
        await asyncio.sleep(0.01)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert seen == ["a"]


async def test_reported_usage_is_copied_to_the_caller():
    usage = Usage()
    chunks = [
        FakeChunk("Hel"),
        # OpenAI-compatible servers send counts with one final, empty chunk.
        FakeChunk("lo", {"input_tokens": 12, "output_tokens": 2, "total_tokens": 14}),
    ]

    answer = await client.stream_answer(
        KIT, HELLO, lambda piece: None, usage=usage, chat_factory=chunk_factory(chunks)
    )

    assert answer == "Hello"
    assert (usage.input_tokens, usage.output_tokens) == (12, 2)


async def test_reasoning_pieces_are_kept_apart_from_the_answer():
    seen: list[str] = []
    thoughts: list[str] = []
    chunks = [
        FakeChunk("", additional_kwargs={"reasoning_content": "hmm "}),
        FakeChunk("", additional_kwargs={"reasoning_content": "ok"}),
        FakeChunk("Answer"),
    ]

    answer = await client.stream_answer(
        KIT,
        HELLO,
        seen.append,
        on_reasoning=thoughts.append,
        chat_factory=chunk_factory(chunks),
    )

    assert answer == "Answer"
    assert seen == ["Answer"]
    assert thoughts == ["hmm ", "ok"]


def test_reasoning_and_answer_text_are_read_from_the_same_chunk():
    chunk = FakeChunk("hi", additional_kwargs={"reasoning_content": "thinking"})

    assert client.chunk_reasoning(chunk) == "thinking"
    assert client.chunk_text(chunk) == "hi"


def test_client_keeps_the_reasoning_field_of_the_delta():
    chat = client.build_chat_model(KIT)
    # Ollama names the field `reasoning`, DeepSeek names it `reasoning_content`.
    for delta in ({"reasoning": "hmm"}, {"reasoning_content": "hmm"}):
        chunk = {"choices": [{"delta": delta, "finish_reason": None}]}

        generation = chat._convert_chunk_to_generation_chunk(chunk, AIMessageChunk, None)

        assert client.chunk_reasoning(generation.message) == "hmm"


def test_client_leaves_a_plain_delta_alone():
    chat = client.build_chat_model(KIT)
    chunk = {"choices": [{"delta": {"content": "hi"}, "finish_reason": None}]}

    generation = chat._convert_chunk_to_generation_chunk(chunk, AIMessageChunk, None)

    assert client.chunk_reasoning(generation.message) == ""
    assert client.chunk_text(generation.message) == "hi"


def test_the_hook_the_reasoning_relies_on_is_still_there():
    """ReasoningChat overrides a private hook, so its shape is pinned here.

    A rename upstream would turn the override into dead code and drop the
    thinking without any error; a changed signature would only fail once a
    stream is running. The test fails first in both cases.
    """
    hook = getattr(ChatOpenAI, "_convert_chunk_to_generation_chunk", None)

    assert hook is not None
    assert list(inspect.signature(hook).parameters) == [
        "self",
        "chunk",
        "default_chunk_class",
        "base_generation_info",
    ]
