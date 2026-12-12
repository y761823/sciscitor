"""The prompt and the shape that turn one text into knowledge points.

The model is asked for one object shaped by ``Extraction``, so the arguments
it sends are checked before anything reaches the library. Nothing here knows
about endpoints or Qt; only the wording and the rules live in this module.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..library import Draft
from .kits import Kit
from .usage import estimate_tokens

# Share of the context window the text may take; prompt and reply need the rest.
CONTEXT_SHARE = 0.8

INSTRUCTIONS = """\
You read one passage of study material and record the knowledge points it \
teaches as question and answer pairs.

- A point is one concept, term or rule that can be asked about on its own.
- question: the term exactly as the passage names it, including the form the \
passage gives in another language.
- answer: one complete sentence that answers the question from this passage \
alone, naming the term rather than starting with a pronoun.
- source: the passage's own words the answer rests on, copied word for word.
- Skip examples, headings, asides, repeated points and anything the passage \
does not explain. Prefer a few self-contained points over many fragments; a \
page of text usually holds ten to thirty of them.
- Answer in the language the passage is written in.
"""


class KnowledgePoint(BaseModel):
    """One point as the model hands it over."""

    question: str = Field(description="The term, with its other-language form when given")
    answer: str = Field(description="One complete sentence defining or explaining the term")
    source: str = Field(default="", description="The passage's own wording for this point")


class Extraction(BaseModel):
    """The object the model is asked to fill in."""

    points: list[KnowledgePoint]


class InputTooLong(ValueError):
    """The text cannot be sent without cutting it or overflowing the window."""


def check_length(text: str, kit: Kit) -> None:
    """Refuse a text that would not fit; a window of 0 is unknown and passes."""
    window = kit.context_window
    if window <= 0:
        return
    budget = int(window * CONTEXT_SHARE)
    needed = estimate_tokens(text) + estimate_tokens(INSTRUCTIONS)
    if needed > budget:
        raise InputTooLong(
            f"The text is about {needed:,} tokens, and {kit.name} allows "
            f"{budget:,} of its {window:,}-token context window. "
            f"Shorten the text, or pick a kit with a larger window."
        )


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
