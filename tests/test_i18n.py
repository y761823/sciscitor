"""Tests for finding the compiled translations, including compiling them."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from sciscitor.i18n import HERE, qm_file, ts_file
from sciscitor.i18n.build import translation_file


def one_ts(tmp_path: Path) -> Path:
    """A source directory holding a single real .ts, so nothing shared is touched."""
    sources = tmp_path / "sources"
    sources.mkdir()
    shutil.copy(HERE / "sciscitor_zh.ts", sources / "sciscitor_zh.ts")
    return sources


def test_the_source_language_needs_no_file(tmp_path):
    assert translation_file("en", tmp_path / "cache", one_ts(tmp_path)) is None


def test_a_missing_compiled_file_is_compiled_into_the_cache(tmp_path):
    cache = tmp_path / "cache"

    path = translation_file("zh", cache, one_ts(tmp_path))

    assert path == cache / "sciscitor_zh.qm"
    assert path.exists()
    assert not qm_file("zh", tmp_path / "sources").exists()


def test_a_fresh_compiled_file_is_not_compiled_again(tmp_path):
    sources = one_ts(tmp_path)
    cache = tmp_path / "cache"
    path = translation_file("zh", cache, sources)
    assert path is not None
    before = path.stat().st_mtime_ns

    assert translation_file("zh", cache, sources) == path
    assert path.stat().st_mtime_ns == before


def test_a_source_newer_than_the_compiled_file_rebuilds_it(tmp_path):
    sources = one_ts(tmp_path)
    cache = tmp_path / "cache"
    path = translation_file("zh", cache, sources)
    assert path is not None
    before = path.stat().st_mtime_ns
    source = ts_file("zh", sources)
    assert source is not None
    later = before + 10**9
    os.utime(source, ns=(later, later))

    assert translation_file("zh", cache, sources) == path
    assert path.stat().st_mtime_ns > before


def test_a_compiled_file_beside_the_sources_is_preferred(tmp_path):
    sources = one_ts(tmp_path)
    source = ts_file("zh", sources)
    assert source is not None
    os.utime(source, (0, 0))
    beside = qm_file("zh", sources)
    assert beside is not None
    beside.write_bytes(b"pretend this is compiled")

    assert translation_file("zh", tmp_path / "cache", sources) == beside
    assert not (tmp_path / "cache" / "sciscitor_zh.qm").exists()
