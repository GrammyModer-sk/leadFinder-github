"""Hard requirement extraction and description.

A request often contains checkable requirements ("must have Instagram", "no
website", "rating from 4.7", "small private clinics, not chains"). These are
turned into a normalized dict of constraints and enforced deterministically.

Normalized constraint keys (all optional; only present when requested):
    instagram: True      - lead must have an Instagram link
    telegram: True       - lead must have a Telegram link
    phone: True          - lead must have a phone
    email: True          - lead must have an email
    website: "required" | "excluded"
    min_rating: float    - minimum Google rating (0-5)
    min_reviews: int     - minimum number of reviews
    exclude_chains: True - drop large chains / networks
"""

from __future__ import annotations

import re
from typing import Any


def extract_constraints_from_text(text: str) -> dict:
    """Best-effort extraction of hard requirements from a plain-language request."""
    low = (text or "").lower()
    constraints: dict = {}
    if not low:
        return constraints

    if _has(low, ("instagram", "інстаг", "инстаг", "інста", "инста", "інст ", "ig ")):
        constraints["instagram"] = True
    if _has(low, ("telegram", "телеграм", "тг ", " tg")):
        constraints["telegram"] = True
    if _has(low, ("email", "e-mail", "пошт", "почт", "мейл", "майл")):
        constraints["email"] = True

    if _has(low, ("без сайт", "нема сайт", "немає сайт", "без веб", "no website", "без вебсайт", "не має сайт")):
        constraints["website"] = "excluded"
    elif _has(low, ("з сайтом", "із сайтом", "має сайт", "есть сайт", "с сайтом", "with website", "власний сайт")):
        constraints["website"] = "required"

    if _has(low, ("телефон", "подзвон", "дзвон", "phone", "номер телефон")):
        constraints["phone"] = True

    rating = _find_min_rating(low)
    if rating is not None:
        constraints["min_rating"] = rating

    reviews = _find_min_reviews(low)
    if reviews is not None:
        constraints["min_reviews"] = reviews

    if _has(low, (
        "не мереж", "без мереж", "не сеть", "без сети", "приватн", "маленьк", "невелик",
        "небольш", "small", "private", "не франшиз", "локальн бізнес",
    )):
        constraints["exclude_chains"] = True

    return constraints


def normalize_ai_constraints(raw: Any) -> dict:
    """Normalize the 'constraints' object returned by the planner LLM."""
    constraints: dict = {}
    if not isinstance(raw, dict):
        return constraints
    if _truthy(raw.get("requires_instagram")):
        constraints["instagram"] = True
    if _truthy(raw.get("requires_telegram")):
        constraints["telegram"] = True
    if _truthy(raw.get("requires_phone")):
        constraints["phone"] = True
    if _truthy(raw.get("requires_email")):
        constraints["email"] = True
    website = str(raw.get("website") or "").strip().lower()
    if website in ("required", "yes", "true", "must", "потрібен", "need"):
        constraints["website"] = "required"
    elif website in ("excluded", "no", "false", "none", "without", "без"):
        constraints["website"] = "excluded"
    rating = _to_float(raw.get("min_rating"))
    if rating is not None and 0 < rating <= 5:
        constraints["min_rating"] = round(rating, 1)
    reviews = _to_int(raw.get("min_reviews"))
    if reviews:
        constraints["min_reviews"] = reviews
    if _truthy(raw.get("exclude_chains")):
        constraints["exclude_chains"] = True
    return constraints


def merge_constraints(primary: dict, secondary: dict) -> dict:
    """Merge two constraint dicts; primary wins on conflicts."""
    merged = dict(secondary or {})
    merged.update(primary or {})
    return merged


def describe_constraints(constraints: dict, language: str = "ua") -> str:
    """Human-readable, comma-separated description of active constraints."""
    if not constraints:
        return ""
    ua = language != "ru"
    labels = []
    if constraints.get("instagram"):
        labels.append("є Instagram" if ua else "есть Instagram")
    if constraints.get("telegram"):
        labels.append("є Telegram" if ua else "есть Telegram")
    if constraints.get("phone"):
        labels.append("є телефон" if ua else "есть телефон")
    if constraints.get("email"):
        labels.append("є email")
    if constraints.get("website") == "required":
        labels.append("є сайт" if ua else "есть сайт")
    if constraints.get("website") == "excluded":
        labels.append("без сайту" if ua else "без сайта")
    if constraints.get("min_rating"):
        labels.append(f"рейтинг ≥ {constraints['min_rating']}")
    if constraints.get("min_reviews"):
        labels.append(f"відгуків ≥ {constraints['min_reviews']}" if ua else f"отзывов ≥ {constraints['min_reviews']}")
    if constraints.get("exclude_chains"):
        labels.append("без мереж" if ua else "без сетей")
    return ", ".join(labels)


def _find_min_rating(low: str):
    match = re.search(
        r"(?:рейтинг|оцінк|оценк|зірок|звёзд|звезд|від|from|более|больше|вище|выше|>=?)\D{0,8}([1-5][.,]\d)",
        low,
    )
    if match:
        return round(float(match.group(1).replace(",", ".")), 1)
    match = re.search(r"([1-5][.,]\d)\s*(?:\+|та вище|и выше|or higher)", low)
    if match:
        return round(float(match.group(1).replace(",", ".")), 1)
    return None


def _find_min_reviews(low: str):
    match = re.search(r"(?:відгук\w*|отзыв\w*|reviews?)\D{0,8}(\d{2,5})", low)
    if match:
        return int(match.group(1))
    match = re.search(r"(?:від|from|більше|больше|>=?)\D{0,4}(\d{2,5})\D{0,12}(?:відгук|отзыв|review)", low)
    if match:
        return int(match.group(1))
    return None


def _has(text: str, needles) -> bool:
    return any(n in text for n in needles)


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "1", "required", "y", "так", "да")
    return False


def _to_float(value: Any):
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _to_int(value: Any):
    try:
        return int(float(str(value).replace(",", ".")))
    except (TypeError, ValueError):
        return None
