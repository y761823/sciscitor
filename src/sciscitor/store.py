"""The one SQLite file the window keeps its own data in.

Knowledge points and the reader's prompts used to live in separate JSON files,
each rewritten whole on every save. They now share one ``data.db``, and this
module is the part they share: where the file is, the one connection to it, and
what to say when it cannot be opened.

A missing file is not a fault -- nothing was ever saved, so there is nothing to
read -- and reading never creates it. A file that is there but cannot be read is
held as an error instead, because reading it as empty would let the next save
replace whatever it held. Writing is what makes the file, and a write against a
broken one raises rather than quietly starting over.

No table is made here: each part of the window creates the ones it needs when it
first writes, so this module never has to know what the data means.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


class StoreError(Exception):
    """The data file could not be read or written."""


class Store:
    """One data file, opened on demand and then kept open until closed."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._connection: sqlite3.Connection | None = None
        self._error = ""
        if path.exists():
            self._open()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def error(self) -> str:
        """Why the file could not be opened, empty when it did."""
        return self._error

    def connection(self) -> sqlite3.Connection | None:
        """What a read uses: the connection, or None when there is nothing to read."""
        return None if self._error else self._connection

    def writable(self) -> sqlite3.Connection:
        """What a write uses: the connection, made together with the file.

        A library that was never written therefore leaves no file behind, and
        the first save is what puts one on the disk.
        """
        if self._error:
            raise StoreError(self._error)
        if self._connection is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(self._path)
        return self._connection

    def reason(self, exc: Exception) -> str:
        """One short line naming the file and what went wrong with it."""
        return f"{self._path.name}: {exc}"

    def mark(self, exc: Exception) -> None:
        """Hold a failure found after opening, so reads fall back to nothing."""
        if not self._error:
            self._error = self.reason(exc)

    def close(self) -> None:
        """Close the file; safe to call when nothing was ever opened."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _open(self) -> None:
        """Open an existing file, or hold the reason it cannot be opened.

        Touching sqlite_master is what tells a database from a file that merely
        has the right name: connecting alone reads nothing, so a copy of
        something else would only fail at the first save.
        """
        connection: sqlite3.Connection | None = None
        try:
            connection = sqlite3.connect(self._path)
            connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        except (OSError, sqlite3.Error) as exc:
            if connection is not None:
                connection.close()
            self._error = self.reason(exc)
            return
        self._connection = connection
