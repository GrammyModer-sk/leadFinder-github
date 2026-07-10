"""Optional OpenAI client for JSON-first scoring, planning, and messaging."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Optional

from config.settings import settings
from app.utils.logger import get_logger


class OpenAIClient:
    """Thin wrapper around the OpenAI Python SDK with caching and safe fallback."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        retries: int = 2,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.model = model or settings.openai_model
        self.temperature = settings.ai_temperature if temperature is None else temperature
        self.retries = retries
        self.logger = get_logger(__name__)
        self._client = None
        self._cache: dict[str, Any] = {}
        if self.api_key:
            self._client = self._build_client()

    @property
    def available(self) -> bool:
        """Return True when OpenAI calls can be attempted."""
        return self._client is not None

    def complete(self, prompt: str) -> str:
        """Backward-compatible text completion helper."""
        data = self.generate_json("Return JSON with one key named response.", prompt)
        if isinstance(data, dict):
            return str(data.get("response", ""))
        return ""

    def chat(self, system_prompt: str, user_prompt: str, max_tokens: int = 900) -> str:
        """Ask the model for free-form text and return it, or empty string on failure."""
        if not self.available:
            return ""
        cache_key = self._cache_key("chat", system_prompt, user_prompt)
        if cache_key in self._cache:
            return self._cache[cache_key]
        content = self._call(system_prompt, user_prompt, max_tokens=max_tokens, as_json=False)
        text = content or ""
        self._cache[cache_key] = text
        return text

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1200,
    ) -> Optional[dict[str, Any]]:
        """Ask OpenAI for a JSON object and return parsed data (cached)."""
        if not self.available:
            return None
        cache_key = self._cache_key("json", system_prompt, user_prompt)
        if cache_key in self._cache:
            return self._cache[cache_key]

        content = self._call(system_prompt, user_prompt, max_tokens=max_tokens, as_json=True)
        if not content:
            return None
        try:
            parsed = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            parsed = self._loads_loose(content)
        result = parsed if isinstance(parsed, dict) else None
        if result is not None:
            self._cache[cache_key] = result
        return result

    def _call(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        as_json: bool,
    ) -> Optional[str]:
        """Perform one chat completion with retries and graceful failure."""
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            try:
                kwargs: dict[str, Any] = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": self.temperature,
                    "max_tokens": max_tokens,
                }
                if as_json:
                    kwargs["response_format"] = {"type": "json_object"}
                response = self._client.chat.completions.create(**kwargs)
                return response.choices[0].message.content or ""
            except Exception as exc:
                last_error = exc
                self.logger.warning(
                    "OpenAI call failed (attempt %s/%s): %s", attempt + 1, self.retries + 1, exc
                )
                if attempt < self.retries:
                    time.sleep(1 + attempt)
        if last_error is not None:
            self.logger.warning("OpenAI unavailable, deterministic fallback will be used.")
        return None

    @staticmethod
    def _loads_loose(content: str) -> Optional[dict[str, Any]]:
        """Best-effort recovery of a JSON object embedded in extra text."""
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            parsed = json.loads(content[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, TypeError):
            return None

    @staticmethod
    def _cache_key(kind: str, system_prompt: str, user_prompt: str) -> str:
        digest = hashlib.sha256(f"{kind}\n{system_prompt}\n{user_prompt}".encode("utf-8")).hexdigest()
        return f"{kind}:{digest}"

    def _build_client(self):
        try:
            from openai import OpenAI
        except ImportError:
            self.logger.warning("OPENAI_API_KEY is set, but the openai package is not installed.")
            return None
        try:
            return OpenAI(api_key=self.api_key)
        except Exception as exc:
            self.logger.warning("OpenAI client could not be initialized: %s", exc)
            return None
