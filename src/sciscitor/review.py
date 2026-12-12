"""Which point the review page asks next.

The one rule the page has, kept away from the window so it can be reasoned
about -- and tested -- without one.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from .library import Point


def pick(points: Sequence[Point], avoid: str | None = None) -> Point | None:
    """A random point, never the one with the id `avoid`.

    A library holding only that point cannot honour the request, so the point
    comes back rather than the page going blank.
    """
    if not points:
        return None
    others = [point for point in points if point.id != avoid]
    return random.choice(others or list(points))
