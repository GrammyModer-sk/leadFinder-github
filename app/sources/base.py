"""Common interface for LeadFinder source adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.lead import RawLead, SearchQuery


class BaseSource(ABC):
    """Every source returns raw leads from a SearchQuery."""

    name = "base"

    @abstractmethod
    def search(self, query: SearchQuery) -> list[RawLead]:
        """Return raw leads for the given query."""
