"""Outreach message generation."""

from __future__ import annotations

import json
from typing import Any, Optional

from app.integrations.openai_client import OpenAIClient
from app.models.lead import RawLead
from app.utils.text_cleaner import clean_text


class MessageGenerator:
    """Generate concise, non-spam outreach drafts."""

    def __init__(self, openai_client: Optional[OpenAIClient] = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def generate(
        self,
        lead: RawLead,
        analysis: Optional[dict[str, Any]] = None,
        language: str = "ru",
        use_ai: bool = True,
    ) -> str:
        """Return an outreach draft for the lead."""
        if use_ai and self.openai_client.available:
            message = self._ai_generate(lead, analysis or {}, language)
            if message:
                return message
        return self._fallback_message(lead, analysis or {}, language)

    def _ai_generate(self, lead: RawLead, analysis: dict[str, Any], language: str) -> Optional[str]:
        system_prompt = (
            "You write short, ethical B2B outreach drafts. Return JSON with one key: message. "
            "Do not promise guaranteed profit. Do not sound aggressive. Keep it concise and personalized."
        )
        user_prompt = (
            f"Language: {language}. Soft CTA: ask whether to send a short demo.\n"
            f"Lead: {json.dumps(lead.to_dict(), ensure_ascii=False)}\n"
            f"Analysis: {json.dumps(analysis, ensure_ascii=False)}"
        )
        data = self.openai_client.generate_json(system_prompt, user_prompt)
        if not data:
            return None
        message = clean_text(str(data.get("message") or ""))
        return message if 20 <= len(message) <= 900 else None

    def _fallback_message(self, lead: RawLead, analysis: dict[str, Any], language: str) -> str:
        niche = lead.niche or "вашего сервиса"
        city = lead.city or "вашем городе"
        offer = analysis.get("offer_angle") or (
            "AI/Telegram-администратор, который собирает данные заявки и передает менеджеру готовый запрос"
        )
        if language == "ua":
            return (
                f"Вітаю. Побачив ваш сервіс у ніші {niche} в місті {city}.\n\n"
                "Ймовірно, у вас є типові звернення: що потрібно, терміновість, район, телефон, деталі заявки.\n\n"
                f"Я роблю {offer}. Скинути коротке демо, як це може працювати для вашого сервісу?"
            )
        return (
            f"Привет. Увидел ваш сервис в нише {niche} в городе {city}.\n\n"
            "Скорее всего, у вас есть однотипные заявки: что нужно, срочность, район, телефон, детали обращения.\n\n"
            f"Я делаю {offer}. Скинуть короткое демо, как это может работать для вашего сервиса?"
        )
