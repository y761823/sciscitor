"""Qt application window and the bridge between QML and the chat model."""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import qasync
from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    QObject,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from . import llm
from .conversation import ASSISTANT, ERROR, USER, Conversation
from .kits import Kit, KitStore, kits_from_entries
from .usage import FRAMING_TOKENS, AnswerStats, SessionStats, Usage, token_cost

QML_FILE = Path(__file__).with_name("Main.qml")


class Backend(QAbstractListModel):
    """Exposed to QML as `backend`.

    The rows are the transcript, with `role` and `text` carrying what one
    message looks like, and `reasoning` the thinking shown above an answer
    while it streams. Appending always goes through beginInsertRows so the
    view stays in step with the conversation, and a streaming answer is just a
    row that grows while the chunks arrive.
    """

    busyChanged = Signal()
    streamingRowChanged = Signal()
    statsChanged = Signal()
    kitChanged = Signal()

    RoleRole = Qt.ItemDataRole.UserRole + 1
    TextRole = Qt.ItemDataRole.UserRole + 2
    StatsRole = Qt.ItemDataRole.UserRole + 3
    ReasoningRole = Qt.ItemDataRole.UserRole + 4

    def __init__(self, store: KitStore, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._kit = store.active
        self._conversation = Conversation()
        self._task: asyncio.Task[str] | None = None
        self._reply_row = -1
        self._busy = False

        # Cost of the running or last answer. The estimates from usage.py hold
        # until the endpoint reports real counts, which then take over.
        self._usage = Usage()
        self._prompt_cost = 0.0
        self._output_cost = 0.0
        self._started: float | None = None

        # Keeps the elapsed time ticking while the endpoint is still silent.
        self._ticker = QTimer(self)
        self._ticker.setInterval(200)
        self._ticker.timeout.connect(self._tick)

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
        if role == self.StatsRole:
            return message.stats.summary() if message.stats else ""
        if role == self.ReasoningRole:
            return message.reasoning
        return None

    def roleNames(self) -> dict[int, bytes]:
        return {
            self.RoleRole: b"role",
            self.TextRole: b"text",
            self.StatsRole: b"stats",
            self.ReasoningRole: b"reasoning",
        }

    # --- properties ----------------------------------------------------

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(int, notify=streamingRowChanged)
    def streamingRow(self) -> int:
        """Row receiving chunks right now, or -1 when nothing is running."""
        return self._reply_row

    @Property(str, notify=statsChanged)
    def totals(self) -> str:
        """Totals under the transcript, empty before the first answer."""
        elapsed = 0.0
        output = 0
        context = 0
        seen = False
        for row in range(len(self._conversation)):
            stats = self._conversation[row].stats
            if stats is None:
                continue
            seen = True
            elapsed += stats.elapsed
            output += stats.output_tokens
            # The last answer is the one whose prompt covered the whole chat.
            context = stats.prompt_tokens + stats.output_tokens
        if not seen:
            return ""
        return SessionStats(
            elapsed=elapsed,
            output_tokens=output,
            context_tokens=context,
            context_window=self._kit.context_window,
        ).summary()

    @Property("QStringList", notify=kitChanged)
    def kitNames(self) -> list[str]:
        """Names offered by the Kit menu."""
        return [kit.name for kit in self._store.kits]

    @Property(str, notify=kitChanged)
    def activeKit(self) -> str:
        """Name of the kit every request uses."""
        return self._kit.name

    @Property(int, notify=kitChanged)
    def activeKitIndex(self) -> int:
        for index, kit in enumerate(self._store.kits):
            if kit.name == self._kit.name:
                return index
        return 0

    @Property(str, notify=kitChanged)
    def activeModel(self) -> str:
        """Model of the active kit, shown beside the switch."""
        return self._kit.model

    @Property("QVariantList", notify=kitChanged)
    def kits(self) -> list[dict[str, object]]:
        """Every kit as the settings dialog reads it."""
        return [
            {
                "name": kit.name,
                "baseUrl": kit.base_url,
                "apiKey": kit.api_key,
                "model": kit.model,
                "contextWindow": kit.context_window,
            }
            for kit in self._store.kits
        ]

    @Property("QVariantMap", constant=True)
    def kitTemplate(self) -> dict[str, object]:
        """Fields a kit starts from when the reader adds one."""
        blank = Kit("")
        return {
            "name": "New kit",
            "baseUrl": blank.base_url,
            "apiKey": blank.api_key,
            "model": blank.model,
            "contextWindow": blank.context_window,
        }

    # --- slots ---------------------------------------------------------

    @Slot(str)
    def request(self, prompt: str) -> None:
        """Append the question, reserve its answer row, then start streaming.

        The active kit is taken here, so switching kits while an answer streams
        changes the endpoint of the next request and leaves this one alone.
        """
        text = prompt.strip()
        if self._busy or not text:
            return

        self._append_row(USER, text)
        self._reply_row = self._append_row(ASSISTANT)
        self.streamingRowChanged.emit()
        self._start_stats()
        self._set_busy(True)
        self._task = asyncio.create_task(self._run(self._kit))

    @Slot(str, result=str)
    def selectKit(self, name: str) -> str:
        """Switch the kit the next request uses; an empty string means done."""
        try:
            self._kit = self._store.select(name)
        except OSError as exc:
            return f"Could not save the kits file: {exc}"
        self._adopt_kit()
        return ""

    @Slot("QVariantList", str, result=str)
    def saveKits(self, entries: list, active: str) -> str:
        """Store the list edited in the dialog; an empty string means saved."""
        try:
            kits, chosen = kits_from_entries(entries, active)
            self._kit = self._store.replace_all(kits, chosen)
        except ValueError as exc:
            return str(exc)
        except OSError as exc:
            return f"Could not save the kits file: {exc}"
        self._adopt_kit()
        return ""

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
        self._started = None
        self.statsChanged.emit()

    # --- internals -----------------------------------------------------

    async def _run(self, kit: Kit) -> None:
        try:
            await llm.stream_answer(
                kit,
                self._conversation.history(),
                self._collect,
                on_reasoning=self._collect_reasoning,
                usage=self._usage,
            )
        except asyncio.CancelledError:
            # Whatever arrived before the stop stays as a real message.
            raise
        except Exception as exc:  # shown verbatim in the window
            self._append_row(ERROR, str(exc) or type(exc).__name__)
        finally:
            # Freeze the final numbers on the reply row before the row can go.
            self._refresh_reply_stats()
            self._drop_blank_reply()
            self._reply_row = -1
            self.streamingRowChanged.emit()
            self._set_busy(False)
            self.statsChanged.emit()

    def _collect(self, piece: str) -> None:
        self._output_cost += token_cost(piece)
        row = self._reply_row
        if not self._conversation.append_text(row, piece):
            return  # the row was cleared away by newChat
        self._refresh_reply_stats()
        index = self.index(row, 0)
        self.dataChanged.emit(index, index, [self.TextRole])
        self.statsChanged.emit()

    def _collect_reasoning(self, piece: str) -> None:
        """Grow the thinking above the answer, which is billed like output."""
        self._output_cost += token_cost(piece)
        row = self._reply_row
        if not self._conversation.append_reasoning(row, piece):
            return
        self._refresh_reply_stats()
        index = self.index(row, 0)
        self.dataChanged.emit(index, index, [self.ReasoningRole])
        self.statsChanged.emit()

    def _start_stats(self) -> None:
        """Attach a live cost record to the reply row, prompt estimated up front."""
        history = self._conversation.history()
        self._usage = Usage()
        self._prompt_cost = sum(token_cost(str(message.text)) for message in history)
        self._prompt_cost += FRAMING_TOKENS * len(history)
        self._output_cost = 0.0
        self._started = time.perf_counter()
        self._conversation[self._reply_row].stats = AnswerStats(
            prompt_tokens=round(self._prompt_cost),
            output_tokens=0,
            elapsed=0.0,
        )
        self._refresh_reply_stats()
        self.statsChanged.emit()

    def _refresh_reply_stats(self) -> None:
        """Copy the running numbers onto the reply row and repaint its line."""
        row = self._reply_row
        if not 0 <= row < len(self._conversation):
            return
        stats = self._conversation[row].stats
        if stats is None:
            return
        if self._started is not None:
            stats.elapsed = time.perf_counter() - self._started
        stats.prompt_tokens = self._usage.input_tokens or round(self._prompt_cost)
        stats.output_tokens = self._usage.output_tokens or round(self._output_cost)
        index = self.index(row, 0)
        self.dataChanged.emit(index, index, [self.StatsRole])

    def _tick(self) -> None:
        self._refresh_reply_stats()
        self.statsChanged.emit()

    def _append_row(self, role: str, text: str = "") -> int:
        """Announce the row, then let the conversation create it."""
        row = len(self._conversation)
        self.beginInsertRows(QModelIndex(), row, row)
        self._conversation.append(role, text)
        self.endInsertRows()
        return row

    def _drop_blank_reply(self) -> None:
        """A reply that received nothing worth looking at is dropped."""
        row = self._reply_row
        if not 0 <= row < len(self._conversation):
            return
        message = self._conversation[row]
        if message.text or message.reasoning:
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        self._conversation.remove(row)
        self.endRemoveRows()

    def _adopt_kit(self) -> None:
        """Announce a new active kit: the switch, the model and the totals move."""
        self.kitChanged.emit()
        self.statsChanged.emit()

    def _set_busy(self, busy: bool) -> None:
        if self._busy == busy:
            return
        self._busy = busy
        if busy:
            self._ticker.start()
        else:
            self._ticker.stop()
        self.busyChanged.emit()


def kits_path() -> Path:
    """Where the kits live: the per-user config directory of the app."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    return Path(base, "kits.json")


def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Sciscitor")

    backend = Backend(KitStore(kits_path()))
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
