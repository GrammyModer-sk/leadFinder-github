"""Console entry point for ClientDesk LeadFinder."""

from __future__ import annotations

import argparse
from typing import Any, Optional

from config.settings import settings
from app.models.lead import SearchQuery
from app.services.search_service import PipelineResult, SearchService

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
except ImportError:
    Console = None
    Panel = None
    Table = None


MAX_LEADS = 100

SOURCE_MENU = {
    "1": "google_maps",
    "2": "local_search",
    "3": "interest",
    "4": "specific_site",
    "5": "search_engine",
    "6": "full_pipeline",
    "7": "manual_csv",
    "8": "mock",
    "9": "freelance",
    "10": "exit",
}

SOURCE_LABELS = {
    "mock": "Тестовий режим без API",
    "google_maps": "Google Maps (телефони, адреси, рейтинги)",
    "local_search": "Локальний пошук (місцевий пакет Google)",
    "interest": "Пошук по інтересах (опишіть клієнта словами)",
    "specific_site": "Пошук по конкретному сайту",
    "search_engine": "Пошукова видача сайтів (organic)",
    "manual_csv": "Збагачення CSV вручну",
    "freelance": "Моніторинг freelance-можливостей",
    "full_pipeline": "Повний пайплайн (усі джерела разом)",
}

DEPTH_LABELS = {
    "fast": "швидкий",
    "normal": "нормальний",
    "deep": "глибокий",
}


