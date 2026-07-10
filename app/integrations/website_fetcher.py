"""Website fetching utilities with bounded, polite crawling."""

from __future__ import annotations

import gzip
import random
import re
import time
import zlib
from http.client import BadStatusLine, HTTPException, IncompleteRead, RemoteDisconnected
from socket import timeout as SocketTimeout
from ssl import SSLError
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlparse
from urllib.request import Request, urlopen

from config.settings import settings
from app.utils.logger import get_logger
from app.utils.validators import normalize_url


BROWSER_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
]


class WebsiteFetcher:
    """Download a small set of pages from a lead website."""

    contact_paths = [
        "/",
        "/contact",
        "/contacts",
        "/contact-us",
        "/kontakty",
        "/kontakti",
        "/контакти",
        "/контакты",
        "/about",
        "/about-us",
        "/pro-nas",
        "/ua/contacts",
        "/uk/contacts",
        "/ru/contacts",
    ]
    contact_link_re = re.compile(r"href=[\"']([^\"'#]+)[\"']", re.IGNORECASE)
    contact_tokens = (
        "contact",
        "contacts",
        "kontakty",
        "kontakti",
        "контакт",
        "контакти",
        "контакты",
        "zvyaz",
        "зв'яз",
        "about",
        "pro-nas",
    )
    max_bytes = 1_500_000

    def __init__(
        self,
        timeout: Optional[int] = None,
        max_pages: Optional[int] = None,
        delay: Optional[float] = None,
        retries: int = 1,
    ) -> None:
        self.timeout = timeout or settings.request_timeout
        self.max_pages = max_pages or settings.max_site_pages
        self.delay = settings.request_delay if delay is None else delay
        self.retries = retries
        self.logger = get_logger(__name__)
        self._last_fetch_ts = 0.0

    def fetch(self, url: str) -> str:
        """Fetch one URL and return HTML, or an empty string on failure.

        Uses a realistic browser User-Agent, gzip support, a polite delay between
        requests, and a small retry with backoff. This is robustness for flaky
        sites, not an anti-bot or CAPTCHA bypass.
        """
        normalized = normalize_url(url)
        if not normalized:
            return ""
        parsed = urlparse(normalized)
        if parsed.hostname and parsed.hostname.endswith((".local", ".example")):
            return ""
        safe_url = self._quote_url(normalized)

        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            self._respect_delay()
            try:
                request = Request(
                    safe_url,
                    headers={
                        "User-Agent": random.choice(BROWSER_USER_AGENTS),
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8,en;q=0.6",
                        "Accept-Encoding": "gzip, deflate, identity",
                        "Connection": "close",
                    },
                )
                with urlopen(request, timeout=self.timeout) as response:
                    content_type = response.headers.get("Content-Type", "")
                    if content_type and "text/html" not in content_type and "application/xhtml" not in content_type:
                        return ""
                    raw = self._read_response(response, normalized)
                    encoding = response.headers.get("Content-Encoding", "")
                return self._decode(raw, encoding)
            except (
                HTTPError,
                URLError,
                TimeoutError,
                SocketTimeout,
                ConnectionError,
                OSError,
                ValueError,
                SSLError,
                BadStatusLine,
                RemoteDisconnected,
                HTTPException,
            ) as exc:
                last_error = exc
                if attempt < self.retries and self._is_transient(exc):
                    time.sleep(self.delay * (attempt + 1))
                    continue
                self.logger.info("Не вдалося завантажити сайт %s: %s", normalized, exc)
                return ""
        if last_error is not None:
            self.logger.info("Не вдалося завантажити сайт %s: %s", normalized, last_error)
        return ""

    def _respect_delay(self) -> None:
        """Sleep so requests stay polite and spaced out."""
        if self.delay <= 0:
            return
        elapsed = time.monotonic() - self._last_fetch_ts
        if 0 < elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_fetch_ts = time.monotonic()

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        if isinstance(exc, HTTPError):
            return exc.code in {408, 429, 500, 502, 503, 504}
        return isinstance(exc, (URLError, TimeoutError, SocketTimeout, ConnectionError, RemoteDisconnected))

    @staticmethod
    def _decode(raw: bytes, encoding: str) -> str:
        data = raw
        encoding = (encoding or "").lower()
        try:
            if "gzip" in encoding:
                data = gzip.decompress(raw)
            elif "deflate" in encoding:
                try:
                    data = zlib.decompress(raw)
                except zlib.error:
                    data = zlib.decompress(raw, -zlib.MAX_WBITS)
        except (OSError, zlib.error):
            data = raw
        return data.decode("utf-8", errors="ignore")

    def fetch_pages(self, base_url: str) -> dict[str, str]:
        """Fetch homepage and common contact/about pages, bounded by max_pages."""
        normalized = normalize_url(base_url)
        if not normalized:
            return {}
        parsed = urlparse(normalized)
        root = f"{parsed.scheme}://{parsed.netloc}"
        pages: dict[str, str] = {}
        candidates = [urljoin(root, path) for path in self.contact_paths]
        seen_candidates: set[str] = set()

        while candidates and len(pages) < self.max_pages:
            page_url = candidates.pop(0)
            if page_url in pages or page_url in seen_candidates:
                continue
            seen_candidates.add(page_url)
            if not self._same_host(root, page_url):
                continue
            html = self.fetch(page_url)
            if not html:
                continue
            pages[page_url] = html
            for discovered_url in self._discover_contact_links(html, page_url):
                if len(pages) + len(candidates) >= max(self.max_pages * 3, self.max_pages):
                    break
                if discovered_url not in seen_candidates and discovered_url not in pages:
                    candidates.append(discovered_url)

        return pages

    def _read_response(self, response, url: str) -> bytes:
        try:
            return response.read(self.max_bytes)
        except IncompleteRead as exc:
            partial = exc.partial or b""
            if partial:
                self.logger.info(
                    "Сайт %s обірвав відповідь, використовую частину HTML (%s bytes).",
                    url,
                    len(partial),
                )
                return partial[: self.max_bytes]
            raise

    def _discover_contact_links(self, html: str, base_url: str) -> list[str]:
        links: list[str] = []
        for match in self.contact_link_re.finditer(html or ""):
            href = match.group(1).strip()
            if not href or href.startswith(("mailto:", "tel:", "javascript:")):
                continue
            href_lower = href.lower()
            if not any(token in href_lower for token in self.contact_tokens):
                continue
            full_url = urljoin(base_url, href)
            if self._same_host(base_url, full_url):
                links.append(full_url)
        return self._unique(links)

    @staticmethod
    def _same_host(base_url: str, candidate_url: str) -> bool:
        base = urlparse(base_url)
        candidate = urlparse(candidate_url)
        return bool(candidate.scheme in {"http", "https"} and candidate.netloc == base.netloc)

    @staticmethod
    def _unique(values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for value in values:
            if value not in seen:
                seen.add(value)
                result.append(value)
        return result

    @staticmethod
    def _quote_url(url: str) -> str:
        parsed = urlparse(url)
        return parsed._replace(path=quote(parsed.path), query=quote(parsed.query, safe="=&?/:+%")).geturl()
