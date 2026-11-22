"""Qt application window and the bridge between QML and the chat model."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import qasync
from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    QObject,
    Qt,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from . import llm
from .config import Config, load_config
from .conversation import ASSISTANT, ERROR, USER, Conversation

QML_FILE = Path(__file__).with_name("Main.qml")


class Backend(QAbstractListModel):
    """Exposed to QML as `backend`.

    The rows are the transcript, with `role` and `text` carrying what one
    message looks like. Appending always goes through beginInsertRows so the
    view stays in step with the conversation, and a streaming answer is just a
    row that grows while the chunks arrive.
    """

    busyChanged = Signal()
    streamingRowChanged = Signal()

    RoleRole = Qt.ItemDataRole.UserRole + 1
    TextRole = Qt.ItemDataRole.UserRole + 2

    def __init__(self, config: Config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._conversation = Conversation()
        self._task: asyncio.Task[str] | None = None
        self._reply_row = -1
        self._busy = False

    # --- model ---------------------------------------------------------

    def rowCount(self, parent: QModelIndex) -> int:
        return 0 if parent.isValid() else len(self._conversation)

    def data(self, index: QModelIndex, role: int = 0) -> object:
        if not index.isValid():
            return None
        message = self._conversation[index.row()]
        if role == self.RoleRole:
            return message.role
        if role == self.TextRole:
            return message.text
        return None

    def roleNames(self) -> dict[int, bytes]:
        return {self.RoleRole: b"role", self.TextRole: b"text"}

    # --- properties ----------------------------------------------------

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(int, notify=streamingRowChanged)
    def streamingRow(self) -> int:
        """Row receiving chunks right now, or -1 when nothing is running."""
        return self._reply_row

    @Property(str, constant=True)
    def defaultModel(self) -> str:
        return self._config.model

    # --- slots ---------------------------------------------------------

    @Slot(str, str)
    def request(self, prompt: str, model: str) -> None:
        """Append the question, reserve its answer row, then start streaming."""
        text = prompt.strip()
        if self._busy or not text:
            return

        self._append_row(USER, text)
        self._reply_row = self._append_row(ASSISTANT)
        self.streamingRowChanged.emit()
        self._set_busy(True)
        self._task = asyncio.create_task(self._run(model.strip() or None))

    @Slot()
    def stop(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()

    @Slot()
    def newChat(self) -> None:
        self.stop()
        if len(self._conversation) == 0:
            return
        self.beginResetModel()
        self._conversation.clear()
        self.endResetModel()

    # --- internals -----------------------------------------------------

    async def _run(self, model: str | None) -> None:
        try:
            await llm.stream_answer(
                self._config, self._conversation.history(), model, self._collect
            )
        except asyncio.CancelledError:
            # Whatever arrived before the stop stays as a real message.
            raise
        except Exception as exc:  # shown verbatim in the window
            self._append_row(ERROR, str(exc) or type(exc).__name__)
        finally:
            self._drop_blank_reply()
            self._reply_row = -1
            self.streamingRowChanged.emit()
            self._set_busy(False)

    def _collect(self, piece: str) -> None:
        row = self._reply_row
        if not self._conversation.append_text(row, piece):
            return  # the row was cleared away by newChat
        index = self.index(row, 0)
        self.dataChanged.emit(index, index, [self.TextRole])

    def _append_row(self, role: str, text: str = "") -> int:
        """Announce the row, then let the conversation create it."""
        row = len(self._conversation)
        self.beginInsertRows(QModelIndex(), row, row)
        self._conversation.append(role, text)
        self.endInsertRows()
        return row

    def _drop_blank_reply(self) -> None:
        """A reply that never received a chunk is not worth looking at."""
        row = self._reply_row
        if not 0 <= row < len(self._conversation) or self._conversation[row].text:
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        self._conversation.remove(row)
        self.endRemoveRows()

    def _set_busy(self, busy: bool) -> None:
        if self._busy == busy:
            return
        self._busy = busy
        self.busyChanged.emit()


def main() -> int:
    config = load_config()
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Sciscitor")

    backend = Backend(config)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))
    if not engine.rootObjects():
        print(f"sciscitor: could not load {QML_FILE}", file=sys.stderr)
        return 1

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    app.aboutToQuit.connect(loop.stop)
    with loop:
        loop.run_forever()

    # Tear the QML tree down while the context property is still alive: during
    # interpreter shutdown the property turns null and Qt re-evaluates the
    # bindings that use it, which prints harmless but confusing TypeErrors.
    del engine
    return 0
