from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from secrets import token_hex
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from redis.asyncio import Redis
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, aliased, mapped_column

from app import access
from app.config import FRONTEND_ORIGIN
from app.commerce import SCHOOLS, require_access
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import Base, Organization, OrganizationType, StudentProfile, User, UserRole
from app.document_text import Language, translations
from app.pdf import draw_qr, draw_text
from app.redis_client import get_redis
from app.storage import private_pdf

router = APIRouter(prefix="/api/v1/sports", tags=["sports"])
admin = require_roles(UserRole.ADMIN)
staff = require_roles(UserRole.ADMIN, UserRole.COORDINATOR)
DB = Annotated[AsyncSession, Depends(get_db)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def today() -> date:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


class SportsEvent(Base):
    __tablename__ = "sports_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    sport: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(120))
    event_date: Mapped[date]
    venue: Mapped[str] = mapped_column(String(200))
    categories: Mapped[list[str]] = mapped_column(JSON)
    age_groups: Mapped[list[str]] = mapped_column(JSON)
    archived: Mapped[bool] = mapped_column(default=False, server_default="false")
    accepting: Mapped[bool] = mapped_column(default=False)
    demo: Mapped[bool] = mapped_column(default=False)

    @property
    def is_open(self) -> bool:
        return not self.archived and self.accepting and self.event_date >= today()


class SportsRegistration(Base):
    __tablename__ = "sports_registrations"
    __table_args__ = (UniqueConstraint("event_id", "athlete_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("sports_events.id"))
    athlete_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    registered_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(50))
    age_group: Mapped[str] = mapped_column(String(50))
    coach_consent: Mapped[bool]
    code: Mapped[str] = mapped_column(String(24), unique=True, default=lambda: token_hex(12))
    withdrawn: Mapped[bool] = mapped_column(default=False, server_default="false")
    checked_in: Mapped[bool] = mapped_column(default=False)
    score: Mapped[str | None] = mapped_column(String(50))
    medal: Mapped[str | None] = mapped_column(String(10))
    talent: Mapped[str | None] = mapped_column(String(50))
    coach_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class EventInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    sport: Label
    title: str = Field(min_length=2, max_length=120)
    event_date: date
    venue: str = Field(min_length=2, max_length=200)
    categories: list[Label] = Field(min_length=1, max_length=20)
    age_groups: list[Label] = Field(min_length=1, max_length=20)

    @field_validator("categories", "age_groups")
    @classmethod
    def unique_options(cls, values):
        return list(dict.fromkeys(values))


class EntryInput(BaseModel):
    athlete_id: int
    category: Label
    age_group: Label
    permission: Literal[True]
    coach_consent: bool = False


class ResultInput(BaseModel):
    score: Label
    medal: Literal["Gold", "Silver", "Bronze"] | None = None
    talent: Label | None = None
    coach_id: int | None = None


class Ticket(BaseModel):
    code: str = Field(pattern=r"^[a-f0-9]{24}$")


@router.get("/events/manage")
async def manage_events(db: DB, _: User = Depends(admin)):
    return await event_list(db, True)


@router.get("/events")
async def events(db: DB):
    return await event_list(db, False)


async def event_list(db: DB, include_archived: bool):
    from app.commerce import DigitalProduct

    rows = await db.execute(
        select(SportsEvent, DigitalProduct.amount_paise, DigitalProduct.school_amount_paise)
        .outerjoin(DigitalProduct, DigitalProduct.event_id == SportsEvent.id)
        .order_by(SportsEvent.demo, SportsEvent.event_date, SportsEvent.id)
    )
    return [
        {**EventInput.model_validate(event, from_attributes=True).model_dump(),
         "id": event.id, "archived": event.archived, "demo": event.demo, "is_open": event.is_open,
         "accepting": event.accepting, "amount_paise": fee, "school_amount_paise": school_fee}
        for event, fee, school_fee in rows if include_archived or not event.archived
    ]


@router.post("/events", status_code=201)
async def publish(data: EventInput, db: DB, _: User = Depends(admin)):
    if data.event_date < today():
        raise HTTPException(422, "Choose today or a future date")
    event = SportsEvent(**data.model_dump())
    db.add(event)
    await db.commit()
    return {"id": event.id}


@router.put("/events/{event_id}")
async def set_accepting(event_id: int, accepting: bool, db: DB, _: User = Depends(admin)):
    event = await db.get(SportsEvent, event_id, with_for_update=True)
    if not event:
        raise HTTPException(404, "Event not found")
    if accepting and event.archived:
        raise HTTPException(409, "Restore this event first.")
    if accepting and event.event_date < today():
        raise HTTPException(409, "Event has ended")
    event.accepting = accepting
    await db.commit()
    return {"is_open": event.is_open}


@router.patch("/events/{event_id}")
async def edit_event(event_id: int, db: DB, data: EventInput | None = None,
                     archived: bool | None = None, _: User = Depends(admin)):
    event = await db.get(SportsEvent, event_id, with_for_update=True)
    if not event:
        raise HTTPException(404, "Event not found")
    if data and archived is None:
        if data.event_date < today():
            raise HTTPException(422, "Choose today or a future date")
        entries = (await db.scalars(select(SportsRegistration).where(SportsRegistration.event_id == event_id))).all()
        if any(e.category not in data.categories or e.age_group not in data.age_groups for e in entries):
            raise HTTPException(409, "Keep categories and age groups already in use.")
        if entries and (event.sport != data.sport or
                        (event.event_date != data.event_date and any(e.checked_in for e in entries))):
            raise HTTPException(409, "Keep the registered sport and checked-in date.")
        for field, value in data.model_dump().items():
            setattr(event, field, value)
    elif archived is not None and not data:
        event.archived = archived
        event.accepting = False
    else:
        raise HTTPException(422, "Check event details.")
    await db.commit()
    return {"id": event.id}


def school_students(user: User):
    return (
        select(User.id, User.full_name)
        .join(StudentProfile, StudentProfile.user_id == User.id)
        .join(Organization, Organization.id == StudentProfile.school_id)
        .where(Organization.admin_user_id == user.id, Organization.org_type == OrganizationType.SCHOOL,
               User.role == UserRole.STUDENT, User.is_active)
    )


@router.get("/athletes")
async def athletes(db: DB, user: User = Depends(require_roles(*SCHOOLS))):
    return (await db.execute(school_students(user).order_by(User.full_name))).mappings().all()


async def approve_coach(db: AsyncSession, redis: Redis, user: User, event: SportsEvent, code: str | None):
    await access.approve_sharing(db, redis, user, f"coach:{event.id}",
                                 f"share the student's name, age group and trial result for {event.title} "
                                 f"({event.event_date}) with an assigned coach", code)


@router.post("/events/{event_id}/register", status_code=201)
async def register(event_id: int, data: EntryInput, db: DB,
                   guardian_code: access.GuardianCode = None, redis: Redis = Depends(get_redis),
                   user: User = Depends(require_roles(UserRole.STUDENT, *SCHOOLS))):
    if user.role in SCHOOLS:
        if data.coach_consent:
            raise HTTPException(403, "Only the athlete account can opt into coach sharing")
        if not await db.scalar(school_students(user).where(User.id == data.athlete_id)):
            raise HTTPException(403, "Select a student enrolled at your school")
    elif user.id != data.athlete_id:
        raise HTTPException(403, "Register only your own account")
    event = await db.get(SportsEvent, event_id, with_for_update=True)
    if not event or not event.is_open:
        raise HTTPException(409, "Registration is closed")
    if data.category not in event.categories or data.age_group not in event.age_groups:
        raise HTTPException(422, "Select a listed category and age group")
    try:
        await require_access(db, user.id, "sports", event.id)
    except HTTPException as error:
        if user.role not in SCHOOLS or error.status_code != 402:
            raise
        await require_access(db, data.athlete_id, "sports", event.id)
    if data.coach_consent:
        await approve_coach(db, redis, user, event, guardian_code)
    entry = SportsRegistration(event_id=event.id, registered_by=user.id,
                               **data.model_dump(exclude={"permission"}))
    db.add(entry)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This athlete is already registered. Find the pass in the dashboard.")
    return {"id": entry.id}


def visible_entries(user: User):
    query = select(SportsRegistration)
    if user.role == UserRole.ADMIN:
        return query
    if user.role == UserRole.COACH_ACADEMY:
        return query.where(SportsRegistration.coach_id == user.id, SportsRegistration.coach_consent, ~SportsRegistration.withdrawn)
    if user.role in SCHOOLS:
        return query.where(SportsRegistration.registered_by == user.id,
                           SportsRegistration.athlete_id.in_(school_students(user).with_only_columns(User.id)))
    return query.where(SportsRegistration.athlete_id == user.id)


@router.get("/entries")
async def entries(db: DB, user: User = Depends(get_current_user)):
    coach = aliased(User)
    query = (visible_entries(user)
             .join(User, User.id == SportsRegistration.athlete_id)
             .outerjoin(coach, (coach.id == SportsRegistration.coach_id) & coach.is_active
                        & (coach.role == UserRole.COACH_ACADEMY))
             .join(SportsEvent, SportsEvent.id == SportsRegistration.event_id)
             .add_columns(User.full_name, coach.full_name, SportsEvent.title, SportsEvent.archived)
             .order_by(SportsRegistration.id.desc()))
    return [
        {"id": entry.id, "event_id": entry.event_id, "event_title": title, "cancelled": cancelled, "name": name, "category": entry.category,
         "age_group": entry.age_group, "checked_in": entry.checked_in,
         **({} if user.role in SCHOOLS or (entry.withdrawn and user.role != UserRole.ADMIN) else {"score": entry.score, "medal": entry.medal,
                                             "talent": entry.talent, "coach": coach_name}),
         **({"withdrawn":entry.withdrawn,"coach_id": entry.coach_id, "coach_consent": entry.coach_consent}
            if user.role == UserRole.ADMIN else {"coach_consent": entry.coach_consent} if user.role == UserRole.STUDENT else {})}
        for entry, name, coach_name, title, cancelled in await db.execute(query)
    ]


@router.put("/entries/{entry_id}/coach-consent")
async def coach_consent(entry_id: int, enabled: bool, db: DB,
                        guardian_code: access.GuardianCode = None, redis: Redis = Depends(get_redis),
                        user: User = Depends(require_roles(UserRole.STUDENT))):
    entry = await db.scalar(select(SportsRegistration).where(
        SportsRegistration.id == entry_id, SportsRegistration.athlete_id == user.id).with_for_update())
    if not entry:
        raise HTTPException(404, "Registration not found")
    if enabled and not entry.coach_consent:
        await approve_coach(db, redis, user, await db.get(SportsEvent, entry.event_id), guardian_code)
    entry.coach_consent = enabled
    if not enabled:
        entry.coach_id = None
    await db.commit()
    return {"coach_consent": enabled}


@router.get("/entries/{entry_id}/pass")
async def athlete_pass(entry_id: int, db: DB, lang: Language = "en",
                       user: User = Depends(require_roles(UserRole.STUDENT, *SCHOOLS))):
    entry = await db.scalar(visible_entries(user).where(SportsRegistration.id == entry_id))
    if not entry:
        raise HTTPException(404, "Pass not found")
    event = await db.get(SportsEvent, entry.event_id)
    if event.archived:
        raise HTTPException(409, "This event was cancelled.")
    athlete = await db.get(User, entry.athlete_id)
    buffer = BytesIO()
    tr = translations(lang)
    canvas = Canvas(buffer, pagesize=(560, 300))
    canvas.setFillColor("#11274b")
    canvas.rect(0, 240, 560, 60, fill=1, stroke=0)
    canvas.setFillColorRGB(1, 1, 1)
    draw_text(canvas, tr("VIDYADRON    /    ATHLETE PASS"), 26, 264, 300, 16, "Helvetica-Bold")
    if event.demo:
        draw_text(canvas, tr("DEMO - NO ADMISSION"), 359, 264, 175, 14, "Helvetica-Bold")
    canvas.setFillColor("#11274b")
    draw_text(canvas, tr(event.title), 26, 201, 332, 21, "Helvetica-Bold")
    draw_text(canvas, athlete.full_name, 26, 163, 332, 18, "Helvetica-Bold")
    draw_text(canvas, f"{tr(entry.category)}  /  {tr(entry.age_group)}", 26, 138, 332)
    draw_text(canvas, event.event_date.strftime("%d/%m/%Y"), 26, 98, 332)
    draw_text(canvas, tr(event.venue), 26, 76, 332)
    query = "" if lang == "en" else f"?lang={lang}"
    draw_qr(canvas, f"{FRONTEND_ORIGIN.rstrip('/')}/sports/check-in{query}#{entry.code}", 370, 68, 165)
    draw_text(canvas, f"{tr('Staff code')}   {entry.code}", 26, 28, 315, 12, "Courier")
    draw_text(canvas, f"{tr('Pass #')} {entry.id}", 414, 36, 104, 13, "Helvetica-Bold")
    canvas.save()
    return await private_pdf(f"sports/{lang}/athlete-pass-{entry.id}.pdf", buffer.getvalue())


@router.get("/events/{event_id}/roster")
async def roster(event_id: int, db: DB, lang: Language = "en", _: User = Depends(staff)):
    event = await db.get(SportsEvent, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    rows = await db.execute(
        select(SportsRegistration, User.full_name)
        .join(User, User.id == SportsRegistration.athlete_id)
        .where(SportsRegistration.event_id == event_id)
        .order_by(SportsRegistration.id)
    )
    buffer = BytesIO()
    tr = translations(lang)
    canvas = Canvas(buffer, pagesize=(842, 595))
    y = 0
    for entry, name in rows:
        if y < 40:
            if y:
                canvas.showPage()
            draw_text(canvas, f"{tr('STAFF ONLY')}   /   {tr(event.title)}   /   {event.event_date}", 30, 552, 780, 16, "Helvetica-Bold")
            draw_text(canvas, tr("Match name and code on the pass. Mark attendance, then enter codes online. Keep this list private."), 30, 530, 780, 11)
            y = 497
        draw_text(canvas, f"[{'x' if entry.checked_in else ' '}] #{entry.id}", 30, y, 70, 11, "Courier")
        draw_text(canvas, name, 112, y, 210, 12)
        draw_text(canvas, f"{tr(entry.category)} / {tr(entry.age_group)}", 330, y, 242, 12)
        draw_text(canvas, entry.code, 595, y, 220, 12, "Courier")
        y -= 25
    if not y:
        draw_text(canvas, tr("No registrations for this event."), 30, 550, 780)
    canvas.save()
    return Response(buffer.getvalue(), media_type="application/pdf", headers={
        "Cache-Control": "private, no-store",
        "Content-Disposition": f'attachment; filename="staff-roster-{event.id}.pdf"',
    })


@router.post("/check-in")
async def check_in(ticket: Ticket, db: DB, confirm: bool = False, _: User = Depends(staff)):
    entry = await db.scalar(select(SportsRegistration).where(
        SportsRegistration.code == ticket.code).with_for_update())
    if not entry:
        raise HTTPException(404, "Unknown pass")
    if entry.checked_in:
        raise HTTPException(409, "This pass was already checked in")
    event = await db.get(SportsEvent, entry.event_id)
    if event.archived:
        raise HTTPException(409, "This event was cancelled.")
    if not event.demo and event.event_date > today():
        raise HTTPException(409, "Check-in starts on the event date")
    athlete = await db.get(User, entry.athlete_id)
    if confirm:
        entry.checked_in = True
        await db.commit()
    return {"name": athlete.full_name, "event": event.title,
            "category": entry.category, "age_group": entry.age_group}


@router.get("/coaches")
async def coaches(db: DB, _: User = Depends(admin)):
    return (await db.execute(select(User.id, User.full_name).where(
        User.role == UserRole.COACH_ACADEMY, User.is_active).order_by(User.full_name))).mappings().all()


@router.patch("/entries/{entry_id}/result")
async def withdraw_result(entry_id: int, withdrawn: bool, db: DB, _: User = Depends(admin)):
    entry = await db.get(SportsRegistration, entry_id, with_for_update=True)
    if not entry or not entry.score:
        raise HTTPException(404, "Result not found.")
    entry.withdrawn = withdrawn
    await db.commit()
    return {"withdrawn":withdrawn}


@router.put("/entries/{entry_id}/result")
async def record_result(entry_id: int, data: ResultInput, db: DB, _: User = Depends(admin)):
    entry = await db.get(SportsRegistration, entry_id, with_for_update=True)
    if not entry or not entry.checked_in:
        raise HTTPException(409, "Check this athlete in first")
    if data.coach_id is not None:
        coach = await db.get(User, data.coach_id)
        if not entry.coach_consent or not coach or not coach.is_active or coach.role != UserRole.COACH_ACADEMY:
            raise HTTPException(422, "Coach assignment requires consent and an active, verified coach")
    entry.score, entry.medal, entry.talent, entry.coach_id = data.score, data.medal, data.talent, data.coach_id
    await db.commit()
    return {"id": entry.id}
