"""The only module that knows about langchain."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any, NamedTuple

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGenerationChunk
from langchain_openai import ChatOpenAI

from .kits import Kit
from .usage import Usage

ChatFactory = Callable[[Kit], Any]


class ReasoningChat(ChatOpenAI):
    """Client that keeps the thinking OpenAI-compatible servers stream.

    ChatOpenAI targets the official API, whose deltas carry only content and
    tool calls, so the extra fields other servers send -- ``reasoning`` from
    Ollama and OpenRouter, ``reasoning_content`` from DeepSeek and vLLM -- are
    dropped. Copying that text under the DeepSeek name hands langchain a shape
    it already knows; nothing is added to the request, so a model that does
    not think simply never sends any.
    """

    def _convert_chunk_to_generation_chunk(
        self,
        chunk: dict,
        default_chunk_class: type,
        base_generation_info: dict | None,
    ) -> ChatGenerationChunk | None:
        generation = super()._convert_chunk_to_generation_chunk(
            chunk, default_chunk_class, base_generation_info
        )
        if generation is None:
            return None
        reasoning = _delta_reasoning(chunk)
        if reasoning:
            generation.message.additional_kwargs["reasoning_content"] = reasoning
        return generation


def _delta_reasoning(chunk: dict) -> str:
    """Pick the reasoning text out of one raw chat-completions chunk."""
    choices = chunk.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    for key in ("reasoning_content", "reasoning"):
        value = delta.get(key)
        if isinstance(value, str):
            return value
    return ""


def build_chat_model(kit: Kit) -> ChatOpenAI:
    """Create a client for the endpoint one kit points at."""
    return ReasoningChat(
        model=kit.model,
        base_url=kit.base_url,
        api_key=kit.api_key,
        stream_usage=True,
    )


def chunk_usage(chunk: Any) -> Usage | None:
    """Return the token counts carried by one chunk, if it carries any.

    langchain keeps them in ``usage_metadata`` as a plain mapping, and a
    provider that reports nothing simply leaves the attribute out.
    """
    metadata = getattr(chunk, "usage_metadata", None)
    if not isinstance(metadata, dict):
        return None

    input_tokens = metadata.get("input_tokens")
    output_tokens = metadata.get("output_tokens")
    if not isinstance(input_tokens, int) and not isinstance(output_tokens, int):
        return None
    return Usage(
        input_tokens=input_tokens if isinstance(input_tokens, int) else 0,
        output_tokens=output_tokens if isinstance(output_tokens, int) else 0,
    )


def chunk_reasoning(chunk: Any) -> str:
    """Return the thinking carried by one streamed chunk, if it carries any.

    Providers name the field differently; the client normalizes whichever one
    it uses into ``reasoning_content``, and a chunk from a model that does not
    think simply leaves the key out.
    """
    additional = getattr(chunk, "additional_kwargs", None)
    if not isinstance(additional, dict):
        return ""
    reasoning = additional.get("reasoning_content")
    return reasoning if isinstance(reasoning, str) else ""


async def structured_reply(
    kit: Kit,
    instructions: str,
    text: str,
    schema: type,
    *,
    usage: Usage | None = None,
    chat_factory: ChatFactory = build_chat_model,
) -> Any:
    """Ask for one object shaped by ``schema`` and hand it back parsed.

    The shape travels as the arguments of one tool call, so the endpoint has
    to offer them; a server that offers none answers with an error, which the
    caller shows as it is rather than working around. Counts reported by the
    endpoint are copied into ``usage``, since a single reply carries no
    streamed chunks to read them from.
    """
    chat = chat_factory(kit)
    structured = chat.with_structured_output(schema, include_raw=True)
    result = await structured.ainvoke(
        [SystemMessage(content=instructions), HumanMessage(content=text)]
    )

    raw = result.get("raw")
    reported = chunk_usage(raw) if raw is not None else None
    if reported is not None and usage is not None:
        usage.record(reported.input_tokens, reported.output_tokens)

    error = result.get("parsing_error")
    if error is not None:
        raise ValueError(f"The model did not return usable arguments: {error}")
    parsed = result.get("parsed")
    if parsed is None:
        raise ValueError("The model returned nothing that could be read.")
    return parsed


def chunk_text(chunk: Any) -> str:
    """Return the text carried by one streamed chunk.

    langchain types content as ``str | list[str | dict]`` but cannot enforce it:
    a provider answering ``null`` or sending a single block would otherwise kill
    the stream or silently drop text, so anything else is normalized first.
    """
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    if not content:  # None, or nothing left to read
        return ""

    blocks = content if isinstance(content, (list, tuple)) else [content]
    parts: list[str] = []
    for block in blocks:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "".join(parts)


class Piece(NamedTuple):
    """One piece of a reply: the model's thinking, or its answer."""

    text: str
    reasoning: bool = False


async def stream_reply(
    kit: Kit,
    messages: list[BaseMessage],
    *,
    usage: Usage | None = None,
    chat_factory: ChatFactory = build_chat_model,
) -> AsyncIterator[Piece]:
    """Yield the reply piece by piece, flagging the thinking as it passes.

    Counts reported by the endpoint are copied into ``usage`` as they arrive,
    so the caller can show the cost before the stream ends.
    """
    chat = chat_factory(kit)
    async for chunk in chat.astream(messages):
        reported = chunk_usage(chunk)
        if reported is not None and usage is not None:
            usage.record(reported.input_tokens, reported.output_tokens)
        reasoning = chunk_reasoning(chunk)
        if reasoning:
            yield Piece(reasoning, reasoning=True)
        text = chunk_text(chunk)
        if text:
            yield Piece(text)


async def stream_answer(
    kit: Kit,
    messages: list[BaseMessage],
    on_piece: Callable[[str], None],
    *,
    on_reasoning: Callable[[str], None] | None = None,
    usage: Usage | None = None,
    chat_factory: ChatFactory = build_chat_model,
) -> str:
    """Consume the reply, handing thinking and answer to their own callbacks.

    ``on_piece`` receives the answer and ``on_reasoning`` the thinking that
    preceded it; the answer is returned whole. Cancelling the surrounding task
    aborts the request, and pieces already handed out stay with the caller,
    which is what the window keeps showing.
    """
    answer = ""
    async for piece in stream_reply(kit, messages, usage=usage, chat_factory=chat_factory):
        if piece.reasoning:
            if on_reasoning is not None:
                on_reasoning(piece.text)
        else:
            answer += piece.text
            on_piece(piece.text)
    return answer
