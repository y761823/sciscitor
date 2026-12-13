"""The window is torn down before its context properties turn null.

Runs in a process of its own: the flood this guards against only appears while
interpreter shutdown tears the objects down, so it has to be observed from how
the process exits rather than from inside it.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap

SCRIPT = textwrap.dedent(
    """
    import os
    from pathlib import Path
    from tempfile import mkdtemp

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

    from sciscitor.app import QML_FILE, Backend, Language
    from sciscitor.library import Library
    from sciscitor.llm.kits import KitStore
    from sciscitor.llm.prompts import PromptStore
    from sciscitor.review_store import ReviewStore
    from sciscitor.settings import SettingsStore
    from sciscitor.store import Store

    base = Path(mkdtemp()).resolve()
    app = QGuiApplication([])
    app.setApplicationName("Probe")
    database = Store(base / "data.db")
    backend = Backend(
        KitStore(base / "kits.json"),
        PromptStore(database),
        Library(database),
        ReviewStore(database),
    )
    engine = QQmlApplicationEngine()
    language = Language(app, SettingsStore(base / "settings.ini"), cache=base / "i18n")
    language.changed.connect(engine.retranslate)
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("language", language)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))
    assert engine.rootObjects()

    # Exactly what main() does before it returns.
    del engine
    """
)


def test_teardown_reports_no_null_context_property():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert result.returncode == 0, result.stderr
    assert "TypeError" not in result.stderr, result.stderr
