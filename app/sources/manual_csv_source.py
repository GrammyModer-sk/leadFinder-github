"""Manual CSV enrichment source."""

from __future__ import annotations

import csv
from pathlib import Path

from config.settings import settings
from app.models.lead import RawLead, SearchQuery
from app.utils.logger import get_logger


class ManualCsvSource:
    """Load leads from data/input/leads.csv for enrichment."""

    name = "manual_csv"

    def __init__(self) -> None:
        self.logger = get_logger(__name__)
        self.used_mock = False
        self.error_message = ""

    def search(self, query: SearchQuery) -> list[RawLead]:
        self.error_message = ""
        path = Path(query.input_csv or settings.input_csv_path)
        if not path.exists():
            self.error_message = f"CSV-файл не знайдено: {path}"
            self.logger.warning("Manual CSV file was not found: %s", path)
            return []

        leads: list[RawLead] = []
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                name = row.get("name") or row.get("title")
                if not name:
                    continue
                leads.append(
                    RawLead(
                        name=name,
                        niche=row.get("niche") or query.niche,
                        city=row.get("city") or query.city,
                        phone=row.get("phone"),
                        website=row.get("website"),
                        instagram=row.get("instagram"),
                        telegram=row.get("telegram"),
                        email=row.get("email"),
                        address=row.get("address"),
                        source=self.name,
                        raw_description=row.get("raw_description"),
                        metadata={"csv_row": row},
                    )
                )
                if len(leads) >= query.limit:
                    break
        return leads
