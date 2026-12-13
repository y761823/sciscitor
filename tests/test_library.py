"""Library table tests. Nothing here imports Qt."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from sciscitor.library import Draft, Library, normalize
from sciscitor.store import Store, StoreError

LIBRARY_FILE = Path("data.db")


def library(tmp_path: Path) -> Library:
    return Library(Store(tmp_path / LIBRARY_FILE))


def rows(tmp_path: Path) -> list[tuple]:
    """Every row as the database holds it, oldest first."""
    with sqlite3.connect(tmp_path / LIBRARY_FILE) as connection:
        return connection.execute(
            "SELECT id, question, answer, topic, source, created_at, normalized"
            " FROM knowledge_point ORDER BY rowid"
        ).fetchall()


def store(tmp_path: Path, entries: list[tuple[str, str, str, str, str, str]]) -> None:
    """Write rows behind the library's back, as another writer would."""
    with sqlite3.connect(tmp_path / LIBRARY_FILE) as connection:
        connection.executemany(
            "INSERT INTO knowledge_point (id, question, answer, topic, source,"
            " created_at, normalized) VALUES (?, ?, ?, ?, '', '', ?)",
            entries,
        )


def test_a_missing_file_holds_no_points(tmp_path):
    points = library(tmp_path)

    assert points.points == ()
    assert points.count() == 0
    assert points.error == ""
    # Reading a fresh install writes nothing: the file comes with the first save.
    assert not (tmp_path / LIBRARY_FILE).exists()


def test_the_file_appears_with_the_first_save(tmp_path):
    library(tmp_path).add([Draft("q", "a")], "Topic")

    assert (tmp_path / LIBRARY_FILE).exists()


def test_saved_points_come_back_with_an_id_and_a_topic(tmp_path):
    added, skipped = library(tmp_path).add([Draft("q1", "a1", "the source")], "Chapter 1")

    assert (added, skipped) == (1, 0)

    points = library(tmp_path)
    point = points.points[0]
    assert point.id == "k-0001"
    assert (point.question, point.answer, point.source) == ("q1", "a1", "the source")
    assert point.topic == "Chapter 1"
    assert point.created_at
    assert points.count() == 1


def test_the_topic_is_stored_without_surrounding_space(tmp_path):
    points = library(tmp_path)

    points.add([Draft("q", "a")], "  Chapter 1  ")

    assert points.points[0].topic == "Chapter 1"


def test_a_second_batch_continues_the_ids(tmp_path):
    points = library(tmp_path)
    points.add([Draft("q1", "a1"), Draft("q2", "a2")], "One")

    points.add([Draft("q3", "a3")], "Two")

    assert [point.id for point in points.points] == ["k-0001", "k-0002", "k-0003"]
    assert points.points[-1].topic == "Two"


def test_points_come_back_in_the_order_they_were_saved(tmp_path):
    points = library(tmp_path)
    points.add([Draft("q1", "a1"), Draft("q2", "a2")], "One")
    points.add([Draft("q3", "a3")], "Two")

    assert [point.question for point in library(tmp_path).points] == ["q1", "q2", "q3"]


def test_the_repeat_rule_is_stored_beside_the_point(tmp_path):
    # The database is given the same normalised form the check compares with,
    # so a second writer cannot slip a repeat past the unique index.
    library(tmp_path).add([Draft("Opportunity Cost (机会成本).", "a1")], "Topic")

    assert rows(tmp_path)[0][6] == normalize("Opportunity Cost (机会成本).")


def test_the_database_refuses_a_repeat_on_its_own(tmp_path):
    library(tmp_path).add([Draft("Opportunity cost", "a1")], "Topic")

    with sqlite3.connect(tmp_path / LIBRARY_FILE) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO knowledge_point (id, question, answer, topic, source,"
                " created_at, normalized) VALUES (?, ?, ?, ?, '', '', ?)",
                ("k-0002", "opportunity COST", "a2", "Topic", normalize("opportunity COST")),
            )


def test_a_question_already_stored_is_skipped(tmp_path):
    points = library(tmp_path)
    points.add([Draft("Opportunity cost", "a1")], "One")

    added, skipped = points.add([Draft(" opportunity COST. ", "a2")], "Two")

    assert (added, skipped) == (0, 1)
    assert points.count() == 1


def test_a_repeat_inside_one_batch_is_skipped_too(tmp_path):
    added, skipped = library(tmp_path).add([Draft("Q", "a"), Draft("q", "a")], "Topic")

    assert (added, skipped) == (1, 1)


def test_nothing_is_written_when_everything_was_skipped(tmp_path):
    points = library(tmp_path)
    points.add([Draft("q", "a")], "Topic")
    before = rows(tmp_path)

    points.add([Draft("q", "a again")], "Topic")

    assert rows(tmp_path) == before
    assert points.points[0].answer == "a"


def test_a_failed_save_leaves_the_table_as_it_was(tmp_path):
    points = library(tmp_path)
    points.add([Draft("stored", "a1")], "Topic")
    # A point written behind the library's back, so the batch below meets the
    # unique index halfway through instead of being turned away beforehand.
    store(tmp_path, [("k-0009", "sneaked", "a2", "Topic", "sneaked")])

    with pytest.raises(StoreError):
        points.add([Draft("fresh", "a3"), Draft("sneaked", "a4")], "Topic")

    assert [row[1] for row in rows(tmp_path)] == ["stored", "sneaked"]
    assert [point.question for point in points.points] == ["stored"]


def test_a_closed_library_opens_again_on_the_next_save(tmp_path):
    store = Store(tmp_path / LIBRARY_FILE)
    points = Library(store)
    points.add([Draft("q1", "a1")], "One")
    store.close()

    assert points.add([Draft("q2", "a2")], "Two") == (1, 0)
    assert [point.id for point in points.points] == ["k-0001", "k-0002"]


def test_a_file_that_is_not_a_database_is_reported(tmp_path):
    # Reading it as empty would let the next save replace whatever it held.
    (tmp_path / LIBRARY_FILE).write_text("{ not json", encoding="utf-8")

    points = library(tmp_path)

    assert points.points == ()
    assert "data.db" in points.error
    with pytest.raises(StoreError, match="data.db"):
        points.add([Draft("q", "a")], "Topic")


def test_unusable_rows_are_dropped_when_reading(tmp_path):
    library(tmp_path).add([Draft("kept", "a1")], "Topic")
    store(
        tmp_path,
        [
            ("k-0005", "   ", "a2", "Topic", "blank"),
            ("k-0009", "kept two", "a3", "Topic", "kepttwo"),
        ],
    )

    points = library(tmp_path)

    assert [point.id for point in points.points] == ["k-0001", "k-0009"]
    # The next batch starts after the highest id ever stored, kept or not.
    assert points.add([Draft("new", "a4")], "Topic") == (1, 0)
    assert points.points[-1].id == "k-0010"


def test_normalize_ignores_case_spacing_and_punctuation():
    assert normalize("Opportunity Cost, 机会成本.") == normalize(" opportunitycost 机会成本 ")


def test_an_empty_question_is_skipped_rather_than_stored(tmp_path):
    points = library(tmp_path)

    assert points.add([Draft("   ", "a")], "Topic") == (0, 1)
    assert points.points == ()
    assert not (tmp_path / LIBRARY_FILE).exists()
