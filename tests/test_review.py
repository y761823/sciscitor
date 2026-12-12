"""The rule that decides which point the review page asks next."""

from __future__ import annotations

from sciscitor.library import Point
from sciscitor.review import pick


def point(number: int) -> Point:
    return Point(
        id=f"k-{number:04d}",
        question=f"question {number}",
        answer=f"answer {number}",
        topic="Topic",
    )


def test_an_empty_library_offers_nothing():
    assert pick(()) is None


def test_the_only_point_comes_back_rather_than_nothing():
    only = point(1)

    assert pick([only], avoid=only.id) is only


def test_an_unknown_avoidance_leaves_every_point_in_play():
    only = point(1)

    assert pick([only], avoid="k-9999") is only


def test_the_point_just_asked_is_never_asked_again():
    first, second = point(1), point(2)

    for _ in range(20):
        assert pick([first, second], avoid=first.id) is second
        assert pick([first, second], avoid=second.id) is first


def test_every_point_can_come_up_when_nothing_is_avoided():
    points = [point(number) for number in range(1, 4)]

    asked = {pick(points).id for _ in range(200)}

    assert asked == {each.id for each in points}
