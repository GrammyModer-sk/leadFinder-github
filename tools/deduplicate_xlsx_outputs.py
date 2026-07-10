"""Deduplicate the latest LeadFinder XLSX outputs in-place.

The script keeps the first occurrence in file modification order (newest first)
and removes later duplicate rows from the same or older workbooks.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"

HEADER_ALIASES = {
    "name": ["Назва бізнесу", "name"],
    "city": ["Місто", "city"],
    "niche": ["Ніша", "niche"],
    "contact": ["Контакт", "contact_value", "best_contact"],
    "action_url": ["Посилання для дії", "contact_url"],
    "phone": ["Телефон", "phone"],
    "website": ["Сайт", "website"],
    "instagram": ["Instagram", "instagram"],
    "telegram": ["Telegram", "telegram"],
    "email": ["Email", "email"],
    "maps": ["Google Maps", "google_maps_url"],
    "address": ["Адреса", "address"],
}

NAME_NOISE = [
    "тов",
    "ооо",
    "фоп",
    "чп",
    "пп",
    "llc",
    "ltd",
    "сервісний центр",
    "сервисный центр",
    "сервіс",
    "сервис",
    "ремонт побутової техніки",
    "ремонт техніки",
    "ремонт техники",
]

GENERIC_SOCIAL_PATHS = {
    "",
    "p",
    "reel",
    "reels",
    "stories",
    "explore",
    "accounts",
    "share",
}


@dataclass
class Record:
    file: Path
    file_index: int
    row: int
    name: str
    city: str
    address: str
    keys: list[tuple[str, str]]


def norm_text(value: Any) -> str:
    text = str(value or "").strip().lower()
    return re.sub(r"\s+", " ", text)


def norm_name(value: Any) -> str:
    text = norm_text(value)
    text = re.sub(r"\[[^\]]+\]", "", text)
    for word in NAME_NOISE:
        text = text.replace(word, " ")
    return re.sub(r"[^0-9a-zа-яіїєґё]+", "", text)


def norm_phone(value: Any) -> str:
    digits = re.sub(r"\D+", "", str(value or ""))
    if len(digits) < 10:
        return ""
    if len(digits) > 12 and digits.startswith("380"):
        digits = digits[:12]
    if digits.startswith("380") and len(digits) >= 12:
        return digits[:12]
    if digits.startswith("0") and len(digits) == 10:
        return f"38{digits}"
    return digits[-10:] if len(digits) >= 10 else digits


def norm_email(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("mailto:"):
        text = text[7:].split("?", 1)[0]
    return text if "@" in text else ""


def norm_url(value: Any, *, social: bool = False) -> str:
    text = str(value or "").strip()
    if not text or text.lower() in {"none", "null"}:
        return ""
    if text.startswith(("mailto:", "tel:")):
        return ""
    if not re.match(r"^[a-z]+://", text, re.I):
        text = f"https://{text}"
    try:
        parsed = urlparse(text)
    except ValueError:
        return ""
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host in {"serpapi.com", "www.serpapi.com"}:
        return ""

    path = unquote(parsed.path or "").strip("/").lower()
    if social:
        first_part = path.split("/", 1)[0] if path else ""
        if first_part in GENERIC_SOCIAL_PATHS:
            return ""
        path = first_part
    return f"{host}{('/' + path) if path else ''}".rstrip("/")


def latest_xlsx_files(limit: int) -> list[Path]:
    files = [path for path in OUTPUT_DIR.glob("*.xlsx") if not path.name.startswith("~$")]
    return sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)[:limit]


def header_map(row: tuple[Any, ...]) -> dict[str, int]:
    return {str(value).strip(): index for index, value in enumerate(row) if value is not None}


def get_value(row: tuple[Any, ...], headers: dict[str, int], key: str) -> Any:
    for alias in HEADER_ALIASES[key]:
        if alias in headers:
            index = headers[alias]
            return row[index] if index < len(row) else None
    return None


def record_keys(values: dict[str, Any]) -> list[tuple[str, str]]:
    phones = {norm_phone(values["phone"]), norm_phone(values["contact"])} - {""}
    websites = {norm_url(values["website"]), norm_url(values["action_url"])} - {""}
    socials = {
        norm_url(values["instagram"], social=True),
        norm_url(values["telegram"], social=True),
    } - {""}
    email = norm_email(values["email"]) or norm_email(values["contact"])
    maps = norm_url(values["maps"])
    name = norm_name(values["name"])
    city = norm_text(values["city"])
    address = norm_text(values["address"])

    keys: list[tuple[str, str]] = []
    keys.extend(("phone", value) for value in sorted(phones))
    keys.extend(("website", value) for value in sorted(websites))
    keys.extend(("social", value) for value in sorted(socials))
    if email:
        keys.append(("email", email))
    if maps:
        keys.append(("maps", maps))
    if name and address:
        keys.append(("name_address", f"{name}|{address}"))
    elif name and city:
        keys.append(("name_city", f"{name}|{city}"))
    return keys


def read_records(files: list[Path]) -> list[Record]:
    records: list[Record] = []
    for file_index, path in enumerate(files):
        workbook = load_workbook(path, read_only=True, data_only=True)
        worksheet = workbook.active
        rows = list(worksheet.iter_rows(values_only=True))
        if not rows:
            workbook.close()
            continue
        headers = header_map(rows[0])
        for row_index, row in enumerate(rows[1:], start=2):
            values = {key: get_value(row, headers, key) for key in HEADER_ALIASES}
            if not any(values.values()):
                continue
            records.append(
                Record(
                    file=path,
                    file_index=file_index,
                    row=row_index,
                    name=str(values["name"] or ""),
                    city=str(values["city"] or ""),
                    address=str(values["address"] or ""),
                    keys=record_keys(values),
                )
            )
        workbook.close()
    return records


def find_duplicates(records: list[Record]) -> list[tuple[Record, tuple[str, str], Record]]:
    seen: dict[tuple[str, str], Record] = {}
    duplicates: list[tuple[Record, tuple[str, str], Record]] = []
    for record in records:
        matched_key: tuple[str, str] | None = None
        original: Record | None = None
        for key in record.keys:
            if key in seen:
                matched_key = key
                original = seen[key]
                break
        if matched_key and original:
            duplicates.append((record, matched_key, original))
            continue
        for key in record.keys:
            seen[key] = record
    return duplicates


def backup_files(files: list[Path]) -> Path:
    backup_dir = OUTPUT_DIR / f"backup_before_dedup_{datetime.now():%Y%m%d_%H%M%S}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.copy2(path, backup_dir / path.name)
    return backup_dir


def delete_duplicate_rows(duplicates: list[tuple[Record, tuple[str, str], Record]]) -> dict[str, int]:
    rows_by_file: dict[Path, set[int]] = {}
    for record, _key, _original in duplicates:
        rows_by_file.setdefault(record.file, set()).add(record.row)

    removed: dict[str, int] = {}
    for path, rows in rows_by_file.items():
        workbook = load_workbook(path)
        worksheet = workbook.active
        for row_index in sorted(rows, reverse=True):
            worksheet.delete_rows(row_index, 1)
        workbook.save(path)
        workbook.close()
        removed[path.name] = len(rows)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    files = latest_xlsx_files(args.limit)
    records = read_records(files)
    duplicates = find_duplicates(records)

    report = {
        "files": [path.name for path in files],
        "total_rows": len(records),
        "duplicates": len(duplicates),
        "keep_rows": len(records) - len(duplicates),
        "duplicate_rows": [
            {
                "delete_file": record.file.name,
                "delete_row": record.row,
                "delete_name": record.name,
                "delete_city": record.city,
                "matched_by": f"{key[0]}={key[1]}",
                "keep_file": original.file.name,
                "keep_row": original.row,
                "keep_name": original.name,
                "keep_city": original.city,
            }
            for record, key, original in duplicates
        ],
    }

    if args.apply:
        backup_dir = backup_files(files)
        report["backup_dir"] = str(backup_dir)
        report["removed_by_file"] = delete_duplicate_rows(duplicates)

    sys.stdout.buffer.write(json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
    sys.stdout.buffer.write(b"\n")


if __name__ == "__main__":
    main()
