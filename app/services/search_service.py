"""LeadFinder pipeline orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.integrations.website_fetcher import WebsiteFetcher
from app.models.lead import EnrichedLead, RawLead, SearchQuery
from app.services.ai_query_planner import AIQueryPlanner, SearchPlan
from app.services.constraint_filter import ConstraintFilter
from app.services.constraints import describe_constraints
from app.services.contact_extractor import ContactExtractor
from app.services.dedup_service import DedupService
from app.services.export_service import ExportService
from app.services.lead_scorer import LeadScorer
from app.services.relevance_filter import RelevanceFilter
from app.sources.freelance_source import FreelanceSource
from app.sources.full_pipeline_source import FullPipelineSource
from app.sources.google_maps_source import GoogleMapsSource
from app.sources.interest_source import InterestSource
from app.sources.local_search_source import LocalSearchSource
from app.sources.manual_csv_source import ManualCsvSource
from app.sources.mock_source import MockSource
from app.sources.search_engine_source import SearchEngineSource
from app.sources.specific_site_source import SpecificSiteSource
from app.utils.logger import get_logger


AI_SEARCH_SOURCES = {
    "google_maps",
    "local_search",
    "search_engine",
    "websites",
    "interest",
    "specific_site",
    "full_pipeline",
}


@dataclass
class PipelineResult:
    """Summary returned after one LeadFinder run."""

    query: SearchQuery
    raw_count: int
    deduped_count: int
    enriched_count: int
    good_count: int
    excellent_count: int
    used_mock: bool
    csv_path: Optional[Path]
    json_path: Optional[Path]
    xlsx_path: Optional[Path]
    exported: bool
    message: str
    status_path: Optional[Path]
    leads: list[EnrichedLead]
    plan_summary: str = ""
    constraints_desc: str = ""
    dropped_by_constraints: int = 0


class SearchService:
    """Coordinates source search, enrichment, scoring, sorting, and export."""

    def __init__(
        self,
        dedup_service: Optional[DedupService] = None,
        website_fetcher: Optional[WebsiteFetcher] = None,
        contact_extractor: Optional[ContactExtractor] = None,
        lead_scorer: Optional[LeadScorer] = None,
        export_service: Optional[ExportService] = None,
        planner: Optional[AIQueryPlanner] = None,
        relevance_filter: Optional[RelevanceFilter] = None,
    ) -> None:
        self.dedup_service = dedup_service or DedupService()
        self.website_fetcher = website_fetcher or WebsiteFetcher()
        self.contact_extractor = contact_extractor or ContactExtractor()
        self.lead_scorer = lead_scorer or LeadScorer()
        self.export_service = export_service or ExportService()
        self.planner = planner or AIQueryPlanner()
        self.relevance_filter = relevance_filter or RelevanceFilter()
        self.constraint_filter = ConstraintFilter()
        self.logger = get_logger(__name__)

    def search(self, query: str, limit: int = 10) -> list[RawLead]:
        """Backward-compatible simple search."""
        search_query = SearchQuery(source="mock", city="", niche=query, limit=limit, depth="fast")
        return MockSource().search(search_query)

    def run(self, query: SearchQuery) -> PipelineResult:
        """Run the full lead discovery pipeline and export results."""
        plan = self._build_plan(query)
        query = self._apply_plan_defaults(query, plan)
        source = self._source_for(query.source)
        self._attach_plan(source, plan)
        source_limit = query.limit if query.source == "mock" else self._source_limit(query.limit)
        source_query = query.model_copy(update={"limit": source_limit})
        try:
            raw_leads = source.search(source_query)
        except Exception as exc:
            self.logger.exception("Джерело %s впало: %s", query.source, exc)
            raw_leads = []
            if not getattr(source, "error_message", ""):
                source.error_message = f"Джерело {query.source} завершилося з помилкою: {type(exc).__name__}."
        raw_count = len(raw_leads)
        self.logger.info("Знайдено сирих лідів: %s, джерело: %s", raw_count, query.source)
        used_mock = getattr(source, "used_mock", False) or query.source == "mock"
        plan_summary = plan.summary if plan else ""

        constraints = dict(plan.constraints) if plan else {}
        constraints_desc = describe_constraints(constraints, query.language)

        if raw_count == 0:
            message = getattr(source, "error_message", "") or "Реальних лідів не знайдено."
            status_path = self.export_service.write_status(query, message)
            return PipelineResult(
                query=query,
                raw_count=0,
                deduped_count=0,
                enriched_count=0,
                good_count=0,
                excellent_count=0,
                used_mock=used_mock,
                csv_path=None,
                json_path=None,
                xlsx_path=None,
                exported=False,
                message=message,
                status_path=status_path,
                leads=[],
                plan_summary=plan_summary,
                constraints_desc=constraints_desc,
            )

        deduped = self.dedup_service.deduplicate(raw_leads)
        ranked = self._rank_by_relevance(deduped, plan, query)

        kept_items, dropped_items = self.constraint_filter.apply(
            [item["lead"] for item in ranked], constraints
        )
        dropped_by_constraints = len(dropped_items)
        if constraints and not kept_items:
            message = (
                f"Усі знайдені ліди ({dropped_by_constraints}) відсіяно за жорсткими умовами: "
                f"{constraints_desc}. Файли не створено, щоб не видавати невідповідні ліди за результат. "
                "Спрости умову або зміни запит."
            )
            status_path = self.export_service.write_status(query, message)
            return PipelineResult(
                query=query,
                raw_count=raw_count,
                deduped_count=len(deduped),
                enriched_count=0,
                good_count=0,
                excellent_count=0,
                used_mock=used_mock,
                csv_path=None,
                json_path=None,
                xlsx_path=None,
                exported=False,
                message=message,
                status_path=status_path,
                leads=[],
                plan_summary=plan_summary,
                constraints_desc=constraints_desc,
                dropped_by_constraints=dropped_by_constraints,
            )
        kept_ids = {id(lead) for lead in kept_items}
        selected = [item for item in ranked if id(item["lead"]) in kept_ids][: query.limit]

        enriched = [self._enrich_lead_safe(item["lead"], query, item, used_mock) for item in selected]
        sorted_leads = self._sort(enriched)
        csv_path, json_path, xlsx_path = self.export_service.export(sorted_leads, query)
        good_count = sum(1 for lead in sorted_leads if lead.lead_quality == "good")
        excellent_count = sum(1 for lead in sorted_leads if lead.lead_quality == "excellent")
        message = "Результат готовий."
        return PipelineResult(
            query=query,
            raw_count=raw_count,
            deduped_count=len(deduped),
            enriched_count=len(sorted_leads),
            good_count=good_count,
            excellent_count=excellent_count,
            used_mock=used_mock,
            csv_path=csv_path,
            json_path=json_path,
            xlsx_path=xlsx_path,
            exported=True,
            message=message,
            status_path=None,
            leads=sorted_leads,
            plan_summary=plan_summary,
            constraints_desc=constraints_desc,
            dropped_by_constraints=dropped_by_constraints,
        )

    @staticmethod
    def _apply_plan_defaults(query: SearchQuery, plan: Optional[SearchPlan]) -> SearchQuery:
        """Fill empty city/niche/intent from the plan so exports and scoring are richer."""
        if plan is None:
            return query
        updates = {}
        if not query.city and plan.city:
            updates["city"] = plan.city
        if not query.niche and plan.niche:
            updates["niche"] = plan.niche
        if not query.intent and plan.intent:
            updates["intent"] = plan.intent
        return query.model_copy(update=updates) if updates else query

    def _build_plan(self, query: SearchQuery) -> Optional[SearchPlan]:
        """Build a search plan for search-style sources; skip for mock/CSV/freelance."""
        if query.source not in AI_SEARCH_SOURCES:
            return None
        try:
            return self.planner.plan(query)
        except Exception as exc:
            self.logger.warning("Планувальник впав, працюю за замовчуванням: %s", exc)
            return None

    def _rank_by_relevance(self, leads: list, plan: Optional[SearchPlan], query: SearchQuery) -> list:
        """Return leads wrapped as {lead, relevance, reason}, best matches first."""
        if plan is None or query.source not in AI_SEARCH_SOURCES:
            return [{"lead": lead, "relevance": 0, "reason": ""} for lead in leads]
        try:
            return self.relevance_filter.apply(leads, plan)
        except Exception as exc:
            self.logger.warning("Фільтр релевантності впав, залишаю всі ліди: %s", exc)
            return [{"lead": lead, "relevance": 0, "reason": ""} for lead in leads]

    def _source_for(self, source: str):
        """Build a source instance (without plan). Kept as a stable patch point."""
        sources = {
            "mock": MockSource,
            "google_maps": GoogleMapsSource,
            "local_search": LocalSearchSource,
            "search_engine": SearchEngineSource,
            "websites": SearchEngineSource,
            "interest": InterestSource,
            "specific_site": SpecificSiteSource,
            "manual_csv": ManualCsvSource,
            "csv": ManualCsvSource,
            "freelance": FreelanceSource,
            "full_pipeline": FullPipelineSource,
        }
        if source not in sources:
            raise ValueError(f"Unknown source: {source}")
        return sources[source]()

    @staticmethod
    def _attach_plan(source, plan: Optional[SearchPlan]) -> None:
        """Inject the plan into the source (and its children for composites)."""
        if plan is None:
            return
        setter = getattr(source, "set_plan", None)
        if callable(setter):
            setter(plan)
        elif hasattr(source, "plan"):
            source.plan = plan

    @staticmethod
    def _source_limit(limit: int) -> int:
        """Ask sources for a small buffer so deduplication does not shrink results too much."""
        return min(max(limit * 3, limit), 100)

    def _enrich_lead(
        self,
        lead: RawLead,
        query: SearchQuery,
        relevance_info: Optional[dict] = None,
        used_mock: bool = False,
    ) -> EnrichedLead:
        working = lead
        if query.depth in {"normal", "deep"} and self._should_fetch_website(lead):
            working = self._merge_website_contacts(lead)

        use_ai = query.depth in {"normal", "deep"}
        analysis = self.lead_scorer.analyze(working, query.language, use_ai=use_ai, intent=query.intent)
        contact = self._contact_details(working)
        data = working.to_dict()
        data.update(analysis)
        for unused_field in ("message", "offer_angle", "recommended_product", "pain_points"):
            data.pop(unused_field, None)
        data.setdefault("status", "new")
        data["data_origin"] = "test" if used_mock else "real"
        data["best_contact"] = contact["value"]
        data["contact_action"] = self._contact_action(working, contact["channel"], used_mock)
        data["contact_channel"] = contact["channel"]
        data["contact_value"] = contact["value"]
        data["contact_url"] = contact["url"]
        if relevance_info:
            data["relevance"] = int(relevance_info.get("relevance") or 0)
            data["relevance_reason"] = str(relevance_info.get("reason") or "")
        return EnrichedLead(**data)

    def _enrich_lead_safe(
        self,
        lead: RawLead,
        query: SearchQuery,
        relevance_info: Optional[dict] = None,
        used_mock: bool = False,
    ) -> EnrichedLead:
        try:
            return self._enrich_lead(lead, query, relevance_info, used_mock)
        except Exception as exc:
            self.logger.exception("Не вдалося збагатити лід %s: %s", lead.name, exc)
            return self._fallback_enriched_lead(lead, exc, relevance_info, used_mock)

    def _merge_website_contacts(self, lead: RawLead) -> RawLead:
        pages = self.website_fetcher.fetch_pages(lead.website or "")
        if not pages:
            return lead
        contacts = self.contact_extractor.extract_many(pages)
        data = lead.to_dict()
        data["email"] = data.get("email") or self._first(contacts["emails"])
        data["phone"] = data.get("phone") or self._first(contacts["phones"])
        data["instagram"] = data.get("instagram") or self._first(contacts["instagram"])
        data["telegram"] = data.get("telegram") or self._first(contacts["telegram"])
        data["facebook"] = data.get("facebook") or self._first(contacts["facebook"])
        metadata = dict(data.get("metadata") or {})
        metadata["fetched_pages"] = list(pages.keys())
        metadata["contact_pages"] = contacts["contact_pages"]
        data["metadata"] = metadata
        return RawLead(**data)

    def _fallback_enriched_lead(
        self,
        lead: RawLead,
        exc: Exception,
        relevance_info: Optional[dict] = None,
        used_mock: bool = False,
    ) -> EnrichedLead:
        contact = self._contact_details(lead)
        contactability = min(
            10,
            (4 if lead.phone else 0)
            + (3 if lead.telegram or lead.instagram else 0)
            + (2 if lead.email else 0)
            + (1 if lead.website or lead.google_maps_url else 0),
        )
        data = lead.to_dict()
        data.setdefault("status", "new")
        data["data_origin"] = "test" if used_mock else "real"
        data["best_contact"] = contact["value"]
        data["contact_action"] = self._contact_action(lead, contact["channel"], used_mock)
        data["contact_channel"] = contact["channel"]
        data["contact_value"] = contact["value"]
        data["contact_url"] = contact["url"]
        if relevance_info:
            data["relevance"] = int(relevance_info.get("relevance") or 0)
            data["relevance_reason"] = str(relevance_info.get("reason") or "")
        data["contactability"] = contactability
        data["niche_fit"] = 5
        data["automation_need"] = 5
        data["budget_potential"] = 5
        data["urgency"] = 3
        data["lead_score"] = 5 if contactability else 2
        data["lead_quality"] = "medium" if contactability else "bad"
        data["lead_reason"] = f"Лід збережено без повного збагачення: {type(exc).__name__}."
        return EnrichedLead(**data)

    @staticmethod
    def _sort(leads: list[EnrichedLead]) -> list[EnrichedLead]:
        return sorted(
            leads,
            key=lambda lead: (
                lead.relevance,
                lead.lead_score,
                lead.contactability,
                lead.reviews_count or 0,
            ),
            reverse=True,
        )

    @staticmethod
    def _first(values: list[str]) -> Optional[str]:
        return values[0] if values else None

    @staticmethod
    def _should_fetch_website(lead: RawLead) -> bool:
        if not lead.website or lead.source == "mock":
            return False
        return True

    @staticmethod
    def _contact_details(lead: RawLead) -> dict[str, str]:
        if lead.phone:
            return {"channel": "phone", "value": lead.phone, "url": f"tel:{lead.phone}"}
        if lead.telegram:
            return {"channel": "telegram", "value": lead.telegram, "url": SearchService._telegram_url(lead.telegram)}
        if lead.instagram:
            return {"channel": "instagram", "value": lead.instagram, "url": SearchService._social_url(lead.instagram, "https://instagram.com/")}
        if lead.email:
            return {"channel": "email", "value": lead.email, "url": f"mailto:{lead.email}"}
        if lead.website:
            return {"channel": "website", "value": lead.website, "url": lead.website}
        if lead.google_maps_url:
            return {"channel": "google_maps", "value": lead.google_maps_url, "url": lead.google_maps_url}
        return {"channel": "none", "value": "", "url": ""}

    @staticmethod
    def _contact_action(lead: RawLead, channel: str, used_mock: bool = False) -> str:
        if used_mock or lead.source == "mock":
            return "ТЕСТ: не контактувати"
        actions = {
            "phone": "Подзвонити",
            "telegram": "Написати в Telegram",
            "instagram": "Написати в Instagram",
            "email": "Написати email",
            "website": "Відкрити сайт",
            "google_maps": "Відкрити Google Maps",
        }
        if channel in actions:
            return actions[channel]
        return "Контакт не знайдено"

    @staticmethod
    def _telegram_url(value: str) -> str:
        cleaned = value.strip()
        if cleaned.startswith(("http://", "https://")):
            return cleaned
        if cleaned.startswith("@"):
            return f"https://t.me/{cleaned[1:]}"
        return f"https://t.me/{cleaned}"

    @staticmethod
    def _social_url(value: str, base_url: str) -> str:
        cleaned = value.strip()
        if cleaned.startswith(("http://", "https://")):
            return cleaned
        return f"{base_url}{cleaned.lstrip('@')}"
