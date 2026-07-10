"""Validation and normalization helpers."""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlparse


def is_valid_email(email: Optional[str]) -> bool:
    """Perform a practical email shape check."""
    if not email:
        return False
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()))


def is_valid_url(url: Optional[str]) -> bool:
    """Return True for HTTP(S) URLs with a host."""
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def normalize_url(url: Optional[str]) -> Optional[str]:
    """Normalize a website URL for comparison and fetching."""
    if not url:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if not parsed.netloc:
        return None
    path = parsed.path.rstrip("/")
    return parsed._replace(netloc=parsed.netloc.lower(), path=path, params="", query="", fragment="").geturl()


def normalize_phone(phone: Optional[str]) -> Optional[str]:
    """Normalize a phone to comparable digits while preserving enough signal."""
    if not phone:
        return None
    digits = re.sub(r"\D+", "", phone)
    if len(digits) < 7:
        return None
    if digits.startswith("380"):
        return digits
    if digits.startswith("0") and len(digits) == 10:
        return f"38{digits}"
    return digits
