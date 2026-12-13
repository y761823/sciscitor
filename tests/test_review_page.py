"""The review page as the window drives it: Start, a rating, and the wait.

Qt runs off-screen, so what is asserted is the bridge rather than the drawing:
what reaches the data file after a rating, and what the page is told to show.
"""

from __future__ import annotations

import os
import re
from datetime import UTC, datetime, timedelta

import pytest
from PySide6.QtGui import QGuiApplication

import sciscitor.app as app_module
from sciscitor.app import Backend
from sciscitor.library import Draft, Library
from sciscitor.llm.kits import KitStore
from sciscitor.llm.prompts import PromptStore
from sciscitor.review import ReviewState
from sciscitor.review_store import ReviewStore
from sciscitor.store import Store

COUNTDOWN = re.compile(r"^\d\d:\d\d$")


@pytest.fixture(scope="module", autouse=True)
def application():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def page(tmp_path):
    """A page holding two saved points, with nothing rated yet."""
    database = Store(tmp_path / "data.db")
    library = Library(database)
    library.add(
        [Draft("question one", "answer one"), Draft("question two", "answer two")],
        "Topic",
    )
    backend = Backend(
        KitStore(tmp_path / "kits.json"),
        PromptStore(database),
        library,
        ReviewStore(database),
    )
    backend.startReview()
    return backend


def test_start_puts_a_question_on_screen_with_its_answer_folded(page):
    assert page.reviewStarted is True
    assert page.reviewRevealed is False
    assert page.reviewQuestion in {"question one", "question two"}
    assert page.reviewWaiting is False


def test_both_points_are_due_before_anything_was_rated(page):
    assert page.reviewDue == 2


def test_remembering_climbs_and_moves_the_point_out_of_sight(page):
    page.revealReview()
    rated = page.reviewQuestion

    page.rateReview("remember")

    assert page.reviewFeedback == "Next in 10 minute(s)"
    assert page.reviewQuestion != rated
    assert page.reviewDue == 1


def test_forgetting_keeps_the_point_due_in_a_minute(page):
    page.revealReview()

    page.rateReview("forgot")

    assert page.reviewFeedback == "Next in 1 minute(s)"


def test_the_page_waits_with_a_countdown_when_nothing_is_due(page, tmp_path):
    for _ in range(2):
        page.revealReview()
        page.rateReview("remember")

    assert page.reviewWaiting is True
    assert page.reviewQuestion == ""
    assert COUNTDOWN.match(page.reviewCountdown)


def test_taking_one_now_brings_the_next_point_forward(page):
    for _ in range(2):
        page.revealReview()
        page.rateReview("forgot")

    assert page.reviewWaiting is True

    page.takeReviewNow()

    assert page.reviewWaiting is False
    assert page.reviewQuestion in {"question one", "question two"}
    # No rating was given here, so there is no gap to report.
    assert page.reviewFeedback == ""


def test_an_unknown_rating_changes_nothing(page):
    page.revealReview()
    rated = page.reviewQuestion

    page.rateReview("easy")

    assert page.reviewQuestion == rated
    assert page.reviewFeedback == ""


def test_a_rating_survives_a_restart(tmp_path):
    database = Store(tmp_path / "data.db")
    library = Library(database)
    library.add([Draft("question one", "answer one")], "Topic")
    reviews = ReviewStore(database)
    backend = Backend(KitStore(tmp_path / "kits.json"), PromptStore(database), library, reviews)
    backend.startReview()
    backend.revealReview()
    backend.rateReview("remember")

    kept = ReviewStore(Store(tmp_path / "data.db")).states

    assert kept[library.points[0].id].level == 1


def test_the_wait_speeds_up_as_a_point_comes_close(page, monkeypatch):
    now = datetime.now(UTC)
    due = now + timedelta(hours=2)
    for point in page._library.points:
        page._review._states[point.id] = ReviewState(level=5, due_at=due, last_at=now, reps=2)
    page._review_started = True
    page._review_point = None
    page._update_review_ticker()
    assert page._review_ticker.interval() == 60_000

    monkeypatch.setattr(app_module, "_now", lambda: due - timedelta(minutes=10))
    page._review_tick()

    assert page._review_ticker.interval() == 1_000


def test_an_automatic_question_drops_the_last_rating_line(page, monkeypatch):
    now = datetime.now(UTC)
    due = now + timedelta(seconds=1)
    for point in page._library.points:
        page._review._states[point.id] = ReviewState(level=5, due_at=due, last_at=now, reps=2)
    page._review_started = True
    page._review_point = None
    page._review_gap = 600
    monkeypatch.setattr(app_module, "_now", lambda: due + timedelta(seconds=1))

    page._review_tick()

    assert page.reviewQuestion
    assert page.reviewFeedback == ""
