from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..declarations import otp as otp_module

router = APIRouter(prefix="/api/otp", tags=["otp"])


class OtpRequestIn(BaseModel):
    email: EmailStr


class OtpRequestOut(BaseModel):
    token: str


class OtpConfirmIn(BaseModel):
    token: str = Field(min_length=8)
    code: str = Field(min_length=4, max_length=10)


class OtpConfirmOut(BaseModel):
    voucher: str


@router.post("/request", response_model=OtpRequestOut)
async def request_otp(payload: OtpRequestIn, session: AsyncSession = Depends(get_session)) -> OtpRequestOut:
    token = await otp_module.request_otp(session, str(payload.email))
    return OtpRequestOut(token=token)


@router.post("/confirm", response_model=OtpConfirmOut)
async def confirm_otp(payload: OtpConfirmIn, session: AsyncSession = Depends(get_session)) -> OtpConfirmOut:
    try:
        voucher = await otp_module.confirm_otp(session, payload.token, payload.code)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return OtpConfirmOut(voucher=voucher)
