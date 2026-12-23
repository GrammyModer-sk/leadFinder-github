"""End-to-end smoke test for the mock pipeline."""

import tempfile
import unittest
from pathlib import Path

from app.models.lead import SearchQuery
from app.services.export_service import ExportService
from app.services.search_service import SearchService


class MockPipelineTests(unittest.TestCase):
    def test_mock_pipeline_exports_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            query = SearchQuery(source="mock", city="Киев", niche="ремонт телефонов", limit=5, depth="fast")
            result = SearchService(export_service=ExportService(output_dir=tmp)).run(query)

            self.assertEqual(result.raw_count, 5)
            self.assertEqual(result.enriched_count, 5)
            self.assertTrue(result.exported)
            self.assertIsNotNone(result.csv_path)
            self.assertIsNotNone(result.json_path)
            self.assertTrue(Path(result.csv_path).exists())
            self.assertTrue(Path(result.json_path).exists())
            self.assertTrue(result.xlsx_path is None or Path(result.xlsx_path).exists())
            self.assertTrue(all("message" not in lead.to_dict() for lead in result.leads))
            self.assertTrue(all("offer_angle" not in lead.to_dict() for lead in result.leads))
            self.assertTrue(all("recommended_product" not in lead.to_dict() for lead in result.leads))
            self.assertTrue(all("pain_points" not in lead.to_dict() for lead in result.leads))
            self.assertTrue(all(lead.contact_action == "ТЕСТ: не контактувати" for lead in result.leads))

    def test_freelance_mock_leads_are_marked_as_test(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            query = SearchQuery(source="freelance", limit=2, depth="fast")
            result = SearchService(export_service=ExportService(output_dir=tmp)).run(query)

            self.assertTrue(result.used_mock)
            self.assertTrue(result.exported)
            self.assertTrue(all(lead.data_origin == "test" for lead in result.leads))
            self.assertTrue(all(lead.contact_action == "ТЕСТ: не контактувати" for lead in result.leads))


if __name__ == "__main__":
    unittest.main()
