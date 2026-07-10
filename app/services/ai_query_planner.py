"""Search planner: turn a free-form request into concrete search queries."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Optional

from config.settings import settings
from app.integrations.openai_client import OpenAIClient
from app.models.lead import SearchQuery
from app.services.constraints import (
    extract_constraints_from_text,
    merge_constraints,
    normalize_ai_constraints,
)
from app.utils.logger import get_logger
from app.utils.text_cleaner import clean_text


@dataclass
class SearchPlan:
    """Structured, executable search plan produced from a user request."""

    city: str
    niche: str
    intent: str = ""
    goal: str = ""
    language: str = "ua"
    maps_queries: list = field(default_factory=list)
    local_queries: list = field(default_factory=list)
    organic_queries: list = field(default_factory=list)
    keywords: list = field(default_factory=list)
    negative_keywords: list = field(default_factory=list)
    constraints: dict = field(default_factory=dict)
    summary: str = ""
    used_ai: bool = False

    def queries_for(self, kind: str) -> list:
        """Return the query list for 'maps', 'local' or 'organic'."""
        mapping = {
            "maps": self.maps_queries,
            "local": self.local_queries,
            "organic": self.organic_queries,
        }
        return [q for q in mapping.get(kind, []) if q]


class AIQueryPlanner:
    """Build a SearchPlan using the model when available, deterministic otherwise."""

    def __init__(self, openai_client: Optional[OpenAIClient] = None) -> None:
        self.openai_client = openai_client or OpenAIClient()
        self.logger = get_logger(__name__)

    def plan(self, query: SearchQuery) -> SearchPlan:
        """Return an executable search plan for the query."""
        max_queries = max(2, settings.ai_max_queries)
        if settings.ai_planner_enabled and self.openai_client.available:
            ai_plan = self._ai_plan(query, max_queries)
            if ai_plan is not None:
                return ai_plan
        return self._fallback_plan(query, max_queries)


    def _ai_plan(self, query: SearchQuery, max_queries: int) -> Optional[SearchPlan]:
        goal = self._goal_text(query)
        system_prompt = (
            "You are a senior lead-generation research strategist. "
            "The user wants to find LOCAL service businesses that are good prospects "
            "for an AI/Telegram administrator that handles inbound client requests. "
            "Read the user's plain-language goal and output ONLY valid JSON with keys: "
            "normalized_niche (string), city (string), intent (string, what the user really wants), "
            "maps_queries (array of search strings for Google Maps), "
            "local_queries (array of local-intent search strings), "
            "organic_queries (array of web search strings, may use operators like site: or inurl:), "
            "keywords (array of positive relevance words), "
            "negative_keywords (array of words that mean a bad-fit result), "
            "constraints (object with the user's HARD requirements: requires_instagram bool, "
            "requires_telegram bool, requires_phone bool, requires_email bool, "
            "website one of 'required'/'excluded'/'any', min_rating number 0-5 or null, "
            "min_reviews integer or null, exclude_chains bool — set a flag ONLY when the user "
            "explicitly asked for it, otherwise false/null/'any'), "
            "summary (one short sentence, in the user's language, describing what you understood). "
            f"Produce at most {max_queries} items per query array. Reuse the given city in every query. "
            "Queries must be realistic phrases a person would type, in the target language."
        )
        user_prompt = (
            f"Target language for text/queries: {self._language_name(query.language)}.\n"
            f"City: {query.city or '(not specified)'}\n"
            f"Niche: {query.niche or '(not specified)'}\n"
            f"User goal / interests: {goal or '(not specified)'}\n"
            "Return the JSON plan now."
        )
        data = self.openai_client.generate_json(system_prompt, user_prompt)
        if not data:
            return None
        try:
            plan = SearchPlan(
                city=clean_text(str(data.get("city") or query.city)) or query.city,
                niche=clean_text(str(data.get("normalized_niche") or query.niche)) or query.niche,
                intent=clean_text(str(data.get("intent") or query.intent or query.interests)),
                goal=goal,
                language=query.language,
                maps_queries=self._clean_list(data.get("maps_queries"), max_queries),
                local_queries=self._clean_list(data.get("local_queries"), max_queries),
                organic_queries=self._clean_list(data.get("organic_queries"), max_queries),
                keywords=self._clean_list(data.get("keywords"), 20, lower=True),
                negative_keywords=self._clean_list(data.get("negative_keywords"), 20, lower=True),
                constraints=merge_constraints(
                    normalize_ai_constraints(data.get("constraints")),
                    extract_constraints_from_text(goal),
                ),
                summary=clean_text(str(data.get("summary") or "")),
                used_ai=True,
            )
        except (TypeError, ValueError) as exc:
            self.logger.warning("Plan parsing failed, using fallback: %s", exc)
            return None

        if not any([plan.maps_queries, plan.local_queries, plan.organic_queries]):
            return None
        fallback = self._fallback_plan(query, max_queries)
        plan.maps_queries = plan.maps_queries or fallback.maps_queries
        plan.local_queries = plan.local_queries or fallback.local_queries
        plan.organic_queries = plan.organic_queries or fallback.organic_queries
        plan.keywords = plan.keywords or fallback.keywords
        return plan


    def _fallback_plan(self, query: SearchQuery, max_queries: int) -> SearchPlan:
        city = query.city or "Київ"
        niche = query.niche or self._niche_from_interests(query) or "локальний бізнес"
        intent = clean_text(query.intent or query.interests)

        maps_templates = [
            "{niche} {city}",
            "{niche} поруч {city}",
            "кращий {niche} {city}",
            "{niche} відгуки {city}",
            "{niche} центр {city}",
        ]
        local_templates = [
            "{niche} {city}",
            "{niche} біля мене {city}",
            "{niche} район {city}",
            "{niche} каталог {city}",
        ]
        organic_templates = [
            "{niche} {city} site:.ua",
            "{niche} {city} instagram",
            "{niche} {city} telegram",
            "{niche} {city} контакти",
            "{niche} {city} записатися",
        ]

        def render(templates: list) -> list:
            rendered = [t.format(niche=niche, city=city) for t in templates]
            return self._dedupe(rendered)[:max_queries]

        keywords = self._dedupe(
            [w for w in niche.lower().split() if len(w) > 2]
            + [w for w in intent.lower().split() if len(w) > 3]
        )
        plan = SearchPlan(
            city=city,
            niche=niche,
            intent=intent,
            goal=clean_text(query.interests or query.intent),
            language=query.language,
            maps_queries=render(maps_templates),
            local_queries=render(local_templates),
            organic_queries=render(organic_templates),
            keywords=keywords[:20],
            negative_keywords=[
                "вакансі", "робота", "wikipedia", "youtube", "olx", "prom.ua", "rozetka",
                "банк", "державн", "міністерств",
            ],
            constraints=extract_constraints_from_text(clean_text(query.interests or query.intent)),
            summary=(
                f"Шукаю '{niche}' у місті {city}"
                + (f" з фокусом на: {intent}" if intent else "")
                + " (за шаблонами)."
            ),
            used_ai=False,
        )
        return plan


    @staticmethod
    def _goal_text(query: SearchQuery) -> str:
        parts = [query.interests, query.intent]
        return clean_text(" ".join(p for p in parts if p))

    @staticmethod
    def _niche_from_interests(query: SearchQuery) -> str:
        """Best-effort short niche from a plain-language description."""
        text = clean_text(query.interests or query.intent)
        if not text:
            return ""
        stop = {
            "яким", "який", "яка", "які", "потрібен", "потрібно", "потрібна", "нужен", "нужна",
            "нужно", "для", "бот", "клієнтів", "клиентов", "запису", "записи", "які", "що",
            "в", "у", "и", "і", "та", "on", "the", "a", "an",
        }
        words = [w for w in text.split() if w.lower() not in stop]
        return " ".join(words[:3]) if words else text[:40]

    @staticmethod
    def _language_name(language: str) -> str:
        return "Ukrainian" if (language or "").lower() in {"ua", "uk"} else "Russian"

    @staticmethod
    def _dedupe(values: list) -> list:
        seen: set = set()
        result: list = []
        for value in values:
            key = clean_text(str(value)).lower()
            if key and key not in seen:
                seen.add(key)
                result.append(clean_text(str(value)))
        return result

    @classmethod
    def _clean_list(cls, value: Any, limit: int, lower: bool = False) -> list:
        if not isinstance(value, (list, tuple)):
            if isinstance(value, str) and value.strip():
                value = [value]
            else:
                return []
        cleaned = []
        for item in value:
            text = clean_text(str(item))
            if not text:
                continue
            cleaned.append(text.lower() if lower else text)
        return cls._dedupe(cleaned)[:limit]
