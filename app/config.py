import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GCP_PROJECT: str = os.getenv("GCP_PROJECT", "").strip()
GCS_BUCKET: str = os.getenv("GCS_BUCKET", "dignitymatch-vault-2gjeqo").strip()
JWT_SECRET: str = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    # Ephemeral fallback only if env is completely unset; never commit a static secret.
    import secrets
    JWT_SECRET = secrets.token_urlsafe(32)

JWT_ALGORITHM: str = "HS256"
JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "12"))
SESSION_COOKIE_NAME: str = "dm_session"
COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
GROQ_BASE_URL: str = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip().rstrip("/")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()

GEMINI_PRIMARY_MODEL: str = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-helium").strip()
GEMINI_FALLBACK_MODEL: str = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.8-flash").strip()

LOCAL_DATA_DIR: Path = BASE_DIR / ".local_data"
LOCAL_VAULT_DIR: Path = BASE_DIR / ".local_vault"
PORT: int = int(os.getenv("PORT", "8080"))
