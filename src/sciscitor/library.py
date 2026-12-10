"""Knowledge points kept in one JSON file.

A stand-in for the library this app is heading for: everything the rest of the
code knows about storage lives here, so replacing the file with a database
means changing this module alone.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

FILE_VERSION = 1
ID_PREFIX = "k-"
ID_DIGITS = 4


class Draft(NamedTuple):
    """One point as the extractor returned it, before it has an id."""

    question: str
    answer: str
    source: str = ""


@dataclass(frozen=True)
class Point:
    """One stored question and the answer it expects."""

    id: str
    question: str
    answer: str
    topic: str
    source: str = ""
    created_at: str = ""


class Library:
    """Every point in one file, plus the rule that decides what is new.

    Reading never fails: a damaged file reads as an empty library, so a bad
    write cannot keep the window from starting. Writing does raise, because a
    write that did not happen is worth telling the reader about.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._points = _read(path)

    @property
    def path(self) -> Path:
        return self._path

    @property
    def points(self) -> tuple[Point, ...]:
        return tuple(self._points)

    def add(
        self, drafts: Iterable[Draft], topic: str, *, now: str | None = None
    ) -> tuple[int, int]:
        """Append the drafts not stored yet; returns (added, skipped).

        A draft counts as stored when its question matches an existing one
        apart from case, spacing and punctuation; the wording already in the
        file wins and the newcomer is dropped.
        """
        stamp = now or datetime.now(UTC).isoformat(timespec="seconds")
        label = topic.strip()
        known = {normalize(point.question) for point in self._points}
        added: list[Point] = []
        skipped = 0
        number = _next_number(self._points)
        for draft in drafts:
            key = normalize(draft.question)
            if not key or key in known:
                skipped += 1
                continue
            known.add(key)
            added.append(
                Point(
                    id=f"{ID_PREFIX}{number:0{ID_DIGITS}d}",
                    question=draft.question,
                    answer=draft.answer,
                    topic=label,
                    source=draft.source,
                    created_at=stamp,
                )
            )
            number += 1
        if added:
            self._write(self._points + added)
            self._points.extend(added)
        return len(added), skipped

    def _write(self, points: list[Point]) -> None:
        payload = {"version": FILE_VERSION, "points": [asdict(point) for point in points]}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Write beside the target first, so a crash cannot leave half a file.
        temporary = self._path.with_name(self._path.name + ".tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        temporary.replace(self._path)


def normalize(text: str) -> str:
    """Case-, spacing- and punctuation-blind form used to spot repeats."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())


def _next_number(points: Iterable[Point]) -> int:
    """The number after the highest id already in the file."""
    return max((_number_of(point.id) for point in points), default=0) + 1


def _number_of(identifier: str) -> int:
    digits = identifier[len(ID_PREFIX) :] if identifier.startswith(ID_PREFIX) else ""
    return int(digits) if digits.isdigit() else 0


def _read(path: Path) -> list[Point]:
    """Load the file; a missing or unusable one simply holds no points."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, dict):
        return []
    items = raw.get("points")
    if not isinstance(items, list):
        return []

    points: list[Point] = []
    for item in items:
        point = _point_from_file(item)
        if point is not None:
            points.append(point)
    return points


def _point_from_file(item: object) -> Point | None:
    """Turn one saved entry into a Point, or None when it is unusable."""
    if not isinstance(item, dict):
        return None
    identifier = _text(item.get("id"))
    question = _text(item.get("question"))
    answer = _text(item.get("answer"))
    if not identifier or not question or not answer:
        return None
    return Point(
        id=identifier,
        question=question,
        answer=answer,
        topic=_text(item.get("topic")),
        source=_text(item.get("source")),
        created_at=_text(item.get("created_at")),
    )


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""
