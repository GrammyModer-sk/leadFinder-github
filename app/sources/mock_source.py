"""Reliable mock source used when API keys are missing or for demos/tests."""

from __future__ import annotations

from app.models.lead import RawLead, SearchQuery


class MockSource:
    """Generate realistic local-business leads without network access."""

    name = "mock"

    def search(self, query: SearchQuery) -> list[RawLead]:
        """Return stable mock leads tailored to the requested city and niche."""
        city = query.city or "Київ"
        niche = query.niche or "ремонт телефонів"
        samples = [
            {
                "name": f"[ТЕСТ] {niche.title()} ProFix",
                "address": f"вул. Саксаганського, 42, {city}",
                "rating": 4.8,
                "reviews_count": 137,
                "raw_description": "Сервісний центр, ремонт, запис, консультації, термінові заявки.",
            },
            {
                "name": f"[ТЕСТ] Smart Service {city}",
                "address": f"проспект Перемоги, 12, {city}",
                "rating": 4.6,
                "reviews_count": 84,
                "raw_description": "Ремонт техніки, консультації, багато вхідних питань від клієнтів.",
            },
            {
                "name": f"[ТЕСТ] Mobile Help {city}",
                "address": f"вул. Хрещатик, 18, {city}",
                "rating": 4.4,
                "reviews_count": 49,
                "raw_description": "Локальний сервіс із записом на діагностику та уточненням моделі пристрою.",
            },
            {
                "name": f"[ТЕСТ] {niche.title()} 24",
                "address": f"Оболонь, {city}",
                "rating": 4.2,
                "reviews_count": 18,
                "raw_description": "Приймають заявки онлайн і телефоном, терміновий ремонт.",
            },
            {
                "name": f"[ТЕСТ] Apple & Android Care {city}",
                "address": f"Лівий берег, {city}",
                "rating": 4.9,
                "reviews_count": 221,
                "raw_description": "Сервіс пристроїв, консультації, запис, менеджери обробляють заявки.",
            },
            {
                "name": "[ТЕСТ] MegaBank відділення",
                "address": f"центр, {city}",
                "rating": 3.9,
                "reviews_count": 1200,
                "raw_description": "Банк, велика мережа відділень.",
            },
            {
                "name": f"[ТЕСТ] MiniFix {city}",
                "address": f"ринок електроніки, {city}",
                "rating": 3.7,
                "reviews_count": 6,
                "raw_description": "Невелика майстерня без сайту, мало відгуків.",
            },
            {
                "name": f"[ТЕСТ] Service Lab {city}",
                "address": f"вул. Антоновича, 88, {city}",
                "rating": 4.7,
                "reviews_count": 312,
                "raw_description": "Ремонт, діагностика, запис, уточнення проблеми та терміновості.",
            },
        ]

        leads: list[RawLead] = []
        for sample in samples[: query.limit]:
            leads.append(
                RawLead(
                    niche=niche,
                    city=city,
                    source="mock",
                    google_maps_url=None,
                    **sample,
                )
            )
        return leads
