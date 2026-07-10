"""Interest / natural-language search source.

The user describes the ideal client in plain language; the planner turns that
into concrete queries, and this source runs them across Google Maps, the local
pack, and organic web search, then merges the leads.
"""

from __future__ import annotations

from typing import Optional

from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import RawLead, SearchQuery
from app.sources.google_maps_source import GoogleMapsSource
from app.sources.local_search_source import LocalSearchSource
from app.sources.search_engine_source import SearchEngineSource
from app.utils.logger import get_logger


class InterestSource:
    """Run a planned search over every available real source."""

    name = "interest"

    def __init__(self, serpapi_client: Optional[SerpApiClient] = None, plan=None) -> None:
        client = serpapi_client or SerpApiClient()
        self.plan = plan
        self.client = client
        self.sources = [
            GoogleMapsSource(serpapi_client=client, plan=plan),
            LocalSearchSource(serpapi_client=client, plan=plan),
            SearchEngineSource(serpapi_client=client, plan=plan),
        ]
        self.used_mock = False
        self.error_message = ""
        self.logger = get_logger(__name__)

    def set_plan(self, plan) -> None:
        """Propagate the plan to this source and all child sources."""
        self.plan = plan
        for source in self.sources:
            source.plan = plan

    def search(self, query: SearchQuery) -> list[RawLead]:
        self.used_mock = False
        self.error_message = ""
        if not self.client.available:
            self.error_message = "SERPAPI_API_KEY не знайдено. Пошук по інтересах не виконано."
            self.logger.warning(self.error_message)
            return []

        leads: list[RawLead] = []
        errors: list[str] = []
        per_source_limit = max(15, min(query.limit, 45))
        max_candidates = max(40, min(query.limit * 2, 150))
        for source in self.sources:
            if len(leads) >= max_candidates:
                break
            sub_query = query.model_copy(update={"limit": per_source_limit})
            try:
                found = source.search(sub_query)
            except Exception as exc:
                self.logger.warning("Джерело %s впало під час пошуку: %s", source.name, exc)
                found = []
            leads.extend(found)
            error_message = getattr(source, "error_message", "")
            if error_message:
                errors.append(error_message)

        leads = leads[:max_candidates]
        if not leads:
            self.error_message = " ".join(dict.fromkeys(errors)) or (
                "Пошук по інтересах не знайшов реальних лідів. Уточни опис або місто."
            )
        return leads
