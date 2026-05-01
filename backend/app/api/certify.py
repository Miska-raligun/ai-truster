from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..services import certify_service

router = APIRouter(prefix="/api", tags=["certify"])


@router.post("/certify")
async def certify_endpoint(
    request: Request,
    file: UploadFile = File(...),
    mode: str = Form("auto_detect"),
    declarant_email: str | None = Form(None),
    declarant_name: str | None = Form(None),
    claim: str | None = Form(None),
    statement: str | None = Form(None),
    voucher: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    contents = await file.read()
    if not contents:
        raise HTTPException(400, "Empty file")
    issuer = request.headers.get("host", "ai-truster.local")
    try:
        result = await certify_service.certify(
            session=session,
            file_bytes=contents,
            filename=file.filename or "untitled",
            mime_type=file.content_type or "application/octet-stream",
            mode=mode,
            issuer=issuer,
            declarant_email=declarant_email,
            declarant_name=declarant_name,
            claim=claim,
            statement=statement,
            voucher=voucher,
        )
    except certify_service.CertifyError as e:
        raise HTTPException(400, str(e)) from e

    base_name = file.filename or "untitled"
    embedded_filename = _signed_filename(base_name) if result["embed_supported"] else base_name
    return JSONResponse(
        {
            "manifest": result["manifest"],
            "signature_b64": result["signature_b64"],
            "sidecar_b64": base64.b64encode(result["sidecar_bytes"]).decode("ascii"),
            "embedded_b64": base64.b64encode(result["embedded_bytes"]).decode("ascii"),
            "embed_supported": result["embed_supported"],
            "embed_skip_reason": result.get("embed_skip_reason"),
            "embedded_filename": embedded_filename,
            "key": result["key"],
        }
    )


def _signed_filename(name: str) -> str:
    """Insert ``.signed`` before the extension so users can tell embedded files apart."""
    if "." in name:
        stem, _, ext = name.rpartition(".")
        return f"{stem}.signed.{ext}"
    return f"{name}.signed"
