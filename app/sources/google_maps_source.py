"""Google Maps / Local Search source backed by SerpApi."""

from __future__ import annotations

from typing import Optional

from app.integrations.serpapi_client import SerpApiClient
from app.models.lead import RawLead, SearchQuery
from app.utils.logger import get_logger


class GoogleMapsSource:
    """Find local businesses through SerpApi Google Maps results."""

    name = "google_maps"

    def __init__(self, serpapi_client: Optional[SerpApiClient] = None, plan=None) -> None:
        self.client = serpapi_client or SerpApiClient()
        self.plan = plan
        self.used_mock = False
        self.error_message = ""
        self.logger = get_logger(__name__)

    def search(self, query: SearchQuery) -> list[RawLead]:
        """Search Google Maps. Real sources never fall back to mock leads."""
        self.used_mock = False
        self.error_message = ""
        if not self.client.available:
            self.error_message = "SERPAPI_API_KEY не знайдено. Реальний Google Maps пошук не виконано."
            self.logger.warning(self.error_message)
            return []

        serp_queries = self._plan_queries()
        if not serp_queries:
            templates = [
                "{niche} {city}",
                "{niche} поруч {city}",
                "кращий {niche} {city}",
                "{niche} відгуки {city}",
            ]
            serp_queries = [t.format(niche=query.niche, city=query.city) for t in templates]

        leads: list[RawLead] = []
        for serp_query in serp_queries:
            if len(leads) >= query.limit:
                break
            for item in self.client.google_maps_search(serp_query, query.limit, query.language):
                lead = self._map_local_result(item, query)
                if lead is not None:
                    leads.append(lead)
                if len(leads) >= query.limit:
                    break
        if not leads:
            client_error = getattr(self.client, "last_error_message", "")
            if client_error:
                self.error_message = client_error
            else:
                self.error_message = "Google Maps через SerpApi не повернув реальних лідів для цього запиту."
            self.logger.warning(self.error_message)
        return leads

    def _plan_queries(self) -> list:
        if self.plan is None:
            return []
        return list(getattr(self.plan, "maps_queries", []) or [])

    def _map_local_result(self, item: dict, query: SearchQuery) -> Optional[RawLead]:
        name = item.get("title") or item.get("name")
        if not name:
            return None
        reviews = item.get("reviews") or item.get("reviews_count")
        try:
            reviews_count = int(str(reviews).replace(",", "").strip()) if reviews is not None else None
        except ValueError:
            reviews_count = None
        rating = item.get("rating")
        try:
            rating_value = float(rating) if rating is not None else None
        except (TypeError, ValueError):
            rating_value = None
        return RawLead(
            name=str(name),
            niche=query.niche,
            city=query.city,
            phone=item.get("phone"),
            website=item.get("website"),
            address=item.get("address"),
            rating=rating_value,
            reviews_count=reviews_count,
            google_maps_url=item.get("link") or item.get("place_id_search") or item.get("maps_url"),
            source=self.name,
            raw_description=item.get("description") or item.get("snippet") or item.get("type"),
            opening_hours=self._format_hours(item.get("hours") or item.get("operating_hours")),
            metadata={"serpapi": item},
        )

    @staticmethod
    def _format_hours(hours: object) -> Optional[str]:
        if isinstance(hours, dict):
            return "; ".join(f"{day}: {value}" for day, value in hours.items())
        if isinstance(hours, list):
            return "; ".join(str(value) for value in hours)
        if hours:
            return str(hours)
        return None
