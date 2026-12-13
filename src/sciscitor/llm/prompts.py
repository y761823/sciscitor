"""The instruction texts the extract page picks from, built in or written by hand.

Wording that used to be a constant of the extractor lives here instead, so the
reader can rewrite it from the window. A prompt shipped with the program is a
constant of this module and cannot be edited, so its wording keeps improving
with the version; a prompt the reader adds is kept in the shared data file
beside the kits and may be edited, renamed or removed freely.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ..store import Store, StoreError

TABLE = "prompt"
CONFIG_TABLE = "config"
ACTIVE_KEY = "prompt_active"

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    name TEXT PRIMARY KEY,
    instructions TEXT NOT NULL
)
"""

# A place for the one-off choices that belong to no row. The active prompt is
# a name rather than a reference, because it may name a built-in prompt, which
# is a constant of this module and has no row here.
_CONFIG_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {CONFIG_TABLE} (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)
"""

_UPSERT_ACTIVE = (
    f"INSERT INTO {CONFIG_TABLE} (key, value) VALUES (?, ?)"
    " ON CONFLICT(key) DO UPDATE SET value = excluded.value"
)


@dataclass(frozen=True)
class Prompt:
    """One named instruction text, sent as the system message."""

    name: str
    instructions: str


BUILTIN_PROMPTS: tuple[Prompt, ...] = (
    Prompt(
        name="Knowledge points",
        instructions="""\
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
""",
    ),
)

# Names are how a prompt is chosen, so no two prompts may share one; this set
# is what the reader's own names are checked against.
BUILTIN_NAMES = frozenset(prompt.name.casefold() for prompt in BUILTIN_PROMPTS)


def is_builtin(prompt: Prompt) -> bool:
    """Whether this prompt came with the program rather than from the file."""
    return prompt.name.casefold() in BUILTIN_NAMES


class PromptStore:
    """The built-in prompts plus the ones in the table, and the one in use.

    Opening never fails: a missing or unreadable file simply means the reader
    has added nothing, so the built-in prompts alone are offered and ``error``
    says why. Writing does raise, because a write that did not happen is worth
    telling the reader about. Only the reader's own prompts travel in the
    table; the built-in ones are constants and never appear there.
    """

    def __init__(self, store: Store) -> None:
        self._store = store
        self._own: list[Prompt] = []
        self._active = BUILTIN_PROMPTS[0].name
        self._load()

    @property
    def path(self) -> Path:
        return self._store.path

    @property
    def error(self) -> str:
        """Why the data file could not be opened, empty when it did."""
        return self._store.error

    @property
    def prompts(self) -> tuple[Prompt, ...]:
        """Every prompt offered, the built-in ones first."""
        return (*BUILTIN_PROMPTS, *self._own)

    @property
    def active(self) -> Prompt:
        for prompt in self.prompts:
            if prompt.name == self._active:
                return prompt
        return self.prompts[0]

    def select(self, name: str) -> Prompt:
        """Make one prompt active and remember the choice."""
        if name == self._active:
            return self.active
        if all(prompt.name != name for prompt in self.prompts):
            return self.active
        self._remember(name)
        self._active = name
        return self.active

    def replace_all(self, prompts: Sequence[Prompt]) -> Prompt:
        """Adopt an edited list; the table is untouched when the list is wrong.

        The active prompt is left alone unless the edit removed it, in which
        case the first prompt takes over: the list is never empty, since the
        built-in ones cannot be removed. The rows and the choice go in one
        transaction, so the choice never names a row that is not there.
        """
        checked = validate(prompts)
        merged = (*BUILTIN_PROMPTS, *checked)
        names = [prompt.name for prompt in merged]
        active = self._active if self._active in names else names[0]
        self._replace(checked, active)
        self._own, self._active = checked, active
        return self.active

    def _load(self) -> None:
        """Read the reader's prompts and the choice, once, at start."""
        connection = self._store.connection()
        if connection is None:
            return
        try:
            own = _rows(connection)
            active = _active_name(connection, own)
        except sqlite3.Error as exc:
            self._store.mark(exc)
            return
        self._own, self._active = own, active

    def _remember(self, name: str) -> None:
        """Store one choice; the rows are left as they are."""
        try:
            connection = self._store.writable()
            with connection:
                _make_tables(connection)
                connection.execute(_UPSERT_ACTIVE, (ACTIVE_KEY, name))
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(self._store.reason(exc)) from exc

    def _replace(self, prompts: Sequence[Prompt], active: str) -> None:
        """Replace every row and the choice in one transaction."""
        rows = [(prompt.name, prompt.instructions) for prompt in prompts]
        try:
            connection = self._store.writable()
            with connection:
                _make_tables(connection)
                connection.execute(f"DELETE FROM {TABLE}")
                connection.executemany(
                    f"INSERT INTO {TABLE} (name, instructions) VALUES (?, ?)", rows
                )
                connection.execute(_UPSERT_ACTIVE, (ACTIVE_KEY, active))
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(self._store.reason(exc)) from exc


