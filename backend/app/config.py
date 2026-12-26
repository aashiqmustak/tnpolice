import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _b(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    database_url = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{ROOT}/data/sentinel.db")
    jwt_secret = os.getenv("JWT_SECRET", "dev-secret-change-me")
    demo_mode = _b("DEMO_MODE", "true")
    public_base_url = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    allowed_web_domains = [d.strip().lower() for d in os.getenv("ALLOWED_WEB_DOMAINS", "localhost,127.0.0.1").split(",") if d.strip()]

    llm_mode = os.getenv("LLM_MODE", "auto").lower()
    llm_api_key = os.getenv("LLM_API_KEY", "")
    llm_model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")

    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    telegram_mode = os.getenv("TELEGRAM_MODE", "polling").lower()

    meta_app_secret = os.getenv("META_APP_SECRET", "")
    meta_page_token = os.getenv("META_PAGE_TOKEN", "")
    meta_verify_token = os.getenv("META_VERIFY_TOKEN", "")
    meta_graph_version = os.getenv("META_GRAPH_VERSION", "v21.0")

    data_dir = ROOT / "data"
    export_dir = ROOT / "data" / "exports"
    evidence_dir = ROOT / "data" / "evidence"


settings = Settings()
for d in (settings.data_dir, settings.export_dir, settings.evidence_dir):
    d.mkdir(parents=True, exist_ok=True)
