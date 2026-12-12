"""Tests for the saved choices and the language they resolve to."""

from __future__ import annotations

import pytest

from sciscitor.i18n import CHOICES, FOLLOW_SYSTEM, qm_file, resolve_language
from sciscitor.settings import SettingsStore


def test_no_choice_follows_the_preferred_languages():
    assert resolve_language(None, ["ja_JP"]) == "ja"
    assert resolve_language(None, ["zh_TW"]) == "zh"
    assert resolve_language(None, ["fr_FR"]) == "en"


def test_the_first_language_the_window_speaks_wins():
    assert resolve_language(None, ["fr_FR", "ja_JP", "zh_CN"]) == "ja"
    assert resolve_language(None, ["en_US", "zh_CN"]) == "en"


def test_a_chinese_display_language_beats_an_english_region():
    # What Windows reports where the formats are US English and the display
    # language is Chinese: the region alone would answer English.
    assert resolve_language(None, ["zh-Hans-CN", "zh-CN", "en-US", "ja-JP"]) == "zh"


def test_a_saved_choice_wins_over_the_system():
    assert resolve_language("en", ["ja_JP"]) == "en"
    assert resolve_language("ja", ["zh_CN"]) == "ja"


def test_a_choice_following_the_system_asks_the_system():
    assert resolve_language(FOLLOW_SYSTEM, ["ja_JP"]) == "ja"
    assert resolve_language(FOLLOW_SYSTEM, ["fr_FR"]) == "en"


def test_a_choice_the_window_does_not_know_follows_the_system():
    assert resolve_language("klingon", ["ja_JP"]) == "ja"


def test_a_hyphenated_locale_reads_like_an_underscored_one():
    assert resolve_language(None, ["zh-CN"]) == "zh"
    assert resolve_language(None, ["ja-JP"]) == "ja"


def test_a_system_the_window_does_not_speak_gets_the_source_language():
    assert resolve_language(None, []) == "en"
    assert resolve_language(None, ["de_DE", "ko_KR"]) == "en"


def test_the_source_language_needs_no_compiled_file():
    assert qm_file("en") is None
    assert qm_file("zh") is not None
    assert qm_file("zh").name == "sciscitor_zh.qm"


def test_the_page_offers_the_source_language_and_both_translations():
    assert CHOICES == ("system", "en", "zh", "ja")


def test_a_missing_file_means_following_the_system(tmp_path):
    store = SettingsStore(tmp_path / "settings.ini")

    assert store.language is None
    assert store.language_code(["zh-Hans-CN", "en-US"]) == "zh"


def test_a_choice_survives_a_reopen(tmp_path):
    path = tmp_path / "settings.ini"
    SettingsStore(path).set_language("zh")

    assert SettingsStore(path).language == "zh"
    assert SettingsStore(path).language_code(["ja_JP"]) == "zh"


def test_following_the_system_is_what_the_key_says(tmp_path):
    store = SettingsStore(tmp_path / "settings.ini")
    store.set_language(FOLLOW_SYSTEM)

    assert store.language == FOLLOW_SYSTEM
    assert store.language_code(["ja_JP"]) == "ja"


def test_a_choice_the_window_does_not_speak_is_refused(tmp_path):
    store = SettingsStore(tmp_path / "settings.ini")

    with pytest.raises(ValueError, match="not a language"):
        store.set_language("klingon")
    assert store.language is None
