"""Tests for robust website fetching."""

import unittest
from http.client import IncompleteRead
from unittest.mock import patch

from app.integrations.website_fetcher import WebsiteFetcher


class _Response:
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        raise IncompleteRead(b"<html>Email: hello@example.com</html>", 1000)


class WebsiteFetcherTests(unittest.TestCase):
    def test_fetch_uses_partial_html_on_incomplete_read(self) -> None:
        with patch("app.integrations.website_fetcher.urlopen", return_value=_Response()):
            html = WebsiteFetcher(timeout=1, max_pages=1).fetch("https://example.org")

        self.assertIn("hello@example.com", html)

    def test_fetch_pages_discovers_contact_links_from_homepage(self) -> None:
        responses = {
            "https://beauty.example/": "<a href='/kontakty'>Контакти</a>",
            "https://beauty.example/kontakty": "Phone: +380 67 111 22 33",
        }

        def fake_fetch(url: str) -> str:
            return responses.get(url, "")

        fetcher = WebsiteFetcher(timeout=1, max_pages=2)
        fetcher.fetch = fake_fetch

        pages = fetcher.fetch_pages("https://beauty.example")

        self.assertIn("https://beauty.example/", pages)
        self.assertIn("https://beauty.example/kontakty", pages)


if __name__ == "__main__":
    unittest.main()
