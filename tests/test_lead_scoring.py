"""Tests for deterministic fallback lead scoring."""

import unittest

from app.models.lead import RawLead
from app.services.lead_scorer import LeadScorer


class LeadScoringTests(unittest.TestCase):
    def test_service_business_scores_higher_than_bad_lead(self) -> None:
        scorer = LeadScorer()
        good = RawLead(
            name="Ремонт телефонов ProFix",
            niche="ремонт телефонов",
            city="Киев",
            phone="+380 67 111 22 33",
            website="https://example.com",
            rating=4.8,
            reviews_count=120,
            raw_description="Ремонт, запись, консультации, срочные заявки.",
            source="mock",
        )
        bad = RawLead(
            name="MegaBank отделение",
            niche="банк",
            city="Киев",
            website="https://bank.example",
            reviews_count=2000,
            raw_description="Банк, крупная сеть.",
            source="mock",
        )

        self.assertGreater(scorer.score(good), scorer.score(bad))
        self.assertIn(scorer.analyze(good, use_ai=False)["lead_quality"], {"medium", "good", "excellent"})


if __name__ == "__main__":
    unittest.main()
