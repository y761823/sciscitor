"""Token and timing accounting for one answer."""

from __future__ import annotations

from dataclasses import dataclass

# Roughly four Latin characters per token, while a CJK character is close to a
# whole token on its own. These estimates only fill in when the endpoint
# reports nothing; a reported count always wins.
_WIDE_RANGES = (
    (0x1100, 0x11FF),  # Hangul Jamo
    (0x2E80, 0x9FFF),  # radicals, kana, unified ideographs
    (0xAC00, 0xD7AF),  # Hangul syllables
    (0xF900, 0xFAFF),  # compatibility ideographs
    (0xFF00, 0xFF60),  # full-width forms
    (0x20000, 0x3FFFF),  # supplementary ideographs
)

# Every message carries a few tokens of framing around its text.
FRAMING_TOKENS = 4


def token_cost(text: str) -> float:
    """Fractional token estimate for text, additive across streamed pieces."""
    return sum(1.0 if _is_wide(char) else 0.25 for char in text)


def estimate_tokens(text: str) -> int:
    """Rounded token estimate for text the endpoint did not report."""
    return round(token_cost(text))


def _is_wide(char: str) -> bool:
    code = ord(char)
    return any(low <= code <= high for low, high in _WIDE_RANGES)


@dataclass
class Usage:
    """Counts reported by the endpoint; zero means nothing was reported."""

    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens

    def record(self, input_tokens: int, output_tokens: int) -> None:
        """Keep the latest counts; providers send them with the last chunk."""
        if input_tokens > 0:
            self.input_tokens = input_tokens
        if output_tokens > 0:
            self.output_tokens = output_tokens


@dataclass
class AnswerStats:
    """What one answer cost, in the form its reply shows.

    Backend keeps updating a row's instance while the answer streams, so the
    reply line counts up instead of appearing at the end.
    """

    prompt_tokens: int
    output_tokens: int
    elapsed: float

    @property
    def tokens_per_second(self) -> float | None:
        if self.elapsed <= 0 or self.output_tokens <= 0:
            return None
        return self.output_tokens / self.elapsed

    def summary(self) -> str:
        parts = [f"{self.elapsed:.1f}s"]
        rate = self.tokens_per_second
        if rate is not None:
            parts.append(f"{rate:.0f} tok/s")
        parts.append(f"in {self.prompt_tokens:,} · out {self.output_tokens:,}")
        return "  ·  ".join(parts)


@dataclass
class SessionStats:
    """Totals across the answers of one chat, in the form the footer shows."""

    elapsed: float
    output_tokens: int
    # Tokens the latest answer left in the window: the live conversation size.
    context_tokens: int
    context_window: int = 0

    @property
    def tokens_per_second(self) -> float | None:
        """Average output speed across every answer of the chat."""
        if self.elapsed <= 0 or self.output_tokens <= 0:
            return None
        return self.output_tokens / self.elapsed

    @property
    def context_percent(self) -> float | None:
        """Share of the context window used, or None when the window is unknown."""
        if self.context_window <= 0:
            return None
        return 100.0 * self.context_tokens / self.context_window

    def summary(self) -> str:
        parts = [f"total {self.elapsed:.1f}s"]
        rate = self.tokens_per_second
        if rate is not None:
            parts.append(f"{rate:.0f} tok/s")
        percent = self.context_percent
        if percent is not None:
            parts.append(
                f"context {self.context_tokens:,} / {self.context_window:,} ({percent:.1f}%)"
            )
        return "  ·  ".join(parts)
