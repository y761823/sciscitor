"""Compiles the translations with the official tool while the wheel is built.

``pyside6-project build`` is what the Qt for Python docs call the build step for
translation files: it compiles every ``.ts`` listed in ``[tool.pyside6-project]``
into the ``.qm`` beside it. Running the same command here keeps the wheel and a
developer's checkout on one path rather than two.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

ROOT = Path(__file__).resolve().parent


class TranslationBuildHook(BuildHookInterface):
    """Writes the .qm files before the wheel is collected."""

    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict) -> None:
        tool = Path(sys.executable).with_name(
            "pyside6-project.exe" if sys.platform == "win32" else "pyside6-project"
        )
        # The tool calls its sibling tools by name, so the directory they sit in
        # has to be on PATH even though this entry point is known already.
        environment = dict(os.environ)
        environment["PATH"] = os.pathsep.join([str(tool.parent), environment.get("PATH", "")])
        subprocess.run(
            [str(tool), "build", str(ROOT)],
            check=True,
            cwd=ROOT,
            env=environment,
        )
