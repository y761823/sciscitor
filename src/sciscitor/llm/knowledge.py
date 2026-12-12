"""The shape that turns one text into knowledge points.

The model is asked for one object shaped by ``Extraction``, so the arguments
it sends are checked before anything reaches the library. The wording of the
request lives in ``prompts.py``; nothing here knows about endpoints or Qt.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..library import Draft
from .kits import Kit
from .usage import estimate_tokens

# Share of the context window the text may take; prompt and reply need the rest.
CONTEXT_SHARE = 0.8


class KnowledgePoint(BaseModel):
    """One point as the model hands it over."""

    question: str = Field(description="The term, with its other-language form when given")
    answer: str = Field(description="One complete sentence defining or explaining the term")
    source: str = Field(default="", description="The passage's own wording for this point")


class Extraction(BaseModel):
    """The object the model is asked to fill in."""

    points: list[KnowledgePoint]


class InputTooLong(ValueError):
    """The text cannot be sent without cutting it or overflowing the window.

    The counts travel with the error, so a window that refuses the text in
    another language can rebuild the same sentence from them.
    """

    def __init__(self, needed: int, budget: int, window: int, kit: str) -> None:
        super().__init__(
            f"The text is about {needed:,} tokens, and {kit} allows "
            f"{budget:,} of its {window:,}-token context window. "
            f"Shorten the text, or pick a kit with a larger window."
        )
        self.needed = needed
        self.budget = budget
        self.window = window
        self.kit = kit


def check_length(text: str, kit: Kit, instructions: str) -> None:
    """Refuse a text that would not fit; a window of 0 is unknown and passes.

    The instructions that will travel beside the text take their share of the
    window too, so they are counted before a token is spent.
    """
    window = kit.context_window
    if window <= 0:
        return
    budget = int(window * CONTEXT_SHARE)
    needed = estimate_tokens(text) + estimate_tokens(instructions)
    if needed > budget:
        raise InputTooLong(needed, budget, window, kit.name)


def drafts(result: object) -> list[Draft]:
    """Turn the model's answer into tidy drafts, dropping unusable points."""
    points = getattr(result, "points", None) or []
    ready: list[Draft] = []
    for point in points:
        question = _line(getattr(point, "question", ""))
        answer = _line(getattr(point, "answer", ""))
        if question and answer:
            ready.append(Draft(question, answer, _line(getattr(point, "source", ""))))
    return ready


def _line(value: object) -> str:
    """Flatten whatever the model sent into one tidy line of text."""
    return " ".join(str(value or "").split())
