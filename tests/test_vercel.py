import os
import subprocess
import sys

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.config import database_url
from app.models import Reminder, Task, TaskCompletionHistory


def test_hosted_database_urls():
    assert database_url("postgres://host/db?sslmode=require") == (
        "postgresql+psycopg://host/db?sslmode=require"
    )
    assert database_url("postgresql://host/db") == "postgresql+psycopg://host/db"


def test_postgres_timestamp_ids():
    dialect = postgresql.dialect()
    for model in (Task, Reminder, TaskCompletionHistory):
        ddl = str(CreateTable(model.__table__).compile(dialect=dialect))
        assert "BIGINT" in ddl or "BIGSERIAL" in ddl


def test_gemini_environment_configuration():
    env = dict(os.environ, GEMINI_API_KEY="test-key", GEMINI_MODEL="test-model",
               AI_API_URL="https://example.invalid", VERCEL="0")
    result = subprocess.check_output(
        [sys.executable, "-c",
         "from app.config import Config; "
         "print(Config.AI_API_URL, Config.AI_MODEL, Config.AI_API_KEY)"],
        env=env, text=True,
    ).strip()
    assert result == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions "
        "test-model test-key"
    )
