"""Where each point stands on the review ladder, kept in one table.

Only the current state is stored -- the rung, when the point is due next, when
it was last asked and how many times -- and every rating overwrites the row, so
the table never grows beyond the library it describes. Nothing is written when
the file is read: a point with no row has simply never been rated, and that is
what the rules in ``review`` already assume about it.

The table is made by the first rating, which is also why a data file written by
an older version needs no migration: a missing table holds no states, exactly
like a table that has none yet.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from .review import TOP, ReviewState
from .store import Store, StoreError

TABLE = "review"

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    point_id TEXT PRIMARY KEY,
    level INTEGER NOT NULL,
    due_at TEXT NOT NULL,
    last_at TEXT NOT NULL,
    reps INTEGER NOT NULL
)
"""

_UPSERT = (
    f"INSERT INTO {TABLE} (point_id, level, due_at, last_at, reps)"
    " VALUES (?, ?, ?, ?, ?)"
    " ON CONFLICT(point_id) DO UPDATE SET"
    " level = excluded.level, due_at = excluded.due_at,"
    " last_at = excluded.last_at, reps = excluded.reps"
)


class ReviewStore:
    """Every stored state, read once at start and written one row at a time.

    Opening never raises: a missing file, a missing table or a table holding
    nothing all mean the same thing -- no point has been rated yet -- and the
    rules fall back to what a fresh point looks like. Writing does raise,
    because a rating that was not saved is worth telling the reader about.
    """

    def __init__(self, store: Store) -> None:
        self._store = store
        self._states: dict[str, ReviewState] = {}
        self._load()

    @property
    def path(self) -> Path:
        return self._store.path

    @property
    def error(self) -> str:
        """Why the data file could not be opened, empty when it did."""
        return self._store.error

    @property
    def states(self) -> dict[str, ReviewState]:
        """A copy, so a page reading it cannot change what is kept here."""
        return dict(self._states)

    def record(self, point_id: str, state: ReviewState) -> None:
        """Store one point's state, replacing whatever it had before."""
        row = (
            point_id,
            state.level,
            _stamp(state.due_at),
            _stamp(state.last_at),
            state.reps,
        )
        try:
            connection = self._store.writable()
            with connection:
                connection.execute(_SCHEMA)
                connection.execute(_UPSERT, row)
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(self._store.reason(exc)) from exc
        self._states[point_id] = state

    def _load(self) -> None:
        """Read every stored state once, at start; a missing table holds none."""
        connection = self._store.connection()
        if connection is None:
            return
        try:
            rows = _rows(connection)
        except sqlite3.Error as exc:
            self._store.mark(exc)
            return
        self._states = {point_id: state for point_id, state in rows}


def _rows(connection: sqlite3.Connection) -> list[tuple[str, ReviewState]]:
    """Every row this code can read; rows it cannot are left behind."""
    if not _has_table(connection):
        return []
    rows = connection.execute(
        f"SELECT point_id, level, due_at, last_at, reps FROM {TABLE}"
    ).fetchall()
    read: list[tuple[str, ReviewState]] = []
    for row in rows:
        found = _from_row(row)
        if found is not None:
            read.append(found)
    return read


def _has_table(connection: sqlite3.Connection) -> bool:
    """Whether a first rating has made the table yet."""
    found = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (TABLE,)
    ).fetchone()
    return found is not None


def _from_row(row: Sequence[object]) -> tuple[str, ReviewState] | None:
    """One stored row as a state, or None when it is too damaged to use.

    A row that cannot be read is dropped rather than repaired: the point then
    reads as one that was never rated, which is due at once and costs only the
    knowledge of how far it had climbed.
    """
    if len(row) != 5:
        return None
    point_id, level, due_at, last_at, reps = row
    if not isinstance(point_id, str) or not point_id:
        return None
    if not isinstance(level, int) or not isinstance(reps, int):
        return None
    due, last = _moment(due_at), _moment(last_at)
    if due is None or last is None:
        return None
    return point_id, ReviewState(
        level=min(max(level, 0), TOP),
        due_at=due,
        last_at=last,
        reps=max(reps, 0),
    )


def _moment(value: object) -> datetime | None:
    """A stored timestamp, or None when it is not one."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _stamp(moment: datetime) -> str:
    """How a moment is kept: UTC, seconds, sortable as text."""
    return moment.astimezone(UTC).isoformat(timespec="seconds")
