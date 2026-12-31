import io
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from redis.asyncio import Redis
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import ForeignKey, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app import access
from app.commerce import require_access
from app.config import FRONTEND_ORIGIN
from app.redis_client import get_redis
from app.sheets import rows_by_email
from app.storage import private_pdf
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import (
    Base, Exam, Organization, OrganizationType, StudentProfile, User, UserRole,
)
from app.document_text import Language, translations
from app.pdf import draw_text

router = APIRouter()
SCHOOL_ROLES = (UserRole.SCHOOL_ADMIN, UserRole.COORDINATOR)


class ExamRegistration(Base):
    __tablename__ = "exam_registrations"
    __table_args__ = (UniqueConstraint("exam_id", "user_id", name="uq_exam_student"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    school_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"))

    @property
    def roll(self) -> str:
        return f"VD-{self.exam_id}-{self.id:06d}"


async def _school(db: AsyncSession, code: int) -> Organization:
    school = await db.scalar(
        select(Organization).join(User, User.id == Organization.admin_user_id).where(
            Organization.org_type == OrganizationType.SCHOOL,
            User.id == code, User.role.in_(SCHOOL_ROLES), User.is_active,
        )
    )
    if not school:
        raise HTTPException(404, "School code not found")
    return school


@router.get("/school")
async def school_info(
    code: int | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict | None:
    if code is None:
        school = await db.scalar(
            select(Organization).join(StudentProfile, StudentProfile.school_id == Organization.id)
            .where(StudentProfile.user_id == user.id)
        )
    else:
        school = await _school(db, code)
    if not school:
        return None
    profile = await db.get(StudentProfile, user.id)
    return {"name": school.name, "code": school.admin_user_id,
            "share_results": bool(profile and profile.school_id == school.id and profile.share_school_results)}


@router.put("/school/results")
async def share_results(code: int, enabled: bool, db: AsyncSession = Depends(get_db),
                        guardian_code: access.GuardianCode = None, redis: Redis = Depends(get_redis),
                        user: User = Depends(require_roles(UserRole.STUDENT))):
    profile = await db.get(StudentProfile, user.id, with_for_update=True)
    school = await _school(db, code)
    if not profile or profile.school_id != school.id:
        raise HTTPException(409, "School connection changed. Reload your dashboard.")
    if enabled and not profile.share_school_results:
        await access.approve_sharing(db, redis, user, f"marks:{school.id}",
                                     f"share best marks and school rank with {school.name} for papers it registered", guardian_code)
    profile.share_school_results = enabled
    await db.commit()
    return {"share_results": enabled}


@router.post("/school/{code}")
async def link_school(
    code: int,
    db: AsyncSession = Depends(get_db),
    guardian_code: access.GuardianCode = None, redis: Redis = Depends(get_redis),
    user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict:
    profile = await db.get(StudentProfile, user.id, with_for_update=True)
    if not profile:
        raise HTTPException(404, "Student profile not found")
    if code and profile.school_id:
        raise HTTPException(409, "Disconnect your current school before joining another")
    school = await _school(db, code) if code else None
    if school:
        await access.approve_sharing(db, redis, user, f"school:{school.id}",
                                     f"let {school.name} see the student's name, register them for exams and sports "
                                     "and print their admit cards and passes", guardian_code)
    profile.share_school_results = False
    profile.school_id = school.id if school else None
    await db.commit()
    return {"linked": bool(code)}


async def register_students(
    db: AsyncSession, exam: Exam, user: User, emails: dict | None = None,
) -> int:
    school_id = None
    if emails is None:
        student_ids = [user.id]
    else:
        query = select(User.id).where(User.role == UserRole.STUDENT, User.is_active, User.email.in_(emails))
        if user.role in SCHOOL_ROLES:
            school_id = (await _school(db, user.id)).id
            query = query.join(StudentProfile).where(StudentProfile.school_id == school_id)
        student_ids = list(await db.scalars(query))
        if len(student_ids) != len(emails):
            raise HTTPException(422, "Check every student email and school connection before uploading.")
    if user.role == UserRole.STUDENT:
        school_owner = await db.scalar(
            select(Organization.admin_user_id).join(ExamRegistration, ExamRegistration.school_id == Organization.id)
            .where(ExamRegistration.exam_id == exam.id, ExamRegistration.user_id == user.id)
        )
        if school_owner:
            try:
                await require_access(db, school_owner, "exam", exam.id)
            except HTTPException as error:
                if error.status_code not in (402, 403):
                    raise
            else:
                return 0
        await require_access(db, user.id, "exam", exam.id)
    existing = set(await db.scalars(
        select(ExamRegistration.user_id).where(
            ExamRegistration.exam_id == exam.id, ExamRegistration.user_id.in_(student_ids),
        )
    ))
    new = set(student_ids) - existing
    if new:
        if user.role != UserRole.STUDENT:
            await require_access(db, user.id, "exam", exam.id)
        db.add_all(
            ExamRegistration(exam_id=exam.id, user_id=student_id, school_id=school_id)
            for student_id in sorted(new)
        )
        try:
            await db.flush()
        except IntegrityError as error:
            await db.rollback()
            raise HTTPException(409, "Registrations changed. Reload and try again.") from error
    return len(new)


@router.post("/{exam_id}/register")
async def register_exam(
    exam_id: int,
    file: UploadFile | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN, *SCHOOL_ROLES)),
) -> dict:
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if not exam or not exam.is_published or exam.archived:
        raise HTTPException(404, "Published exam not found")
    if user.role == UserRole.STUDENT and file:
        raise HTTPException(403, "Only schools and administrators can submit a student list")
    if user.role != UserRole.STUDENT and not file:
        raise HTTPException(422, "Upload the student list CSV or XLSX")
    emails = await rows_by_email(file) if file else None
    added = await register_students(db, exam, user, emails)
    await db.commit()
    return {"added": added}


def _visible(user: User):
    query = select(ExamRegistration).select_from(ExamRegistration)
    if user.role == UserRole.ADMIN:
        return query
    if user.role in SCHOOL_ROLES:
        return (
            query.join(Organization, Organization.id == ExamRegistration.school_id)
            .join(StudentProfile, StudentProfile.user_id == ExamRegistration.user_id)
            .where(Organization.admin_user_id == user.id, StudentProfile.school_id == Organization.id)
        )
    return query.where(ExamRegistration.user_id == user.id)


async def exam_rolls(db: AsyncSession, user: User) -> dict[int, list[str]]:
    rolls = defaultdict(list)
    registrations = _visible(user).where(ExamRegistration.user_id.in_(select(User.id).where(User.role == UserRole.STUDENT)))
    for row in await db.scalars(registrations):
        rolls[row.exam_id].append(row.roll)
    return rolls


@router.get("/{exam_id}/admit-cards")
async def admit_cards(
    exam_id: int, lang: Language = "en",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    exam = await db.get(Exam, exam_id)
    if not exam or not exam.is_published:
        raise HTTPException(404, "Published exam not found")
    rows = (await db.execute(
        _visible(user).join(User, User.id == ExamRegistration.user_id).add_columns(User.full_name)
        .where(ExamRegistration.exam_id == exam_id, User.role == UserRole.STUDENT).order_by(ExamRegistration.id)
    )).all()
    if not rows:
        raise HTTPException(404, "No accessible registrations for this exam")
    buffer = io.BytesIO()
    tr = translations(lang)
    canvas = Canvas(buffer, pagesize=A4)
    canvas.setTitle("Vidyadron | Admit cards")
    for index, (row, name) in enumerate(rows):
        if index and index % 3 == 0:
            canvas.showPage()
        top = 812 - 263 * (index % 3)
        canvas.setStrokeColorRGB(.8, .84, .92)
        canvas.roundRect(30, top - 240, 535, 240, 12)
        canvas.setFillColorRGB(.14, .34, .87)
        draw_text(canvas, tr("VIDYADRON   /   ADMIT CARD"), 50, top - 33, 260, 12, "Helvetica-Bold")
        draw_text(canvas, row.roll, 385, top - 33, 160, 14, "Helvetica-Bold")
        canvas.setFillColorRGB(.06, .15, .29)
        draw_text(canvas, name, 50, top - 80, 495, 24, "Helvetica-Bold")
        draw_text(canvas, tr(exam.title), 50, top - 110, 495, 18)
        draw_text(canvas, f"{tr(exam.mode.value)}   /   {tr('Class')} {tr(exam.grade.value)}   /   {exam.duration_mins} {tr('min')}   /   {exam.total_marks:g} {tr('marks')}", 50, top - 138, 495, 12)
        draw_text(canvas, exam.schedule or f"{tr('Date and time')} _______________________     {tr('Venue')} _________________________", 50, top - 180, 495, 12)
        draw_text(canvas, tr("Confirm the schedule with your coordinator. Bring this card and your student ID."), 50, top - 211, 495, 11)
    canvas.save()
    return await private_pdf(f"admit/{user.id}/{lang}/admit-cards-{exam_id}.pdf", buffer.getvalue())


@router.post("/{exam_id}/email-admit")
async def email_admit(exam_id: int, db: AsyncSession = Depends(get_db),
                      redis: Redis = Depends(get_redis), user: User = Depends(get_current_user)):
    registration = await db.scalar(_visible(user).join(Exam).where(
        ExamRegistration.exam_id == exam_id, Exam.is_published))
    if not registration:
        raise HTTPException(404, "No accessible registrations for this exam")
    if not await redis.set(f"vidyadron:admit:{user.id}", "1", ex=60, nx=True):
        raise HTTPException(429, "Please wait one minute before requesting another email.")
    exam = await db.get(Exam, exam_id)
    message = (f"Your admit cards for {exam.title} are ready. {exam.schedule}\n"
               f"Sign in to view or print them at {FRONTEND_ORIGIN.rstrip('/')}/dashboard#exam-{exam_id}. "
               "Keep your documents private.")
    if not await access.send_email(user.email, "Your Vidyadron admit card", message):
        raise HTTPException(503, "Email unavailable. Download the admit card from your dashboard.")
    return {"sent": True}
