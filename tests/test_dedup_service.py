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


if __name__ == "__main__":
    unittest.main()
