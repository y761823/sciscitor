"""Named endpoint settings the window switches between, kept in one file.

A kit holds everything needed to reach one endpoint and exactly one kit is
active, the way Qt Creator's kits work. The file is the only source of
settings: nothing is read from the environment, so what the window shows is
what the next request uses.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

DEFAULT_KIT_NAME = "Local Ollama"
DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_MODEL = "qwen3:14b"

# Size of the model's context window, used only to show how full it is.
DEFAULT_CONTEXT_WINDOW = 32768

# OpenAI-compatible clients reject an empty key; local servers never look at it.
PLACEHOLDER_API_KEY = "ollama"

FILE_VERSION = 1


@dataclass(frozen=True)
class Kit:
    """Everything needed to talk to one chat endpoint, under a name."""

    name: str
    base_url: str = DEFAULT_BASE_URL
    api_key: str = PLACEHOLDER_API_KEY
    model: str = DEFAULT_MODEL
    context_window: int = DEFAULT_CONTEXT_WINDOW


class KitStore:
    """The kits on disk, plus the one the window is using.

    Reading never fails: a missing or unreadable file becomes one default kit,
    so a damaged file cannot keep the window from starting. Writing does raise,
    because a write that did not happen is worth telling the reader about.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._kits, self._active = _read(path)

    @property
    def path(self) -> Path:
        return self._path

    @property
    def kits(self) -> tuple[Kit, ...]:
        return tuple(self._kits)

    @property
    def active(self) -> Kit:
        for kit in self._kits:
            if kit.name == self._active:
                return kit
        return self._kits[0]

    def select(self, name: str) -> Kit:
        """Make one kit active and remember the choice."""
        if name == self._active:
            return self.active
        if all(kit.name != name for kit in self._kits):
            return self.active
        self._write(self._kits, name)
        self._active = name
        return self.active

    def replace_all(self, kits: Sequence[Kit], active: str) -> Kit:
        """Adopt an edited list; the file is untouched when the list is wrong."""
        checked, chosen = validate(kits, active)
        self._write(checked, chosen)
        self._kits, self._active = checked, chosen
        return self.active

    def _write(self, kits: Sequence[Kit], active: str) -> None:
        payload = {
            "version": FILE_VERSION,
            "active": active,
            "kits": [asdict(kit) for kit in kits],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Write beside the target first, so a crash cannot leave half a file.
        temporary = self._path.with_name(self._path.name + ".tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        temporary.replace(self._path)


def kits_from_entries(entries: Iterable[object], active: str) -> tuple[list[Kit], str]:
    """Build kits from the rows of the settings dialog, then check them."""
    return validate([_kit_from_entry(entry) for entry in entries], active)


def validate(kits: Sequence[Kit], active: str) -> tuple[list[Kit], str]:
    """Strip an edited list; raises ValueError naming whatever is wrong."""
    if not kits:
        raise ValueError("Keep at least one kit.")

    checked: list[Kit] = []
    seen: set[str] = set()
    for kit in kits:
        name = kit.name.strip()
        if not name:
            raise ValueError("Every kit needs a name.")
        if name.casefold() in seen:
            raise ValueError(f'Two kits are named "{name}".')
        seen.add(name.casefold())
        base_url = kit.base_url.strip()
        if not base_url:
            raise ValueError(f'Kit "{name}" needs a base URL.')
        model = kit.model.strip()
        if not model:
            raise ValueError(f'Kit "{name}" needs a model.')
        if kit.context_window < 0:
            raise ValueError(f'Kit "{name}" needs a context window of 0 or more.')
        checked.append(
            replace(
                kit,
                name=name,
                base_url=base_url,
                api_key=kit.api_key.strip() or PLACEHOLDER_API_KEY,
                model=model,
            )
        )

    names = [kit.name for kit in checked]
    return checked, active if active in names else names[0]


def context_window_value(raw: object) -> int:
    """Parse a saved context window; 0 hides the percentage, junk falls back."""
    try:
        value = int(str(raw).strip())
    except ValueError:
        return DEFAULT_CONTEXT_WINDOW
    return value if value >= 0 else DEFAULT_CONTEXT_WINDOW


def _read(path: Path) -> tuple[list[Kit], str]:
    """Load the file, falling back to one default kit when it is unusable."""
    default = Kit(DEFAULT_KIT_NAME)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [default], default.name
    if not isinstance(raw, dict):
        return [default], default.name

    kits = [kit for kit in map(_kit_from_file, raw.get("kits") or []) if kit is not None]
    if not kits:
        return [default], default.name

    names = [kit.name for kit in kits]
    active = raw.get("active")
    return kits, active if isinstance(active, str) and active in names else names[0]


def _kit_from_file(item: object) -> Kit | None:
    """Turn one saved entry into a Kit, or None when it carries no name."""
    if not isinstance(item, dict):
        return None
    name = _text(item.get("name"), "")
    if not name:
        return None
    return Kit(
        name=name,
        base_url=_text(item.get("base_url"), DEFAULT_BASE_URL),
        api_key=_text(item.get("api_key"), PLACEHOLDER_API_KEY),
        model=_text(item.get("model"), DEFAULT_MODEL),
        context_window=context_window_value(item.get("context_window")),
    )


def _kit_from_entry(entry: object) -> Kit:
    """Turn one row of the dialog into a Kit, keeping its text as typed."""
    if not isinstance(entry, dict):
        raise ValueError("A kit row arrived in an unexpected shape.")
    return Kit(
        name=_entry_text(entry.get("name")),
        base_url=_entry_text(entry.get("baseUrl")),
        api_key=_entry_text(entry.get("apiKey")),
        model=_entry_text(entry.get("model")),
        context_window=_entry_window(entry.get("contextWindow")),
    )


def _entry_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _entry_window(value: object) -> int:
    """Read the context window field, refusing anything that is not a number.

    QML hands every number over as a float, so 32768 may well arrive as
    32768.0 and has to be read as the whole number it stands for.
    """
    try:
        number = int(float(str(value).strip()))
    except (ValueError, OverflowError):
        raise ValueError("The context window must be a whole number; 0 hides it.") from None
    if number < 0:
        raise ValueError("The context window must be 0 or more; 0 hides it.")
    return number


def _text(value: object, fallback: str) -> str:
    text = value.strip() if isinstance(value, str) else ""
    return text or fallback
