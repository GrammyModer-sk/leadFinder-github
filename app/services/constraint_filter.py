"""Deterministic enforcement of hard requirements on leads.

Checks structured fields (Instagram/Telegram/phone/email/website/rating/reviews)
in code so requirements are always obeyed. If enforcing removes every lead, the
caller reports an empty result instead of exporting leads that violate the request.
"""

from __future__ import annotations

from typing import Any


class ConstraintFilter:
    """Split leads into those that satisfy the constraints and those that violate them."""

    chain_review_threshold = 1500
    chain_tokens = ("мереж", "сеть", "network", "франшиз", "franchise", "chain")

    def apply(self, leads: list, constraints: dict) -> tuple:
        """Return (kept, dropped) where dropped is a list of (lead, reason)."""
        if not constraints:
            return list(leads), []
        kept: list = []
        dropped: list = []
        for lead in leads:
            reason = self.violation(lead, constraints)
            if reason:
                dropped.append((lead, reason))
            else:
                kept.append(lead)
        return kept, dropped

    def violation(self, lead: Any, constraints: dict) -> str:
        """Return a short reason string if the lead violates a constraint, else ''."""
        if constraints.get("instagram") and not _get(lead, "instagram"):
            return "немає Instagram"
        if constraints.get("telegram") and not _get(lead, "telegram"):
            return "немає Telegram"
        if constraints.get("phone") and not _get(lead, "phone"):
            return "немає телефону"
        if constraints.get("email") and not _get(lead, "email"):
            return "немає email"
        website = constraints.get("website")
        if website == "required" and not _get(lead, "website"):
            return "немає сайту"
        if website == "excluded" and _get(lead, "website"):
            return "має сайт (треба без)"
        min_rating = constraints.get("min_rating")
        if min_rating:
            rating = _get(lead, "rating") or 0
            if rating < min_rating:
                return f"рейтинг {rating or 'нема'} < {min_rating}"
        min_reviews = constraints.get("min_reviews")
        if min_reviews:
            reviews = _get(lead, "reviews_count") or 0
            if reviews < min_reviews:
                return f"відгуків {reviews} < {min_reviews}"
        if constraints.get("exclude_chains") and self._looks_like_chain(lead):
            return "схоже на велику мережу"
        return ""

    def _looks_like_chain(self, lead: Any) -> bool:
        reviews = _get(lead, "reviews_count") or 0
        if reviews and reviews >= self.chain_review_threshold:
            return True
        haystack = " ".join(
            str(_get(lead, field) or "").lower()
            for field in ("name", "raw_description", "niche")
        )
        return any(token in haystack for token in self.chain_tokens)


def _get(lead: Any, field: str) -> Any:
    if isinstance(lead, dict):
        return lead.get(field)
    return getattr(lead, field, None)
