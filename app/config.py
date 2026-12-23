import os
import time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

VERCEL = os.environ.get("VERCEL") == "1"
if VERCEL:
    timezone_name = os.environ.get("TIMEBOT_TIMEZONE", "UTC")
    ZoneInfo(timezone_name)  # Reject invalid timezone names at startup.
    os.environ["TZ"] = timezone_name
    if hasattr(time, "tzset"):
        time.tzset()


def database_url(value):
    """Use the psycopg 3 driver for hosted PostgreSQL URLs."""
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value[len("postgres://"):]
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value[len("postgresql://"):]
    return value


gemini_key = os.environ.get("GEMINI_API_KEY")


class Config:
    """Settings read from environment variables and the local .env file."""

    SECRET_KEY = os.environ.get("SECRET_KEY")
    VERCEL = VERCEL
    TIMEBOT_PRODUCTION = os.environ.get("TIMEBOT_PRODUCTION") == "1" or VERCEL
    SIGNUP_TOKEN = os.environ.get("TIMEBOT_SIGNUP_TOKEN")
    SESSION_COOKIE_SECURE = TIMEBOT_PRODUCTION
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    AI_API_KEY = gemini_key or os.environ.get("AI_API_KEY")
    AI_API_URL = ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
                  if gemini_key else os.environ.get("AI_API_URL", "https://api.openai.com/v1/chat/completions"))
    AI_MODEL = ((os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite")
                if gemini_key else os.environ.get("AI_MODEL", "gpt-4o-mini"))
    SQLALCHEMY_DATABASE_URI = database_url(os.environ.get("DATABASE_URL") or "sqlite:///timebot.sqlite3")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = ({"pool_pre_ping": True, "pool_size": 2, "max_overflow": 0}
                                 if VERCEL else {})

