from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def isolated_storage(monkeypatch, tmp_path):
    storage = tmp_path / "storage"
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("STORAGE_DIR", str(storage))
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("ACTIVE_KEY_ID", "test-key")
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:3000")

    from app import db as app_db
    from app import settings as app_settings

    app_settings.get_settings.cache_clear()
    app_db.reset_engine()
    yield
    app_settings.get_settings.cache_clear()
    app_db.reset_engine()
