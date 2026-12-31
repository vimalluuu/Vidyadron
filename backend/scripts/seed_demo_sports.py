import asyncio
from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal, engine
from app.sports import SportsEvent, today


async def seed() -> None:
    async with SessionLocal() as db:
        existing = set(await db.scalars(select(SportsEvent.sport).where(SportsEvent.demo)))
        for days, sport, categories in (
            (21, "Athletics", ["100 m sprint", "200 m sprint", "Long jump"]),
            (28, "Chess", ["Rapid", "Blitz"]),
            (35, "Badminton", ["Singles", "Doubles"]),
        ):
            if sport not in existing:
                db.add(SportsEvent(
                    title=f"Demo {sport} Trials", sport=sport, categories=categories,
                    event_date=today() + timedelta(days=days), demo=True, accepting=True,
                    age_groups=["Under 12", "Under 14", "Under 16", "Under 18", "Open"],
                    venue="Sample venue only",
                ))
        await db.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
