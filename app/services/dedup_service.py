"""Lead deduplication service."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Optional

from app.models.lead import RawLead
from app.utils.text_cleaner import clean_text
from app.utils.validators import normalize_phone, normalize_url


class DedupService:
    """Remove duplicate leads using phone, website, maps URL, and fuzzy name."""

    def deduplicate(self, leads: list[RawLead]) -> list[RawLead]:
        unique: list[RawLead] = []
        for lead in leads:
            duplicate_index = self._find_duplicate(unique, lead)
            if duplicate_index is None:
                unique.append(lead)
            else:
                unique[duplicate_index] = self._merge(unique[duplicate_index], lead)
        return unique

    def _find_duplicate(self, unique: list[RawLead], lead: RawLead) -> Optional[int]:
        phone = normalize_phone(lead.phone)
        website = normalize_url(lead.website)
        maps_url = normalize_url(lead.google_maps_url)
        for index, existing in enumerate(unique):
            if phone and phone == normalize_phone(existing.phone):
                return index
            if website and website == normalize_url(existing.website):
                return index
            if maps_url and maps_url == normalize_url(existing.google_maps_url):
                return index
            if self._same_name_city(existing, lead):
                return index
        return None

    def _same_name_city(self, left: RawLead, right: RawLead) -> bool:
        left_city = clean_text(left.city).lower()
        right_city = clean_text(right.city).lower()
        if not left_city or not right_city or left_city != right_city:
            return False
        left_name = clean_text(left.name).lower()
        right_name = clean_text(right.name).lower()
        if not left_name or not right_name:
            return False
        return SequenceMatcher(None, left_name, right_name).ratio() >= 0.92

    @staticmethod
    def _merge(base: RawLead, incoming: RawLead) -> RawLead:
        data = base.to_dict()
        incoming_data = incoming.to_dict()
        for key, value in incoming_data.items():
            if key == "metadata":
                merged = dict(data.get("metadata") or {})
                merged.update(value or {})
                data[key] = merged
            elif data.get(key) in (None, "", [], {}):
                data[key] = value
            elif key == "reviews_count" and isinstance(value, int):
                current = data.get(key) or 0
                data[key] = max(current, value)
            elif key == "rating" and isinstance(value, (int, float)):
                current_rating = data.get(key)
                data[key] = max(current_rating or 0, float(value))
        return RawLead(**data)
