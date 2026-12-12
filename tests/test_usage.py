"""Cost line tests. Nothing here imports Qt."""

from __future__ import annotations

from sciscitor.llm.usage import AnswerStats, SessionStats, Usage, estimate_tokens, token_cost


def test_latin_text_is_about_four_characters_per_token():
    assert estimate_tokens("hello world") == 3


def test_cjk_characters_count_as_whole_tokens():
    assert estimate_tokens("你好世界") == 4


def test_token_cost_is_additive_across_pieces():
    assert token_cost("Hello ") + token_cost("世界") == token_cost("Hello 世界")


def test_usage_keeps_the_latest_reported_counts():
    usage = Usage()
    usage.record(12, 0)
    usage.record(0, 8)

    assert (usage.input_tokens, usage.output_tokens) == (12, 8)
    assert usage.total == 20


def test_answer_summary_shows_time_speed_and_tokens():
    stats = AnswerStats(prompt_tokens=1000, output_tokens=250, elapsed=5.0)

    assert stats.tokens_per_second == 50.0
    assert stats.summary() == "5.0s  ·  50 tok/s  ·  in 1,000 · out 250"


def test_answer_summary_skips_speed_without_output():
    stats = AnswerStats(prompt_tokens=10, output_tokens=0, elapsed=0.0)

    assert stats.tokens_per_second is None
    assert stats.summary() == "0.0s  ·  in 10 · out 0"


def test_session_summary_shows_time_average_speed_and_context():
    totals = SessionStats(
        elapsed=28.7,
        output_tokens=3880,
        context_tokens=2016,
        context_window=32768,
    )

    assert totals.tokens_per_second is not None
    assert round(totals.tokens_per_second, 1) == 135.2
    assert totals.summary() == ("total 28.7s  ·  135 tok/s  ·  context 2,016 / 32,768 (6.2%)")


def test_session_summary_omits_context_without_a_limit():
    totals = SessionStats(elapsed=3.0, output_tokens=30, context_tokens=15, context_window=0)

    assert totals.context_percent is None
    assert totals.summary() == "total 3.0s  ·  10 tok/s"


def test_session_summary_drops_speed_without_output():
    totals = SessionStats(elapsed=0.0, output_tokens=0, context_tokens=0, context_window=0)

    assert totals.tokens_per_second is None
    assert totals.summary() == "total 0.0s"
