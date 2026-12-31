"""Privileged local operator command for independently verified staff."""
import argparse
import asyncio

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, UserRole


async def grant(email: str, role: str):
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email.strip().lower()))
        expected = UserRole.SCHOOL_ADMIN if role == "COORDINATOR" else UserRole.STUDENT
        if not user or user.role != expected:
            raise SystemExit(f"Expected a registered {expected.value} account")
        user.role = UserRole(role)
        user.session_version += 1
        await db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("role", choices=["COORDINATOR", "COACH_ACADEMY", "ADMIN"])
    args = parser.parse_args()
    asyncio.run(grant(args.email, args.role))
