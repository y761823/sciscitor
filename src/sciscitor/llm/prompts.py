"""The instruction texts the extract page picks from, built in or written by hand.

Wording that used to be a constant of the extractor lives here instead, so the
reader can rewrite it from the window. A prompt shipped with the program is a
constant of this module and cannot be edited, so its wording keeps improving
with the version; a prompt the reader adds is kept in one file beside the kits
and may be edited, renamed or removed freely.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

FILE_VERSION = 1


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
    """The built-in prompts plus the ones on disk, and the one in use.

    Reading never fails: a missing or unreadable file simply means the reader
    has added nothing, so the built-in prompts alone are offered. Writing does
    raise, because a write that did not happen is worth telling the reader
    about. Only the reader's own prompts travel in the file; the built-in ones
    are constants and never appear there.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._own, self._active = _read(path)

    @property
    def path(self) -> Path:
        return self._path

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
        self._write(self._own, name)
        self._active = name
        return self.active

    def replace_all(self, prompts: Sequence[Prompt]) -> Prompt:
        """Adopt an edited list; the file is untouched when the list is wrong.

        The active prompt is left alone unless the edit removed it, in which
        case the first prompt takes over: the list is never empty, since the
        built-in ones cannot be removed.
        """
        checked = validate(prompts)
        merged = (*BUILTIN_PROMPTS, *checked)
        names = [prompt.name for prompt in merged]
        active = self._active if self._active in names else names[0]
        self._write(checked, active)
        self._own, self._active = checked, active
        return self.active

    def _write(self, prompts: Sequence[Prompt], active: str) -> None:
        payload = {
            "version": FILE_VERSION,
            "active": active,
            "prompts": [asdict(prompt) for prompt in prompts],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Write beside the target first, so a crash cannot leave half a file.
        temporary = self._path.with_name(self._path.name + ".tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        temporary.replace(self._path)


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


def _read(path: Path) -> tuple[list[Prompt], str]:
    """Load the reader's prompts, falling back to the built-in ones alone."""
    default = BUILTIN_PROMPTS[0].name
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], default
    if not isinstance(raw, dict):
        return [], default

    own = [prompt for prompt in map(_prompt_from_file, raw.get("prompts") or []) if prompt]
    names = [prompt.name for prompt in (*BUILTIN_PROMPTS, *own)]
    active = raw.get("active")
    return own, active if isinstance(active, str) and active in names else names[0]


def _prompt_from_file(item: object) -> Prompt | None:
    """Turn one saved entry into a Prompt, dropping it when it is unusable.

    A row carrying no name, no instructions, or a name the built-in prompts
    already take would only duplicate one of them, so it is dropped.
    """
    if not isinstance(item, dict):
        return None
    name = _text(item.get("name"))
    instructions = _text(item.get("instructions"))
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
