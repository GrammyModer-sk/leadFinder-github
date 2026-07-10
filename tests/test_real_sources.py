"""Tests that real sources never silently fall back to mock data."""

import tempfile
import unittest

from app.integrations.openai_client import OpenAIClient
from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import SearchQuery
from app.services.ai_query_planner import AIQueryPlanner
from app.services.export_service import ExportService
from app.services.relevance_filter import RelevanceFilter
from app.services.search_service import SearchService
from app.sources.google_maps_source import GoogleMapsSource


class RealSourceTests(unittest.TestCase):
    def test_google_maps_without_api_key_returns_no_mock_leads(self) -> None:
        query = SearchQuery(source="google_maps", city="Київ", niche="ремонт техніки", limit=3)
        source = GoogleMapsSource(serpapi_client=SerpApiClient(api_key=""))

        leads = source.search(query)

        self.assertEqual(leads, [])
        self.assertFalse(source.used_mock)
        self.assertIn("SERPAPI_API_KEY", source.error_message)

    def test_empty_real_result_does_not_export_fake_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            query = SearchQuery(source="google_maps", city="Київ", niche="ремонт техніки", limit=3)
            offline_ai = OpenAIClient(api_key="")
            service = SearchService(
                export_service=ExportService(output_dir=tmp),
                planner=AIQueryPlanner(openai_client=offline_ai),
                relevance_filter=RelevanceFilter(openai_client=offline_ai),
            )
            service._source_for = lambda _: GoogleMapsSource(serpapi_client=SerpApiClient(api_key=""))

            result = service.run(query)

            self.assertFalse(result.exported)
            self.assertFalse(result.used_mock)
            self.assertIsNone(result.csv_path)
            self.assertIsNone(result.json_path)
            self.assertIsNone(result.xlsx_path)
            self.assertIsNotNone(result.status_path)


if __name__ == "__main__":
    unittest.main()
