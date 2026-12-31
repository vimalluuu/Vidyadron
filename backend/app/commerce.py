import csv
import hmac
from io import BytesIO, StringIO
import json
import os
from asyncio import to_thread
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import uuid4

import razorpay
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from reportlab.pdfgen.canvas import Canvas
from pydantic import BaseModel, ConfigDict, Field, model_validator
from razorpay.errors import BadRequestError, GatewayError, ServerError
from requests import RequestException
from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.access import send_email
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import Base, Exam, ExamMode, Organization, OrganizationType, User, UserRole
from app.storage import private_pdf, storage_ready
from app.document_text import Language, translations
from app.pdf import draw_text

router = APIRouter(prefix="/api/v1/commerce", tags=["commerce"])
admin = require_roles(UserRole.ADMIN)
SCHOOLS = (UserRole.SCHOOL_ADMIN, UserRole.COORDINATOR)
MODE = "live" if os.getenv("APP_ENV") == "production" else "test"
Paise = Annotated[int, Field(strict=True, ge=100, le=2_147_483_647)]
ResourceId = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]


class DigitalProduct(Base):
    __tablename__ = "digital_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(32))
    amount_paise: Mapped[int]
    school_amount_paise: Mapped[int | None]
    archived: Mapped[bool] = mapped_column(default=False, server_default="false")
    pdf_key: Mapped[str | None] = mapped_column(String(255), unique=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("sports_events.id"), unique=True)
    exams: Mapped[list[Exam]] = relationship(secondary="product_exams", order_by=Exam.id)


class ProductExam(Base):
    __tablename__ = "product_exams"
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("digital_products.id"))


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "product_id", "mode"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("digital_products.id"))
    mode: Mapped[str] = mapped_column(String(4))
    school_license: Mapped[bool]
    amount_paise: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    payment_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=2, max_length=200)
    kind: Literal["exam_entry", "mock_test_pack", "sports_event_entry", "pyq_pdf"]
    amount_paise: Paise
    school_amount_paise: Paise | None = None
    exam_ids: list[ResourceId] = Field(default_factory=list, max_length=100)
    event_id: ResourceId | None = None
    pdf_key: str | None = Field(None, max_length=255, pattern=r"^pyq/([a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.pdf$")

    @model_validator(mode="after")
    def validate_resource(self):
        if sum((bool(self.exam_ids), bool(self.event_id), bool(self.pdf_key))) != 1:
            raise ValueError("Choose one type of content.")
        if (self.kind == "pyq_pdf") != bool(self.pdf_key) or (self.kind == "sports_event_entry") != bool(self.event_id):
            raise ValueError("Content must match the product type.")
        if self.kind == "exam_entry" and len(self.exam_ids) != 1:
            raise ValueError("Select exactly one exam.")
        if self.school_amount_paise and self.pdf_key:
            raise ValueError("PDF purchases are for individual students only.")
        return self


def checkout_ready() -> bool:
    return os.getenv("RAZORPAY_KEY_ID", "").startswith(f"rzp_{MODE}_") and all(
        os.getenv(name) for name in ("RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET")
    )


async def require_access(db: AsyncSession, user_id: int, kind: Literal["exam", "sports"], resource_id: int) -> None:
    query = (select(ProductExam.product_id).where(ProductExam.exam_id == resource_id)
             if kind == "exam" else select(DigitalProduct.id).where(DigitalProduct.event_id == resource_id))
    product_id = await db.scalar(query)
    if product_id is None:
        return
    user = await db.get(User, user_id)
    if not user or user.role not in (UserRole.STUDENT, *SCHOOLS):
        raise HTTPException(403, "Only a student or licensed school can register for a paid entry.")
    # Each captured order grants one account access, with school licences kept separate.
    if not await db.scalar(select(Order.id).where(
        Order.user_id == user_id, Order.product_id == product_id, Order.mode == MODE,
        Order.school_license == (user.role in SCHOOLS), Order.paid_at.is_not(None),
    )):
        raise HTTPException(402, "This entry needs a purchase in the digital store.")


@router.get("/resources")
async def available_resources(db: AsyncSession = Depends(get_db), _: User = Depends(admin)) -> dict:
    from app.sports import SportsEvent, SportsRegistration, today

    exams = await db.scalars(select(Exam).where(
        ~Exam.is_published, ~Exam.id.in_(select(ProductExam.exam_id))
    ).order_by(Exam.id.desc()))
    events = await db.scalars(select(SportsEvent).outerjoin(
        DigitalProduct, DigitalProduct.event_id == SportsEvent.id
    ).where(DigitalProduct.id.is_(None), ~SportsEvent.demo, ~SportsEvent.archived, ~SportsEvent.accepting,
            ~SportsEvent.id.in_(select(SportsRegistration.event_id)), SportsEvent.event_date >= today())
        .order_by(SportsEvent.event_date.desc()))
    return {
        "exams": [{"id": e.id, "title": e.title, "mode": e.mode} for e in exams],
        "events": [{"id": e.id, "title": e.title, "date": e.event_date} for e in events],
        "storage": storage_ready(), "checkout": checkout_ready(), "mode": MODE,
    }


