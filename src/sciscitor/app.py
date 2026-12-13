"""Qt application window and the bridge between QML and the chat model."""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import qasync
from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QLibraryInfo,
    QLocale,
    QModelIndex,
    QObject,
    QStandardPaths,
    Qt,
    QTimer,
    QTranslator,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .i18n import CHOICES, FOLLOW_SYSTEM, QT_LOCALES, SOURCE_LANGUAGE, resolve_language
from .i18n.build import translation_file
from .library import Draft, Library, Point
from .llm import client, knowledge
from .llm.conversation import ASSISTANT, ERROR, USER, Conversation
from .llm.kits import Kit, KitStore, kits_from_entries
from .llm.prompts import PromptStore, is_builtin, prompts_from_entries
from .llm.usage import FRAMING_TOKENS, AnswerStats, SessionStats, Usage, token_cost
from .review import PATIENCE, choose, due_count, following, next_state, rating_of, soonest
from .review_store import ReviewStore
from .settings import SettingsStore
from .store import Store, StoreError

QML_FILE = Path(__file__).with_name("qml") / "Main.qml"


def _now() -> datetime:
    """The moment a due count or a rating is taken at."""
    return datetime.now(UTC)


class Language(QObject):
    """The language the window speaks, exposed to QML as `language`.

    The saved choice is applied before the window loads, so the first frame is
    already in the right language, and it changes only when the Common page
    applies a new one -- Cancel in the settings window leaves the language
    alone, like every other field. `changed` is what asks the engine to read
    every qsTr() again; the window connects it, so nothing here holds on to the
    engine and the window can be torn down without this object outliving it.
    """

    changed = Signal()

    def __init__(
        self,
        app: QGuiApplication,
        settings: SettingsStore,
        cache: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._settings = settings
        self._translators: list[QTranslator] = []
        # Where a .qm that is not shipped is compiled to, so a start never has to
        # write next to the sources.
        self._cache = cache or Path(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation),
            "i18n",
        )
        self._install(self._current())

    @Property("QStringList", constant=True)
    def choices(self) -> list[str]:
        """Every option the Common page offers, in the order it shows them."""
        return list(CHOICES)

    @Property(str, notify=changed)
    def choice(self) -> str:
        """The saved choice; following the system while none was ever made."""
        return self._settings.language or FOLLOW_SYSTEM

    def _current(self) -> str:
        """The language in effect now, for the system as it stands today."""
        return self._settings.language_code(QLocale.system().uiLanguages())

    @Slot(str, result=str)
    def applyChoice(self, choice: str) -> str:
        """Store and show one choice; an empty string means it was applied."""
        try:
            self._settings.set_language(choice)
        except (OSError, ValueError) as exc:
            return str(exc)
        self._install(resolve_language(choice, QLocale.system().uiLanguages()))
        self.changed.emit()
        return ""

    def _install(self, language: str) -> None:
        """Put one language's translations in place, or none for the source one."""
        for translator in self._translators:
            self._app.removeTranslator(translator)
        self._translators = []
        if language == SOURCE_LANGUAGE:
            return

        # Qt's own strings -- the standard buttons of a dialog, the menus of
        # its controls -- come from the translations that ship beside PySide6.
        # They go in first, so this project's files win where both speak.
        qt = QTranslator(self)
        directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if qt.load(QLocale(QT_LOCALES.get(language, language)), "qtbase", "_", directory):
            self._app.installTranslator(qt)
            self._translators.append(qt)

        path = translation_file(language, self._cache)
        if path is None:
            return
        translator = QTranslator(self)
        if translator.load(str(path)):
            self._app.installTranslator(translator)
            self._translators.append(translator)


