# LeadFinder

**English** · [Українська](#leadfinder-українська)

<p align="center">
  <img src="assets/demo.png" width="820" alt="LeadFinder interactive run"/>
</p>

<p align="center">
  <sub>One plain-language request → a planned multi-source search → a scored, constraint-filtered list of real local businesses, exported to Excel / CSV / JSON.</sub>
</p>

**LeadFinder is a command-line lead-generation engine for local businesses.** You type what you want in plain language — *"barbershops in Lviv with an Instagram and a phone for booking"* — and it turns that into concrete search queries, runs them across Google Maps, the local pack and organic results, deduplicates and enriches every hit with real contacts, scores each one for relevance, hard-filters against your exact requirements, and exports a clean Excel / CSV / JSON sheet of businesses you can actually reach.

No forms, no query-building, no dashboard to learn: one request in, a ranked list of real prospects out. An LLM does the planning and ranking; deterministic code guarantees the result — quality over volume, and never a fabricated lead.

## Why this project is interesting

The hard part of a scraper isn't hitting an API — it's turning a vague human request into precise queries, then *guaranteeing* the results actually match what was asked. LeadFinder uses the LLM as a planner and a ranker, but never lets it be the source of truth. The design in [`app/services/ai_query_planner.py`](app/services/ai_query_planner.py), [`app/services/relevance_filter.py`](app/services/relevance_filter.py) and [`app/services/constraint_filter.py`](app/services/constraint_filter.py) reflects that:

- **Plain language → an executable search plan.** [`AIQueryPlanner.plan()`](app/services/ai_query_planner.py) turns a free-form goal into a typed `SearchPlan`: a normalized niche, ready-to-run queries for Maps / local / organic, positive and negative keywords, and a structured set of hard constraints — all via `response_format={"type": "json_object"}` so control flow branches on a schema, not on parsed prose.
- **The model proposes, the code disposes.** Requirements like *has Instagram*, *no website*, *rating ≥ 4.7*, *"private, not chains"* are extracted in [`extract_constraints_from_text`](app/services/constraints.py) and enforced deterministically in [`ConstraintFilter.apply`](app/services/constraint_filter.py). The model can rank a lead highly, but if it violates a checkable constraint it is dropped in code — a hard requirement cannot be overridden.
- **Relevance scoring that doesn't silently degrade.** [`RelevanceFilter`](app/services/relevance_filter.py) scores leads in batches of 12. This is deliberate: a single call over 60–80 leads overflowed the JSON token budget, the parse failed, and scoring silently fell back to keyword matching. Batching keeps every response parseable and every lead judged against the user's verbatim request.
- **A multi-source pipeline with real dedup.** [`SearchService.run`](app/services/search_service.py) fans out across Maps, the local pack and organic search, then [`DedupService`](app/services/dedup_service.py) merges duplicates by phone, website, Maps URL and fuzzy name + city — so the same business found three ways collapses into one enriched record.
- **Polite and resilient by design, not evasive.** [`WebsiteFetcher`](app/integrations/website_fetcher.py) uses realistic headers with User-Agent rotation, gzip, a rate-limit between requests and retries with backoff; [`SerpApiClient`](app/integrations/serpapi_client.py) is the sanctioned path to Google data. No CAPTCHA solving, no ban-evasion proxies, no browser automation — robustness, not abuse.
- **Everything has a deterministic fallback.** No `OPENAI_API_KEY`? The planner falls back to strong query templates, relevance to keyword scoring, constraints to regex extraction. The pipeline never crashes and never fabricates: real sources never return mock data, and a run with no matches writes a status file instead of a fake result.

## Features

- **Natural-language search** — describe the ideal client; the planner infers niche, city and queries.
- **Six real sources** — Google Maps, Google local pack, organic search, single-domain crawl (`site:` + direct contact scraping), a combined pipeline, and an offline mock mode.
- **Hard-requirement filtering** — Instagram / Telegram / phone / email present, website required or excluded, minimum rating and review count, exclude chains.
- **Contact enrichment** — visits business sites and extracts emails, phones, Instagram, Telegram, Facebook and contact pages.
- **Lead scoring** — each business is scored 0–10 as a prospect, with a short reason.
- **Clean exports** — formatted `.xlsx` (wide columns, filters, hyperlinks), plus `.csv` and `.json`.
- **Up to 100 leads per run**, sorted by relevance, then by score.

## Tech stack

- Python 3.9+ with typed [pydantic](https://docs.pydantic.dev/) v2 models
- [OpenAI API](https://platform.openai.com/) (`gpt-4.1-mini`, JSON mode) for planning, relevance and scoring
- [SerpApi](https://serpapi.com/) for Google Maps / local / organic data
- `openpyxl` for Excel export (with a pure-stdlib fallback), `rich` for console output
- `pytest` — 34 unit tests covering the planner, relevance, constraints, dedup and export

## Project structure

```text
LeadFinder/
├── app/
│   ├── integrations/   # OpenAI client, SerpApi client, polite website fetcher
│   ├── models/         # pydantic models (SearchQuery, RawLead, EnrichedLead)
│   ├── services/       # planner, relevance, constraints, scoring, dedup, export
│   ├── sources/        # google_maps, local_search, interest, specific_site, ...
│   └── utils/          # logging, validators, text cleaning
├── config/             # settings loaded from .env
├── data/output/        # generated CSV / JSON / XLSX
├── tests/              # unit tests
└── main.py             # console entry point
```

## Running locally

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  ·  source .venv/bin/activate on macOS / Linux
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add keys (optional — the tool runs offline without them):

```env
OPENAI_API_KEY=...
SERPAPI_API_KEY=...
```

Run it — interactive menu, or a single command:

```bash
python main.py                                   # interactive menu
python main.py --source mock --city "Kyiv" --niche "phone repair" --limit 10
python main.py --source interest --city "Lviv" \
  --interests "barbershops that need an online booking bot" --limit 20
```

Results land in `data/output/` as `.xlsx`, `.csv` and `.json`.

## License

MIT © 2026 Oleksii Pometun

---

# LeadFinder (Українська)

[English](#leadfinder) · **Українська**

<p align="center">
  <img src="assets/demo.png" width="820" alt="Запуск LeadFinder"/>
</p>

<p align="center">
  <sub>Один запит звичайними словами → спланований пошук по кількох джерелах → оцінений і відфільтрований за умовами список реальних локальних бізнесів, експорт у Excel / CSV / JSON.</sub>
</p>

**LeadFinder — це консольний рушій для пошуку лідів серед локальних бізнесів.** Ви пишете, кого шукаєте, звичайними словами — *«барбершопи у Львові з Instagram і телефоном для запису»* — і він перетворює це на конкретні пошукові запити, запускає їх по Google Maps, локальному пакету й organic-видачі, зливає дублікати й збагачує кожен результат реальними контактами, оцінює за релевантністю, жорстко фільтрує за вашими вимогами й експортує чисту таблицю Excel / CSV / JSON із бізнесами, до яких справді можна достукатися.

Жодних форм, ручного складання запитів чи дашбордів: один запит на вході — ранжований список реальних потенційних клієнтів на виході. LLM планує й ранжує; детермінований код гарантує результат — якість замість кількості й жодного вигаданого ліда.

## Чому цей проєкт цікавий

Складне у парсері — не виклик API, а перетворення розмитого людського запиту на точні пошукові запити й **гарантія**, що результати справді відповідають проханому. LeadFinder використовує LLM як планувальник і ранжувальник, але ніколи не робить його джерелом істини. Логіка у [`app/services/ai_query_planner.py`](app/services/ai_query_planner.py), [`app/services/relevance_filter.py`](app/services/relevance_filter.py) та [`app/services/constraint_filter.py`](app/services/constraint_filter.py) відображає це:

- **Звичайні слова → готовий план пошуку.** [`AIQueryPlanner.plan()`](app/services/ai_query_planner.py) перетворює вільну мету на типізований `SearchPlan`: нормалізовану нішу, готові запити для Maps / local / organic, позитивні та негативні ключові слова й структурований набір жорстких умов — усе через `response_format={"type": "json_object"}`, тож потік керування розгалужується за схемою, а не за розбором тексту.
- **Модель пропонує, код вирішує.** Вимоги на кшталт *є Instagram*, *без сайту*, *рейтинг ≥ 4.7*, *«приватні, не мережі»* витягуються у [`extract_constraints_from_text`](app/services/constraints.py) і детерміновано застосовуються у [`ConstraintFilter.apply`](app/services/constraint_filter.py). Модель може оцінити лід високо, але якщо він порушує перевірювану умову — його відкидає код. Жорстку вимогу неможливо обійти.
- **Оцінка релевантності, яка не деградує тихо.** [`RelevanceFilter`](app/services/relevance_filter.py) оцінює ліди батчами по 12. Це свідомо: один виклик на 60–80 лідів переповнював ліміт токенів у JSON, розбір падав, і оцінка тихо відкочувалась до збігу ключових слів. Батчі роблять кожну відповідь придатною до розбору, а кожен лід — оціненим за дослівним запитом користувача.
- **Пайплайн із кількох джерел і справжній дедуп.** [`SearchService.run`](app/services/search_service.py) розгортає пошук по Maps, локальному пакету й organic, а [`DedupService`](app/services/dedup_service.py) зливає дублікати за телефоном, сайтом, Maps-URL і нечітким збігом назви + міста — тож один бізнес, знайдений трьома шляхами, стає єдиним збагаченим записом.
- **Ввічливо й стійко за задумом, а не через обхід.** [`WebsiteFetcher`](app/integrations/website_fetcher.py) використовує реалістичні заголовки з ротацією User-Agent, gzip, паузу між запитами й повтори з backoff; [`SerpApiClient`](app/integrations/serpapi_client.py) — офіційний шлях до даних Google. Жодного розв'язування CAPTCHA, проксі для обходу банів чи браузерної автоматизації — надійність, а не зловживання.
- **Усе має детермінований фолбек.** Немає `OPENAI_API_KEY`? Планувальник відкочується до шаблонів запитів, релевантність — до збігу ключових слів, умови — до regex-витягання. Пайплайн ніколи не падає й нічого не вигадує: реальні джерела ніколи не повертають mock-дані, а запуск без збігів пише статус-файл замість фейкового результату.

## Можливості

- **Пошук звичайними словами** — опишіть ідеального клієнта; планувальник сам виведе нішу, місто й запити.
- **Шість реальних джерел** — Google Maps, локальний пакет Google, organic-видача, обхід одного домену (`site:` + прямий збір контактів), об'єднаний пайплайн і офлайн mock-режим.
- **Фільтр за жорсткими умовами** — наявність Instagram / Telegram / телефону / email, сайт обов'язковий чи виключений, мінімальний рейтинг і кількість відгуків, виключення мереж.
- **Збагачення контактами** — відвідує сайти бізнесів і витягує email, телефони, Instagram, Telegram, Facebook і сторінки контактів.
- **Скоринг лідів** — кожен бізнес оцінюється 0–10 як потенційний клієнт із коротким поясненням.
- **Чистий експорт** — форматований `.xlsx` (широкі колонки, фільтри, гіперпосилання), а також `.csv` і `.json`.
- **До 100 лідів за запуск**, відсортованих за релевантністю, потім за оцінкою.

## Технології

- Python 3.9+ із типізованими моделями [pydantic](https://docs.pydantic.dev/) v2
- [OpenAI API](https://platform.openai.com/) (`gpt-4.1-mini`, JSON-режим) для планування, релевантності й скорингу
- [SerpApi](https://serpapi.com/) для даних Google Maps / local / organic
- `openpyxl` для експорту в Excel (з фолбеком лише на стандартну бібліотеку), `rich` для консолі
- `pytest` — 34 юніт-тести на планувальник, релевантність, умови, дедуп та експорт

## Структура проєкту

```text
LeadFinder/
├── app/
│   ├── integrations/   # клієнт OpenAI, клієнт SerpApi, ввічливий завантажувач сайтів
│   ├── models/         # моделі pydantic (SearchQuery, RawLead, EnrichedLead)
│   ├── services/       # планувальник, релевантність, умови, скоринг, дедуп, експорт
│   ├── sources/        # google_maps, local_search, interest, specific_site, ...
│   └── utils/          # логування, валідатори, очищення тексту
├── config/             # налаштування з .env
├── data/output/        # згенеровані CSV / JSON / XLSX
├── tests/              # юніт-тести
└── main.py             # консольна точка входу
```

## Запуск локально

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  ·  source .venv/bin/activate на macOS / Linux
pip install -r requirements.txt
```

Скопіюйте `.env.example` у `.env` і додайте ключі (опційно — без них інструмент працює офлайн):

```env
OPENAI_API_KEY=...
SERPAPI_API_KEY=...
```

Запуск — інтерактивне меню або одна команда:

```bash
python main.py                                   # інтерактивне меню
python main.py --source mock --city "Київ" --niche "ремонт телефонів" --limit 10
python main.py --source interest --city "Львів" \
  --interests "барбершопи, яким потрібен бот для онлайн запису" --limit 20
```

Результати з'являються в `data/output/` як `.xlsx`, `.csv` і `.json`.

## Ліцензія

MIT © 2026 Oleksii Pometun
