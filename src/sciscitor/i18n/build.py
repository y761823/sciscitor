"""Finds the ``.qm`` the window loads, compiling it when it is out of date.

The compiled files are build output and never live in the repository. They are
made by the official build step -- ``uv run pyside6-project build .``, which
compiles every ``.ts`` listed in ``[tool.pyside6-project]``, and which the wheel
hook runs as well. What is left here covers the gap that a Python checkout has
no build step of its own (``uv run`` just interprets the sources): a ``.qm`` that
is missing or older than its ``.ts`` is compiled into a cache directory when the
window starts, which leaves the sources and a read-only installation alone. Two
stats are the whole cost of a normal start.

Nothing here imports the rest of the package, and the paths are taken from this
file's own location.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def translation_file(language: str, cache: Path, sources: Path | None = None) -> Path | None:
    """The ``.qm`` to load for one language, compiled on demand when stale.

    A ``.qm`` beside the ``.ts`` wins when it is up to date, since that is the
    one the wheel ships. Anything else -- a checkout, or a translation edited
    after the last compile -- is compiled into `cache`, so a start never writes
    next to the sources. The source language has no file and returns None.
    """
    from . import qm_file, ts_file

    directory = sources or HERE
    source = ts_file(language, directory)
    if source is None:
        return None

    beside = qm_file(language, directory)
    if beside is not None and not stale(source, beside):
        return beside

    compiled = qm_file(language, cache)
    if compiled is None:
        return beside
    if not stale(source, compiled):
        return compiled

    try:
        compile_one(source, compiled)
    except (OSError, subprocess.CalledProcessError) as exc:
        # A window in the wrong language beats a window that does not open.
        print(f"sciscitor: could not compile {source.name}: {exc}", file=sys.stderr)
        return beside if beside is not None and beside.exists() else None
    return compiled


def stale(source: Path, compiled: Path) -> bool:
    """Whether a compiled file is missing or older than the file it comes from."""
    if not compiled.exists():
        return True
    return compiled.stat().st_mtime_ns < source.stat().st_mtime_ns


def compile_one(source: Path, target: Path) -> None:
    """Compile one ``.ts`` into one ``.qm``, leaving no half-written file behind."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    subprocess.run(
        [str(lrelease()), "-silent", str(source), "-qm", str(temporary)],
        check=True,
    )
    os.replace(temporary, target)


def lrelease() -> Path:
    """The lrelease of this interpreter's environment, else one on PATH."""
    name = "pyside6-lrelease.exe" if sys.platform == "win32" else "pyside6-lrelease"
    beside = Path(sys.executable).with_name(name)
    if beside.exists():
        return beside
    found = shutil.which(name) or shutil.which("lrelease")
    if found is None:
        raise FileNotFoundError(
            "pyside6-lrelease was found neither beside the interpreter nor on PATH."
        )
    return Path(found)
