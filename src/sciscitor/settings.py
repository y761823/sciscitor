"""The reader's own choices that belong to no kit, kept in one file.

The file sits beside ``kits.json`` and ``prompts.json`` and holds what the
Common page edits. An INI file of its own is used instead of the platform's
native store, so what the window follows can be read, copied and deleted like
the rest of the settings. Reading never fails: a missing file, a missing key or
junk in it all mean the default, which is to follow the system. Writing raises,
because a choice that did not reach the disk is worth telling the reader about.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QSettings

from .i18n import CHOICES, resolve_language

LANGUAGE_KEY = "language"


class SettingsStore:
    """The settings file, read on demand and written one key at a time."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._settings = QSettings(str(path), QSettings.Format.IniFormat)

    @property
    def path(self) -> Path:
        return self._path

    @property
    def language(self) -> str | None:
        """The saved choice, or None while no choice has ever been made."""
        value = self._settings.value(LANGUAGE_KEY)
        return value if isinstance(value, str) and value else None

    def language_code(self, preferred: Iterable[str]) -> str:
        """The language to show now, for the languages the system prefers."""
        return resolve_language(self.language, preferred)

    def set_language(self, choice: str) -> None:
        """Remember one choice from the Common page; raises when unwritable."""
        if choice not in CHOICES:
            raise ValueError(f'"{choice}" is not a language this window speaks.')
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._settings.setValue(LANGUAGE_KEY, choice)
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            raise OSError(f"Could not write the settings file: {self._path}")
