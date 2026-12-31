import logging
import os
import secrets
from typing import Annotated

import httpx
from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel, EmailStr
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import COOKIE_SECURE
from app.models import StudentProfile, User
from app.redis_client import get_redis

RESEND_KEY = os.getenv("RESEND_API_KEY")
SENDER = os.getenv("RESEND_FROM_EMAIL")
TURNSTILE_KEY = os.getenv("TURNSTILE_SECRET_KEY")
VERIFY_EMAIL = bool(COOKIE_SECURE or RESEND_KEY)
GuardianCode = Annotated[str | None, Header(alias="X-Guardian-Code", pattern=r"^[0-9]{6}$")]


class ConsentRequest(BaseModel):
    email: EmailStr
    guardian_email: EmailStr


async def protect_form(request: Request, redis: Redis = Depends(get_redis)):
    key = f"vidyadron:auth:{request.client.host if request.client else 'unknown'}"
    try:
        await redis.set(key, "0", nx=True, ex=60)
        if await redis.incr(key) > 20:
            raise HTTPException(429, "Too many attempts. Please wait one minute.")
    except RedisError:
        raise HTTPException(503, "Sign-in service unavailable. Try again shortly.")
    if TURNSTILE_KEY:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                    data={"secret": TURNSTILE_KEY, "response": request.headers.get("X-Turnstile", "")},
                )
                response.raise_for_status()
                if not response.json().get("success"):
                    raise HTTPException(403, "Please repeat the security check.")
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Security check unavailable. Try again shortly.")


async def send_email(recipient: str, subject: str, text: str) -> bool:
    if not RESEND_KEY or not SENDER:
        return False
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            result = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {RESEND_KEY}"},
                json={"from": SENDER, "to": [recipient], "subject": subject, "text": text},
            )
            result.raise_for_status()
            return True
    except httpx.HTTPError:
        logging.warning("Transactional email delivery failed")
        return False


async def request_consent(data: ConsentRequest, redis: Redis = Depends(get_redis)):
    email, guardian = data.email.lower(), data.guardian_email.lower()
    if email == guardian:
        raise HTTPException(422, "Enter a separate parent or guardian email")
    if not await redis.set(f"vidyadron:cooldown:{guardian}", "1", nx=True, ex=60):
        raise HTTPException(429, "Wait one minute before requesting another code.")
    code = f"{secrets.randbelow(1000000):06d}"
    if not await send_email(
        guardian, "Approve a Vidyadron student account",
        f"Only enter {code} on Vidyadron if you are the parent or guardian of {email} and agree "
        "to their registration and the storage of contact, class, exam and sports records. "
        "This code is valid for 10 minutes. Ignore unexpected requests.",
    ):
        raise HTTPException(503, "Guardian email delivery unavailable. Try again later.")
    await redis.set(f"vidyadron:guardian:{guardian}", f"{email}:{code}", ex=600)
    return {"sent": True}


async def approve_sharing(db: AsyncSession, redis: Redis, user: User, scope: str, permission: str,
                          code: str | None):
    if not VERIFY_EMAIL:
        return
    profile = await db.get(StudentProfile, user.id)
    if not profile:
        raise HTTPException(403, "Missing student profile. Contact your coordinator.")
    guardian = profile.guardian_email
    if not guardian:
        return
    key = f"vidyadron:sharing:{user.id}:{scope}"
    if code:
        if await redis.getdel(key) != code:
            raise HTTPException(403, "Invalid or expired guardian code. Try again to request a new one.")
        return
    message = f"Approve only if you are the guardian of {user.email} and agree to {permission}."
    await db.rollback()  # Release the school or event lock before waiting for email.
    if await redis.get(key) is None:
        if not await redis.set(f"vidyadron:sharing-wait:{guardian}:{scope.split(':')[0]}", "1", nx=True, ex=60):
            raise HTTPException(429, "Wait one minute before requesting another guardian code.")
        value = f"{secrets.randbelow(1000000):06d}"
        if not await send_email(guardian, "Vidyadron sharing permission",
                                f"{message} Enter {value} on Vidyadron within 10 minutes. Ignore unexpected requests."):
            raise HTTPException(503, "Guardian email delivery unavailable. Try again later.")
        await redis.set(key, value, ex=600)
    raise HTTPException(428, "Ask your parent or guardian to enter the six-digit code emailed to them. It lasts 10 minutes.")
