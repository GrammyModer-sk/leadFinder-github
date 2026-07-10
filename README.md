# ClientDesk LeadFinder

> A professional console tool for finding and enriching high-quality
> small-business leads — quality over volume.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](tests)

**Language / Мова:** [English](#english) · [Українська](#українська)

---

## English

ClientDesk LeadFinder finds and enriches leads for the ClientDesk service — a
Telegram administrator that collects inbound requests, asks clarifying questions,
forwards ready requests to a manager, and saves them to a table or CRM.

The pipeline is built for **quality, not volume**: it produces a shorter list of
stronger leads instead of a large, noisy scrape.

### How the search works

1. **Query planner** — reads your goal in plain language (for example,
   *"dental clinics that need a booking bot"*) and builds a normalized niche,
   ready-to-run queries for Google Maps, the local pack, and organic search, plus
   positive/negative keywords.
2. **Relevance filter** — scores every lead 0–10 against your exact goal and
   drops noise (marketplaces, job posts, government, wrong niche). Scoring runs
   in small batches so responses always fit the token budget.
3. **Hard constraints** — checkable requirements are extracted from your request
   (has Instagram/Telegram/phone, no website, rating ≥ 4.7, "private, not
   chains") and are **guaranteed in code**, not just requested from the model.
   If nothing matches every constraint, the best-by-relevance leads are shown.
4. **Scoring** — each lead is scored as a ClientDesk prospect (respects your
   `--intent`).

Up to **100 leads per run**. Without `OPENAI_API_KEY`, everything still works via
deterministic fallbacks (templates + keyword matching), so the pipeline never
crashes.

### Search modes

| Source | Description |
| --- | --- |
| `google_maps` | Google Maps businesses via SerpApi (phones, addresses, ratings). |
| `local_search` | Google local pack via SerpApi. |
| `interest` | Natural-language search: describe the client in words; the planner turns it into queries and runs maps + local + organic together. |
| `specific_site` | Search inside one domain via `site:` queries plus a polite direct crawl for contacts. |
| `search_engine` | Google organic results via SerpApi. |
| `full_pipeline` | Maps + local + organic together. |
| `manual_csv` | Enriches `data/input/leads.csv`. |
| `freelance` | Placeholder opportunity source (no auto-replies). |
| `mock` | Realistic sample data, no network — always works. |

Real sources never fall back to fake mock data. If no real leads are found, no
CSV/XLSX/JSON is written and a status file explains why.

### Install

Python **3.9+** is supported (the code avoids 3.10-only typing syntax).

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

If `python` is not available, use the Python launcher (`py`) or your IDE
interpreter.

### Configure

Copy `.env.example` to `.env` and fill keys only when you need real APIs:

```env
OPENAI_API_KEY=your_openai_api_key
SERPAPI_API_KEY=your_serpapi_key
OPENAI_MODEL=gpt-4.1-mini
DEFAULT_LIMIT=50
OUTPUT_DIR=data/output
REQUEST_TIMEOUT=10
MAX_SITE_PAGES=5
DEEP_ANALYSIS_ENABLED=true

AI_PLANNER_ENABLED=true
AI_RELEVANCE_ENABLED=true
AI_MAX_QUERIES=8
AI_TEMPERATURE=0.2
MIN_RELEVANCE=4

REQUEST_DELAY=0.4
COUNTRY_CODE=ua
```

Without API keys the project still works through mock and fallback logic.

### Interactive mode

```bash
python main.py
```

```text
SEARCH:
1. Google Maps (phones, addresses, ratings)
2. Local search (Google local pack)
3. Search by interests — describe the client in words
4. Search a specific site (enter a domain)
5. Search-engine websites (organic)
6. Full pipeline (all sources together)
EXTRA:
7. Manual CSV enrichment
8. Test mode (mock, no API)
9. Exit
```

### CLI examples

Test mode without API keys (always works):

```bash
python main.py --source mock --city "Kyiv" --niche "phone repair" --limit 10
```

Search by interests (niche and city are inferred automatically):

```bash
python main.py --source interest --city "Lviv" \
  --interests "barbershops that need an online booking bot" --limit 20 --lang ua
```

Google Maps with a specific goal:

```bash
python main.py --source google_maps --city "Kyiv" --niche "clinics" \
  --intent "need appointment automation" --limit 25 --depth deep
```

Local search:

```bash
python main.py --source local_search --city "Kyiv" --niche "car service" --limit 30
```

Specific site (`site:` search + direct contact crawl):

```bash
python main.py --source specific_site --site "example.com" --niche "dentistry" --limit 20
```

### Manual CSV enrichment

Put `data/input/leads.csv` with columns:

```text
name, website, phone, instagram, telegram, city, niche
```

Then run:

```bash
python main.py --source manual_csv --limit 50 --depth normal
```

### Output

Results are written to `data/output/`:

- `.xlsx` — main file for Excel: wide columns, filters, wrapped text.
- `.csv` — technical backup for importing into other tools.
- `.json` — technical copy for data review.

`LAST_RESULT.*` are quick-access copies of the latest run. `logs/leadfinder.log`
is a diagnostic log, not a result.

CSV columns:

```text
data_origin, name, city, niche, contact_action, contact_channel, contact_value,
website, instagram, telegram, email, google_maps_url, address, rating,
reviews_count, relevance, lead_score, lead_quality, source, status
```

The `relevance` column (0–10) shows how well a lead matches your goal; leads are
sorted by relevance first, then by lead score. If `data_origin = test`, the row
is sample data — do not contact it. Real leads have `data_origin = real`.

### Responsible scraping

Instead of breaking CAPTCHAs or evading anti-bot systems (against terms of
service and unlawful), the tool does **robust, polite collection**: the official
SerpApi for Google data, realistic headers and User-Agent rotation, gzip support,
a delay between requests (rate-limit), and retries with backoff. CAPTCHA solving,
ban-evasion proxies, and browser automation for spam are **deliberately not
implemented**.

### Not implemented (by design)

- No auto-sending or mass outreach.
- No Instagram login.
- No CAPTCHA bypass / anti-bot evasion / ban-evasion proxies.
- No browser automation for spam.
- No web UI or SaaS layer.

### Project structure

```text
LeadFinder/
├── app/
│   ├── integrations/   # OpenAI client, SerpApi client, website fetcher
│   ├── models/         # pydantic data models
│   ├── services/       # planner, relevance, constraints, scoring, dedup, export
│   ├── sources/        # google_maps, local, interest, specific_site, ...
│   └── utils/          # logging, validators, text cleaning
├── config/             # settings loaded from .env
├── data/
│   ├── input/          # manual CSV input
│   └── output/         # generated CSV / JSON / XLSX
├── tests/              # unit tests
├── main.py             # console entry point
└── requirements.txt
```

### Tech stack

Python 3.9+ · pydantic v2 · SerpApi · OpenAI · openpyxl (optional) · rich
(optional) · pytest.

### Running tests

```bash
python -m pytest -q
```

### License

Released under the [MIT License](LICENSE) — © 2026 Oleksii Pometun.

---

## Українська

ClientDesk LeadFinder шукає та збагачує ліди для сервісу ClientDesk — це
Telegram-адміністратор, який приймає вхідні звернення, ставить уточнюючі
питання, передає готові заявки менеджеру та зберігає їх у таблицю або CRM.

Пайплайн побудований на **якості, а не кількості**: він дає коротший список
сильніших лідів замість великого «шумного» скрапу.

### Як працює пошук

1. **Планувальник запитів** — читає вашу мету звичайними словами (наприклад,
   *«стоматології, яким потрібен бот для запису»*) і сам будує нормалізовану
   нішу, готові запити для Google Maps, локального пакета й organic-видачі, а
   також позитивні/негативні ключові слова.
2. **Фільтр релевантності** — оцінює кожен лід 0–10 за відповідністю саме вашій
   меті й відкидає сміття (маркетплейси, вакансії, держустанови, не ту нішу).
   Оцінка йде батчами, щоб відповідь завжди вкладалась у ліміт токенів.
3. **Жорсткі умови** — з вашого запиту витягуються конкретні вимоги (є
   Instagram/Telegram/телефон, без сайту, рейтинг ≥ 4.7, «приватні, не мережі»)
   і **гарантовано виконуються у коді**, а не лише просяться в моделі. Якщо під
   усі умови нічого не підходить — показуються найкращі за релевантністю.
4. **Скоринг** — кожен лід оцінюється як потенційний клієнт ClientDesk (враховує
   вашу мету `--intent`).

За один запуск — **максимум 100 лідів**. Без `OPENAI_API_KEY` усе працює на
детермінованих фолбеках (шаблони + збіг ключових слів), тому пайплайн ніколи не
падає.

### Режими пошуку

| Джерело | Опис |
| --- | --- |
| `google_maps` | Бізнеси з Google Maps через SerpApi (телефони, адреси, рейтинги). |
| `local_search` | Локальний пакет Google через SerpApi. |
| `interest` | Пошук звичайними словами: опишіть клієнта — планувальник побудує запити й запустить maps + local + organic разом. |
| `specific_site` | Пошук усередині одного домену через `site:` + ввічливий прямий обхід контактів. |
| `search_engine` | Organic-видача Google через SerpApi. |
| `full_pipeline` | Maps + local + organic разом. |
| `manual_csv` | Збагачує `data/input/leads.csv`. |
| `freelance` | Заглушка джерела можливостей (без авто-відповідей). |
| `mock` | Реалістичні тестові дані без мережі — працює завжди. |

Реальні джерела ніколи не підставляють фейкові mock-дані. Якщо реальних лідів
немає — CSV/XLSX/JSON не створюється, а статус-файл пояснює причину.

### Встановлення

Підтримується Python **3.9+** (код уникає синтаксису типізації лише для 3.10+).

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

Якщо команда `python` недоступна — використайте лаунчер `py` або інтерпретатор
вашої IDE.

### Налаштування

Скопіюйте `.env.example` у `.env` і заповніть ключі лише коли потрібні реальні
API:

```env
OPENAI_API_KEY=ваш_ключ_openai
SERPAPI_API_KEY=ваш_ключ_serpapi
OPENAI_MODEL=gpt-4.1-mini
DEFAULT_LIMIT=50
OUTPUT_DIR=data/output
REQUEST_TIMEOUT=10
MAX_SITE_PAGES=5
DEEP_ANALYSIS_ENABLED=true

AI_PLANNER_ENABLED=true
AI_RELEVANCE_ENABLED=true
AI_MAX_QUERIES=8
AI_TEMPERATURE=0.2
MIN_RELEVANCE=4

REQUEST_DELAY=0.4
COUNTRY_CODE=ua
```

Без ключів проєкт усе одно працює через mock і фолбек-логіку.

### Інтерактивний режим

```bash
python main.py
```

```text
ПОШУК:
1. Google Maps (телефони, адреси, рейтинги)
2. Локальний пошук (місцевий пакет Google)
3. Пошук по інтересах — опишіть клієнта словами
4. Пошук по конкретному сайту (введіть домен)
5. Пошукова видача сайтів (organic)
6. Повний пайплайн (усі джерела разом)
ДОДАТКОВО:
7. Збагачення CSV вручну
8. Тестовий режим (mock, без API)
9. Вийти
```

### Приклади CLI

Тестовий режим без ключів (працює завжди):

```bash
python main.py --source mock --city "Київ" --niche "ремонт телефонів" --limit 10
```

Пошук по інтересах (нішу й місто визначить сам):

```bash
python main.py --source interest --city "Львів" \
  --interests "барбершопи, яким потрібен бот для онлайн запису" --limit 20 --lang ua
```

Google Maps з уточненою метою:

```bash
python main.py --source google_maps --city "Київ" --niche "клініки" \
  --intent "потрібна автоматизація запису пацієнтів" --limit 25 --depth deep
```

Локальний пошук:

```bash
python main.py --source local_search --city "Київ" --niche "автосервіс" --limit 30
```

Пошук по конкретному сайту (`site:` + прямий обхід контактів):

```bash
python main.py --source specific_site --site "example.com" --niche "стоматологія" --limit 20
```

### Збагачення CSV вручну

Покладіть `data/input/leads.csv` з колонками:

```text
name, website, phone, instagram, telegram, city, niche
```

Потім запустіть:

```bash
python main.py --source manual_csv --limit 50 --depth normal
```

### Результат

Файли створюються в `data/output/`:

- `.xlsx` — головний файл для Excel: широкі колонки, фільтри, перенос тексту.
- `.csv` — технічний резерв для імпорту в інші інструменти.
- `.json` — технічна копія для перевірки даних.

`LAST_RESULT.*` — швидкі копії останнього запуску. `logs/leadfinder.log` — це
технічний журнал, а не результат.

Колонки CSV:

```text
data_origin, name, city, niche, contact_action, contact_channel, contact_value,
website, instagram, telegram, email, google_maps_url, address, rating,
reviews_count, relevance, lead_score, lead_quality, source, status
```

Колонка `relevance` (0–10) показує, наскільки лід відповідає вашій меті; ліди
сортуються спершу за релевантністю, потім за оцінкою. Якщо `data_origin = test`
— це тестовий рядок, по ньому не контактувати. Реальні ліди мають
`data_origin = real`.

### Відповідальний збір даних

Замість зламу CAPTCHA чи обходу антибот-систем (це проти правил сервісів і
незаконно) зроблено **надійний та ввічливий збір**: офіційний SerpApi для даних
Google, реалістичні заголовки й ротація User-Agent, підтримка gzip, пауза між
запитами (rate-limit) і повтори з backoff. Розв'язувач CAPTCHA, проксі для
обходу банів і браузерну автоматизацію для спаму **свідомо не реалізовано**.

### Не реалізовано (свідомо)

- Немає авто-розсилки чи масового спаму.
- Немає входу в Instagram.
- Немає обходу CAPTCHA / антибот-систем / проксі для обходу банів.
- Немає браузерної автоматизації для спаму.
- Немає веб-інтерфейсу чи SaaS-шару.

### Структура проєкту

```text
LeadFinder/
├── app/
│   ├── integrations/   # клієнт OpenAI, клієнт SerpApi, завантажувач сайтів
│   ├── models/         # моделі даних pydantic
│   ├── services/       # планувальник, релевантність, умови, скоринг, дедуп, експорт
│   ├── sources/        # google_maps, local, interest, specific_site, ...
│   └── utils/          # логування, валідатори, очищення тексту
├── config/             # налаштування з .env
├── data/
│   ├── input/          # вхідний CSV
│   └── output/         # згенеровані CSV / JSON / XLSX
├── tests/              # юніт-тести
├── main.py             # консольна точка входу
└── requirements.txt
```

### Технології

Python 3.9+ · pydantic v2 · SerpApi · OpenAI · openpyxl (опційно) · rich
(опційно) · pytest.

### Запуск тестів

```bash
python -m pytest -q
```

### Ліцензія

Проєкт випущено під [ліцензією MIT](LICENSE) — © 2026 Oleksii Pometun.
