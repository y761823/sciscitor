"""The ladder that decides when a point comes back, and which one is next."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sciscitor.library import Point
from sciscitor.review import (
    INTERVALS,
    TOP,
    WINDOW,
    Rating,
    ReviewState,
    choose,
    due_count,
    following,
    level_after,
    next_state,
    rating_of,
    soonest,
    state_of,
)

NOW = datetime(2026, 12, 13, 9, 0, tzinfo=UTC)


def point(number: int, *, created_at: str = "") -> Point:
    return Point(
        id=f"k-{number:04d}",
        question=f"question {number}",
        answer=f"answer {number}",
        topic="Topic",
        created_at=created_at,
    )


def state(level: int, due: datetime | None = None) -> ReviewState:
    return ReviewState(level=level, due_at=due or NOW, last_at=NOW, reps=1)


def test_the_page_names_a_rating():
    assert rating_of("remember") is Rating.REMEMBER
    assert rating_of("unsure") is Rating.UNSURE
    assert rating_of("forgot") is Rating.FORGOT


def test_a_rating_this_module_does_not_know_is_refused():
    assert rating_of("easy") is None


def test_the_ladder_starts_in_minutes_and_ends_in_a_year():
    assert INTERVALS[0] == 60
    assert INTERVALS[-1] == 365 * 86_400
    assert list(INTERVALS) == sorted(set(INTERVALS))


def test_remembering_climbs_one_rung():
    assert level_after(0, Rating.REMEMBER) == 1
    assert level_after(5, Rating.REMEMBER) == 6


def test_the_top_rung_holds():
    assert level_after(TOP, Rating.REMEMBER) == TOP


def test_being_unsure_steps_back_one():
    assert level_after(7, Rating.UNSURE) == 6


def test_the_bottom_rung_holds_when_the_answer_was_unsure():
    assert level_after(0, Rating.UNSURE) == 0


def test_forgetting_starts_again_from_the_bottom():
    assert level_after(TOP, Rating.FORGOT) == 0


def test_a_first_rating_climbs_from_the_bottom_rung():
    after = next_state(None, Rating.REMEMBER, NOW)

    assert after.level == 1
    assert after.due_at == NOW + timedelta(seconds=INTERVALS[1])
    assert (after.last_at, after.reps) == (NOW, 1)


def test_every_rating_counts_as_one_more_review():
    assert next_state(state(3), Rating.UNSURE, NOW).reps == 2


def test_the_next_review_is_the_rating_time_plus_the_rung():
    after = next_state(state(4), Rating.REMEMBER, NOW)

    assert after.due_at == NOW + timedelta(seconds=INTERVALS[5])


def test_a_point_never_rated_is_due_when_it_was_saved():
    saved = "2026-12-10T08:00:00+00:00"

    found = state_of(point(1, created_at=saved), {})

    assert found.level == 0
    assert found.due_at == datetime(2026, 12, 10, 8, tzinfo=UTC)


def test_a_point_without_a_usable_stamp_counts_as_overdue():
    assert state_of(point(1), {}).due_at < NOW


def test_a_stored_state_wins_over_the_saving_time():
    kept = state(4)
    saved = "2026-12-10T08:00:00+00:00"

    assert state_of(point(1, created_at=saved), {"k-0001": kept}) is kept


def test_only_points_that_are_due_are_counted():
    points = [point(1), point(2)]
    states = {"k-0002": state(3, NOW + timedelta(hours=1))}

    assert due_count(points, states, NOW) == 1


def test_an_empty_library_has_nothing_coming():
    assert soonest((), {}) is None


def test_the_first_point_to_come_back_is_named():
    points = [point(1), point(2)]
    states = {
        "k-0001": state(2, NOW + timedelta(hours=3)),
        "k-0002": state(1, NOW + timedelta(minutes=5)),
    }

    assert soonest(points, states) == NOW + timedelta(minutes=5)


def test_the_point_nearest_to_due_is_the_one_brought_forward():
    points = [point(1), point(2)]
    states = {
        "k-0001": state(2, NOW + timedelta(hours=3)),
        "k-0002": state(1, NOW + timedelta(minutes=5)),
    }

    assert following(points, states) is points[1]


def test_an_empty_library_has_nothing_to_bring_forward():
    assert following((), {}) is None


def test_an_empty_library_offers_nothing():
    assert choose((), {}, NOW) is None


def test_a_point_that_is_not_due_yet_is_not_asked():
    states = {"k-0001": state(2, NOW + timedelta(minutes=1))}

    assert choose([point(1)], states, NOW) is None


def test_the_point_just_asked_is_left_out():
    first, second = point(1), point(2)

    for _ in range(20):
        assert choose([first, second], {}, NOW, avoid=first.id) is second
        assert choose([first, second], {}, NOW, avoid=second.id) is first


def test_a_library_holding_only_the_asked_point_gives_it_back():
    only = point(1)

    assert choose([only], {}, NOW, avoid=only.id) is only


def test_only_the_most_overdue_points_are_in_the_window():
    points = [point(number) for number in range(1, WINDOW + 6)]
    long_ago = NOW - timedelta(days=1)
    states = {
        each.id: state(1, long_ago + timedelta(seconds=index)) for index, each in enumerate(points)
    }

    asked = {choose(points, states, NOW).id for _ in range(500)}

    assert asked == {f"k-{number:04d}" for number in range(1, WINDOW + 1)}


def test_every_point_in_the_window_can_come_up():
    points = [point(number) for number in range(1, 4)]

    asked = {choose(points, {}, NOW).id for _ in range(200)}

    assert asked == {each.id for each in points}
