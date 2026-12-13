"""When each point comes back for review.

Forgetting is steepest right after learning and flattens out with every recall,
so the gap between two reviews starts in minutes and stretches to a year. This
module holds that ladder and the two rules built on it: what a rating does to a
point's place on the ladder, and which point the page asks next. Neither rule
touches the window or the data file, so both are cheap to reason about and to
test.

A point with no stored state has never been rated. It sits at the bottom of the
ladder and falls due when it was saved, which is also what lets an older data
file work without a migration.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from .library import Point

# Seconds between two reviews, from one minute to a year. The first four rungs
# keep a point inside one sitting: the minute and hour steps are what make the
# curve visible while the reader is still at the window. The day rungs are the
# ones every scheme agrees on, doubled out to a year.
INTERVALS: tuple[int, ...] = (
    60,  # 1 minute
    600,  # 10 minutes
    3_600,  # 1 hour
    21_600,  # 6 hours
    86_400,  # 1 day
    259_200,  # 3 days
    604_800,  # 7 days
    1_296_000,  # 15 days
    2_592_000,  # 30 days
    5_184_000,  # 60 days
    10_368_000,  # 120 days
    20_736_000,  # 240 days
    31_536_000,  # 365 days
)

TOP = len(INTERVALS) - 1

# How many of the most overdue points one pick draws from. A window rather than
# the whole backlog, so what has waited longest is seen soon; ten rather than
# one, so the order is never a thing to memorize.
WINDOW = 10

# A point that is late by less than this is worth waiting for on the page.
PATIENCE = 30 * 60

# What a point saved without a usable stamp counts as, which is: long overdue.
EPOCH = datetime.fromtimestamp(0, UTC)


class Rating(StrEnum):
    """What the reader said about the answer that was just on screen."""

    REMEMBER = "remember"
    UNSURE = "unsure"
    FORGOT = "forgot"


@dataclass(frozen=True)
class ReviewState:
    """One point's place on the ladder, and when it is due again."""

    level: int
    due_at: datetime
    last_at: datetime
    reps: int


def rating_of(value: str) -> Rating | None:
    """The rating a page names, or None for a name this module does not know."""
    try:
        return Rating(value)
    except ValueError:
        return None


def level_after(level: int, rating: Rating) -> int:
    """The rung a rating moves a point to.

    Remembering climbs one, forgetting starts again from the bottom, and being
    unsure steps back one -- which is no move at all on the bottom rung, so a
    point that was never remembered comes back within the same minute.
    """
    if rating is Rating.REMEMBER:
        return min(level + 1, TOP)
    if rating is Rating.UNSURE:
        return max(level - 1, 0)
    return 0


def next_state(state: ReviewState | None, rating: Rating, now: datetime) -> ReviewState:
    """The state a rating leaves behind; a point never rated starts at the bottom."""
    level = level_after(state.level if state is not None else 0, rating)
    return ReviewState(
        level=level,
        due_at=now + timedelta(seconds=INTERVALS[level]),
        last_at=now,
        reps=(state.reps if state is not None else 0) + 1,
    )


def state_of(point: Point, states: Mapping[str, ReviewState]) -> ReviewState:
    """The stored state, or the one a point that was never rated has."""
    found = states.get(point.id)
    if found is not None:
        return found
    saved = _saved_at(point)
    return ReviewState(level=0, due_at=saved, last_at=saved, reps=0)


def due_count(points: Sequence[Point], states: Mapping[str, ReviewState], now: datetime) -> int:
    """How many points are waiting to be asked."""
    return sum(1 for point in points if state_of(point, states).due_at <= now)


def soonest(points: Sequence[Point], states: Mapping[str, ReviewState]) -> datetime | None:
    """When the first point is due, or None when the library holds nothing."""
    return min((state_of(point, states).due_at for point in points), default=None)


def following(points: Sequence[Point], states: Mapping[str, ReviewState]) -> Point | None:
    """The point that comes back soonest, whether or not it is due yet.

    This is what the page offers a reader who does not want to wait out the
    countdown: the nearest point, brought forward, rather than none at all.
    """
    if not points:
        return None
    return min(points, key=lambda point: state_of(point, states).due_at)


def choose(
    points: Sequence[Point],
    states: Mapping[str, ReviewState],
    now: datetime,
    avoid: str | None = None,
) -> Point | None:
    """The point to ask next: overdue first, drawn from the ten most overdue.

    The point named by `avoid` is left out whenever the window offers anything
    else, so the same question is not asked twice in a row; a window holding
    only that point gives it back rather than leaving the page blank.
    """
    waiting = [(state_of(point, states).due_at, point) for point in points]
    waiting = sorted((entry for entry in waiting if entry[0] <= now), key=lambda e: e[0])
    window = [point for _, point in waiting[:WINDOW]]
    others = [point for point in window if point.id != avoid]
    return random.choice(others or window) if window else None


def _saved_at(point: Point) -> datetime:
    """When a point was stored; a point carrying no usable stamp counts as overdue."""
    try:
        moment = datetime.fromisoformat(point.created_at)
    except ValueError:
        return EPOCH
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
