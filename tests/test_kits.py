"""Kit file tests. Nothing here imports Qt."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sciscitor.llm.kits import (
    DEFAULT_BASE_URL,
    DEFAULT_CONTEXT_WINDOW,
    DEFAULT_KIT_NAME,
    DEFAULT_MODEL,
    PLACEHOLDER_API_KEY,
    Kit,
    KitStore,
    kits_from_entries,
    validate,
)

KITS_FILE = Path("kits.json")


def store(tmp_path: Path) -> KitStore:
    return KitStore(tmp_path / KITS_FILE)


def test_a_missing_file_becomes_one_default_kit(tmp_path):
    kits = store(tmp_path)

    assert [kit.name for kit in kits.kits] == [DEFAULT_KIT_NAME]
    assert kits.active == Kit(DEFAULT_KIT_NAME)
    assert not (tmp_path / KITS_FILE).exists()


def test_a_saved_list_comes_back_unchanged(tmp_path):
    kits = store(tmp_path)
    kits.replace_all(
        [
            Kit("Ollama", model="qwen3:14b", context_window=32768),
            Kit(
                "DeepSeek",
                base_url="https://api.deepseek.com/v1",
                api_key="sk-1",
                model="deepseek-chat",
            ),
        ],
        "DeepSeek",
    )

    reopened = store(tmp_path)

    assert [kit.name for kit in reopened.kits] == ["Ollama", "DeepSeek"]
    assert reopened.active.name == "DeepSeek"
    assert reopened.active.base_url == "https://api.deepseek.com/v1"
    assert reopened.active.model == "deepseek-chat"


def test_the_file_records_a_version_and_the_active_kit(tmp_path):
    store(tmp_path).replace_all([Kit("Only")], "Only")

    saved = json.loads((tmp_path / KITS_FILE).read_text(encoding="utf-8"))

    assert saved["version"] == 1
    assert saved["active"] == "Only"
    assert saved["kits"][0]["base_url"] == DEFAULT_BASE_URL


def test_selecting_a_kit_survives_a_restart(tmp_path):
    kits = store(tmp_path)
    kits.replace_all([Kit("One"), Kit("Two")], "One")

    kits.select("Two")

    assert kits.active.name == "Two"
    assert store(tmp_path).active.name == "Two"


def test_selecting_an_unknown_kit_changes_nothing(tmp_path):
    kits = store(tmp_path)
    kits.replace_all([Kit("One"), Kit("Two")], "One")

    assert kits.select("Three").name == "One"
    assert kits.active.name == "One"


def test_an_unknown_active_name_falls_back_to_the_first_kit(tmp_path):
    path = tmp_path / KITS_FILE
    path.write_text(
        json.dumps({"version": 1, "active": "Gone", "kits": [{"name": "One"}, {"name": "Two"}]}),
        encoding="utf-8",
    )

    assert store(tmp_path).active.name == "One"


def test_a_damaged_file_falls_back_to_the_default_kit(tmp_path):
    path = tmp_path / KITS_FILE
    path.write_text("{ not json", encoding="utf-8")

    assert [kit.name for kit in store(tmp_path).kits] == [DEFAULT_KIT_NAME]


def test_entries_without_a_name_are_dropped_when_reading(tmp_path):
    path = tmp_path / KITS_FILE
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "active": "",
                "kits": [{"name": ""}, {"name": "Kept", "model": "m", "context_window": "8192"}],
            }
        ),
        encoding="utf-8",
    )

    kits = store(tmp_path)

    assert [kit.name for kit in kits.kits] == ["Kept"]
    assert kits.active.context_window == 8192


def test_saved_values_are_stripped_and_readable_first(tmp_path):
    kits = store(tmp_path)

    kits.replace_all(
        [Kit("  Spaced  ", base_url=" " + DEFAULT_BASE_URL + " ", api_key="  ", model=" m ")],
        "  Spaced  ",
    )

    kit = kits.active
    assert (kit.name, kit.base_url, kit.model) == ("Spaced", DEFAULT_BASE_URL, "m")
    assert kit.api_key == PLACEHOLDER_API_KEY


def test_defaults_fill_in_for_a_kit_that_only_has_a_name():
    kit = Kit("Bare")

    assert kit.base_url == DEFAULT_BASE_URL
    assert kit.api_key == PLACEHOLDER_API_KEY
    assert kit.model == DEFAULT_MODEL
    assert kit.context_window == DEFAULT_CONTEXT_WINDOW


def test_an_empty_list_is_refused():
    with pytest.raises(ValueError, match="at least one"):
        validate([], "anything")


def test_names_have_to_be_present_and_unique():
    with pytest.raises(ValueError, match="needs a name"):
        validate([Kit("   ")], "")

    with pytest.raises(ValueError, match="Two kits"):
        validate([Kit("Same"), Kit("same")], "Same")


def test_a_kit_needs_a_base_url_and_a_model():
    with pytest.raises(ValueError, match="base URL"):
        validate([Kit("One", base_url="  ")], "One")

    with pytest.raises(ValueError, match="needs a model"):
        validate([Kit("One", model=" ")], "One")


def test_an_active_name_that_vanished_becomes_the_first_kit():
    kits, active = validate([Kit("One"), Kit("Two")], "Removed")

    assert [kit.name for kit in kits] == ["One", "Two"]
    assert active == "One"


def test_entries_from_the_dialog_parse_their_context_window():
    kits, active = kits_from_entries(
        [
            {
                "name": "Local",
                "baseUrl": "http://127.0.0.1:11434/v1",
                "apiKey": "ollama",
                "model": "qwen3:14b",
                # QML hands numbers over as floats, not as text.
                "contextWindow": 32768.0,
            }
        ],
        "Local",
    )

    assert active == "Local"
    assert kits[0].context_window == 32768

    typed, _ = kits_from_entries(
        [
            {
                "name": "Local",
                "baseUrl": "http://127.0.0.1:11434/v1",
                "apiKey": "ollama",
                "model": "qwen3:14b",
                "contextWindow": " 8192 ",
            }
        ],
        "Local",
    )

    assert typed[0].context_window == 8192


def test_an_unreadable_context_window_field_is_refused():
    entry = {"name": "One", "baseUrl": "u", "apiKey": "k", "model": "m", "contextWindow": "lots"}

    with pytest.raises(ValueError, match="whole number"):
        kits_from_entries([entry], "One")


def test_a_negative_context_window_is_refused():
    entry = {"name": "One", "baseUrl": "u", "apiKey": "k", "model": "m", "contextWindow": "-1"}

    with pytest.raises(ValueError, match="0 or more"):
        kits_from_entries([entry], "One")


def test_a_row_that_is_not_a_mapping_is_refused():
    with pytest.raises(ValueError, match="unexpected shape"):
        kits_from_entries(["One"], "One")
