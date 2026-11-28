"""Deterministic label normalization. Pure; no I/O."""

from __future__ import annotations

import re
import unicodedata

_TRAILING_MARKER = re.compile(r"\((?:optional|required)\)\s*$")
_NON_WORD = re.compile(r"[\W_]+")


def normalize_label(text: str | None) -> str:
    """Return a comparison key: NFKC, casefolded, marker-free, single-spaced words.

    ``"  E-mail  Address *"`` -> ``"e mail address"``. This is the only
    transformation applied before exact comparison; there is no fuzzy matching.
    """
    if not text:
        return ""
    folded = unicodedata.normalize("NFKC", text).casefold().strip()
    folded = _TRAILING_MARKER.sub("", folded.rstrip("* ").strip())
    return " ".join(_NON_WORD.sub(" ", folded).split())
