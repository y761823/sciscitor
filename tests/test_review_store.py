"""The review table. Nothing here imports Qt."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from sciscitor.review import TOP, ReviewState
from sciscitor.review_store import ReviewStore
from sciscitor.store import Store, StoreError

DATA_FILE = Path("data.db")
NOW = datetime(2026, 12, 13, 9, 0, tzinfo=UTC)


def state(level: int = 3, reps: int = 2) -> ReviewState:
    return ReviewState(
        level=level,
        due_at=NOW + timedelta(days=1),
        last_at=NOW,
        reps=reps,
    )


def reviews(tmp_path: Path) -> ReviewStore:
    return ReviewStore(Store(tmp_path / DATA_FILE))


def rows(tmp_path: Path) -> list[tuple]:
    """Every row as the database holds it, oldest name first."""
    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        return connection.execute(
            "SELECT point_id, level, due_at, last_at, reps FROM review ORDER BY point_id"
        ).fetchall()


def test_a_missing_file_holds_no_states(tmp_path):
    kept = reviews(tmp_path)

    assert kept.states == {}
    assert kept.error == ""
    # Reading a fresh install writes nothing: the table comes with a rating.
    assert not (tmp_path / DATA_FILE).exists()


def test_a_file_holding_no_table_holds_no_states_either(tmp_path):
    sqlite3.connect(tmp_path / DATA_FILE).close()

    assert reviews(tmp_path).states == {}


def test_a_state_is_written_with_the_first_rating(tmp_path):
    reviews(tmp_path).record("k-0001", state())

    assert rows(tmp_path) == [
        ("k-0001", 3, "2026-12-14T09:00:00+00:00", "2026-12-13T09:00:00+00:00", 2)
    ]


def test_a_stored_state_comes_back_after_a_restart(tmp_path):
    reviews(tmp_path).record("k-0001", state())

    assert reviews(tmp_path).states["k-0001"] == state()


def test_a_second_rating_replaces_the_first(tmp_path):
    kept = reviews(tmp_path)
    kept.record("k-0001", state(level=1))
    kept.record("k-0001", state(level=6))

    assert len(rows(tmp_path)) == 1
    assert kept.states["k-0001"].level == 6


def test_the_table_never_holds_more_rows_than_points(tmp_path):
    kept = reviews(tmp_path)
    kept.record("k-0001", state())
    kept.record("k-0002", state())

    assert [row[0] for row in rows(tmp_path)] == ["k-0001", "k-0002"]


def test_the_states_handed_out_cannot_change_what_is_kept(tmp_path):
    kept = reviews(tmp_path)
    kept.record("k-0001", state())

    kept.states.clear()

    assert "k-0001" in kept.states


def test_unusable_rows_are_dropped_when_reading(tmp_path):
    reviews(tmp_path).record("k-0001", state())
    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        connection.executemany(
            "INSERT INTO review (point_id, level, due_at, last_at, reps) VALUES (?, ?, ?, ?, ?)",
            [
                ("k-0002", 2, "not a moment", "2026-12-13T09:00:00+00:00", 1),
                ("k-0003", 2, "2026-12-14T09:00:00+00:00", "2026-12-13T09:00:00+00:00", 1),
            ],
        )

    assert sorted(reviews(tmp_path).states) == ["k-0001", "k-0003"]


def test_a_level_off_the_ladder_is_pulled_back_onto_it(tmp_path):
    reviews(tmp_path).record("k-0001", state())
    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        connection.execute("UPDATE review SET level = 99")

    assert reviews(tmp_path).states["k-0001"].level == TOP


def test_a_file_that_is_not_a_database_is_reported(tmp_path):
    (tmp_path / DATA_FILE).write_text("{ not sqlite", encoding="utf-8")

    kept = reviews(tmp_path)

    assert kept.states == {}
    assert "data.db" in kept.error
    with pytest.raises(StoreError, match="data.db"):
        kept.record("k-0001", state())
