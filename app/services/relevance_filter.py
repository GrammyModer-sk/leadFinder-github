"""Relevance filtering: keep only leads that match the user's request.

Each lead is scored 0-10 against the request (including requirements the user
wrote in their own words). Scoring runs in small batches so the JSON response
stays within the token budget; a deterministic keyword scorer is used when no
model key is available.
"""

from __future__ import annotations

import json
from typing import Optional

from config.settings import settings
from app.integrations.openai_client import OpenAIClient
from app.models.lead import RawLead
from app.services.ai_query_planner import SearchPlan
from app.utils.logger import get_logger
from app.utils.text_cleaner import clean_text


class RelevanceFilter:
    """Score and filter leads against a SearchPlan."""

    batch_size = 12

    def __init__(self, openai_client: Optional[OpenAIClient] = None) -> None:
        self.openai_client = openai_client or OpenAIClient()
        self.logger = get_logger(__name__)

    def apply(self, leads: list, plan: SearchPlan, min_relevance: Optional[int] = None) -> list:
        """Return leads (as RawLead) annotated with relevance, keeping strong matches.

        Result items are dicts: {"lead": RawLead, "relevance": int, "reason": str}.
        """
        if not leads:
            return []
        threshold = settings.min_relevance if min_relevance is None else min_relevance

        scores = self._score_all(leads, plan)
        annotated = [
            {"lead": lead, "relevance": relevance, "reason": reason}
            for lead, (relevance, reason) in zip(leads, scores)
        ]

        keep = [item for item in annotated if item["relevance"] >= threshold]
        if keep:
            keep.sort(key=lambda item: item["relevance"], reverse=True)
            return keep
        annotated.sort(key=lambda item: item["relevance"], reverse=True)
        return annotated[: max(1, min(len(annotated), 5))]

    def _score_all(self, leads: list, plan: SearchPlan) -> list:
        """Score every lead, using batched model calls with a deterministic fallback."""
        use_ai = settings.ai_relevance_enabled and self.openai_client.available
        results: list = [None] * len(leads)
        for start in range(0, len(leads), self.batch_size):
            batch = leads[start : start + self.batch_size]
            batch_scores = None
            if use_ai:
                batch_scores = self._ai_scores(batch, plan)
            if batch_scores is None:
                batch_scores = self._fallback_scores(batch, plan)
            for offset, score in enumerate(batch_scores):
                results[start + offset] = score
        return [score if score is not None else (0, "") for score in results]


    def _ai_scores(self, leads: list, plan: SearchPlan) -> Optional[list]:
        items = []
        for index, lead in enumerate(leads):
            items.append(
                {
                    "id": index,
                    "name": lead.name,
                    "niche": lead.niche,
                    "city": lead.city,
                    "description": clean_text(lead.raw_description or "")[:240],
                    "address": lead.address,
                    "has_website": bool(lead.website),
                    "has_instagram": bool(lead.instagram),
                    "has_telegram": bool(lead.telegram),
                    "has_phone": bool(lead.phone),
                    "has_email": bool(lead.email),
                    "rating": lead.rating,
                    "reviews": lead.reviews_count,
                }
            )
        request = plan.goal or plan.intent or plan.niche
        system_prompt = (
            "You rank sales leads by how well each one matches the user's request. "
            "Return ONLY valid JSON: {\"results\": [{\"id\": int, \"relevance\": int 0-10, "
            "\"reason\": short string}]}, one entry per lead id you were given. "
            "Rules: (1) The user's request may contain HARD requirements — e.g. must have "
            "Instagram/Telegram/phone/website, must NOT have a website, minimum rating, "
            "'small/private' vs 'chain', a specific sub-niche. If a lead clearly VIOLATES a "
            "hard requirement, score it 0-3, no matter how good it otherwise looks. "
            "(2) Give high scores (8-10) only to leads that fit the niche AND satisfy the "
            "stated requirements and could use an AI/Telegram request administrator. "
            "(3) Score marketplaces, aggregators, catalogs, job posts, government, and "
            "unrelated niches 0-3. Write the reason in the user's language and mention the "
            "decisive factor (e.g. 'немає Instagram', 'велика мережа', 'підходить')."
        )
        user_prompt = (
            f"USER REQUEST (verbatim, obey it exactly): {request}\n"
            f"Niche: {plan.niche}\nCity: {plan.city}\n"
            f"Positive signals: {', '.join(plan.keywords) or '(none)'}\n"
            f"Negative signals: {', '.join(plan.negative_keywords) or '(none)'}\n"
            f"Reason language: {plan.language}\n"
            f"Leads to score ({len(items)}):\n{json.dumps(items, ensure_ascii=False)}"
        )
        data = self.openai_client.generate_json(system_prompt, user_prompt, max_tokens=1400)
        if not data or not isinstance(data.get("results"), list):
            return None

        by_id: dict = {}
        for entry in data["results"]:
            if not isinstance(entry, dict):
                continue
            try:
                lead_id = int(entry.get("id"))
            except (TypeError, ValueError):
                continue
            by_id[lead_id] = (
                self._clamp(entry.get("relevance")),
                clean_text(str(entry.get("reason") or "")),
            )
        if not by_id:
            return None

        fallback = self._fallback_scores(leads, plan)
        return [by_id.get(index, fallback[index]) for index in range(len(leads))]


    def _fallback_scores(self, leads: list, plan: SearchPlan) -> list:
        keywords = [k for k in plan.keywords if k]
        negatives = [n for n in plan.negative_keywords if n]
        niche_words = [w for w in (plan.niche or "").lower().split() if len(w) > 2]
        goal = (plan.goal or plan.intent or "").lower()
        wants = self._contact_requirements(goal)
        results = []
        for lead in leads:
            haystack = " ".join(
                clean_text(v).lower()
                for v in [lead.name, lead.niche, lead.raw_description, lead.address, lead.website]
                if v
            )
            score = 5
            hits = sum(1 for word in niche_words if word in haystack)
            score += min(3, hits)
            score += min(2, sum(1 for kw in keywords if kw in haystack))
            if any(neg in haystack for neg in negatives):
                score -= 5
            if lead.phone or lead.website or lead.telegram or lead.instagram:
                score += 1

            violated = self._violates_requirements(lead, wants)
            reason = "Оцінка за збігом ключових слів ніші та намірів."
            if any(neg in haystack for neg in negatives):
                reason = "Схоже на нерелевантний результат (стоп-слова)."
            if violated:
                score = min(score, 2)
                reason = f"Не відповідає умові: {violated}."
            results.append((self._clamp(score), reason))
        return results

    @staticmethod
    def _contact_requirements(goal: str) -> dict:
        """Detect simple hard requirements the fallback can enforce on structured fields."""
        wants: dict = {}
        if "instagram" in goal or "інстаг" in goal or "инстаг" in goal:
            wants["instagram"] = True
        if "telegram" in goal or "телеграм" in goal:
            wants["telegram"] = True
        if "без сайт" in goal or "нема сайт" in goal or "без веб" in goal:
            wants["website"] = False
        elif "сайт" in goal or "веб" in goal:
            wants["website"] = True
        if "телефон" in goal or "подзвон" in goal or "phone" in goal:
            wants["phone"] = True
        return wants

    @staticmethod
    def _violates_requirements(lead: RawLead, wants: dict) -> str:
        checks = {
            "instagram": (bool(lead.instagram), "потрібен Instagram"),
            "telegram": (bool(lead.telegram), "потрібен Telegram"),
            "phone": (bool(lead.phone), "потрібен телефон"),
        }
        for field, want in wants.items():
            if field == "website":
                if want and not lead.website:
                    return "потрібен сайт"
                if not want and lead.website:
                    return "має бути без сайту"
                continue
            present, label = checks.get(field, (True, ""))
            if want and not present:
                return label
        return ""

    @staticmethod
    def _clamp(value) -> int:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError):
            number = 0
        return max(0, min(10, number))
