"""ClientDesk lead scoring service."""

from __future__ import annotations

import json
from typing import Any, Optional

from app.integrations.openai_client import OpenAIClient
from app.models.lead import RawLead
from app.utils.text_cleaner import clean_text


class LeadScorer:
    """Score leads with OpenAI when available and deterministic fallback otherwise."""

    service_keywords = {
        "ремонт",
        "сервис",
        "стомат",
        "клиник",
        "салон",
        "курсы",
        "школа",
        "доставка",
        "авто",
        "вет",
        "юрист",
        "консульта",
        "запис",
        "cleaning",
        "repair",
        "service",
        "clinic",
        "salon",
    }
    bad_keywords = {
        "банк",
        "bank",
        "гос",
        "держ",
        "министер",
        "университет",
        "благотвор",
        "non-profit",
        "ngo",
        "mega",
        "сеть",
    }
    pain_keywords = {"заяв", "запис", "консульта", "менедж", "вопрос", "ремонт", "диагност", "сроч", "доставка"}

    def __init__(self, openai_client: Optional[OpenAIClient] = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def score(self, lead: Any) -> int:
        """Return only the deterministic fallback score for compatibility with older tests."""
        raw_lead = self._coerce_lead(lead)
        return int(self.analyze(raw_lead, use_ai=False)["lead_score"])

    def analyze(self, lead: RawLead, language: str = "ru", use_ai: bool = True, intent: str = "") -> dict[str, Any]:
        """Return scoring details for one lead."""
        if use_ai and self.openai_client.available:
            ai_result = self._ai_analyze(lead, language, intent)
            if ai_result is not None:
                return ai_result
        return self._fallback_analyze(lead, language)

    def _ai_analyze(self, lead: RawLead, language: str, intent: str = "") -> Optional[dict[str, Any]]:
        system_prompt = (
            "You are a strict B2B lead analyst for ClientDesk AI. "
            "Return only valid JSON with keys: lead_score, lead_quality, lead_reason, "
            "pain_points, offer_angle, recommended_product, niche_fit, contactability, "
            "automation_need, budget_potential, urgency. Scores must be integers 0-10."
        )
        intent_line = f"User's specific goal for this search: {intent}\n" if intent else ""
        user_prompt = (
            "Evaluate whether this local business is a strong prospect for an "
            "AI/Telegram administrator that collects inbound requests, asks clarifying "
            "questions, sends a ready lead to a manager, and saves it to a table/CRM.\n"
            f"{intent_line}"
            f"Language for text fields: {language}\n"
            f"Lead JSON:\n{json.dumps(lead.to_dict(), ensure_ascii=False)}"
        )
        data = self.openai_client.generate_json(system_prompt, user_prompt)
        if not data:
            return None
        try:
            lead_score = self._clamp_score(data.get("lead_score"))
            return {
                "lead_score": lead_score,
                "lead_quality": self._quality(lead_score),
                "lead_reason": clean_text(str(data.get("lead_reason") or "")),
                "pain_points": [clean_text(str(item)) for item in data.get("pain_points", [])][:5],
                "offer_angle": clean_text(str(data.get("offer_angle") or "")),
                "recommended_product": clean_text(
                    str(data.get("recommended_product") or "AI/Telegram-administrator for inbound leads")
                ),
                "niche_fit": self._clamp_score(data.get("niche_fit")),
                "contactability": self._clamp_score(data.get("contactability")),
                "automation_need": self._clamp_score(data.get("automation_need")),
                "budget_potential": self._clamp_score(data.get("budget_potential")),
                "urgency": self._clamp_score(data.get("urgency")),
            }
        except (TypeError, ValueError):
            return None

    def _fallback_analyze(self, lead: RawLead, language: str) -> dict[str, Any]:
        haystack = " ".join(
            clean_text(value).lower()
            for value in [lead.name, lead.niche, lead.raw_description, lead.address]
            if value
        )
        contactability = min(
            10,
            (3 if lead.phone else 0)
            + (3 if lead.website else 0)
            + (2 if lead.instagram else 0)
            + (2 if lead.telegram else 0)
            + (2 if lead.email else 0),
        )
        niche_fit = 7 if any(keyword in haystack for keyword in self.service_keywords) else 4
        automation_need = min(10, 4 + sum(1 for keyword in self.pain_keywords if keyword in haystack))

        reviews = lead.reviews_count or 0
        if 10 <= reviews <= 500:
            budget_potential = 8
        elif 1 <= reviews < 10:
            budget_potential = 4
        elif 500 < reviews <= 1500:
            budget_potential = 6
        else:
            budget_potential = 5 if reviews == 0 else 3

        urgency = min(
            10,
            4 + (2 if "сроч" in haystack else 0) + (2 if "заяв" in haystack else 0) + (2 if lead.phone else 0),
        )
        if lead.rating and lead.rating >= 4.4:
            budget_potential = min(10, budget_potential + 1)
        if any(keyword in haystack for keyword in self.bad_keywords):
            niche_fit = max(0, niche_fit - 5)
            automation_need = max(0, automation_need - 3)
            budget_potential = max(0, budget_potential - 3)
        if contactability == 0:
            niche_fit = max(0, niche_fit - 2)

        overall = round(
            niche_fit * 0.25
            + contactability * 0.2
            + automation_need * 0.25
            + budget_potential * 0.2
            + urgency * 0.1
        )
        overall = self._clamp_score(overall)
        return {
            "lead_score": overall,
            "lead_quality": self._quality(overall),
            "lead_reason": self._reason(overall, language),
            "pain_points": self._pain_points(language),
            "offer_angle": self._offer_angle(lead, language),
            "recommended_product": (
                "AI/Telegram-администратор заявок"
                if language == "ru"
                else "AI/Telegram-адміністратор заявок"
            ),
            "niche_fit": niche_fit,
            "contactability": contactability,
            "automation_need": automation_need,
            "budget_potential": budget_potential,
            "urgency": urgency,
        }

    def _reason(self, score: int, language: str) -> str:
        if language == "ua":
            return (
                f"Оцінка {score}/10: локальний сервісний бізнес з ознаками вхідних звернень; "
                "перспективність залежить від контактів, відгуків і потреби в автоматизації."
            )
        return (
            f"Оценка {score}/10: локальный сервисный бизнес с признаками входящих заявок; "
            "качество зависит от контактов, отзывов и потребности в автоматизации."
        )

    def _pain_points(self, language: str) -> list[str]:
        if language == "ua":
            return [
                "однотипні питання від клієнтів",
                "потрібно уточнювати деталі заявки перед менеджером",
                "частина звернень може губитися в месенджерах або дзвінках",
            ]
        return [
            "много однотипных вопросов от клиентов",
            "нужно уточнять детали заявки до передачи менеджеру",
            "часть обращений может теряться в мессенджерах или звонках",
        ]

    def _offer_angle(self, lead: RawLead, language: str) -> str:
        niche = lead.niche or "вашего сервиса"
        if language == "ua":
            return f"AI-адміністратор, який збирає дані заявки для {niche} і передає менеджеру готовий запит."
        return f"AI-администратор, который собирает данные заявки для {niche} и передает менеджеру готовый запрос."

    @staticmethod
    def _quality(score: int) -> str:
        if score >= 9:
            return "excellent"
        if score >= 7:
            return "good"
        if score >= 4:
            return "medium"
        return "bad"

    @staticmethod
    def _clamp_score(value: Any) -> int:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError):
            number = 0
        return max(0, min(10, number))

    @staticmethod
    def _coerce_lead(lead: Any) -> RawLead:
        if isinstance(lead, RawLead):
            return lead
        if isinstance(lead, dict):
            return RawLead(name=str(lead.get("name") or "Unknown lead"), **{k: v for k, v in lead.items() if k != "name"})
        return RawLead(name=str(lead or "Unknown lead"))