class PlainConsole:
    """Tiny fallback when rich is not installed."""

    def print(self, *values: Any, **_: Any) -> None:
        print(*values)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser."""
    parser = argparse.ArgumentParser(description="ClientDesk LeadFinder - пошук якісних лідів")
    parser.add_argument(
        "--source",
        choices=[
            "mock",
            "google_maps",
            "local_search",
            "interest",
            "specific_site",
            "search_engine",
            "manual_csv",
            "freelance",
            "full_pipeline",
        ],
    )
    parser.add_argument("--city")
    parser.add_argument("--niche")
    parser.add_argument("--limit", type=int, default=settings.default_limit)
    parser.add_argument("--depth", choices=["fast", "normal", "deep"], default="normal")
    parser.add_argument("--lang", dest="language", choices=["ru", "ua"], default="ua")
    parser.add_argument("--output-format", default="csv", choices=["csv"])
    parser.add_argument("--input-csv", default=None)
    parser.add_argument("--intent", default="", help="Точна мета пошуку (кого і навіщо шукаємо)")
    parser.add_argument("--interests", default="", help="Опис клієнта звичайними словами (для --source interest)")
    parser.add_argument("--site", dest="target_site", default="", help="Домен для --source specific_site")
    return parser


def main() -> None:
    """Run interactive or argument-driven LeadFinder."""
    parser = build_parser()
    args = parser.parse_args()
    console = Console() if Console is not None else PlainConsole()

    if not args.source:
        query = interactive_query(console)
        if query is None:
            console.print("Вихід.")
            return
    else:
        interests = args.interests
        target_site = args.target_site
        ai_optional = args.source in {"interest", "specific_site"}
        if args.source == "interest" and not interests:
            interests = input("Опишіть клієнта / інтереси: ").strip()
        if args.source == "specific_site" and not target_site:
            target_site = input("Сайт (домен): ").strip()
        if args.city is not None:
            city = args.city
        elif ai_optional:
            city = ""
        else:
            city = input("Місто: ").strip()
        if args.niche is not None:
            niche = args.niche
        elif ai_optional:
            niche = ""
        else:
            niche = input("Ніша: ").strip()
        query = SearchQuery(
            source=args.source,
            city=city,
            niche=niche,
            limit=min(max(1, args.limit), MAX_LEADS),
            depth=args.depth,
            language=args.language,
            output_format=args.output_format,
            input_csv=args.input_csv,
            intent=args.intent,
            interests=interests,
            target_site=target_site,
        )

    show_query(console, query)
    result = SearchService().run(query)
    show_result(console, result)


def interactive_query(console) -> Optional[SearchQuery]:
    """Ask for source and search parameters."""
    console.print("ClientDesk LeadFinder")
    console.print("ПОШУК:")
    console.print("1. Google Maps (телефони, адреси, рейтинги)")
    console.print("2. Локальний пошук (місцевий пакет Google)")
    console.print("3. Пошук по інтересах — опишіть клієнта словами")
    console.print("4. Пошук по конкретному сайту (введіть домен)")
    console.print("5. Пошукова видача сайтів (organic)")
    console.print("6. Повний пайплайн (усі джерела разом)")
    console.print("ДОДАТКОВО:")
    console.print("7. Збагачення CSV вручну")
    console.print("8. Тестовий режим (mock, без API)")
    console.print("9. Моніторинг freelance-можливостей (тестові дані)")
    console.print("10. Вийти")
    choice = input("Оберіть пункт: ").strip()
    source = SOURCE_MENU.get(choice)
    if source is None:
        console.print("Невірний вибір. Запусти програму ще раз і обери пункт 1-10.")
        return None
    if source == "exit":
        return None

    interests = ""
    target_site = ""
    intent = ""

    if source == "specific_site":
        target_site = input("Сайт (домен або посилання): ").strip()
        interests = input("Що шукати на цьому сайті? (напр. 'магазини техніки з телефонами'): ").strip()
        console.print("Аналізую запит і запускаю пошук по сайту...")
        return SearchQuery(
            source=source,
            city="",
            niche="",
            limit=min(settings.default_limit, 25),
            depth="fast",
            language="ua",
            output_format="csv",
            interests=interests,
            target_site=target_site,
        )

    if source == "interest":
        interests = input("Опишіть, кого шукаємо (напр. 'стоматології, яким потрібен бот для запису'): ").strip()
        city = input("Місто (Enter — визначити автоматично): ").strip()
        niche = ""
    else:
        city = input("Місто: ").strip() or "Київ"
        niche = input("Ніша: ").strip() or "ремонт телефонів"
        intent = input("Уточніть мету пошуку (Enter — пропустити): ").strip()

    limit = min(_read_int("Скільки лідів зібрати (макс. 100)", settings.default_limit), MAX_LEADS)
    depth = input("Глибина аналізу [fast/normal/deep]: ").strip().lower() or "normal"
    language = input("Мова аналізу [ua/ru]: ").strip().lower() or "ua"
    return SearchQuery(
        source=source,
        city=city,
        niche=niche,
        limit=limit,
        depth=depth,
        language=language,
        output_format="csv",
        intent=intent,
        interests=interests,
        target_site=target_site,
    )


def show_query(console, query: SearchQuery) -> None:
    """Print selected parameters."""
    if Table is not None and Panel is not None:
        table = Table(show_header=False)
        table.add_column("Параметр")
        table.add_column("Значення")
        for field, value in [
            ("Джерело", SOURCE_LABELS.get(query.source, query.source)),
            ("Місто", query.city),
            ("Ніша", query.niche),
            ("Ліміт", query.limit),
            ("Глибина", DEPTH_LABELS.get(query.depth, query.depth)),
            ("Мова", "українська" if query.language == "ua" else "російська"),
        ]:
            table.add_row(str(field), str(value))
        console.print(Panel(table, title="ClientDesk LeadFinder"))
    else:
        console.print("ClientDesk LeadFinder")
        console.print(
            f"Джерело: {SOURCE_LABELS.get(query.source, query.source)}; "
            f"місто: {query.city}; ніша: {query.niche}; "
            f"ліміт: {query.limit}; глибина: {DEPTH_LABELS.get(query.depth, query.depth)}"
        )


def show_result(console, result: PipelineResult) -> None:
    """Print final pipeline statistics."""
    if result.query.source == "mock":
        console.print(
            "Це тестовий режим. Дані потрібні тільки для перевірки програми, по них не можна контактувати."
        )

    if not result.exported:
        console.print("РЕАЛЬНИХ ЛІДІВ НЕ ЗНАЙДЕНО.")
        console.print(result.message)
        console.print("Файли XLSX/CSV/JSON для цього запуску НЕ створено, щоб не показувати фейковий результат.")
        console.print("Якщо в папці є старий LAST_RESULT.xlsx, це файл попереднього успішного запуску, не нового пошуку.")
        if result.status_path is not None:
            console.print(f"Статус записано тут: {result.status_path.resolve()}")
        console.print("Перевір SERPAPI_API_KEY, місто/нішу або спробуй більший ліміт.")
        return

    if result.csv_path is None or result.json_path is None:
        console.print("Помилка: результат оброблено, але шлях до файлів не створено.")
        return

    main_file = result.xlsx_path or result.csv_path
    latest_file = main_file.parent / "LAST_RESULT.xlsx" if result.xlsx_path else main_file.parent / "LAST_RESULT.csv"
    lines = [
        ("Знайдено сирих лідів", result.raw_count),
        ("Після видалення дублів", result.deduped_count),
        ("Оброблено лідів", result.enriched_count),
        ("Хороших лідів", result.good_count),
        ("Відмінних лідів", result.excellent_count),
        ("Тип даних", "ТЕСТОВІ" if result.used_mock else "РЕАЛЬНІ"),
        ("ГОЛОВНИЙ ФАЙЛ ЦЬОГО ЗАПУСКУ", main_file.resolve()),
        ("Швидкий файл LAST_RESULT", latest_file.resolve()),
        ("Excel файл цього запуску", result.xlsx_path.resolve() if result.xlsx_path else "Не створено"),
        ("CSV файл", result.csv_path.resolve()),
        ("JSON файл для перевірки", result.json_path.resolve()),
        ("Технічний лог", settings.log_file),
    ]
    if Table is not None:
        table = Table(title="Результат LeadFinder")
        table.add_column("Що")
        table.add_column("Значення")
        for key, value in lines:
            table.add_row(key, str(value))
        console.print(table)
    else:
        for key, value in lines:
            console.print(f"{key}: {value}")
    console.print("ГОТОВО. Відкривай головний файл цього запуску. CSV потрібен тільки як резерв.")


def _read_int(label: str, default: int) -> int:
    value = input(f"{label} [{default}]: ").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


if __name__ == "__main__":
    main()