@router.post("/products", status_code=201)
async def publish(data: ProductCreate, db: AsyncSession = Depends(get_db), _: User = Depends(admin)) -> dict:
    from app.sports import SportsEvent, SportsRegistration, today

    item = DigitalProduct(**data.model_dump(exclude={"exam_ids"}))
    if data.event_id:
        event = await db.get(SportsEvent, data.event_id, with_for_update=True)
        if (not event or event.demo or event.archived or event.event_date < today() or event.accepting
                or await db.scalar(select(SportsRegistration.id).where(SportsRegistration.event_id == event.id))):
            raise HTTPException(422, "Choose a new event before opening registration.")
    elif data.exam_ids:
        exams = (await db.scalars(select(Exam).where(
            Exam.id.in_(data.exam_ids), ~Exam.is_published,
        ).with_for_update())).all()
        if len(exams) != len(data.exam_ids):
            raise HTTPException(422, "Select distinct draft exams.")
        if data.kind == "mock_test_pack" and any(exam.mode != ExamMode.ONLINE for exam in exams):
            raise HTTPException(422, "Mock packs must contain online exams.")
        item.exams = list(exams)
    else:
        await private_pdf(data.pdf_key)
    db.add(item)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "This content already belongs to a product.") from exc
    return {"id": item.id}


class PriceUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=2, max_length=200)
    amount_paise: Paise
    school_amount_paise: Paise | None = None


@router.get("/inventory")
async def inventory(db: AsyncSession = Depends(get_db), _: User = Depends(admin)):
    from app.sports import SportsEvent
    rows = await db.execute(select(DigitalProduct, SportsEvent,
        select(Order.id).where(Order.product_id == DigitalProduct.id).exists())
        .outerjoin(SportsEvent, SportsEvent.id == DigitalProduct.event_id)
        .options(selectinload(DigitalProduct.exams)).order_by(DigitalProduct.id.desc()))
    return [{"id": p.id, "kind": p.kind, "title": p.title, "archived": p.archived,
             "locked": locked, "amount_paise": p.amount_paise, "school_amount_paise": p.school_amount_paise,
             "ready": event.is_open if event else all(e.is_published and not e.archived for e in p.exams),
             "contents": [event.title] if event else [p.pdf_key] if p.pdf_key else [e.title for e in p.exams]}
            for p, event, locked in rows]


@router.put("/products/{product_id}")
@router.delete("/products/{product_id}")
async def manage_product(product_id: int, request: Request, data: PriceUpdate | None = None,
                         archived: bool | None = None, db: AsyncSession = Depends(get_db),
                         _: User = Depends(admin)):
    item = await db.get(DigitalProduct, product_id, with_for_update=True)
    if not item:
        raise HTTPException(404, "Product not found.")
    if request.method == "PUT" and archived is not None and data is None:
        item.archived = archived
    elif await db.scalar(select(Order.id).where(Order.product_id == item.id)):
        raise HTTPException(409, "Products with orders can only be paused.")
    elif request.method == "DELETE":
        await db.delete(item)
    elif data and archived is None and not (item.pdf_key and data.school_amount_paise):
        item.title, item.amount_paise, item.school_amount_paise = data.title, data.amount_paise, data.school_amount_paise
    else:
        raise HTTPException(422, "Check the product details.")
    await db.commit()
    return {"id": product_id}


@router.get("/products")
async def products(db: AsyncSession = Depends(get_db)) -> list[dict]:
    from app.sports import SportsEvent

    rows = await db.execute(select(DigitalProduct, SportsEvent).outerjoin(
        SportsEvent, SportsEvent.id == DigitalProduct.event_id
    ).options(selectinload(DigitalProduct.exams)).order_by(DigitalProduct.id.desc()))
    return [{
        "id": item.id, "title": item.title, "kind": item.kind, "event_id": item.event_id,
        "exam_ids": [e.id for e in item.exams], "exam_id": item.exams[0].id if item.exams else None,
        "contents": [event.title] if event else [e.title for e in item.exams],
        "amount_paise": item.amount_paise, "school_amount_paise": item.school_amount_paise,
        "checkout": checkout_ready() and (not item.pdf_key or storage_ready()),
        "mode": MODE,
    } for item, event in rows if not item.archived and (not event or event.is_open) and all(e.is_published and not e.archived for e in item.exams)]


