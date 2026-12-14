"""Tests for website contact extraction."""

import unittest

from app.services.contact_extractor import ContactExtractor


class ContactExtractorTests(unittest.TestCase):
    def test_extracts_contacts_and_social_links(self) -> None:
        html = """
        <a href="/contacts">Contacts</a>
        Email: hello@example.com
        Phone: +380 67 111 22 33
        <a href="https://instagram.com/profix">Instagram</a>
        <a href="https://t.me/profix">Telegram</a>
        """
        data = ContactExtractor().extract(html, "https://example.com")

        self.assertEqual(data["emails"], ["hello@example.com"])
        self.assertIn("+380 67 111 22 33", data["phones"])
        self.assertEqual(data["instagram"], ["https://instagram.com/profix"])
        self.assertEqual(data["telegram"], ["https://t.me/profix"])
        self.assertEqual(data["contact_pages"], ["https://example.com/contacts"])

    def test_extracts_mailto_and_tel_links(self) -> None:
        html = """
        <a href="mailto:booking@salon.ua?subject=Запис">Email</a>
        <a href="tel:+380671112233">Call</a>
        """
        data = ContactExtractor().extract(html, "https://salon.ua")

        self.assertEqual(data["emails"], ["booking@salon.ua"])
        self.assertEqual(data["phones"], ["+380 67 111 22 33"])

    def test_handles_mixed_case_social_and_scheme_links(self) -> None:
        html = """
        <a href="MAILTO:contact@salon.ua">Email</a>
        <a href="TEL:+380671112233">Call</a>
        <a href="JavaScript:void(0)">Noop</a>
        <a href="HTTPS://Instagram.com/profix">Instagram</a>
        <a href="https://T.ME/profix">Telegram</a>
        <a href="https://Facebook.com/profix">Facebook</a>
        """
        data = ContactExtractor().extract(html, "https://salon.ua")

        self.assertEqual(data["emails"], ["contact@salon.ua"])
        self.assertEqual(data["phones"], ["+380 67 111 22 33"])
        self.assertEqual(data["instagram"], ["https://Instagram.com/profix"])
        self.assertEqual(data["telegram"], ["https://T.ME/profix"])
        self.assertEqual(data["facebook"], ["https://Facebook.com/profix"])
        self.assertEqual(data["contact_pages"], [])


if __name__ == "__main__":
    unittest.main()
