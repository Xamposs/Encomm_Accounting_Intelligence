"""Typed application configuration.

All runtime configuration comes from environment variables (prefix ENCOMM_)
plus an optional root `.env` file. No credentials or secrets are hardcoded
anywhere in the source tree; development defaults are synthetic only.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# apps/api/app/core/config.py -> parents[4] is the monorepo root, where the
# root .env lives when the developer works from the repository root.
_REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ENCOMM_",
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "encomm-api"
    version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    log_level: str = "info"

    api_v1_prefix: str = "/api/v1"

    database_url: str = (
        "postgresql+asyncpg://encomm:encomm_dev_change_me@127.0.0.1:5432/encomm"
    )
    redis_url: str = "redis://127.0.0.1:6379/0"

    # Development allowlist only; production TLS/proxying comes later.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Application display timezone; storage is always UTC (encomm_domain).
    timezone: str = "Europe/Athens"

    # ---------------------------------------------------------------- imports
    # Development-only demo tenant identity. When ENCOMM_ENVIRONMENT is
    # "development" AND no X-Encomm-Tenant-Id header is supplied, requests are
    # attributed to this tenant. In "production" this is IGNORED and the
    # tenant resolver FAILS CLOSED (no silent default tenant for real traffic).
    dev_tenant_id: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> object:
        """Accept JSON-array strings from the environment (Pydantic also tries
        JSON parsing for complex fields; this makes the intent explicit)."""
        if isinstance(value, str):
            return json.loads(value)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()