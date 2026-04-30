from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import ManifestRecord

router = APIRouter(prefix="/api", tags=["manifest"])


@router.get("/manifest/{sha256}")
async def get_manifest(sha256: str, session: AsyncSession = Depends(get_session)) -> dict:
    stmt = (
        select(ManifestRecord)
        .where(ManifestRecord.file_sha256 == sha256)
        .order_by(desc(ManifestRecord.created_at))
        .limit(1)
    )
    record = await session.scalar(stmt)
    if record is None:
        raise HTTPException(404, "No manifest for this hash")
    return {
        "manifest": json.loads(record.manifest_json),
        "signature_b64": record.signature_b64,
        "key_id": record.key_id,
        "alg": record.alg,
        "mode": record.mode,
    }