class Backend(QAbstractListModel):
    """Exposed to QML as `backend`.

    The rows are the transcript, with `role` and `text` carrying what one
    message looks like, and `reasoning` the thinking shown above an answer
    while it streams. Appending always goes through beginInsertRows so the
    view stays in step with the conversation, and a streaming answer is just a
    row that grows while the chunks arrive.

    The extract page is served from the same object: `drafts` holds the points
    the last extraction produced and are still unsaved, and every message the
    page shows comes back through `extractNotice` so a failed request can
    report itself without QML polling. `prompts` is the list the page's prompt
    choice reads, one of which is active.
    """

    busyChanged = Signal()
    streamingRowChanged = Signal()
    statsChanged = Signal()
    kitChanged = Signal()
    promptsChanged = Signal()
    extractChanged = Signal()
    draftsChanged = Signal()
    reviewChanged = Signal()

    RoleRole = Qt.ItemDataRole.UserRole + 1
    TextRole = Qt.ItemDataRole.UserRole + 2
    StatsRole = Qt.ItemDataRole.UserRole + 3
    ReasoningRole = Qt.ItemDataRole.UserRole + 4

    def __init__(
        self,
        store: KitStore,
        prompt_store: PromptStore,
        library: Library,
        review_store: ReviewStore,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._library = library
        self._review = review_store
        self._kit = store.active
        self._prompt_store = prompt_store
        self._prompt = prompt_store.active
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

        # Points waiting to be saved, and the state of the request that made
        # them. A structured reply arrives whole, so only the wait is shown.
        self._drafts: list[Draft] = []
        self._extract_task: asyncio.Task[None] | None = None
        self._extract_busy = False
        self._extract_started: float | None = None
        self._extract_notice = ""
        self._extract_failed = False

        # The review page: where every point stands on the ladder, the point
        # on screen, whether its answer is open, and whether Start has been
        # pressed. The gap the last rating produced is kept as a number of
        # seconds, so its wording follows the language the window speaks now
        # rather than the one it was rated in.
        self._review_point: Point | None = None
        self._review_started = False
        self._review_revealed = False
        self._review_gap: float | None = None
        self._review_notice = ""

        # Keeps the elapsed time ticking while the endpoint is still silent.
        self._ticker = QTimer(self)
        self._ticker.setInterval(200)
        self._ticker.timeout.connect(self._tick)

        # Counts down to a point that is due soon, and checks on a distant one
        # once a minute; it stops whenever the page has something to show.
        self._review_ticker = QTimer(self)
        self._review_ticker.setInterval(1000)
        self._review_ticker.timeout.connect(self._review_tick)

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

    @Property("QStringList", notify=promptsChanged)
    def promptNames(self) -> list[str]:
        """Names offered by the extract page's prompt choice."""
        return [prompt.name for prompt in self._prompt_store.prompts]

    @Property(int, notify=promptsChanged)
    def activePromptIndex(self) -> int:
        """Row of the prompt the next extraction uses."""
        for index, prompt in enumerate(self._prompt_store.prompts):
            if prompt.name == self._prompt.name:
                return index
        return 0

    @Property("QVariantList", notify=promptsChanged)
    def prompts(self) -> list[dict[str, object]]:
        """Every prompt as the settings page reads it."""
        return [
            {
                "name": prompt.name,
                "instructions": prompt.instructions,
                "builtin": is_builtin(prompt),
            }
            for prompt in self._prompt_store.prompts
        ]

    @Property("QVariantMap", constant=True)
    def promptTemplate(self) -> dict[str, object]:
        """Fields a prompt starts from when the reader adds one."""
        return {"name": "New prompt", "instructions": "", "builtin": False}

    @Property(bool, notify=extractChanged)
    def extractBusy(self) -> bool:
        """Whether a text is being split into points right now."""
        return self._extract_busy

    @Property(str, notify=extractChanged)
    def extractStatus(self) -> str:
        """How long the running extraction has been waiting, empty when idle."""
        if not self._extract_busy or self._extract_started is None:
            return ""
        elapsed = time.perf_counter() - self._extract_started
        return self.tr("Working\u2026 {seconds:.1f}s").format(seconds=elapsed)

    @Property(str, notify=extractChanged)
    def extractNotice(self) -> str:
        """What the last extraction or save said, shown under the buttons."""
        return self._extract_notice

    @Property(bool, notify=extractChanged)
    def extractFailed(self) -> bool:
        """Whether that notice is a problem rather than a result."""
        return self._extract_failed

    @Property("QVariantList", notify=draftsChanged)
    def drafts(self) -> list[dict[str, str]]:
        """Points of the last extraction, as rows the page can drop."""
        return [
            {"question": draft.question, "answer": draft.answer, "source": draft.source}
            for draft in self._drafts
        ]

    @Property(int, notify=extractChanged)
    def libraryCount(self) -> int:
        """How many points are stored, so a save is seen to have happened."""
        return self._library.count()

    @Property(str, constant=True)
    def dataError(self) -> str:
        """Why the data file could not be opened, empty when it did.

        An unreadable file leaves both the library and the prompts behind for
        the whole session, so this never changes from one value to another: the
        pages read it once and a start is what retries.
        """
        return self._library.error

    @Property(bool, notify=reviewChanged)
    def reviewReady(self) -> bool:
        """Whether the library holds a point to start from."""
        return self._library.count() > 0

    @Property(int, notify=reviewChanged)
    def reviewDue(self) -> int:
        """How many points are waiting; the page puts the words around it."""
        return due_count(self._library.points, self._review.states, _now())

    @Property(bool, notify=reviewChanged)
    def reviewStarted(self) -> bool:
        """Whether Start was pressed; the page offers nothing before that."""
        return self._review_started

    @Property(bool, notify=reviewChanged)
    def reviewRevealed(self) -> bool:
        """Whether the answer stands under the question right now."""
        return self._review_revealed

    @Property(bool, notify=reviewChanged)
    def reviewWaiting(self) -> bool:
        """Whether a round is running and nothing is due to be asked."""
        return self._review_started and self._review_point is None

    @Property(str, notify=reviewChanged)
    def reviewCountdown(self) -> str:
        """Seconds left to the next point, counting only when it is near."""
        left = self._wait_left()
        if left is None or left > PATIENCE:
            return ""
        seconds = max(round(left), 0)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    @Property(str, notify=reviewChanged)
    def reviewNextDue(self) -> str:
        """How far off the next point is, when it is too far to count down."""
        left = self._wait_left()
        if left is None or left <= PATIENCE:
            return ""
        return self._gap_text(left)

    @Property(str, notify=reviewChanged)
    def reviewFeedback(self) -> str:
        """What the last rating did to its point, empty before the first one."""
        if self._review_gap is None:
            return ""
        return self.tr("Next in {gap}").format(gap=self._gap_text(self._review_gap))

    @Property(str, notify=reviewChanged)
    def reviewNotice(self) -> str:
        """Why the last rating could not be kept, empty when it was."""
        return self._review_notice

    @Property(str, notify=reviewChanged)
    def reviewQuestion(self) -> str:
        """The point being asked, empty until Start."""
        return self._review_point.question if self._review_point is not None else ""

    @Property(str, notify=reviewChanged)
    def reviewAnswer(self) -> str:
        """Its answer, which the page keeps out of sight until asked."""
        return self._review_point.answer if self._review_point is not None else ""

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
            return self.tr("Could not save the kits file: {error}").format(error=exc)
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
            return self.tr("Could not save the kits file: {error}").format(error=exc)
        self._adopt_kit()
        return ""

    @Slot()
    def stop(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()

    @Slot(str, result=str)
    def selectPrompt(self, name: str) -> str:
        """Switch the prompt the next extraction uses; empty string means done."""
        try:
            self._prompt = self._prompt_store.select(name)
        except StoreError as exc:
            return self.tr("Could not save the prompts: {error}").format(error=exc)
        self.promptsChanged.emit()
        return ""

    @Slot("QVariantList", result=str)
    def savePrompts(self, entries: list) -> str:
        """Store the list edited in the settings page; an empty string means saved.

        Editing the list never switches what the next extraction uses: the
        active prompt moves only when its own row was removed.
        """
        try:
            self._prompt = self._prompt_store.replace_all(prompts_from_entries(entries))
        except ValueError as exc:
            return str(exc)
        except StoreError as exc:
            return self.tr("Could not save the prompts: {error}").format(error=exc)
        self.promptsChanged.emit()
        return ""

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

    @Slot(str)
    def extract(self, text: str) -> None:
        """Split one pasted text into points, on the active kit's endpoint.

        The kit and the prompt are taken here, so switching either while the
        request runs changes the next one and leaves this alone. A text too
        large for the window is refused before a token is spent.
        """
        body = text.strip()
        if self._extract_busy or not body:
            return
        prompt = self._prompt
        try:
            knowledge.check_length(body, self._kit, prompt.instructions)
        except knowledge.InputTooLong as exc:
            self._set_extract_notice(
                self.tr(
                    "The text is about {needed:,} tokens, and {kit} allows {budget:,} "
                    "of its {window:,}-token context window. Shorten the text, or pick "
                    "a kit with a larger window."
                ).format(
                    needed=exc.needed,
                    kit=exc.kit,
                    budget=exc.budget,
                    window=exc.window,
                ),
                failed=True,
            )
            return

        self._drafts = []
        self.draftsChanged.emit()
        self._set_extract_notice("")
        self._extract_started = time.perf_counter()
        self._set_extract_busy(True)
        self._extract_task = asyncio.create_task(
            self._run_extract(self._kit, prompt.instructions, body)
        )
        self._extract_task.add_done_callback(self._report_extract_failure)

    @Slot()
    def stopExtract(self) -> None:
        if self._extract_task is not None and not self._extract_task.done():
            self._extract_task.cancel()

    @Slot(int)
    def dropDraft(self, row: int) -> None:
        """Forget one point of the last extraction, before it is saved."""
        if not 0 <= row < len(self._drafts):
            return
        del self._drafts[row]
        self.draftsChanged.emit()

    @Slot(str)
    def saveDrafts(self, topic: str) -> None:
        """Append the kept points to the library; the notice counts them."""
        title = topic.strip()
        if not self._drafts:
            self._set_extract_notice(self.tr("There is nothing to save."), failed=True)
            return
        if not title:
            self._set_extract_notice(self.tr("Name the topic before saving."), failed=True)
            return
        # A library that could not be opened says so here as well, rather than
        # only in the pages, so the points stay in sight while it is read.
        reason = self._library.error
        if reason:
            self._set_extract_notice(
                self.tr("Could not save to the library: {error}").format(error=reason),
                failed=True,
            )
            return
        try:
            added, skipped = self._library.add(self._drafts, title)
        except StoreError as exc:
            self._set_extract_notice(
                self.tr("Could not save to the library: {error}").format(error=exc),
                failed=True,
            )
            return

        self._drafts = []
        self.draftsChanged.emit()
        # Both counts go through Qt's plurals, so English gets its two forms
        # and the languages that have none read the same either way.
        parts = [self.tr("Saved %n point(s).", "", added)]
        if skipped:
            parts.append(self.tr("Skipped %n already stored.", "", skipped))
        self._set_extract_notice(" ".join(parts))
        # A save may be the first point the review page has ever had, or one it
        # is already waiting for: either way the page re-reads what is due.
        if self.reviewWaiting:
            self._show_review(self._due_point())
        else:
            self.reviewChanged.emit()

    @Slot()
    def startReview(self) -> None:
        """Put the first point on screen, under the page's own Start button."""
        if self._review_started or not self.reviewReady:
            return
        self._review_started = True
        self._show_review(self._due_point())

    @Slot()
    def revealReview(self) -> None:
        """Put the answer in place of the button that asked for it.

        One way: the answer stays until the next point replaces it.
        """
        if self._review_point is None or self._review_revealed:
            return
        self._review_revealed = True
        self.reviewChanged.emit()

    @Slot(str)
    def rateReview(self, rating: str) -> None:
        """Keep what the reader said, then ask whatever the ladder offers next.

        Remembering climbs one rung, being unsure steps back one and forgetting
        starts again from the bottom, so the rating decides both how soon the
        point returns and what the page asks after it. A rating that could not
        be written leaves the point on screen rather than pretending to have
        been kept.
        """
        point = self._review_point
        chosen = rating_of(rating) if point is not None else None
        if point is None or chosen is None:
            return
        now = _now()
        state = next_state(self._review.states.get(point.id), chosen, now)
        try:
            self._review.record(point.id, state)
        except StoreError as exc:
            self._review_gap = None
            self._review_notice = self.tr("Could not save the rating: {error}").format(error=exc)
            self.reviewChanged.emit()
            return
        self._review_notice = ""
        self._review_gap = (state.due_at - now).total_seconds()
        self._show_review(self._due_point(avoid=point.id))

    @Slot()
    def takeReviewNow(self) -> None:
        """Ask the point nearest to due without waiting out the countdown.

        The reader asked for it, so it comes forward early and is rated like
        any other point: an early review is a review, not a peek.
        """
        if not self.reviewWaiting:
            return
        # Nothing was rated here, so the line about the last rating would only
        # speak about a point that is no longer the one on screen.
        self._review_gap = None
        self._show_review(following(self._library.points, self._review.states))

    # --- internals -----------------------------------------------------

    async def _run(self, kit: Kit) -> None:
        try:
            await client.stream_answer(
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
        if self._busy:
            self._refresh_reply_stats()
            self.statsChanged.emit()
        if self._extract_busy:
            self.extractChanged.emit()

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

    def _show_review(self, point: Point | None) -> None:
        """Put a point on screen, or wait for the next one to come due."""
        self._review_point = point
        self._review_revealed = False
        self._update_review_ticker()
        self.reviewChanged.emit()

    def _due_point(self, avoid: str | None = None) -> Point | None:
        """What the ladder offers now, or None when nothing is due."""
        return choose(self._library.points, self._review.states, _now(), avoid)

    def _review_tick(self) -> None:
        """Ask the point that has just come due, or move the countdown on."""
        point = self._due_point()
        if point is not None:
            # Nobody rated a point here, so the line about the last rating
            # would describe a point that is no longer on screen.
            self._review_gap = None
            self._show_review(point)
            return
        # The wait may have crossed from hours to minutes since the last beat;
        # reset the interval so the countdown ticks in seconds once it is near.
        self._update_review_ticker()
        self.reviewChanged.emit()

    def _wait_left(self) -> float | None:
        """Seconds until the next point, None when the page is not waiting."""
        if not self.reviewWaiting:
            return None
        upcoming = soonest(self._library.points, self._review.states)
        if upcoming is None:
            return None
        return (upcoming - _now()).total_seconds()

    def _update_review_ticker(self) -> None:
        """Count down to a near point, and check on a distant one now and then.

        A point six hours away is not something to count seconds to, but the
        page must not go on saying "in about six hours" once it has passed
        either, so the same timer keeps a slow beat until it comes close.
        """
        left = self._wait_left()
        if left is None:
            self._review_ticker.stop()
            return
        self._review_ticker.setInterval(1000 if left <= PATIENCE else 60_000)
        self._review_ticker.start()

    def _gap_text(self, seconds: float) -> str:
        """One gap between two reviews, in the largest unit that stays whole."""
        if seconds < 3_600:
            return self.tr("%n minute(s)", "", max(round(seconds / 60), 1))
        if seconds < 86_400:
            return self.tr("%n hour(s)", "", round(seconds / 3_600))
        return self.tr("%n day(s)", "", round(seconds / 86_400))

    def _adopt_kit(self) -> None:
        """Announce a new active kit: the switch, the model and the totals move."""
        self.kitChanged.emit()
        self.statsChanged.emit()

    def _set_busy(self, busy: bool) -> None:
        if self._busy == busy:
            return
        self._busy = busy
        self._update_ticker()
        self.busyChanged.emit()

    async def _run_extract(self, kit: Kit, instructions: str, text: str) -> None:
        """Ask for the points whole, then hold them until they are saved.

        Every way out of here says something: a request that ends with no word
        in the window is indistinguishable from a request that never ran.
        """
        try:
            result = await client.structured_reply(kit, instructions, text, knowledge.Extraction)
            # Reading the reply is part of the same attempt, so a shape this
            # code cannot read is reported like any other failure.
            drafts = knowledge.drafts(result)
        except asyncio.CancelledError:
            # Nothing arrived, so there is nothing to keep, but the reader is
            # owed the reason the button went back to Extract.
            self._set_extract_notice(self.tr("Extraction stopped."))
            raise
        except Exception as exc:  # shown verbatim in the window
            self._set_extract_notice(str(exc) or type(exc).__name__, failed=True)
        else:
            self._drafts = drafts
            self.draftsChanged.emit()
            if self._drafts:
                self._set_extract_notice(
                    self.tr("%n point(s) ready to save.", "", len(self._drafts))
                )
            else:
                self._set_extract_notice(
                    self.tr("The model found no knowledge points."), failed=True
                )
        finally:
            self._extract_started = None
            self._set_extract_busy(False)
            self.extractChanged.emit()

    def _report_extract_failure(self, task: asyncio.Task[None]) -> None:
        """Last net: an extraction that died unreported still says so.

        Anything raised outside the handler above -- while tidying up, say --
        would otherwise finish with the button flipping back in silence.
        """
        if task.cancelled():
            return
        error = task.exception()
        if error is not None:
            self._set_extract_notice(f"{type(error).__name__}: {error}", failed=True)

    def _set_extract_busy(self, busy: bool) -> None:
        if self._extract_busy == busy:
            return
        self._extract_busy = busy
        self._update_ticker()
        self.extractChanged.emit()

    def _set_extract_notice(self, notice: str, *, failed: bool = False) -> None:
        self._extract_notice = notice
        self._extract_failed = failed
        self.extractChanged.emit()

    def _update_ticker(self) -> None:
        """The one timer serves both waits, and stops when neither is running."""
        if self._busy or self._extract_busy:
            self._ticker.start()
        else:
            self._ticker.stop()


def kits_path() -> Path:
    """Where the kits live: the per-user config directory of the app."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    return Path(base, "kits.json")


def data_path() -> Path:
    """Where the knowledge points and the reader's prompts live, beside the kits."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    return Path(base, "data.db")


def settings_path() -> Path:
    """Where the reader's own choices live, beside the kits and the prompts."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    return Path(base, "settings.ini")


def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Sciscitor")

    database = Store(data_path())
    library = Library(database)
    prompts = PromptStore(database)
    reviews = ReviewStore(database)
    backend = Backend(KitStore(kits_path()), prompts, library, reviews)
    engine = QQmlApplicationEngine()
    # The language is installed before anything loads, so no frame is drawn in
    # a language the reader did not ask for. The engine connects to the language
    # rather than the other way round: it then owns the connection and nothing
    # keeps it from being torn down below.
    language = Language(app, SettingsStore(settings_path()))
    language.changed.connect(engine.retranslate)
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("language", language)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))
    if not engine.rootObjects():
        print(f"sciscitor: could not load {QML_FILE}", file=sys.stderr)
        return 1

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    app.aboutToQuit.connect(loop.stop)
    # The data file is closed on the way out, so nothing is left holding it
    # open after the window goes.
    app.aboutToQuit.connect(database.close)
    with loop:
        loop.run_forever()

    # Tear the QML tree down while the context property is still alive: during
    # interpreter shutdown the property turns null and Qt re-evaluates the
    # bindings that use it, which prints harmless but confusing TypeErrors.
    del engine
    return 0
