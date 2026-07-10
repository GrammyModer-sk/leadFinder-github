"""Search inside one specific website/domain.

Two complementary strategies:
1. Enumerate pages on the domain with `site:domain` queries (great for catalogs,
   directories, marketplaces of local businesses).
2. Directly and politely crawl the domain's homepage/contact pages to extract a
   lead with real contacts (great for a single business site).
"""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from app.integrations.serpapi_client import SerpApiClient
from app.integrations.website_fetcher import WebsiteFetcher
from app.models.lead import RawLead, SearchQuery
from app.services.contact_extractor import ContactExtractor
from app.sources.organic_mapper import map_organic_result
from app.utils.logger import get_logger
from app.utils.validators import normalize_url


class SpecificSiteSource:
    """Find leads on one target domain via site: search and direct crawling."""

    name = "specific_site"

    def __init__(
        self,
        serpapi_client: Optional[SerpApiClient] = None,
        website_fetcher: Optional[WebsiteFetcher] = None,
        contact_extractor: Optional[ContactExtractor] = None,
        plan=None,
    ) -> None:
        self.client = serpapi_client or SerpApiClient()
        self.fetcher = website_fetcher or WebsiteFetcher()
        self.contacts = contact_extractor or ContactExtractor()
        self.plan = plan
        self.used_mock = False
        self.error_message = ""
        self.logger = get_logger(__name__)

    def search(self, query: SearchQuery) -> list[RawLead]:
        self.used_mock = False
        self.error_message = ""
        domain = self._domain(query.target_site)
        if not domain:
            self.error_message = "Не вказано сайт. Додай --site example.com або введи домен у меню."
            self.logger.warning(self.error_message)
            return []

        leads: list[RawLead] = []
        leads.extend(self._site_query_leads(domain, query))
        direct_lead = self._direct_crawl_lead(domain, query)
        if direct_lead is not None:
            leads.append(direct_lead)

        if not leads:
            client_error = getattr(self.client, "last_error_message", "")
            self.error_message = client_error or (
                f"На сайті {domain} не знайдено лідів. Перевір домен або спробуй іншу нішу."
            )
            self.logger.warning(self.error_message)
        return leads[: query.limit]

    def _site_query_leads(self, domain: str, query: SearchQuery) -> list:
        if not self.client.available:
            return []
        niche = query.niche or (query.interests or "")
        serp_queries = [
            f"site:{domain} {niche} {query.city}".strip(),
            f"site:{domain} {niche}".strip(),
            f"site:{domain} контакти",
        ]
        for extra in list(getattr(self.plan, "organic_queries", []) or [])[:3]:
            serp_queries.append(f"site:{domain} {extra}")

        leads: list[RawLead] = []
        seen_links: set = set()
        for serp_query in serp_queries:
            if len(leads) >= query.limit:
                break
            for item in self.client.organic_search(serp_query, query.limit, query.language):
                link = item.get("link")
                if not link or link in seen_links:
                    continue
                seen_links.add(link)
                lead = map_organic_result(item, query, self.name)
                if lead is not None:
                    leads.append(lead)
                if len(leads) >= query.limit:
                    break
        return leads

    def _direct_crawl_lead(self, domain: str, query: SearchQuery) -> Optional[RawLead]:
        base_url = normalize_url(domain)
        if not base_url:
            return None
        pages = self.fetcher.fetch_pages(base_url)
        if not pages:
            return None
        contacts = self.contacts.extract_many(pages)
        has_contact = any(
            contacts.get(key) for key in ("emails", "phones", "instagram", "telegram")
        )
        if not has_contact:
            return None
        title = self._title_from_pages(pages) or domain
        return RawLead(
            name=title,
            niche=query.niche,
            city=query.city,
            phone=self._first(contacts.get("phones")),
            website=base_url,
            email=self._first(contacts.get("emails")),
            instagram=self._first(contacts.get("instagram")),
            telegram=self._first(contacts.get("telegram")),
            facebook=self._first(contacts.get("facebook")),
            source=self.name,
            raw_description=f"Прямий обхід сайту {domain}",
            metadata={"crawled_pages": list(pages.keys()), "contact_pages": contacts.get("contact_pages")},
        )

    @staticmethod
    def _title_from_pages(pages: dict) -> Optional[str]:
        import re

        for html in pages.values():
            match = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.IGNORECASE | re.DOTALL)
            if match:
                title = " ".join(match.group(1).split())
                if title:
                    return title[:120]
        return None

    @staticmethod
    def _domain(value: str) -> str:
        value = (value or "").strip()
        if not value:
            return ""
        if "://" not in value:
            value = "https://" + value
        host = urlparse(value).netloc or urlparse(value).path
        host = host.split("/")[0].lower()
        if host.startswith("www."):
            host = host[4:]
        return host

    @staticmethod
    def _first(values) -> Optional[str]:
        if values:
            return values[0]
        return None
