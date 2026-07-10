"""Local search source backed by the Google local pack via SerpApi."""

from __future__ import annotations

from typing import Optional

from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import RawLead, SearchQuery
from app.utils.logger import get_logger


class LocalSearchSource:
    """Find nearby businesses from Google's local pack ("Місцеві результати")."""

    name = "local_search"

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
            self.error_message = "SERPAPI_API_KEY не знайдено. Локальний пошук не виконано."
            self.logger.warning(self.error_message)
            return []

        serp_queries = self._plan_queries()
        if not serp_queries:
            templates = [
                "{niche} {city}",
                "{niche} біля мене {city}",
                "{niche} район {city}",
            ]
            serp_queries = [t.format(niche=query.niche, city=query.city) for t in templates]

        leads: list[RawLead] = []
        for serp_query in serp_queries:
            if len(leads) >= query.limit:
                break
            for item in self.client.local_search(serp_query, query.limit, query.language):
                lead = self._map_local_result(item, query)
                if lead is not None:
                    leads.append(lead)
                if len(leads) >= query.limit:
                    break

        if not leads:
            client_error = getattr(self.client, "last_error_message", "")
            self.error_message = (
                client_error or "Локальний пакет Google не повернув результатів для цього запиту."
            )
            self.logger.warning(self.error_message)
        return leads

    def _plan_queries(self) -> list:
        if self.plan is None:
            return []
        return list(getattr(self.plan, "local_queries", []) or [])

    def _map_local_result(self, item: dict, query: SearchQuery) -> Optional[RawLead]:
        name = item.get("title") or item.get("name")
        if not name:
            return None
        reviews = item.get("reviews")
        try:
            reviews_count = int(str(reviews).replace(",", "").strip()) if reviews is not None else None
        except ValueError:
            reviews_count = None
        rating = item.get("rating")
        try:
            rating_value = float(rating) if rating is not None else None
        except (TypeError, ValueError):
            rating_value = None
        links = item.get("links") if isinstance(item.get("links"), dict) else {}
        website = item.get("website") or links.get("website")
        maps_url = item.get("place_id_search") or links.get("directions") or item.get("gps_coordinates_link")
        return RawLead(
            name=str(name),
            niche=query.niche,
            city=query.city,
            phone=item.get("phone"),
            website=website,
            address=item.get("address"),
            rating=rating_value,
            reviews_count=reviews_count,
            google_maps_url=maps_url,
            source=self.name,
            raw_description=item.get("type") or item.get("description"),
            metadata={"serpapi_local": item},
        )
