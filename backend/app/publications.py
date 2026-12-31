from asyncio import to_thread
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from PIL import Image, ImageOps
from sqlalchemy import JSON, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.config import COOKIE_SECURE
from app.database import get_db
from app.dependencies import require_roles
from app.document_text import Language
from app.models import Base, Grade, UserRole
from app.schemas import STATES
from app.storage import _object_url, storage_ready

router = APIRouter(prefix="/api/v1/publications", tags=["public"])
admin = [Depends(require_roles(UserRole.ADMIN))]
LOCAL = Path(__file__).resolve().parents[1] / ".uploads"
Kind = Literal["gallery", "document", "brochure", "poster", "registration", "branch", "programme",
               "announcement", "exams_banner", "practice_banner", "sports_banner", "state_exam"]
DOCUMENTS = {"document", "brochure", "poster", "registration", "state_exam"}


class Publication(Base):
    __tablename__ = "publications"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(24))
    replaces: Mapped[int | None] = mapped_column()
    archived: Mapped[bool] = mapped_column(default=False, server_default="false")
    language: Mapped[str | None] = mapped_column(String(2))
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500))
    asset: Mapped[str | None] = mapped_column(String(64))
    exam_info: Mapped[dict | None] = mapped_column(JSON)
    published: Mapped[bool]


def _webp(raw: bytes) -> bytes:
    try:
        with Image.open(BytesIO(raw), formats=["WEBP", "JPEG", "PNG"]) as image:
            if image.width * image.height > 12_000_000 or getattr(image, "is_animated", False):
                raise ValueError()
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1800, 1800))
            output = BytesIO()
            image.save(output, "WEBP", quality=88)
            return output.getvalue()
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Choose a still JPG, PNG or WebP up to 12 megapixels.") from exc


async def _items(db: AsyncSession, lang: Language | None):
    query = select(Publication)
    if lang:
        query = query.where(Publication.published, ~Publication.archived, (Publication.language == lang) | Publication.language.is_(None))
        query = query.order_by(Publication.language.is_(None))
    query = query.order_by(Publication.id.desc())
    return [{"id": p.id, "kind": p.kind, "title": p.title, "description": p.description,
             "archived": p.archived, "replaces": p.replaces, "language": p.language, "exam_info": p.exam_info, "published": p.published} for p in await db.scalars(query)]


@router.get("")
async def publications(lang: Language = "en", db: AsyncSession = Depends(get_db)):
    return await _items(db, lang)


@router.get("/manage", dependencies=admin)
async def manage(db: AsyncSession = Depends(get_db)):
    return await _items(db, None)


@router.post("", dependencies=admin, status_code=201)
async def publish(replaces: int | None = Form(None), kind: Kind = Form(), title: str = Form(min_length=2, max_length=100),
                  language: Language | None = Form(None),
                  description: str = Form("", max_length=500), authorised: bool = Form(),
                  state: str = Form(""), category: int | None = Form(None, ge=0, le=4),
                  grades: list[Grade] = Form(default_factory=list),
                  file: UploadFile | None = None, db: AsyncSession = Depends(get_db)):
    if not authorised or len(title.strip()) < 2:
        raise HTTPException(422, "Confirm publication rights and give a descriptive title.")
    exam_info = None
    if kind == "state_exam":
        if state not in STATES or not grades or category is None or not description.strip():
            raise HTTPException(422, "Select a state, category and class and describe the organiser’s notice.")
        exam_info = {"state": state, "levels": list(dict.fromkeys(grades)), "category": category}
    previous = await db.get(Publication, replaces, with_for_update=True) if replaces is not None else None
    if replaces is not None and (not previous or previous.archived or previous.kind != kind):
        raise HTTPException(409, "Choose an active resource of the same type.")
    asset = None
    pdf = kind in DOCUMENTS
    if previous and previous.asset and not file:
        asset = previous.asset
    elif pdf or kind == "gallery" or kind.endswith("_banner"):
        if not file:
            raise HTTPException(422, "Choose a file")
        raw = await file.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(413, "Choose a file up to 5 MB.")
        if pdf:
            if not raw.startswith(b"%PDF-") or b"%%EOF" not in raw[-1024:]:
                raise HTTPException(422, "Choose a PDF document.")
        else:
            raw = await to_thread(_webp, raw)
        filename = uuid4().hex + (".pdf" if pdf else ".webp")
        if storage_ready():
            asset = "public/" + filename
            await to_thread(_object_url, asset, raw, "application/pdf" if pdf else "image/webp")
        elif COOKIE_SECURE:
            raise HTTPException(503, "Configure object storage before publishing files.")
        else:
            LOCAL.mkdir(exist_ok=True)
            await to_thread((LOCAL / filename).write_bytes, raw)
            asset = filename
    elif file or (not description.strip() and kind != "announcement"):
        raise HTTPException(422, "Use a text description without a file.")
    if previous:
        previous.published = False
        previous.archived = True
    item = Publication(replaces=replaces, kind=kind, title=title.strip(), description=description.strip(),
                       language=language, asset=asset, published=True, exam_info=exam_info)
    db.add(item)
    await db.commit()
    return {"id": item.id}


@router.put("/{item_id}", dependencies=admin)
async def visibility(item_id: int, published: bool, db: AsyncSession = Depends(get_db)):
    item = await db.get(Publication, item_id, with_for_update=True)
    if not item:
        raise HTTPException(404, "Publication not found")
    item.archived = False
    item.published = published
    await db.commit()
    return {"published": published}


@router.delete("/{item_id}", dependencies=admin, status_code=204)
async def archive(item_id: int, db: AsyncSession = Depends(get_db)) -> None:
    item = await db.get(Publication, item_id, with_for_update=True)
    if not item:
        raise HTTPException(404, "Resource not found.")
    item.archived = True
    item.published = False
    await db.commit()


@router.get("/{item_id}/file")
async def download(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(Publication, item_id)
    if not item or not item.published or not item.asset:
        raise HTTPException(404, "File not available")
    pdf = item.kind in DOCUMENTS
    mime = "application/pdf" if pdf else "image/webp"
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if item.asset.startswith("public/"):
        if not storage_ready():
            raise HTTPException(503, "Object storage unavailable")
        return RedirectResponse(await to_thread(_object_url, item.asset, None, mime), headers=headers)
    if Path(item.asset).name != item.asset or not (LOCAL / item.asset).is_file():
        raise HTTPException(404, "File not available")
    return FileResponse(LOCAL / item.asset, headers=headers, media_type=mime,
                        filename=f"vidyadron-{item.kind}-{item.id}.pdf" if pdf else None)
