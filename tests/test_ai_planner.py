"""Tests for the query planner deterministic fallback."""

import unittest

from app.integrations.openai_client import OpenAIClient
from app.models.lead import SearchQuery
from app.services.ai_query_planner import AIQueryPlanner, SearchPlan


def _offline_planner() -> AIQueryPlanner:
    return AIQueryPlanner(openai_client=OpenAIClient(api_key=""))


class AIQueryPlannerTests(unittest.TestCase):
    def test_fallback_plan_builds_runnable_queries(self) -> None:
        planner = _offline_planner()
        query = SearchQuery(source="interest", city="Київ", niche="стоматологія", language="ua")

        plan = planner.plan(query)

        self.assertFalse(plan.used_ai)
        self.assertTrue(plan.maps_queries)
        self.assertTrue(plan.organic_queries)
        self.assertTrue(all("стоматологія" in q.lower() for q in plan.maps_queries))
        self.assertTrue(all("Київ" in q for q in plan.maps_queries))

    def test_fallback_derives_short_niche_from_interests(self) -> None:
        planner = _offline_planner()
        query = SearchQuery(
            source="interest",
            city="Львів",
            niche="",
            interests="барбершопи яким потрібен бот для запису клієнтів",
            language="ua",
        )

        plan = planner.plan(query)

        self.assertIn("барбершопи", plan.niche.lower())
        self.assertLessEqual(len(plan.niche.split()), 4)

    def test_queries_for_selects_right_bucket(self) -> None:
        plan = SearchPlan(
            city="Київ",
            niche="кава",
            maps_queries=["a"],
            local_queries=["b"],
            organic_queries=["c"],
        )
        self.assertEqual(plan.queries_for("maps"), ["a"])
        self.assertEqual(plan.queries_for("local"), ["b"])
        self.assertEqual(plan.queries_for("organic"), ["c"])


if __name__ == "__main__":
    unittest.main()
