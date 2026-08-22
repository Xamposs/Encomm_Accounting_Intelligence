from __future__ import annotations

from app.core.config import Settings


def test_defaults_are_safe_and_greek_product_defaults() -> None:
    settings = Settings()
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.timezone == "Europe/Athens"
    assert settings.environment == "development"
    assert settings.app_name == "encomm-api"
    assert "http://localhost:3000" in settings.cors_origins


def test_cors_origins_accepts_json_env_string(monkeypatch) -> None:
    monkeypatch.setenv("ENCOMM_CORS_ORIGINS", '["http://host.example:3000"]')
    monkeypatch.setenv("ENCOMM_LOG_LEVEL", "debug")
    monkeypatch.setenv("ENCOMM_ENVIRONMENT", "test")
    settings = Settings()
    assert settings.cors_origins == ["http://host.example:3000"]
    assert settings.log_level == "debug"
    assert settings.environment == "test"


def test_database_url_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("ENCOMM_DATABASE_URL", "postgresql+asyncpg://other:pass@db:5432/otherdb")
    settings = Settings()
    assert settings.database_url.startswith("postgresql+asyncpg://other")