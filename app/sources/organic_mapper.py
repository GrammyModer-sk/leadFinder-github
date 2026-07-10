"""Shared mapping from a SerpApi organic result to a RawLead."""

from __future__ import annotations

import re
from typing import Optional

from app.models.lead import RawLead, SearchQuery

_EMAIL_RE = re.compile(r"[\w.\-+%]+@[\w.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")


_NAME_JUNK = re.compile(
    r"\s*(?:[-|•·—]\s*)?(?:on instagram.*|instagram photos and videos.*|"
    r"\(@[^)]*\)\s*(?:on instagram|•\s*instagram).*|• instagram.*|"
    r"\|\s*facebook.*|- youtube.*|\|\s*linkedin.*|- home\b.*|"
    r"головна сторінка.*)$",
    re.IGNORECASE,
)


def clean_business_name(title: str) -> str:
    """Trim social/marketing noise from a page title to get a usable business name."""
    name = " ".join(str(title or "").split())
    name = _NAME_JUNK.sub("", name).strip(" -|•·—:")
    if len(name) > 90:
        for sep in (" | ", " — ", " • ", " – ", ". ", ": "):
            if sep in name:
                candidate = name.split(sep, 1)[0].strip()
                if len(candidate) >= 3:
                    name = candidate
                    break
        name = name[:90].strip()
    return name or " ".join(str(title or "").split())[:90]


def map_organic_result(item: dict, query: SearchQuery, source_name: str) -> Optional[RawLead]:
    """Convert one organic search result into a RawLead, or None if unusable."""
    title = item.get("title")
    link = item.get("link")
    snippet = item.get("snippet") or item.get("description")
    if not title or not link:
        return None
    email = _first_match(_EMAIL_RE, snippet or "")
    phone = _first_match(_PHONE_RE, snippet or "")
    instagram = link if "instagram.com" in link else None
    telegram = link if "t.me/" in link or "telegram.me/" in link else None
    website = None if (instagram or telegram) else link
    return RawLead(
        name=clean_business_name(title),
        niche=query.niche,
        city=query.city,
        phone=phone,
        website=website,
        instagram=instagram,
        telegram=telegram,
        email=email,
        source=source_name,
        raw_description=snippet,
        metadata={"serpapi": item},
    )


def _first_match(pattern: "re.Pattern", value: str) -> Optional[str]:
    match = pattern.search(value)
    return match.group(0) if match else None
