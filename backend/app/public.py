from io import BytesIO
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, ConfigDict
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import JSON
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.config import FRONTEND_ORIGIN
from app.database import get_db
from app.dependencies import require_roles
from app.models import Base, UserRole
from app.document_text import Language, translations
from app.pdf import draw_text, draw_qr
from app.storage import private_pdf

router = APIRouter(prefix="/api/v1", tags=["public"])


class HomeContent(Base):
    __tablename__ = "home_content"
    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[dict] = mapped_column(JSON)


class Notice(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=2, max_length=100)
    href: Literal["/register", "/exams", "/sports", "/store", "/downloads", "/mock-tests", "/dashboard"]
    label: str = Field(min_length=2, max_length=22)
    banner: str = Field(default="", max_length=125)
    practice_banner: str = Field(default="", max_length=125)
    sports_banner: str = Field(default="", max_length=125)


HOME_IDS = {"en": 1, "mr": 2, "hi": 3}


@router.get("/notice")
async def notice(lang: Language = "en", db: AsyncSession = Depends(get_db)):
    row = await db.get(HomeContent, HOME_IDS[lang])
    return row.content if row else {}


@router.put("/notice", dependencies=[Depends(require_roles(UserRole.ADMIN))])
async def update_notice(data: Notice, lang: Language = "en", db: AsyncSession = Depends(get_db)):
    await db.merge(HomeContent(id=HOME_IDS[lang], content=data.model_dump()))
    await db.commit()
    return data


@router.delete("/notice", dependencies=[Depends(require_roles(UserRole.ADMIN))], status_code=204)
async def reset_notice(lang: Language, db: AsyncSession = Depends(get_db)) -> None:
    row = await db.get(HomeContent, HOME_IDS[lang], with_for_update=True)
    if row:
        await db.delete(row)
        await db.commit()


@router.get("/kits/{document}")
async def kit(document: Literal["brochure", "poster", "registration", "students", "marks"], lang: Language = "en"):
    if document in {"students", "marks"}:
        header = "email" if document == "students" else "email,score,wrong_count"
        return Response(header + "\r\n", media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="{document}.csv"',
        })
    tr = translations(lang)
    output = BytesIO()
    pdf = Canvas(output, pagesize=A4)
    title = {"brochure": "School programme guide", "poster": "Join the next exam",
             "registration": "Student registration request"}[document]
    pdf.setTitle("Vidyadron | " + tr(title))
    pdf.setFillColor("#11274b")
    pdf.rect(0, 657, 596, 185, fill=1, stroke=0)
    pdf.setFillColor("#ffcb4c")
    draw_text(pdf, tr("VIDYADRON     /     SCHOOL KIT"), 45, 775, 502, 15, "Helvetica-Bold")
    pdf.setFillColor("white")
    draw_text(pdf, tr(title), 45, 700, 502, 37, "Helvetica-Bold")
    pdf.setFillColor("#11274b")
    if document == "brochure":
        for i, (heading, line1, line2) in enumerate([
            ("Set up your school", "Register as a school with your contact details and classes served.",
             "Share the school code shown under Academics with your students."),
            ("Connect students", "Students register and confirm their school using the code.",
             "A parent or guardian must approve registration for students under 18."),
            ("Register a class", "Download the student CSV and add one linked email per row.",
             "Upload it under the exam, then download the numbered admit cards."),
            ("Run the exam", "Online papers use a timed student session. For offline papers,",
             "confirm arrangements and send the marks sheet to the administrator."),
            ("Review results", "Students can view marks, rank and participation certificates",
             "in their dashboard. Keep all class lists and marks private."),
        ]):
            y = 605 - 97 * i
            draw_text(pdf, f"{i+1}.  {tr(heading)}", 45, y, 500, 18, "Helvetica-Bold")
            draw_text(pdf, tr(line1), 45, y - 27, 500)
            draw_text(pdf, tr(line2), 45, y - 47, 500)
    else:
        poster = document == "poster"
        fields = (["Exam", "Class", "Date and time", "Venue", "Register by", "School coordinator"]
                  if poster else ["Student name", "Account email", "Class", "School", "Exam", "Parent or guardian"])
        for i, label in enumerate(fields):
            y = 590 - 62 * i
            draw_text(pdf, tr(label), 45, y, 170, 16, "Helvetica-Bold")
            pdf.line(223, y - 3, 549, y - 3)
        if poster:
            draw_text(pdf, tr("Scan to explore exams"), 45, 189, 340, 24, "Helvetica-Bold")
            draw_text(pdf, tr("Ask your school for its code before registering."), 45, 157, 350)
            draw_text(pdf, tr("Under 18? Register with a parent or guardian."), 45, 134, 350)
            draw_qr(pdf, FRONTEND_ORIGIN.rstrip("/") + f"/exams?lang={lang}", 405, 94, 143)
        else:
            draw_text(pdf, tr("I authorise the school to enrol the named student in the exam above."), 45, 205, 505)
            draw_text(pdf, tr("Complete account registration and guardian consent online as well."), 45, 180, 505)
            draw_text(pdf, tr("Signature (parent or guardian if under 18)"), 45, 128, 280, 13)
            pdf.line(45, 93, 329, 93)
            draw_text(pdf, tr("Date"), 370, 128, 150, 13)
            pdf.line(370, 93, 545, 93)
    draw_text(pdf, tr("Vidyadron   /   Kopargaon, Maharashtra"), 45, 43, 330, 11)
    pdf.save()
    return await private_pdf(f"kits/{lang}/{document}.pdf", output.getvalue())
