from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI EvalGuard"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./evalguard.db"

    auth_required: bool = True
    jwt_secret: str = "dev-only-secret-change-in-production"
    allow_dev_seed: bool = True
    allow_private_endpoints: bool = True  # Set false in production to block loopback/RFC1918 SSRF
    ssrf_allowlist: str = ""  # Optional comma-separated allowed external hostnames
    redact_pii_on_store: bool = True  # Masks SSNs, cards, emails & API keys before DB storage
    encryption_key: str = ""  # Optional dedicated Fernet key source (defaults to jwt_secret)
    retention_days: int = 90  # Default age threshold for admin retention purge
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080"

    openai_api_key: str = ""
    gemini_api_key: str = ""
    ollama_base_url: str = ""

    gate_min_accuracy: float = 0.75
    gate_min_groundedness: float = 0.75
    gate_max_critical_security: int = 0
    gate_max_high_security: int = 1

    mcp_api_base_url: str = "http://localhost:8000"
    mcp_default_api_key: str = "eg_evaluator_demo_key_2026"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ssrf_allowlist_hosts(self) -> List[str]:
        return [h.strip().lower() for h in self.ssrf_allowlist.split(",") if h.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
