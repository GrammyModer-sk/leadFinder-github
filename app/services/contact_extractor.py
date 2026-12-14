"""Extract contact details from downloaded HTML."""

from __future__ import annotations

import html as html_lib
import re
from typing import Optional
from urllib.parse import urljoin


class ContactExtractor:
    """Extract emails, phones, social links, and contact pages."""

    email_re = re.compile(r"(?<![\w.+-])[\w.+%-]+@[\w.-]+\.[A-Za-zА-Яа-я]{2,}(?![\w.-])")
    phone_re = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
    href_re = re.compile(r"href=[\"']([^\"']+)[\"']", re.IGNORECASE)

    def extract(self, html: str, base_url: Optional[str] = None) -> dict[str, list[str]]:
        """Return structured contacts found in one HTML document."""
        text = html_lib.unescape(html or "")
        hrefs = self._hrefs(text)
        links = self._links(hrefs, base_url)
        emails = self._unique(
            email
            for email in [
                *(match.group(0).strip(".,;:") for match in self.email_re.finditer(text)),
                *self._mailto_emails(hrefs),
            ]
            if self._is_valid_email(email)
        )
        phones = self._unique(
            phone
            for phone in [
                *(self._normalize_phone(match.group(0)) for match in self.phone_re.finditer(text)),
                *self._tel_phones(hrefs),
            ]
            if phone
        )
        instagram = self._unique(link for link in links if "instagram.com" in link.lower())
        telegram = self._unique(link for link in links if "t.me/" in link.lower() or "telegram.me/" in link.lower())
        facebook = self._unique(link for link in links if "facebook.com" in link.lower() or "fb.com" in link.lower())
        contact_pages = self._unique(
            link
            for link in links
            if any(
                token in link.lower()
                for token in ("contact", "contacts", "kontakty", "kontakti", "контакти", "контакты")
            )
        )
        return {
            "emails": emails,
            "phones": phones,
            "instagram": instagram,
            "telegram": telegram,
            "facebook": facebook,
            "contact_pages": contact_pages,
        }

    def extract_many(self, pages: dict[str, str]) -> dict[str, list[str]]:
        """Merge contacts from multiple fetched pages."""
        merged = {
            "emails": [],
            "phones": [],
            "instagram": [],
            "telegram": [],
            "facebook": [],
            "contact_pages": [],
        }
        for url, html in pages.items():
            contacts = self.extract(html, url)
            for key, values in contacts.items():
                merged[key].extend(values)
        return {key: self._unique(values) for key, values in merged.items()}

    def _hrefs(self, html: str) -> list[str]:
        return [match.group(1).strip() for match in self.href_re.finditer(html or "")]

    def _links(self, hrefs: list[str], base_url: Optional[str]) -> list[str]:
        links: list[str] = []
        for href in hrefs:
            if not href or href.lower().startswith(("mailto:", "tel:", "javascript:")):
                continue
            links.append(urljoin(base_url, href) if base_url else href)
        return self._unique(links)

    def _mailto_emails(self, hrefs: list[str]) -> list[str]:
        emails: list[str] = []
        for href in hrefs:
            if not href.lower().startswith("mailto:"):
                continue
            value = href.split(":", 1)[1].split("?", 1)[0].strip()
            if value:
                emails.append(value)
        return emails

    def _tel_phones(self, hrefs: list[str]) -> list[str]:
        phones: list[str] = []
        for href in hrefs:
            if not href.lower().startswith("tel:"):
                continue
            value = href.split(":", 1)[1].split("?", 1)[0].strip()
            phone = self._normalize_phone(value)
            if phone:
                phones.append(phone)
        return phones

    @staticmethod
    def _normalize_phone(value: str) -> Optional[str]:
        cleaned = " ".join(value.replace("\xa0", " ").split()).strip(".,;:")
        digits = re.sub(r"\D+", "", cleaned)
        if len(digits) < 9 or len(digits) > 15:
            return None
        if len(set(digits)) <= 2:
            return None
        if digits.startswith("380") and len(digits) == 12:
            return f"+{digits[:3]} {digits[3:5]} {digits[5:8]} {digits[8:10]} {digits[10:12]}"
        if digits.startswith("0") and len(digits) == 10:
            return f"+38 {digits[:3]} {digits[3:6]} {digits[6:8]} {digits[8:10]}"
        if cleaned.startswith("+"):
            return f"+{digits}"
        return cleaned

    @staticmethod
    def _is_valid_email(value: str) -> bool:
        email = str(value or "").strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-zа-я]{2,}", email):
            return False
        blocked_suffixes = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js")
        return not email.endswith(blocked_suffixes)

    @staticmethod
    def _unique(values) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for value in values:
            if not value:
                continue
            key = str(value).strip()
            if key and key.lower() not in seen:
                seen.add(key.lower())
                result.append(key)
        return result
