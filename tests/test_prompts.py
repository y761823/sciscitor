"""Tests for the prompt store and its rules. Nothing here imports Qt."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from sciscitor.llm import prompts as module
from sciscitor.llm.prompts import BUILTIN_PROMPTS, Prompt, PromptStore
from sciscitor.store import Store, StoreError

DATA_FILE = Path("data.db")


def prompt_store(tmp_path: Path) -> PromptStore:
    return PromptStore(Store(tmp_path / DATA_FILE))


def rows(tmp_path: Path) -> list[tuple]:
    """The reader's prompts as the table holds them, in the order saved."""
    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        return connection.execute("SELECT name, instructions FROM prompt ORDER BY rowid").fetchall()


def test_a_missing_file_offers_the_built_in_prompt(tmp_path):
    store = prompt_store(tmp_path)

    assert store.prompts == BUILTIN_PROMPTS
    assert store.active == BUILTIN_PROMPTS[0]
    assert store.error == ""
    # Reading a fresh install writes nothing: the file comes with the first save.
    assert not (tmp_path / DATA_FILE).exists()


def test_the_built_in_prompt_never_reaches_the_table(tmp_path):
    store = prompt_store(tmp_path)
    store.replace_all([Prompt("Mine", "Read it.")])

    assert rows(tmp_path) == [("Mine", "Read it.")]
    assert store.prompts == (*BUILTIN_PROMPTS, Prompt("Mine", "Read it."))


def test_the_table_keys_prompts_by_name(tmp_path):
    # The name is the identity of a prompt, so the table says so as well and
    # no second row can take a name another one already has.
    prompt_store(tmp_path).replace_all([Prompt("Mine", "Read it.")])

    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        keys = [row[1] for row in connection.execute("PRAGMA table_info(prompt)") if row[5]]

    assert keys == ["name"]


def test_the_choice_is_kept_beside_the_prompts(tmp_path):
    store = prompt_store(tmp_path)
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        value = connection.execute(
            "SELECT value FROM config WHERE key = 'prompt_active'"
        ).fetchone()

    assert value == ("Mine",)


def test_prompts_come_back_in_the_order_they_were_saved(tmp_path):
    prompt_store(tmp_path).replace_all([Prompt("One", "a1"), Prompt("Two", "a2")])

    assert [prompt.name for prompt in prompt_store(tmp_path).prompts] == [
        BUILTIN_PROMPTS[0].name,
        "One",
        "Two",
    ]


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
    store = prompt_store(tmp_path)
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert prompt_store(tmp_path).active == Prompt("Mine", "Read it.")


def test_editing_the_list_leaves_the_active_prompt_alone(tmp_path):
    store = prompt_store(tmp_path)
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert store.replace_all([Prompt("Mine", "Read it twice.")]) == Prompt("Mine", "Read it twice.")


def test_removing_the_active_prompt_falls_back_to_the_first(tmp_path):
    store = prompt_store(tmp_path)
    store.replace_all([Prompt("Mine", "Read it.")])
    store.select("Mine")

    assert store.replace_all([]) == BUILTIN_PROMPTS[0]


def test_rows_from_the_page_are_checked_and_stripped():
    assert module.prompts_from_entries(
        [{"name": "  Mine  ", "instructions": "  Read it.  ", "builtin": False}]
    ) == [Prompt("Mine", "Read it.")]


def test_a_saved_row_named_like_the_built_in_is_dropped(tmp_path):
    # A row put there by hand could name a built-in prompt; the merged list
    # must stay unambiguous, so the row is dropped rather than doubled.
    prompt_store(tmp_path).replace_all([])
    with sqlite3.connect(tmp_path / DATA_FILE) as connection:
        connection.execute(
            "INSERT INTO prompt (name, instructions) VALUES (?, ?)",
            (BUILTIN_PROMPTS[0].name, "x"),
        )

    assert prompt_store(tmp_path).prompts == BUILTIN_PROMPTS


def test_a_file_that_is_not_a_database_leaves_the_built_in_prompt_alone(tmp_path):
    (tmp_path / DATA_FILE).write_text("not json at all", encoding="utf-8")

    store = prompt_store(tmp_path)

    assert store.prompts == BUILTIN_PROMPTS
    assert store.active == BUILTIN_PROMPTS[0]
    assert "data.db" in store.error
    with pytest.raises(StoreError, match="data.db"):
        store.replace_all([Prompt("Mine", "Read it.")])


def test_the_built_in_prompt_belongs_to_the_store():
    assert module.is_builtin(BUILTIN_PROMPTS[0])
    assert not module.is_builtin(Prompt("Mine", "Read it."))
