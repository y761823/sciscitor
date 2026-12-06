"""Transcript of one session. Kept free of Qt so it can be tested headless."""

from __future__ import annotations

from dataclasses import dataclass

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from .usage import AnswerStats

USER = "user"
ASSISTANT = "assistant"
ERROR = "error"


@dataclass
class Message:
    """One row of the transcript, in the shape the window draws it.

    ``stats`` carries the cost line of one answer, so only an assistant row
    has one; it is filled in while the reply streams. ``reasoning`` is the
    thinking that streamed before the answer, shown above it and folded away
    once the answer starts.
    """

    role: str
    text: str = ""
    stats: AnswerStats | None = None
    reasoning: str = ""


class Conversation:
    """The single source of truth for what has been said in this window.

    Every row is shown, but only some are replayed to the endpoint: an error
    line is for the reader rather than the model, and an assistant row that
    never received a chunk carries no meaning.
    """

    def __init__(self) -> None:
        self._rows: list[Message] = []

    def __len__(self) -> int:
        return len(self._rows)

    def __getitem__(self, row: int) -> Message:
        return self._rows[row]

    def append(self, role: str, text: str = "") -> int:
        """Add one row and return its index."""
        self._rows.append(Message(role, text))
        return len(self._rows) - 1

    def append_text(self, row: int, piece: str) -> bool:
        """Grow one row; False when that row no longer exists."""
        if not 0 <= row < len(self._rows):
            return False
        self._rows[row].text += piece
        return True

    def append_reasoning(self, row: int, piece: str) -> bool:
        """Grow the thinking of one row; False when that row is gone."""
        if not 0 <= row < len(self._rows):
            return False
        self._rows[row].reasoning += piece
        return True

    def remove(self, row: int) -> bool:
        """Drop one row; False when that row no longer exists."""
        if not 0 <= row < len(self._rows):
            return False
        del self._rows[row]
        return True

    def history(self) -> list[BaseMessage]:
        """Return the replayed part of the transcript, in endpoint shape.

        Thinking is never replayed: it belongs to the reader of the answer,
        and some endpoints reject it in a request.
        """
        messages: list[BaseMessage] = []
        for message in self._rows:
            if message.role == USER:
                messages.append(HumanMessage(content=message.text))
            elif message.role == ASSISTANT and message.text:
                messages.append(AIMessage(content=message.text))
        return messages

    def clear(self) -> None:
        self._rows.clear()