def prompts_from_entries(entries: Iterable[object]) -> list[Prompt]:
    """Build prompts from the rows of the settings page, then check them."""
    return validate([_prompt_from_entry(entry) for entry in entries])


def validate(prompts: Sequence[Prompt]) -> list[Prompt]:
    """Strip an edited list; raises ValueError naming whatever is wrong."""
    seen = set(BUILTIN_NAMES)
    checked: list[Prompt] = []
    for prompt in prompts:
        name = prompt.name.strip()
        if not name:
            raise ValueError("Every prompt needs a name.")
        if name.casefold() in seen:
            raise ValueError(f'Two prompts are named "{name}".')
        seen.add(name.casefold())
        instructions = prompt.instructions.strip()
        if not instructions:
            raise ValueError(f'Prompt "{name}" needs instructions.')
        checked.append(Prompt(name=name, instructions=instructions))
    return checked


def _make_tables(connection: sqlite3.Connection) -> None:
    """Create the tables this store needs, if this is the first write."""
    connection.execute(_SCHEMA)
    connection.execute(_CONFIG_SCHEMA)


def _has_table(connection: sqlite3.Connection, name: str) -> bool:
    found = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return found is not None


def _rows(connection: sqlite3.Connection) -> list[Prompt]:
    """The reader's prompts in the order they were saved; no table holds none."""
    if not _has_table(connection, TABLE):
        return []
    rows = connection.execute(f"SELECT name, instructions FROM {TABLE} ORDER BY rowid").fetchall()
    return [prompt for row in rows if (prompt := _prompt_from_row(row)) is not None]


def _active_name(connection: sqlite3.Connection, own: Sequence[Prompt]) -> str:
    """The stored choice, or the first prompt when there is none to honour."""
    names = [prompt.name for prompt in (*BUILTIN_PROMPTS, *own)]
    if not _has_table(connection, CONFIG_TABLE):
        return names[0]
    row = connection.execute(
        f"SELECT value FROM {CONFIG_TABLE} WHERE key = ?", (ACTIVE_KEY,)
    ).fetchone()
    value = row[0] if row else None
    return value if isinstance(value, str) and value in names else names[0]


def _prompt_from_row(row: Sequence[object]) -> Prompt | None:
    """Turn one saved row into a Prompt, dropping it when it is unusable.

    A row carrying no name, no instructions, or a name the built-in prompts
    already take would only duplicate one of them, so it is dropped.
    """
    if len(row) != 2:
        return None
    name, instructions = (_text(value) for value in row)
    if not name or not instructions or name.casefold() in BUILTIN_NAMES:
        return None
    return Prompt(name=name, instructions=instructions)


def _prompt_from_entry(entry: object) -> Prompt:
    """Turn one row of the settings page into a Prompt, keeping its text as typed."""
    if not isinstance(entry, dict):
        raise ValueError("A prompt row arrived in an unexpected shape.")
    return Prompt(
        name=_entry_text(entry.get("name")),
        instructions=_entry_text(entry.get("instructions")),
    )


def _entry_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""
