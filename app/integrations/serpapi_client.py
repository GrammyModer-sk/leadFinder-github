"""Small SerpApi client with retries and graceful fallback."""

from __future__ import annotations

import json
import random
import time
from http.client import HTTPException
from socket import timeout as SocketTimeout
from ssl import SSLError
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from config.settings import settings
from app.utils.logger import get_logger


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
    "ClientDesk LeadFinder/2.0 (+respectful; uses official SerpApi)",
]


class SerpApiClient:
    """Client for SerpApi JSON endpoints."""

    base_url = "https://serpapi.com/search.json"

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout: Optional[int] = None,
        retries: int = 2,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.serpapi_api_key
        self.timeout = timeout or settings.request_timeout
        self.retries = retries
        self.last_error_message = ""
        self.logger = get_logger(__name__)

    @property
    def available(self) -> bool:
        """Return True when real SerpApi calls can be made."""
        return bool(self.api_key)

    def google_maps_search(self, query: str, limit: int = 10, language: str = "ru") -> list[dict[str, Any]]:
        """Return Google Maps local results."""
        data = self._request(
            {
                "engine": "google_maps",
                "q": query,
                "type": "search",
                "hl": self._google_language(language),
                "gl": self._google_country(language),
            }
        )
        results = data.get("local_results") or data.get("place_results") or []
        if isinstance(results, dict):
            results = [results]
        return [item for item in results if isinstance(item, dict)][:limit]

    def local_search(self, query: str, limit: int = 10, language: str = "ru") -> list[dict[str, Any]]:
        """Return Google local pack ("local_results") businesses via the google engine."""
        data = self._request(
            {
                "engine": "google",
                "q": query,
                "hl": self._google_language(language),
                "gl": self._google_country(language),
                "num": min(max(limit, 1), 100),
            }
        )
        local = data.get("local_results")
        if isinstance(local, dict):
            places = local.get("places") or []
        elif isinstance(local, list):
            places = local
        else:
            places = []
        return [item for item in places if isinstance(item, dict)][:limit]

    def organic_search(self, query: str, limit: int = 10, language: str = "ru") -> list[dict[str, Any]]:
        """Return Google organic results."""
        data = self._request(
            {
                "engine": "google",
                "q": query,
                "hl": self._google_language(language),
                "gl": self._google_country(language),
                "num": min(max(limit, 1), 100),
            }
        )
        results = data.get("organic_results") or []
        return [item for item in results if isinstance(item, dict)][:limit]

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """Backward-compatible organic search method."""
        return self.organic_search(query, limit)

    def _request(self, params: dict[str, Any]) -> dict[str, Any]:
        self.last_error_message = ""
        if not self.available:
            self.last_error_message = "SERPAPI_API_KEY не знайдено."
            return {}

        request_params = {**params, "api_key": self.api_key}
        url = f"{self.base_url}?{urlencode(request_params)}"
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            try:
                request = Request(url, headers={"User-Agent": random.choice(USER_AGENTS)})
                with urlopen(request, timeout=self.timeout) as response:
                    payload = response.read().decode("utf-8")
                data = json.loads(payload)
                if "error" in data:
                    self.last_error_message = f"SerpApi повернув помилку: {data['error']}"
                    self.logger.warning("SerpApi повернув помилку: %s", data["error"])
                return data if isinstance(data, dict) else {}
            except HTTPError as exc:
                last_error = exc
                error_body = self._read_error_body(exc)
                if error_body:
                    self.last_error_message = f"SerpApi HTTP {exc.code}: {error_body}"
                    self.logger.warning("SerpApi HTTP %s: %s", exc.code, error_body)
                else:
                    self.last_error_message = f"Запит SerpApi не вдався: HTTP {exc.code}"
                    self.logger.warning("Запит SerpApi не вдався, спроба %s: %s", attempt + 1, exc)
                if attempt < self.retries:
                    time.sleep(1 + attempt)
            except (
                URLError,
                TimeoutError,
                SocketTimeout,
                SSLError,
                ConnectionError,
                HTTPException,
                OSError,
                UnicodeDecodeError,
                json.JSONDecodeError,
                ValueError,
            ) as exc:
                last_error = exc
                self.last_error_message = f"Запит SerpApi не вдався: {exc}"
                self.logger.warning("Запит SerpApi не вдався, спроба %s: %s", attempt + 1, exc)
                if attempt < self.retries:
                    time.sleep(1 + attempt)
        if last_error is not None:
            self.last_error_message = f"Запит SerpApi не вдався після повторів: {last_error}"
            self.logger.error("Запит SerpApi не вдався після повторів: %s", last_error)
        return {}

    @staticmethod
    def _google_language(language: str) -> str:
        """Map app language codes to Google hl parameter values."""
        mapping = {
            "ua": "uk",
            "uk": "uk",
            "ru": "ru",
            "en": "en",
        }
        return mapping.get((language or "").lower(), "uk")

    @staticmethod
    def _google_country(language: str) -> str:
        """Map app language codes to Google gl country values."""
        return (settings.country_code or "ua").lower()

    @staticmethod
    def _read_error_body(exc: HTTPError) -> str:
        try:
            raw = exc.read()
            if not raw:
                return ""
            text = raw.decode("utf-8", errors="ignore")
            return text[:1000]
        except Exception:
            return ""
