"""Text cleanup utilities."""

from __future__ import annotations

import re
import unicodedata
from typing import Optional


def clean_text(text: Optional[str]) -> str:
    """Normalize whitespace and invisible characters in text."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = re.sub(r"[\u200b-\u200f\ufeff]", "", normalized)
    return " ".join(normalized.split())


def slugify(value: str, fallback: str = "leadfinder") -> str:
    """Create a filesystem-safe slug that keeps Cyrillic characters readable."""
    cleaned = clean_text(value).lower()
    cleaned = re.sub(r"[^\wа-яіїєґА-ЯІЇЄҐ]+", "_", cleaned, flags=re.UNICODE)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or fallback
