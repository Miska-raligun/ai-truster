from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..crypto import keystore, pqc
from ..db import get_session

router = APIRouter(prefix="/api", tags=["keys"])


@router.get("/pubkey/{key_id}")
async def get_public_key(key_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    record = await keystore.get_key(session, key_id)
    if record is None:
        raise HTTPException(404, "Unknown key id")
    return {
        "key_id": record.key_id,
        "alg": record.alg,
        "public_key_b64": record.public_key_b64,
        "is_post_quantum": record.alg.startswith("ML-DSA") and pqc.is_post_quantum(),
    }


@router.get("/keys/active")
async def get_active_key(session: AsyncSession = Depends(get_session)) -> dict:
    record = await keystore.ensure_active_key(session)
    return {
        "key_id": record.key_id,
        "alg": record.alg,
        "public_key_b64": record.public_key_b64,
        "is_post_quantum": pqc.is_post_quantum(),
    }
