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
    cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174").split(",") if o.strip()]
    public_base_url = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    allowed_web_domains = [d.strip().lower() for d in os.getenv("ALLOWED_WEB_DOMAINS", "localhost,127.0.0.1").split(",") if d.strip()]

    # Production options, both off by default so the demo path is unchanged.
    orchestrator = os.getenv("ORCHESTRATOR", "inline").lower()  # inline | temporal
    temporal_address = os.getenv("TEMPORAL_ADDRESS", "localhost:7233")
    temporal_namespace = os.getenv("TEMPORAL_NAMESPACE", "default")
    temporal_task_queue = os.getenv("TEMPORAL_TASK_QUEUE", "sentinel")
    langfuse_host = os.getenv("LANGFUSE_HOST", "").rstrip("/")
    langfuse_public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    langfuse_secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    langfuse_allow_cloud = _b("LANGFUSE_ALLOW_CLOUD", "false")  # case data must not leave the department's infrastructure unless this is set on purpose

    llm_mode = os.getenv("LLM_MODE", "auto").lower()
    llm_api_key = os.getenv("LLM_API_KEY", "")
    llm_model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")

    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    telegram_mode = os.getenv("TELEGRAM_MODE", "polling").lower()

    meta_app_secret = os.getenv("META_APP_SECRET", "")
    instagram_account_id = os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip()
    meta_page_token = os.getenv("META_PAGE_TOKEN", "")
    meta_verify_token = os.getenv("META_VERIFY_TOKEN", "")
    reply_delay_max = float(os.getenv("REPLY_DELAY_SECONDS", "0"))  # human-like typing pause cap; 0 = off
    whatsapp_token = os.getenv("WHATSAPP_TOKEN", "")
    whatsapp_phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    meta_graph_version = os.getenv("META_GRAPH_VERSION", "v21.0")

    data_dir = ROOT / "data"
    export_dir = ROOT / "data" / "exports"
    evidence_dir = ROOT / "data" / "evidence"


settings = Settings()
if settings.public_base_url and settings.public_base_url not in settings.cors_origins:
    settings.cors_origins.append(settings.public_base_url)
if settings.jwt_secret == "dev-secret-change-me" and not settings.demo_mode:
    raise RuntimeError("Set JWT_SECRET to a long random value before running with DEMO_MODE=false")
for d in (settings.data_dir, settings.export_dir, settings.evidence_dir):
    d.mkdir(parents=True, exist_ok=True)
