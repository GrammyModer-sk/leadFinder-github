"""Freelance opportunity source placeholder without auto-replies."""

from __future__ import annotations

from app.models.lead import RawLead, SearchQuery


class FreelanceSource:
    """Prepare architecture for future freelance monitoring."""

    name = "freelance"

    def __init__(self) -> None:
        self.used_mock = True

    def search(self, query: SearchQuery) -> list[RawLead]:
        city = query.city or "remote"
        niche = query.niche or "telegram bot automation"
        samples = [
            {
                "name": "Нужен Telegram bot для заявок",
                "raw_description": "Проект: принимать заявки, уточнять данные, сохранять в Google Sheets.",
            },
            {
                "name": "Assistant for CRM lead qualification",
                "raw_description": "Client wants automation for repetitive incoming questions and manager handoff.",
            },
            {
                "name": "Чат-бот для записи клиентов",
                "raw_description": "Нужен бот для записи, консультаций и отправки заявок менеджеру.",
            },
        ]
        return [
            RawLead(
                name=item["name"],
                niche=niche,
                city=city,
                source=self.name,
                raw_description=item["raw_description"],
                metadata={"note": "Mock opportunity. No auto-replies are sent."},
            )
            for item in samples[: query.limit]
        ]
