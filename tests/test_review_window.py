"""The review page as the window draws it.

The window is loaded off-screen from the sources, so what is asserted is the
QML that ships rather than a copy of its strings: the number due before Start,
the question after it, and what a rating reports under the buttons.
"""

from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QMetaObject, QObject, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest

from sciscitor.app import QML_FILE, Backend, Language
from sciscitor.library import Draft, Library
from sciscitor.llm.kits import KitStore
from sciscitor.llm.prompts import PromptStore
from sciscitor.review_store import ReviewStore
from sciscitor.settings import SettingsStore
from sciscitor.store import Store


def quiet(mode, context, message: str) -> None:
    pass


def texts(item) -> list[str]:
    """Every text a reader can see under an item, in no particular order."""
    seen = []
    for child in [item, *item.findChildren(QObject)]:
        value = child.property("text")
        if isinstance(value, str) and value:
            seen.append(value)
    return seen


def settle() -> None:
    """Let the views lay out, which is when their bindings are re-read."""
    QTest.qWait(100)


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    """The running window, holding two saved points and nothing rated yet."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qInstallMessageHandler(quiet)

    app = QGuiApplication.instance() or QGuiApplication([])
    base = tmp_path_factory.mktemp("review")
    database = Store(base / "data.db")
    library = Library(database)
    library.add(
        [Draft("question one", "answer one"), Draft("question two", "answer two")],
        "Topic",
    )
    backend = Backend(
        KitStore(base / "kits.json"),
        PromptStore(database),
        library,
        ReviewStore(database),
    )
    engine = QQmlApplicationEngine()
    language = Language(app, SettingsStore(base / "settings.ini"), cache=base / "i18n")
    language.changed.connect(engine.retranslate)
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("language", language)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))

    roots = engine.rootObjects()
    assert roots, "the window did not load"
    # The source language, so the texts asserted below are the ones the QML
    # carries rather than the ones this machine would see.
    assert language.applyChoice("en") == ""
    QTest.qWait(50)
    yield roots[0], backend

    # The tree goes while the context properties are still alive: during
    # interpreter shutdown they turn null and the bindings report TypeErrors.
    roots[0].deleteLater()
    engine.deleteLater()
    QTest.qWait(50)


def test_the_number_due_is_on_the_page_before_start(window):
    root, _ = window
    page = root.findChild(QObject, "reviewPage")
    assert page is not None
    settle()

    assert "2 point(s) due" in texts(page)


def test_start_puts_the_first_question_on_the_page(window):
    root, backend = window
    page = root.findChild(QObject, "reviewPage")

    backend.startReview()
    settle()

    shown = texts(page)
    assert "question one" in shown or "question two" in shown
    assert "Show answer" in shown


def test_a_rating_is_reported_under_the_buttons(window):
    root, backend = window
    page = root.findChild(QObject, "reviewPage")

    backend.revealReview()
    settle()
    backend.rateReview("remember")
    settle()

    shown = texts(page)
    assert "Next in 10 minute(s)" in shown
    assert "1 point(s) due" in shown


def test_take_one_now_brings_the_next_point_forward(window):
    root, backend = window
    page = root.findChild(QObject, "reviewPage")

    # Answer what is left, so nothing is due and the page starts counting.
    backend.revealReview()
    settle()
    backend.rateReview("remember")
    settle()
    assert backend.reviewWaiting is True

    button = next(
        child for child in page.findChildren(QObject) if child.property("text") == "Take one now"
    )
    QMetaObject.invokeMethod(button, "clicked")
    settle()

    assert backend.reviewWaiting is False
    assert backend.reviewQuestion
    assert "Show answer" in texts(page)