async def check_purchase(db: AsyncSession, item: DigitalProduct, user: User) -> None:
    from app.exam_registrations import ExamRegistration
    from app.sports import SportsEvent, SportsRegistration

    if item.event_id:
        event = await db.get(SportsEvent, item.event_id, with_for_update=True)
        if not event or event.demo or not event.is_open:
            raise HTTPException(409, "Registration is closed.")
        if await db.scalar(select(SportsRegistration.event_id).where(
            SportsRegistration.event_id == item.event_id, SportsRegistration.athlete_id == user.id,
        )):
            raise HTTPException(409, "You have already registered for this event.")
    elif item.pdf_key:
        await private_pdf(item.pdf_key)
    else:
        for paper in item.exams:
            await db.refresh(paper, with_for_update=True)
        if not item.exams or not all(e.is_published and not e.archived for e in item.exams):
            raise HTTPException(409, "These exams are not open yet.")
        if user.role == UserRole.STUDENT:
            registered = await db.scalar(select(func.count()).select_from(ExamRegistration)
                .join(Organization, Organization.id == ExamRegistration.school_id)
                .join(Order, Order.user_id == Organization.admin_user_id).where(
                    ExamRegistration.exam_id.in_([e.id for e in item.exams]), ExamRegistration.user_id == user.id,
                    Order.product_id == item.id, Order.mode == MODE, Order.paid_at.is_not(None), Order.school_license,
                ))
            if registered == len(item.exams):
                raise HTTPException(409, "You already have access to these exams.")


@router.post("/orders/{product_id}")
async def checkout(
    product_id: int, db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.STUDENT, *SCHOOLS)),
) -> dict:
    if not checkout_ready():
        raise HTTPException(503, "Checkout is unavailable.")
    item = await db.get(DigitalProduct, product_id, options=[selectinload(DigitalProduct.exams)], with_for_update=True)
    if not item or item.archived:
        raise HTTPException(404, "Product not found.")
    school = user.role in SCHOOLS
    amount = item.school_amount_paise if school else item.amount_paise
    if not amount:
        raise HTTPException(403, "This product is for individual students only.")
    if school and not await db.scalar(select(Organization.id).where(
        Organization.admin_user_id == user.id, Organization.org_type == OrganizationType.SCHOOL,
    )):
        raise HTTPException(403, "A linked school is required for a licence.")
    await check_purchase(db, item, user)
    # Serialize double-clicks and reuse the same Razorpay order on retry.
    await db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    order = await db.scalar(select(Order).where(
        Order.user_id == user.id, Order.product_id == item.id, Order.mode == MODE,
    ))
    if order and (order.paid_at or order.school_license != school or order.amount_paise != amount):
        raise HTTPException(409, "An order already exists. Check your purchases.")
    key = os.environ["RAZORPAY_KEY_ID"]
    if not order:
        client = razorpay.Client(auth=(key, os.environ["RAZORPAY_KEY_SECRET"]))
        try:
            created = await to_thread(client.order.create, {
                "currency": "INR", "amount": amount, "receipt": uuid4().hex,
            }, timeout=10)
            if created["amount"] != amount or created["currency"] != "INR" or not created["id"]:
                raise ValueError
        except (RequestException, BadRequestError, GatewayError, ServerError, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(502, "Razorpay could not create the order. Try again later.") from exc
        order = Order(id=created["id"], user_id=user.id, product_id=item.id, mode=MODE,
                      amount_paise=amount, school_license=school)
        db.add(order)
        await db.commit()
    return {"order_id": order.id, "key": key, "amount": amount, "currency": "INR"}


@router.post("/webhook", status_code=204)
async def payment_captured(request: Request, tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)) -> None:
    secret = os.getenv("RAZORPAY_WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(503, "Webhooks are disabled.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 256 * 1024:
            raise HTTPException(413, "Webhook body too large.")
        body.extend(chunk)
    expected = hmac.new(secret.encode(), body, "sha256").hexdigest()
    signature = request.headers.get("x-razorpay-signature", "")
    if not signature.isascii() or not hmac.compare_digest(expected, signature):
        raise HTTPException(400, "Invalid webhook signature.")
    try:
        event = json.loads(body)
        if event["event"] != "payment.captured":
            return
        payment = event["payload"]["payment"]["entity"]
        order_id, payment_id = payment["order_id"], payment["id"]
        if (not isinstance(order_id, str) or not isinstance(payment_id, str)
                or not 0 < len(payment_id) <= 64 or payment["status"] != "captured"
                or payment["currency"] != "INR" or type(payment["amount"]) is not int):
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(400, "Invalid payment event.") from exc
    order = await db.get(Order, order_id, with_for_update=True)
    if not order or order.mode != MODE or order.amount_paise != payment["amount"]:
        raise HTTPException(400, "Order does not match payment.")
    if order.payment_id == payment_id:
        return
    if order.paid_at:
        raise HTTPException(409, "Payment conflict.")
    buyer = await db.get(User, order.user_id)
    item = await db.get(DigitalProduct, order.product_id)
    order.payment_id, order.paid_at = payment_id, func.now()
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Payment conflict.") from exc
    tasks.add_task(
        send_email, buyer.email, "Vidyadron payment receipt",
        f"{'TEST PAYMENT' if MODE == 'test' else 'Payment received'}\n{item.title}\n"
        f"INR {order.amount_paise / 100:.2f}\nPayment ID {payment_id}\nOpen your dashboard to access your purchase.",
    )


@router.get("/purchases")
async def purchases(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    rows = await db.execute(select(Order, DigitalProduct).join(DigitalProduct).where(
        Order.user_id == user.id, Order.mode == MODE, Order.paid_at.is_not(None),
    ).order_by(Order.paid_at.desc()))
    return [{
        "product_id": item.id, "title": item.title, "kind": item.kind, "event_id": item.event_id,
        "payment_id": order.payment_id, "amount_paise": order.amount_paise, "paid_at": order.paid_at,
        "school_license": order.school_license, "mode": order.mode,
    } for order, item in rows]


IST = timezone(timedelta(hours=5, minutes=30))


def _ist(value: datetime) -> datetime:
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).astimezone(IST)


@router.get("/ledger")
async def ledger(year: int = Query(ge=2000, le=9998), db: AsyncSession = Depends(get_db),
                 _: User = Depends(admin)) -> Response:
    start = datetime(year, 1, 1, tzinfo=IST)
    rows = await db.execute(select(Order, DigitalProduct.kind).join(DigitalProduct).where(
        Order.mode == MODE, Order.paid_at >= start.astimezone(timezone.utc),
        Order.paid_at < start.replace(year=year+1).astimezone(timezone.utc),
    ).order_by(Order.paid_at, Order.id))
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["mode", "paid_ist", "order", "payment", "product_id", "type", "school_licence", "amount_inr"])
    for order, kind in rows:
        writer.writerow([order.mode, _ist(order.paid_at).isoformat(), "Order " + order.id,
                         "Payment " + order.payment_id, order.product_id, kind, order.school_license,
                         f"{order.amount_paise / 100:.2f}"])
    return Response(output.getvalue(), media_type="text/csv", headers={
        "Cache-Control": "private, no-store",
        "Content-Disposition": f'attachment; filename="vidyadron-{MODE}-payments-{year}.csv"',
    })


