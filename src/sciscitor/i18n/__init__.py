"""The languages the window speaks, and how a saved choice becomes one.

English is the language every string is written in, so it needs no file of its
own: choosing it means no translator is installed at all. The other two carry a
``.ts`` beside this module, which ``uv run pyside6-project build .`` compiles
into the ``.qm`` the window loads. The compiled files are build output and stay
out of the repository.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Language of the source strings; choosing it installs no translator.
SOURCE_LANGUAGE = "en"

# Languages that carry translations beside this module.
TRANSLATIONS = ("zh", "ja")

# What the settings file holds instead of a language code.
FOLLOW_SYSTEM = "system"

# Every choice the Common page offers, in the order it shows them.
CHOICES = (FOLLOW_SYSTEM, SOURCE_LANGUAGE, *TRANSLATIONS)

# The Qt locale whose own translations go with each language: Qt's standard
# dialog buttons and the menus of its controls have to be translated too.
QT_LOCALES = {"zh": "zh_CN", "ja": "ja"}


def resolve_language(choice: str | None, preferred: Iterable[str]) -> str:
    """The language to show for a saved choice and the reader's own languages.

    `preferred` is the system's ordered list of wanted languages, most wanted
    first (``QLocale.system().uiLanguages()``). A saved code is taken as it
    stands, so a reader who picked Japanese keeps it whatever the system says.
    No saved choice -- or one this window does not know -- follows that list
    instead: the first entry the window can serve wins, and a system asking for
    nothing it speaks falls back to the source language rather than to no text
    at all.

    The region alone is not enough to go on: on Windows the regional format may
    well be ``en_US`` while the display language list still starts with
    ``zh-Hans-CN``, and reading the region there would answer English.
    """
    if choice in TRANSLATIONS or choice == SOURCE_LANGUAGE:
        return str(choice)
    if isinstance(preferred, str):
        # One locale name is still a string, and reading it as a list would
        # look at letters rather than at the language.
        preferred = (preferred,)
    for locale in preferred:
        language = _language_of(locale)
        if language is not None:
            return language
    return SOURCE_LANGUAGE


def _language_of(locale: str) -> str | None:
    """The window's language for one locale tag, or None when it lacks it."""
    key = locale.replace("-", "_").split("_")[0].strip().lower()
    if key in TRANSLATIONS or key == SOURCE_LANGUAGE:
        return key
    return None


def qm_file(language: str, directory: Path | None = None) -> Path | None:
    """The compiled translations of one language, or None for the source one."""
    if language == SOURCE_LANGUAGE:
        return None
    return (directory or HERE) / f"sciscitor_{language}.qm"


def ts_file(language: str, directory: Path | None = None) -> Path | None:
    """The translations of one language as written, None for the source one."""
    if language == SOURCE_LANGUAGE:
        return None
    return (directory or HERE) / f"sciscitor_{language}.ts"
