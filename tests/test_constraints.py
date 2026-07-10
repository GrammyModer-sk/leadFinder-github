"""Tests for hard-requirement extraction and enforcement."""

import unittest

from app.models.lead import EnrichedLead, RawLead
from app.services.constraint_filter import ConstraintFilter
from app.services.constraints import describe_constraints, extract_constraints_from_text


class ConstraintExtractionTests(unittest.TestCase):
    def test_extracts_instagram_requirement(self) -> None:
        c = extract_constraints_from_text("стоматології, які мають Instagram для запису")
        self.assertTrue(c.get("instagram"))

    def test_extracts_min_rating_and_phone(self) -> None:
        c = extract_constraints_from_text("кав'ярні з рейтингом від 4.7 і телефоном")
        self.assertEqual(c.get("min_rating"), 4.7)
        self.assertTrue(c.get("phone"))

    def test_extracts_no_website(self) -> None:
        c = extract_constraints_from_text("барбершопи без сайту")
        self.assertEqual(c.get("website"), "excluded")

    def test_extracts_exclude_chains(self) -> None:
        c = extract_constraints_from_text("приватні маленькі клініки, не мережі")
        self.assertTrue(c.get("exclude_chains"))

    def test_no_constraints_for_plain_request(self) -> None:
        c = extract_constraints_from_text("стоматології в Києві")
        self.assertEqual(c, {})

    def test_describe_is_human_readable(self) -> None:
        text = describe_constraints({"instagram": True, "min_rating": 4.7}, "ua")
        self.assertIn("Instagram", text)
        self.assertIn("4.7", text)


class ConstraintFilterTests(unittest.TestCase):
    def _lead(self, **kwargs) -> RawLead:
        base = dict(name="Тест", niche="стоматологія", city="Київ")
        base.update(kwargs)
        return RawLead(**base)

    def test_instagram_requirement_drops_leads_without_it(self) -> None:
        good = self._lead(name="A", instagram="https://instagram.com/a")
        bad = self._lead(name="B")
        kept, dropped = ConstraintFilter().apply([good, bad], {"instagram": True})
        self.assertEqual([l.name for l in kept], ["A"])
        self.assertEqual(len(dropped), 1)
        self.assertIn("Instagram", dropped[0][1])

    def test_min_rating_enforced(self) -> None:
        good = self._lead(name="A", rating=4.8)
        low = self._lead(name="B", rating=4.2)
        none = self._lead(name="C")
        kept, dropped = ConstraintFilter().apply([good, low, none], {"min_rating": 4.7})
        self.assertEqual([l.name for l in kept], ["A"])
        self.assertEqual(len(dropped), 2)

    def test_website_excluded(self) -> None:
        with_site = self._lead(name="A", website="https://a.ua")
        without = self._lead(name="B")
        kept, _ = ConstraintFilter().apply([with_site, without], {"website": "excluded"})
        self.assertEqual([l.name for l in kept], ["B"])

    def test_exclude_chains_by_reviews(self) -> None:
        chain = self._lead(name="Мережа", reviews_count=3000)
        small = self._lead(name="Локальна", reviews_count=80)
        kept, _ = ConstraintFilter().apply([chain, small], {"exclude_chains": True})
        self.assertEqual([l.name for l in kept], ["Локальна"])

    def test_no_constraints_keeps_all(self) -> None:
        leads = [self._lead(name="A"), self._lead(name="B")]
        kept, dropped = ConstraintFilter().apply(leads, {})
        self.assertEqual(len(kept), 2)
        self.assertEqual(dropped, [])

    def test_works_on_enriched_leads(self) -> None:
        lead = EnrichedLead(name="A", source="google_maps", rating=4.9, phone="+380671112233")
        kept, _ = ConstraintFilter().apply([lead], {"min_rating": 4.5, "phone": True})
        self.assertEqual(len(kept), 1)


if __name__ == "__main__":
    unittest.main()