@router.get("/products/{product_id}/receipt")
async def receipt(product_id: int, lang: Language = "en", db: AsyncSession = Depends(get_db),
                  user: User = Depends(get_current_user)) -> Response:
    order = await db.scalar(select(Order).where(
        Order.product_id == product_id, Order.mode == MODE, Order.user_id == user.id, Order.paid_at.is_not(None)))
    if not order:
        raise HTTPException(404, "Receipt unavailable")
    item = await db.get(DigitalProduct, product_id)
    output = BytesIO()
    tr = translations(lang)
    pdf = Canvas(output, pagesize=(595, 460))
    pdf.setTitle("Vidyadron | " + tr("PAYMENT RECEIPT"))
    pdf.setFillColor("#10274e")
    pdf.rect(0, 365, 595, 95, fill=1, stroke=0)
    pdf.setFillColor("white")
    heading = "TEST PAYMENT / NO MONEY COLLECTED" if MODE == "test" else "PAYMENT RECEIPT"
    draw_text(pdf, tr("VIDYADRON") + "     /     " + tr(heading), 40, 405, 515, 18, "Helvetica-Bold")
    pdf.setFillColor("#10274e")
    for idx, (label, value) in enumerate([
        ("Received from", user.full_name), ("Product", item.title), ("Access", tr("School licence" if order.school_license else "Individual")),
        ("Payment date", _ist(order.paid_at).strftime("%d/%m/%Y, %H:%M IST")), ("Order", order.id),
        ("Payment", order.payment_id), ("Amount", f"INR {order.amount_paise / 100:.2f}"),
    ]):
        draw_text(pdf, tr(label), 40, 325-idx*39, 115, 13, "Helvetica-Bold")
        draw_text(pdf, value, 172, 325-idx*39, 380)
    draw_text(pdf, tr("Digital purchase receipt only. Keep your payment reference private."), 40, 34, 500, 11)
    pdf.save()
    return Response(output.getvalue(), media_type="application/pdf", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": f'attachment; filename="receipt-{product_id}.pdf"',
    })


@router.get("/products/{product_id}/download")
async def download(product_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    key = await db.scalar(select(DigitalProduct.pdf_key).join(Order).where(
        Order.user_id == user.id, Order.mode == MODE, Order.product_id == product_id, Order.paid_at.is_not(None),
    ))
    if not key:
        raise HTTPException(404, "Purchased PDF not found.")
    return await private_pdf(key)
