"""Tests for the new local/interest/specific-site sources (offline)."""

import unittest

from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import SearchQuery
from app.services.ai_query_planner import SearchPlan
from app.sources.interest_source import InterestSource
from app.sources.local_search_source import LocalSearchSource
from app.sources.manual_csv_source import ManualCsvSource
from app.sources.specific_site_source import SpecificSiteSource


def _no_key_client() -> SerpApiClient:
    return SerpApiClient(api_key="")


class NewSourcesTests(unittest.TestCase):
    def test_local_search_without_key_returns_no_leads(self) -> None:
        source = LocalSearchSource(serpapi_client=_no_key_client())
        leads = source.search(SearchQuery(source="local_search", city="Київ", niche="кава", limit=3))
        self.assertEqual(leads, [])
        self.assertIn("SERPAPI_API_KEY", source.error_message)

    def test_interest_without_key_returns_no_leads(self) -> None:
        source = InterestSource(serpapi_client=_no_key_client())
        leads = source.search(SearchQuery(source="interest", interests="кав'ярні", limit=3))
        self.assertEqual(leads, [])
        self.assertIn("SERPAPI_API_KEY", source.error_message)

    def test_interest_set_plan_propagates_to_children(self) -> None:
        plan = SearchPlan(city="Київ", niche="кава", maps_queries=["кава Київ"])
        source = InterestSource(serpapi_client=_no_key_client())
        source.set_plan(plan)
        self.assertTrue(all(child.plan is plan for child in source.sources))

    def test_specific_site_requires_domain(self) -> None:
        source = SpecificSiteSource(serpapi_client=_no_key_client())
        leads = source.search(SearchQuery(source="specific_site", target_site="", limit=3))
        self.assertEqual(leads, [])
        self.assertTrue(source.error_message)

    def test_domain_normalization(self) -> None:
        source = SpecificSiteSource(serpapi_client=_no_key_client())
        self.assertEqual(source._domain("https://www.Example.com/x"), "example.com")
        self.assertEqual(source._domain("test.org"), "test.org")

    def test_manual_csv_reports_missing_file(self) -> None:
        source = ManualCsvSource()

        leads = source.search(SearchQuery(source="manual_csv", input_csv="data/input/does_not_exist.csv"))

        self.assertEqual(leads, [])
        self.assertIn("не знайдено", source.error_message)


if __name__ == "__main__":
    unittest.main()
