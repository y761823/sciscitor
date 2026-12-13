"""Knowledge points kept in one table of the shared data file.

A stand-in for the library this app is heading for: everything the rest of the
code knows about storage lives here, so the table can grow columns without any
other module noticing. The file itself belongs to ``store``; this module only
keeps the points in memory, read once at start, so a page asking what the
library holds never touches the disk.

The table carries no schema version, and every start reads it whole. The first
time a column is added, opening must therefore probe ``PRAGMA table_info`` and
refuse a table that predates it; without that step an older file fails in the
middle of a save instead of at start.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from .store import Store, StoreError

TABLE = "knowledge_point"
ID_PREFIX = "k-"
ID_DIGITS = 4

# The one table, and the columns a point fills. ``normalized`` is the repeat
# rule of ``normalize`` kept as data, so the database itself refuses a repeat
# a second writer slipped in.
_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    id TEXT PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    topic TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    normalized TEXT NOT NULL UNIQUE
)
"""

_COLUMNS = "id, question, answer, topic, source, created_at, normalized"
_ROW_COLUMNS = "id, question, answer, topic, source, created_at"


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
    """Every point in one table, plus the rule that decides what is new.

    Opening never raises: a missing file is an empty library, and a file that
    cannot be read leaves ``error`` set, holds no points and refuses every
    write through ``StoreError``. Writing does raise, because a save that did
    not happen is worth telling the reader about.
    """

    def __init__(self, store: Store) -> None:
        self._store = store
        self._points: list[Point] = []
        self._load()

    @property
    def path(self) -> Path:
        return self._store.path

    @property
    def points(self) -> tuple[Point, ...]:
        return tuple(self._points)

    @property
    def error(self) -> str:
        """Why the data file could not be opened, empty when it did."""
        return self._store.error

    def count(self) -> int:
        """How many points are stored, without copying them out."""
        return len(self._points)

    def add(
        self, drafts: Iterable[Draft], topic: str, *, now: str | None = None
    ) -> tuple[int, int]:
        """Append the drafts not stored yet; returns (added, skipped).

        A draft counts as stored when its question matches an existing one
        apart from case, spacing and punctuation; the wording already in the
        table wins and the newcomer is dropped. The batch goes in as one
        transaction, so a failure halfway leaves the table as it was.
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
            self._save(added)
            self._points.extend(added)
        return len(added), skipped

    def _load(self) -> None:
        """Read every point once, at start.

        A file that is not a database has already been caught by the store, and
        a file whose table is still missing is an empty library, not a broken
        one: the table is made with the first save.
        """
        connection = self._store.connection()
        if connection is None:
            return
        try:
            rows = _rows(connection)
        except sqlite3.Error as exc:
            self._store.mark(exc)
            return
        self._points = [point for row in rows if (point := _point_from_row(row)) is not None]

    def _save(self, points: Iterable[Point]) -> None:
        """Write a whole batch in one transaction, or write nothing at all."""
        rows = [
            (
                point.id,
                point.question,
                point.answer,
                point.topic,
                point.source,
                point.created_at,
                normalize(point.question),
            )
            for point in points
        ]
        try:
            connection = self._store.writable()
            with connection:
                connection.execute(_SCHEMA)
                connection.executemany(
                    f"INSERT INTO {TABLE} ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(self._store.reason(exc)) from exc


def normalize(text: str) -> str:
    """Case-, spacing- and punctuation-blind form used to spot repeats."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())


def _rows(connection: sqlite3.Connection) -> list[Sequence[object]]:
    """Every stored row in the order it was added; an absent table holds none."""
    found = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (TABLE,)
    ).fetchone()
    if found is None:
        return []
    return connection.execute(f"SELECT {_ROW_COLUMNS} FROM {TABLE} ORDER BY rowid").fetchall()


def _point_from_row(row: Sequence[object]) -> Point | None:
    """Turn one stored row into a Point, or None when it is unusable."""
    if len(row) != 6:
        return None
    identifier, question, answer, topic, source, created_at = (_text(value) for value in row)
    if not identifier or not question or not answer:
        return None
    return Point(
        id=identifier,
        question=question,
        answer=answer,
        topic=topic,
        source=source,
        created_at=created_at,
    )


def _next_number(points: Iterable[Point]) -> int:
    """The number after the highest id already in the table."""
    return max((_number_of(point.id) for point in points), default=0) + 1


def _number_of(identifier: str) -> int:
    digits = identifier[len(ID_PREFIX) :] if identifier.startswith(ID_PREFIX) else ""
    return int(digits) if digits.isdigit() else 0


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""
