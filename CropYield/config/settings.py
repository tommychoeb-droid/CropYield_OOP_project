"""Application settings, read from environment variables / a local .env file.

The password is never hard-coded and is hidden from repr() so it cannot leak
into logs or tracebacks by accident.

Stage 8.4 change: the fallback user is now the least-privilege application
login (cropyield_app), not the superuser "postgres". If .env is missing the
app fails safely with a login error instead of silently using a powerful account.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

APP_ROLE = "cropyield_app"


@dataclass(frozen=True)
class DbSettings:
    host: str = "localhost"
    port: int = 5432
    dbname: str = "crop_yield_db"
    user: str = APP_ROLE
    password: str = field(default="", repr=False)   # hidden from repr()
    schema: str = "cropyield"

    @classmethod
    def from_env(cls) -> "DbSettings":
        return cls(
            host=os.getenv("PGHOST", "localhost"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "crop_yield_db"),
            user=os.getenv("PGUSER", APP_ROLE),
            password=os.getenv("PGPASSWORD", ""),
            schema=os.getenv("PGSCHEMA", "cropyield"),
        )


LOG_DIR = PROJECT_ROOT / "logs"
EXPORT_DIR = PROJECT_ROOT / "exports"
