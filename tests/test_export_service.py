"""Tests for CSV/JSON export."""

import csv
import unittest
from pathlib import Path
import tempfile

from app.models.lead import EnrichedLead, SearchQuery
from app.services.export_service import ExportService


class ExportServiceTests(unittest.TestCase):
    def test_exports_required_columns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            query = SearchQuery(source="mock", city="Киев", niche="ремонт", limit=1)
            lead = EnrichedLead(name="ProFix", source="mock", lead_score=8, pain_points=["заявки"])
            csv_path, json_path, xlsx_path = ExportService(output_dir=tmp).export([lead], query)

            self.assertTrue(Path(csv_path).exists())
            self.assertTrue(Path(json_path).exists())
            self.assertTrue(xlsx_path is None or Path(xlsx_path).exists())
            with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, delimiter=ExportService.csv_delimiter)
                self.assertEqual(reader.fieldnames, ExportService.csv_columns)
                self.assertNotIn("message", reader.fieldnames)
                self.assertNotIn("pain_points", reader.fieldnames)
                self.assertNotIn("phone", reader.fieldnames)
                self.assertNotIn("contact_url", reader.fieldnames)
                self.assertNotIn("lead_reason", reader.fieldnames)
                self.assertIn("contact_value", reader.fieldnames)


if __name__ == "__main__":
    unittest.main()
