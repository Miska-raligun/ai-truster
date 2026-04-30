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
    sidecar: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    contents = await file.read()
    sidecar_bytes = await sidecar.read()
    if not contents or not sidecar_bytes:
        raise HTTPException(400, "Both `file` and `sidecar` are required")
    try:
        result = await certify_service.verify_with_sidecar(
            session=session, file_bytes=contents, sidecar_bytes=sidecar_bytes
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return JSONResponse(result)
