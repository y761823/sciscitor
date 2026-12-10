"""Library file tests. Nothing here imports Qt."""

from __future__ import annotations

import json
from pathlib import Path

from sciscitor.library import FILE_VERSION, Draft, Library, normalize

LIBRARY_FILE = Path("knowledge.json")


def library(tmp_path: Path) -> Library:
    return Library(tmp_path / LIBRARY_FILE)


def test_a_missing_file_holds_no_points(tmp_path):
    points = library(tmp_path)

    assert points.points == ()
    assert not (tmp_path / LIBRARY_FILE).exists()


def test_saved_points_come_back_with_an_id_and_a_topic(tmp_path):
    added, skipped = library(tmp_path).add([Draft("q1", "a1", "the source")], "Chapter 1")

    assert (added, skipped) == (1, 0)

    point = library(tmp_path).points[0]
    assert point.id == "k-0001"
    assert (point.question, point.answer, point.source) == ("q1", "a1", "the source")
    assert point.topic == "Chapter 1"
    assert point.created_at


def test_the_topic_is_stored_without_surrounding_space(tmp_path):
    points = library(tmp_path)

    points.add([Draft("q", "a")], "  Chapter 1  ")

    assert points.points[0].topic == "Chapter 1"


def test_the_file_records_a_version(tmp_path):
    library(tmp_path).add([Draft("q", "a")], "Topic")

    saved = json.loads((tmp_path / LIBRARY_FILE).read_text(encoding="utf-8"))

    assert saved["version"] == FILE_VERSION
    assert saved["points"][0]["question"] == "q"


def test_a_second_batch_continues_the_ids(tmp_path):
    points = library(tmp_path)
    points.add([Draft("q1", "a1"), Draft("q2", "a2")], "One")

    points.add([Draft("q3", "a3")], "Two")

    assert [point.id for point in points.points] == ["k-0001", "k-0002", "k-0003"]
    assert points.points[-1].topic == "Two"


def test_a_question_already_stored_is_skipped(tmp_path):
    points = library(tmp_path)
    points.add([Draft("Opportunity cost", "a1")], "One")

    added, skipped = points.add([Draft(" opportunity COST. ", "a2")], "Two")

    assert (added, skipped) == (0, 1)
    assert len(points.points) == 1


def test_a_repeat_inside_one_batch_is_skipped_too(tmp_path):
    added, skipped = library(tmp_path).add([Draft("Q", "a"), Draft("q", "a")], "Topic")

    assert (added, skipped) == (1, 1)


def test_nothing_is_written_when_everything_was_skipped(tmp_path):
    points = library(tmp_path)
    points.add([Draft("q", "a")], "Topic")
    before = (tmp_path / LIBRARY_FILE).read_text(encoding="utf-8")

    points.add([Draft("q", "a again")], "Topic")

    assert (tmp_path / LIBRARY_FILE).read_text(encoding="utf-8") == before
    assert points.points[0].answer == "a"


def test_a_damaged_file_reads_as_empty(tmp_path):
    (tmp_path / LIBRARY_FILE).write_text("{ not json", encoding="utf-8")

    assert library(tmp_path).points == ()


def test_a_list_where_the_object_belongs_reads_as_empty(tmp_path):
    (tmp_path / LIBRARY_FILE).write_text("[]", encoding="utf-8")

    assert library(tmp_path).points == ()


def test_unusable_entries_are_dropped_when_reading(tmp_path):
    payload = {
        "version": 1,
        "points": [
            "not a point",
            {"id": "", "question": "q", "answer": "a"},
            {"id": "k-0007", "question": "q", "answer": ""},
            {"id": "k-0009", "question": "kept", "answer": "a", "topic": "T"},
        ],
    }
    (tmp_path / LIBRARY_FILE).write_text(json.dumps(payload), encoding="utf-8")

    points = library(tmp_path)

    assert [point.id for point in points.points] == ["k-0009"]
    # The next batch starts after the highest id ever stored, kept or not.
    assert points.add([Draft("new", "a")], "T") == (1, 0)
    assert points.points[-1].id == "k-0010"


def test_normalize_ignores_case_spacing_and_punctuation():
    assert normalize("Opportunity Cost, 机会成本.") == normalize(" opportunitycost 机会成本 ")


def test_an_empty_question_is_skipped_rather_than_stored(tmp_path):
    points = library(tmp_path)

    assert points.add([Draft("   ", "a")], "Topic") == (0, 1)
    assert points.points == ()
