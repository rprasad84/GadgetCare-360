"""All settings in one place. Values come from the .env file."""
import os
import re
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", encoding="utf-8-sig")

# Stop CrewAI from sending usage data or asking about tracing
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

DATA = Path(os.getenv("DATA_DIR") or ROOT / "data")
OPENAI_MODEL = os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
EMBED_MODEL = os.getenv("EMBED_MODEL") or "text-embedding-3-small"
def _clean_url(value):
    """Accept the address even with quotes, spaces, <> or a stray prefix; add https:// if it is missing."""
    value = (value or "").strip()
    if not value:
        return ""
    found = re.search(r"https?://[^\s\"'<>]+", value, re.I)
    if found:
        return found.group(0)
    return "https://" + value.strip("\"'<> /:")


N8N_WEBHOOK_URL = _clean_url(os.getenv("N8N_WEBHOOK_URL"))
N8N_WEBHOOK_SECRET = os.getenv("N8N_WEBHOOK_SECRET", "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
MAX_FILE_BYTES = 5 * 1024 * 1024

# Label shown to the customer -> language name given to the translator. English is the default.
LANGUAGES = {"English": "English", "தமிழ் (Tamil)": "Tamil", "हिन्दी (Hindi)": "Hindi",
             "తెలుగు (Telugu)": "Telugu", "ಕನ್ನಡ (Kannada)": "Kannada", "മലയാളം (Malayalam)": "Malayalam"}

# Agent trace is a debugging aid for the developer. Hidden from customers unless SHOW_TRACE=true in .env
SHOW_TRACE = os.getenv("SHOW_TRACE", "false").strip().lower() in ("1", "true", "yes")
