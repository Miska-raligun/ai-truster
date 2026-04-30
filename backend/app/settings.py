from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8000
    env: str = "development"
    allowed_origins: str = "http://localhost:3000"

    storage_dir: str = "./storage"
    database_url: str = "sqlite+aiosqlite:///./ai_truster.db"

    active_key_id: str = "trust-root-2026-04"
    pqc_alg: str = "ML-DSA-65"

    gptzero_api_key: str = ""
    hive_api_key: str = ""

    otp_ttl_seconds: int = 600
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@ai-truster.local"

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir).resolve()
        (p / "keys").mkdir(parents=True, exist_ok=True)
        (p / "uploads").mkdir(parents=True, exist_ok=True)
        return p

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
