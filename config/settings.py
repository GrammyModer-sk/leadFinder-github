"""Application settings loaded from environment variables and optional .env."""

from __future__ import annotations

from dataclasses import dataclass
from os import environ, getenv
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"

if load_dotenv is not None:
    load_dotenv(ENV_PATH)
else:
    if ENV_PATH.exists():
        for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                environ.setdefault(key, value)


def _get_bool(name: str, default: bool) -> bool:
    value = getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _get_int(name: str, default: int) -> int:
    value = getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    value = getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Runtime settings for LeadFinder."""

    openai_api_key: str = getenv("OPENAI_API_KEY", "")
    serpapi_api_key: str = getenv("SERPAPI_API_KEY", "")
    openai_model: str = getenv("OPENAI_MODEL", "gpt-4.1-mini")
    default_limit: int = _get_int("DEFAULT_LIMIT", 50)
    output_dir: str = getenv("OUTPUT_DIR", "data/output")
    request_timeout: int = _get_int("REQUEST_TIMEOUT", 10)
    max_site_pages: int = _get_int("MAX_SITE_PAGES", 5)
    deep_analysis_enabled: bool = _get_bool("DEEP_ANALYSIS_ENABLED", True)
    input_csv_path: str = getenv("INPUT_CSV_PATH", "data/input/leads.csv")
    log_file: str = getenv("LOG_FILE", "logs/leadfinder.log")

    ai_planner_enabled: bool = _get_bool("AI_PLANNER_ENABLED", True)
    ai_relevance_enabled: bool = _get_bool("AI_RELEVANCE_ENABLED", True)
    ai_max_queries: int = _get_int("AI_MAX_QUERIES", 8)
    ai_temperature: float = _get_float("AI_TEMPERATURE", 0.2)
    min_relevance: int = _get_int("MIN_RELEVANCE", 4)

    request_delay: float = _get_float("REQUEST_DELAY", 0.4)
    country_code: str = getenv("COUNTRY_CODE", "ua")

    @property
    def output_path(self) -> Path:
        """Return the output directory as a Path."""
        return Path(self.output_dir)


settings = Settings()
