"""Tests for the relevance filter deterministic fallback."""

import unittest

from app.integrations.openai_client import OpenAIClient
from app.models.lead import RawLead
from app.services.ai_query_planner import SearchPlan
from app.services.relevance_filter import RelevanceFilter


def _offline_filter() -> RelevanceFilter:
    return RelevanceFilter(openai_client=OpenAIClient(api_key=""))


class RelevanceFilterTests(unittest.TestCase):
    def _plan(self) -> SearchPlan:
        return SearchPlan(
            city="Київ",
            niche="стоматологія",
            intent="стоматології, яким потрібен бот для запису",
            keywords=["стоматолог", "запис", "клінік"],
            negative_keywords=["вакансі", "olx", "wikipedia"],
        )

    def test_relevant_lead_ranks_above_noise(self) -> None:
        good = RawLead(
            name="Стоматологія Дентал", niche="стоматологія", city="Київ",
            phone="+380671112233", raw_description="стоматологічна клініка, запис пацієнтів",
        )
        noise = RawLead(
            name="Вакансія адміністратора", niche="робота", city="Київ",
            raw_description="olx вакансія робота",
        )

        result = _offline_filter().apply([good, noise], self._plan(), min_relevance=6)

        self.assertTrue(result)
        self.assertEqual(result[0]["lead"].name, "Стоматологія Дентал")
        self.assertGreaterEqual(result[0]["relevance"], 6)

    def test_never_returns_empty_when_leads_exist(self) -> None:
        weak = RawLead(name="Щось незрозуміле", niche="інше", city="Київ")
        result = _offline_filter().apply([weak], self._plan(), min_relevance=10)
        self.assertEqual(len(result), 1)

    def test_fallback_enforces_instagram_requirement(self) -> None:
        plan = SearchPlan(
            city="Київ", niche="стоматологія",
            goal="стоматології, які мають Instagram",
            keywords=["стоматолог"],
        )
        with_ig = RawLead(name="Стоматологія A", niche="стоматологія", city="Київ",
                          instagram="https://instagram.com/a", phone="+380671112233")
        without_ig = RawLead(name="Стоматологія B", niche="стоматологія", city="Київ",
                             phone="+380671112244")

        result = _offline_filter().apply([with_ig, without_ig], plan, min_relevance=5)

        names = [item["lead"].name for item in result]
        self.assertIn("Стоматологія A", names)
        self.assertNotIn("Стоматологія B", names)

    def test_scores_every_lead_across_batches(self) -> None:
        leads = [RawLead(name=f"Лід {i}", niche="стоматологія", city="Київ") for i in range(30)]
        result = _offline_filter().apply(leads, self._plan(), min_relevance=0)
        self.assertEqual(len(result), 30)
        self.assertTrue(all("relevance" in item and "reason" in item for item in result))


if __name__ == "__main__":
    unittest.main()
