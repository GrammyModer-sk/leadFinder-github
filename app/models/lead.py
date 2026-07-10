"""LeadFinder domain models."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LeadModel(BaseModel):
    """Base model with helpers used across pydantic v2 serialization."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary for CSV/JSON export."""
        return self.model_dump(mode="json")


class SearchQuery(LeadModel):
    """User request for one LeadFinder run."""

    source: str = Field(default="mock")
    city: str = Field(default="")
    niche: str = Field(default="")
    limit: int = Field(default=10, ge=1, le=100)
    depth: str = Field(default="normal")
    language: str = Field(default="ru")
    output_format: str = Field(default="csv")
    input_csv: Optional[str] = None
    intent: str = Field(default="")
    interests: str = Field(default="")
    target_site: str = Field(default="")

    @field_validator("source", "depth", "language", "output_format")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        """Normalize command codes entered from CLI."""
        return value.strip().lower().replace("-", "_")


class RawLead(LeadModel):
    """Lead as discovered by a source adapter before enrichment."""

    name: str
    niche: Optional[str] = None
    city: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    instagram: Optional[str] = None
    telegram: Optional[str] = None
    facebook: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    rating: Optional[float] = None
    reviews_count: Optional[int] = None
    google_maps_url: Optional[str] = None
    source: str = "unknown"
    raw_description: Optional[str] = None
    opening_hours: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EnrichedLead(RawLead):
    """Final lead with ClientDesk scoring and outreach fields."""

    data_origin: str = "real"
    best_contact: str = ""
    contact_action: str = ""
    contact_channel: str = ""
    contact_value: str = ""
    contact_url: str = ""
    lead_score: int = Field(default=0, ge=0, le=10)
    lead_quality: str = "bad"
    lead_reason: str = ""
    status: str = "new"
    niche_fit: int = Field(default=0, ge=0, le=10)
    contactability: int = Field(default=0, ge=0, le=10)
    automation_need: int = Field(default=0, ge=0, le=10)
    budget_potential: int = Field(default=0, ge=0, le=10)
    urgency: int = Field(default=0, ge=0, le=10)
    relevance: int = Field(default=0, ge=0, le=10)
    relevance_reason: str = ""


Lead = EnrichedLead
