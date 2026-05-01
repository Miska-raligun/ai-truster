from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..services import certify_service

router = APIRouter(prefix="/api", tags=["verify"])


@router.post("/verify")
async def verify_endpoint(
    file: UploadFile = File(...),
    sidecar: UploadFile | None = File(None),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    contents = await file.read()
    if not contents:
        raise HTTPException(400, "`file` is required")
    sidecar_bytes = await sidecar.read() if sidecar is not None else None
    if sidecar is not None and not sidecar_bytes:
        sidecar_bytes = None
    result = await certify_service.verify_file(
        session=session, file_bytes=contents, sidecar_bytes=sidecar_bytes
    )
    return JSONResponse(result)
