"""Tests for deduplication service."""

import unittest

from app.models.lead import RawLead
from app.services.dedup_service import DedupService


class DedupServiceTests(unittest.TestCase):
    def test_deduplicates_by_phone_and_merges_missing_fields(self) -> None:
        leads = [
            RawLead(name="ProFix", city="Киев", phone="+380 67 111 22 33", source="mock"),
            RawLead(name="ProFix Kyiv", city="Киев", phone="0671112233", website="https://example.com", source="mock"),
        ]

        result = DedupService().deduplicate(leads)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].website, "https://example.com")

    def test_deduplicates_maps_url_regardless_of_query_string(self) -> None:
        leads = [
            RawLead(
                name="Alpha",
                city="Київ",
                google_maps_url="https://www.google.com/maps/place/Alpha?hl=ru",
                source="google_maps",
            ),
            RawLead(
                name="Beta",
                city="Київ",
                google_maps_url="https://www.google.com/maps/place/Alpha/",
                source="local_search",
            ),
        ]

        result = DedupService().deduplicate(leads)

        self.assertEqual(len(result), 1)

    def test_does_not_fuzzy_merge_leads_without_city(self) -> None:
        leads = [
            RawLead(name="ProFix", source="google_maps"),
            RawLead(name="ProFix", source="local_search"),
        ]

        result = DedupService().deduplicate(leads)

        self.assertEqual(len(result), 2)


if __name__ == "__main__":
    unittest.main()
