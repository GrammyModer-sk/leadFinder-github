"""Organic search source backed by SerpApi."""

from __future__ import annotations

from typing import Optional

from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import RawLead, SearchQuery
from app.sources.organic_mapper import map_organic_result
from app.utils.logger import get_logger


class SearchEngineSource:
    """Find business websites and social pages through organic search."""

    name = "search_engine"

    def __init__(self, serpapi_client: Optional[SerpApiClient] = None, plan=None) -> None:
        self.client = serpapi_client or SerpApiClient()
        self.plan = plan
        self.used_mock = False
        self.error_message = ""
        self.logger = get_logger(__name__)

    def search(self, query: SearchQuery) -> list[RawLead]:
        self.used_mock = False
        self.error_message = ""
        if not self.client.available:
            self.error_message = "SERPAPI_API_KEY не знайдено. Реальний пошук сайтів не виконано."
            self.logger.warning(self.error_message)
            return []

        serp_queries = self._plan_queries()
        if not serp_queries:
            templates = [
                "{niche} {city} site:.ua",
                "{niche} {city} instagram",
                "{niche} {city} telegram",
                "{niche} {city} контакти",
            ]
            serp_queries = [t.format(niche=query.niche, city=query.city) for t in templates]

        leads: list[RawLead] = []
        for serp_query in serp_queries:
            if len(leads) >= query.limit:
                break
            for item in self.client.organic_search(serp_query, query.limit, query.language):
                lead = map_organic_result(item, query, self.name)
                if lead is not None:
                    leads.append(lead)
                if len(leads) >= query.limit:
                    break
        if not leads:
            client_error = getattr(self.client, "last_error_message", "")
            if client_error:
                self.error_message = client_error
            else:
                self.error_message = "Пошукова видача через SerpApi не повернула реальних лідів для цього запиту."
            self.logger.warning(self.error_message)
        return leads

    def _plan_queries(self) -> list:
        if self.plan is None:
            return []
        return list(getattr(self.plan, "organic_queries", []) or [])
