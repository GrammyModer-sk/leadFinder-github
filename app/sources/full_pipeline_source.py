"""Combined source that queries multiple lead sources."""

from __future__ import annotations

from app.models.lead import RawLead, SearchQuery
from app.sources.google_maps_source import GoogleMapsSource
from app.sources.local_search_source import LocalSearchSource
from app.sources.search_engine_source import SearchEngineSource


class FullPipelineSource:
    """Collect leads from maps, local pack, and organic search in one run."""

    name = "full_pipeline"

    def __init__(self, plan=None) -> None:
        self.plan = plan
        self.sources = [
            GoogleMapsSource(plan=plan),
            LocalSearchSource(plan=plan),
            SearchEngineSource(plan=plan),
        ]
        self.used_mock = False
        self.error_message = ""

    def set_plan(self, plan) -> None:
        """Propagate the plan to this source and all child sources."""
        self.plan = plan
        for source in self.sources:
            source.plan = plan

    def search(self, query: SearchQuery) -> list[RawLead]:
        leads: list[RawLead] = []
        errors: list[str] = []
        self.used_mock = False
        self.error_message = ""
        per_source_limit = max(1, query.limit // len(self.sources))
        for source in self.sources:
            sub_query = query.model_copy(update={"source": source.name, "limit": per_source_limit})
            leads.extend(source.search(sub_query))
            self.used_mock = self.used_mock or getattr(source, "used_mock", False)
            error_message = getattr(source, "error_message", "")
            if error_message:
                errors.append(error_message)
            if len(leads) >= query.limit:
                break
        if not leads:
            self.error_message = " ".join(errors) or "Повний пайплайн не знайшов реальних лідів."
        return leads[: query.limit]
