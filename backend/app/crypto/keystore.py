"""Manages the active signing keypair on disk + DB metadata."""
from __future__ import annotations

import base64
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import KeyRecord
from ..settings import get_settings
from . import pqc


def _keys_dir() -> Path:
    return get_settings().storage_path / "keys"


def _secret_path(key_id: str) -> Path:
    return _keys_dir() / f"{key_id}.sk"


def _public_path(key_id: str) -> Path:
    return _keys_dir() / f"{key_id}.pk"


async def ensure_active_key(session: AsyncSession) -> KeyRecord:
    settings = get_settings()
    key_id = settings.active_key_id

    existing = await session.scalar(select(KeyRecord).where(KeyRecord.key_id == key_id))
    if existing is not None and _secret_path(key_id).exists():
        return existing

    public_key, secret_key = pqc.keygen()

    _keys_dir().mkdir(parents=True, exist_ok=True)
    _secret_path(key_id).write_bytes(secret_key)
    _secret_path(key_id).chmod(0o600)
    _public_path(key_id).write_bytes(public_key)

    record = KeyRecord(
        key_id=key_id,
        alg=pqc.algorithm_name(),
        public_key_b64=base64.b64encode(public_key).decode("ascii"),
        secret_key_path=str(_secret_path(key_id)),
    )
    if existing is not None:
        # Re-write to keep DB and on-disk material consistent if the file was lost.
        existing.alg = record.alg
        existing.public_key_b64 = record.public_key_b64
        existing.secret_key_path = record.secret_key_path
        await session.commit()
        await session.refresh(existing)
        return existing

    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record


async def get_key(session: AsyncSession, key_id: str) -> KeyRecord | None:
    return await session.scalar(select(KeyRecord).where(KeyRecord.key_id == key_id))


def load_secret_key(key_record: KeyRecord) -> bytes:
    return Path(key_record.secret_key_path).read_bytes()


def load_public_key(key_record: KeyRecord) -> bytes:
    return base64.b64decode(key_record.public_key_b64.encode("ascii"))
