"""Tests for the prompt store and its rules. Nothing here imports Qt."""

from __future__ import annotations

import json

import pytest

from sciscitor.llm import prompts as module
from sciscitor.llm.prompts import BUILTIN_PROMPTS, Prompt, PromptStore


def test_a_missing_file_offers_the_built_in_prompt(tmp_path):
    store = PromptStore(tmp_path / "prompts.json")

    assert store.prompts == BUILTIN_PROMPTS
    assert store.active == BUILTIN_PROMPTS[0]


def test_the_built_in_prompt_is_never_written_to_the_file(tmp_path):
    path = tmp_path / "prompts.json"
    store = PromptStore(path)
    store.replace_all([Prompt("Mine", "Read it.")])

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert [row["name"] for row in saved["prompts"]] == ["Mine"]
    assert store.prompts == (*BUILTIN_PROMPTS, Prompt("Mine", "Read it."))


def test_a_name_the_built_in_already_takes_is_refused():
    with pytest.raises(ValueError, match="Two prompts"):
        module.validate([Prompt(BUILTIN_PROMPTS[0].name, "Anything.")])


def test_a_prompt_without_instructions_is_refused():
    with pytest.raises(ValueError, match="needs instructions"):
        module.validate([Prompt("Empty", "   ")])


def test_a_row_without_a_name_is_refused():
    with pytest.raises(ValueError, match="needs a name"):
        module.validate([Prompt("  ", "Read it.")])


def test_a_selection_survives_a_restart(tmp_path):
    path = tmp_path / "prompts.json"
    store = PromptStore(path)
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert PromptStore(path).active == Prompt("Mine", "Read it.")


def test_editing_the_list_leaves_the_active_prompt_alone(tmp_path):
    store = PromptStore(tmp_path / "prompts.json")
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert store.replace_all([Prompt("Mine", "Read it twice.")]) == Prompt("Mine", "Read it twice.")


def test_removing_the_active_prompt_falls_back_to_the_first(tmp_path):
    store = PromptStore(tmp_path / "prompts.json")
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert store.replace_all([]) == BUILTIN_PROMPTS[0]


def test_rows_from_the_page_are_checked_and_stripped():
    assert module.prompts_from_entries(
        [{"name": "  Mine  ", "instructions": "  Read it.  ", "builtin": False}]
    ) == [Prompt("Mine", "Read it.")]


def test_a_saved_row_named_like_the_built_in_is_dropped(tmp_path):
    # A file edited by hand could name a built-in prompt; the merged list must
    # stay unambiguous, so the row is dropped rather than doubled.
    path = tmp_path / "prompts.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "active": BUILTIN_PROMPTS[0].name,
                "prompts": [{"name": BUILTIN_PROMPTS[0].name, "instructions": "x"}],
            }
        ),
        encoding="utf-8",
    )

    assert PromptStore(path).prompts == BUILTIN_PROMPTS


def test_a_damaged_file_leaves_the_built_in_prompt_alone(tmp_path):
    path = tmp_path / "prompts.json"
    path.write_text("not json at all", encoding="utf-8")

    store = PromptStore(path)
    assert store.prompts == BUILTIN_PROMPTS
    assert store.active == BUILTIN_PROMPTS[0]


def test_the_built_in_prompt_belongs_to_the_store(tmp_path):
    assert module.is_builtin(BUILTIN_PROMPTS[0])
    assert not module.is_builtin(Prompt("Mine", "Read it."))
