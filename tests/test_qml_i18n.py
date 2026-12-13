"""Tests that the window really speaks each language it offers.

The window is loaded off-screen from the sources, so what is asserted is the
QML that ships rather than a copy of its strings. The translations are compiled
first: the .qm files are build output and a fresh checkout has none.
"""

from __future__ import annotations

import os

import pytest
from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, QObject, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from sciscitor.app import QML_FILE, Backend, Language
from sciscitor.library import Library
from sciscitor.llm.kits import KitStore
from sciscitor.llm.prompts import PromptStore
from sciscitor.review_store import ReviewStore
from sciscitor.settings import SettingsStore
from sciscitor.store import Store

# Everything Qt prints during the tests, so a binding loop cannot pass unseen.
MESSAGES: list[str] = []


def _watch(mode, context, message: str) -> None:
    MESSAGES.append(message)


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    """The running window, with its own config directory and no display."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qInstallMessageHandler(_watch)

    app = QGuiApplication.instance() or QGuiApplication([])
    base = tmp_path_factory.mktemp("config")
    database = Store(base / "data.db")
    backend = Backend(
        KitStore(base / "kits.json"),
        PromptStore(database),
        Library(database),
        ReviewStore(database),
    )
    engine = QQmlApplicationEngine()
    # An empty cache, so the translations have to come from the sources.
    language = Language(app, SettingsStore(base / "settings.ini"), cache=base / "i18n")
    language.changed.connect(engine.retranslate)
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("language", language)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))

    roots = engine.rootObjects()
    assert roots, "the window did not load"
    yield roots[0], language, backend

    # The tree goes while the context properties are still alive: during
    # interpreter shutdown they turn null and the bindings report TypeErrors.
    roots[0].deleteLater()
    engine.deleteLater()
    QTest.qWait(50)


def settle() -> None:
    """Let the views lay out, which is when their delegates are created."""
    QTest.qWait(100)


def texts(item) -> list[str]:
    """Every text a reader can see under an item, in no particular order."""
    seen = []
    for child in [item, *item.findChildren(QObject)]:
        value = child.property("text")
        if isinstance(value, str) and value:
            seen.append(value)
    return seen


def repeated(item, name: str) -> list[str]:
    """The texts of a Repeater's items, which the object tree does not hold."""
    repeater = item.findChild(QObject, name)
    assert repeater is not None, f"{name} was not found"
    return [delegate.property("text") for delegate in repeat_items(repeater)]


def repeat_items(repeater) -> list:
    """The items a Repeater built, in model order."""
    found = []
    for index in range(repeater.property("count")):
        delegate = QMetaObject.invokeMethod(
            repeater, "itemAt", Q_RETURN_ARG(QQuickItem), Q_ARG(int, index)
        )
        if delegate is not None:
            found.append(delegate)
    return found


def test_the_window_speaks_chinese(window):
    root, language, backend = window

    assert language.applyChoice("zh") == ""

    shown = texts(root)
    assert "设置" in shown
    assert "复习" in shown
    assert "抽取" in shown
    assert "对话" in shown
    assert "Settings" not in shown
    # The notices the backend writes are translated in the same change.
    assert backend.tr("Extraction stopped.") == "抽取已停止。"
    assert backend.tr("Could not save to the library: {error}") == "无法保存到知识库：{error}"
    assert backend.tr("Could not save the prompts: {error}") == "无法保存提示词：{error}"
    # So are the ones the review page reads.
    assert backend.tr("Next in {gap}").format(gap="10 分钟") == "10 分钟后再见"


def test_the_window_speaks_japanese(window):
    root, language, _ = window

    assert language.applyChoice("ja") == ""

    shown = texts(root)
    assert "設定" in shown
    assert "復習" in shown
    assert "抽出" in shown
    assert "チャット" in shown
    assert "设置" not in shown


def test_the_window_returns_to_the_source_language(window):
    root, language, _ = window

    assert language.applyChoice("en") == ""

    shown = texts(root)
    assert "Settings" in shown
    assert "Review" in shown
    assert "設定" not in shown


def test_the_settings_window_lists_a_translated_common_page_first(window):
    root, language, _ = window

    assert language.applyChoice("en") == ""
    dialog = root.findChild(QObject, "settingsDialog")
    assert dialog is not None
    dialog.open()
    settle()

    assert "Common" in repeated(dialog, "categoryList")
    assert "Cancel" in texts(dialog)

    # A language change reaches the names of a window already open.
    assert language.applyChoice("zh") == ""
    settle()

    shown = texts(dialog)
    assert "通用" in repeated(dialog, "categoryList")
    assert "套件" in repeated(dialog, "categoryList")
    assert "提示词" in repeated(dialog, "categoryList")
    assert "取消" in shown
    assert "确定" in shown
    # A language finds itself by its own name whatever the window speaks.
    assert "跟随系统" in repeated(dialog, "languageOptions")
    assert "English" in repeated(dialog, "languageOptions")
    assert "简体中文" in repeated(dialog, "languageOptions")
    assert "日本語" in repeated(dialog, "languageOptions")
    assert "Common" not in repeated(dialog, "categoryList")

    dialog.close()


def test_the_plain_entry_point_opens_on_the_first_page(window):
    root, _, _ = window
    dialog = root.findChild(QObject, "settingsDialog")
    assert dialog is not None

    # A jump asked for by another entry point lands where it was asked for...
    dialog.setProperty("startPage", "kits")
    dialog.open()
    settle()
    assert dialog.property("page") == 1
    dialog.close()
    settle()

    # ... and does not move the plain entry point of the next opening.
    assert dialog.property("startPage") == "common"
    dialog.open()
    settle()
    assert dialog.property("page") == 0
    dialog.close()


def test_switching_languages_leaves_no_binding_loop(window):
    _, language, _ = window
    MESSAGES.clear()

    assert language.applyChoice("zh") == ""
    settle()
    assert language.applyChoice("ja") == ""
    settle()

    loops = [message for message in MESSAGES if "Binding loop" in message]
    assert loops == []


def test_the_category_column_stays_narrow(window):
    """The pages keep the width: a sidebar that fills its own items must not
    be handed the whole window by the row it sits in."""
    root, _, _ = window
    dialog = root.findChild(QObject, "settingsDialog")
    assert dialog is not None
    dialog.open()
    settle()

    column = dialog.findChild(QObject, "categoryList").parent()
    assert column.property("width") <= 200

    options = repeat_items(dialog.findChild(QObject, "languageOptions"))
    assert len(options) == 4
    assert all(option.property("width") > 0 for option in options)

    dialog.close()
