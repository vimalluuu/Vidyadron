import hmac
import json
import io
from collections import Counter
from datetime import datetime, timedelta, timezone
from math import ceil, isfinite
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from redis.asyncio import Redis
from redis.exceptions import RedisError
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import access
from app.config import FRONTEND_ORIGIN, JWT_SECRET
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.exam_cache import (
    acquire_lock,
    active_lock_key,
    clear_answers,
    read_answers,
    release_lock,
    save_answers,
)
from app.exam_registrations import (
    SCHOOL_ROLES, ExamRegistration, _visible, exam_rolls, register_students, router as registration_router,
)
from app.exam_schemas import (
    AttemptStartResponse,
    AutosaveRequest,
    ExamCreate,
    QuestionCreate,
    OfflineMarksImport,
    ProctorEventRequest,
)
from app.models import (
    AttemptAnswer,
    AttemptStatus,
    Exam,
    ExamAttempt,
    ExamMode,
    Grade,
    Organization,
    ProctoringEvent,
    Question,
    ScholarNomination,
    StudentProfile,
    User,
    UserRole,
)
from app.document_text import Language, translations
from app.pdf import draw_qr, draw_text
from app.redis_client import get_redis
from app.security import set_auth_cookie
from app.storage import private_pdf
from app.sheets import read_sheet, rows_by_email

router = APIRouter(prefix="/api/v1/exams", tags=["exams"])
router.include_router(registration_router)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _is_expired(attempt: ExamAttempt) -> bool:
    return datetime.now(timezone.utc) >= _utc(attempt.server_expires_at)


def _lock_key(attempt: ExamAttempt) -> str:
    return active_lock_key(attempt.exam_id, attempt.user_id)


def _grade_exam(exam: Exam, questions: list[Question], answers: dict[str, dict]) -> dict:
    sections: dict[str, dict] = {}
    correct_marks = 0.0
    wrong_count = 0
    for question in questions:
        section = sections.setdefault(
            question.section,
            {"section": question.section, "correct": 0, "wrong": 0, "unanswered": 0, "total_marks": 0.0, "score": 0.0},
        )
        section["total_marks"] += question.marks
        answer = answers.get(str(question.id), {})
        selected = answer.get("selected_index")
        if selected is None:
            section["unanswered"] += 1
        elif selected == question.correct_index:
            section["correct"] += 1
            correct_marks += question.marks
            section["score"] += question.marks
        else:
            section["wrong"] += 1
            wrong_count += 1
            section["score"] -= exam.negative_marking
    score = max(0.0, correct_marks - wrong_count * exam.negative_marking)
    return {
        "score": round(score, 2),
        "wrong_count": wrong_count,
        "section_breakdown": [
            {
                **section,
                "score": round(section["score"], 2),
                "total_marks": round(section["total_marks"], 2),
            }
            for section in sections.values()
        ],
    }


async def _attempt_for_user(
    db: AsyncSession, attempt_id: int, user_id: int, *, lock: bool = False
) -> ExamAttempt:
    query = select(ExamAttempt).where(
        ExamAttempt.id == attempt_id, ExamAttempt.user_id == user_id
    )
    if lock:
        query = query.with_for_update()
    attempt = await db.scalar(query)
    if attempt is None:
        raise HTTPException(status_code=404, detail="Exam attempt not found")
    return attempt


async def _result_from_database(
    db: AsyncSession, attempt: ExamAttempt, exam: Exam
) -> dict:
    questions = list(
        (await db.scalars(select(Question).where(Question.exam_id == exam.id))).all()
    )
    saved = list(
        (
            await db.scalars(
                select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)
            )
        ).all()
    )
    answer_data = {
        str(answer.question_id): {
            "selected_index": answer.selected_index,
            "marked_for_review": answer.marked_for_review,
        }
        for answer in saved
    }
    graded = _grade_exam(exam, questions, answer_data)
    return {
        "attempt_id": attempt.id,
        "status": attempt.status.value,
        "score": attempt.score,
        "wrong_count": attempt.wrong_count,
        "strike_count": attempt.strike_count,
        "submitted_at": attempt.submitted_at,
        "section_breakdown": graded["section_breakdown"] if exam.mode == ExamMode.ONLINE else [],
        "solutions": [{
            "prompt": q.prompt, "options": q.options, "translations": q.translations or {}, "correct_index": q.correct_index,
            "selected_index": answer_data.get(str(q.id), {}).get("selected_index"),
            "source": q.source, "explanation": q.explanation,
        } for q in sorted(questions, key=lambda q: q.id)] if exam.show_solutions and exam.mode == ExamMode.ONLINE else [],
    }


async def _finalize_attempt(
    db: AsyncSession,
    redis: Redis,
    attempt: ExamAttempt,
    exam: Exam,
    *,
    auto_submitted: bool = False,
) -> dict:
    if attempt.status != AttemptStatus.IN_PROGRESS:
        return await _result_from_database(db, attempt, exam)

    answer_data = await read_answers(redis, attempt.id) or attempt.checkpoint or {}
    questions = list(
        (await db.scalars(select(Question).where(Question.exam_id == exam.id))).all()
    )
    question_ids = {question.id for question in questions}
    if any(int(question_id) not in question_ids for question_id in answer_data):
        raise HTTPException(status_code=409, detail="Saved answers do not match this exam")
    for question in questions:
        answer = answer_data.get(str(question.id), {})
        selected = answer.get("selected_index")
        if selected is not None and (not isinstance(selected, int) or selected not in range(4)):
            raise HTTPException(status_code=409, detail="Saved answer is invalid")
        db.add(
            AttemptAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_index=selected,
                marked_for_review=bool(answer.get("marked_for_review", False)),
            )
        )

    graded = _grade_exam(exam, questions, answer_data)
    now = datetime.now(timezone.utc)
    attempt.status = (
        AttemptStatus.AUTO_SUBMITTED
        if auto_submitted or _is_expired(attempt)
        else AttemptStatus.SUBMITTED
    )
    attempt.score = graded["score"]
    attempt.wrong_count = graded["wrong_count"]
    attempt.submitted_at = min(now, _utc(attempt.server_expires_at))
    attempt.checkpoint = None
    await db.execute(update(Exam).where(Exam.id == exam.id).values(results_version=Exam.results_version + 1))
    await db.commit()
    await release_lock(redis, _lock_key(attempt), attempt.id)
    await clear_answers(redis, attempt.id)
    return {
        "attempt_id": attempt.id,
        "status": attempt.status.value,
        "score": attempt.score,
        "wrong_count": attempt.wrong_count,
        "strike_count": attempt.strike_count,
        "submitted_at": attempt.submitted_at,
        "section_breakdown": graded["section_breakdown"],
    }


def _ranking_key(attempt: ExamAttempt) -> tuple:
    submitted_at = _utc(attempt.submitted_at or attempt.server_expires_at)
    return (
        -attempt.score,
        attempt.wrong_count,
        submitted_at,
        attempt.user_id,
        attempt.id,
    )


async def _close_expired(db: AsyncSession, redis: Redis, scope):
    overdue = select(ExamAttempt).where(scope, ExamAttempt.status == AttemptStatus.IN_PROGRESS,
        ExamAttempt.server_expires_at <= datetime.now(timezone.utc)).order_by(ExamAttempt.id)
    while attempt := await db.scalar(overdue.limit(1).with_for_update(skip_locked=True)):
        await _finalize_attempt(db, redis, attempt, await db.get(Exam, attempt.exam_id), auto_submitted=True)


async def _rankings(db: AsyncSession, redis: Redis, exam_id: int,
                    since: datetime | None = None, before: datetime | None = None) -> list[dict]:
    version = await db.scalar(select(Exam.results_version).where(Exam.id == exam_id))
    key = f"vidyadron:rank:v2:{exam_id}:{version}:{since}"
    try:
        cached = None if before else await redis.get(key)
    except RedisError:
        cached = None
    if cached:
        scores = json.loads(cached)
    else:
        query = select(ExamAttempt).where(ExamAttempt.exam_id == exam_id,
            ExamAttempt.status != AttemptStatus.IN_PROGRESS)
        if since:
            query = query.where(ExamAttempt.submitted_at >= since)
        if before:
            query = query.where(ExamAttempt.submitted_at < before)
        attempts = await db.scalars(query)
        best = {}
        for attempt in sorted(attempts, key=_ranking_key):
            best.setdefault(attempt.user_id, attempt)
        scores = [{"attempt_id": a.id, "user_id": a.user_id, "score": a.score, "wrong_count": a.wrong_count,
                   "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None} for a in best.values()]
        try:
            if not before:
                await redis.set(key, json.dumps(scores), ex=300)
        except RedisError:
            pass
    # Refresh school membership, identity and nominations even when scores are cached.
    profiles = {
        uid: (name, school, state, grade, nominated)
        for uid, name, school, state, grade, nominated in await db.execute(
            select(User.id, User.full_name, StudentProfile.school_id, StudentProfile.state, StudentProfile.grade,
                   ScholarNomination.user_id.is_not(None))
            .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
            .outerjoin(ScholarNomination, (ScholarNomination.user_id == User.id)
                       & (ScholarNomination.exam_id == exam_id))
            .join(ExamRegistration, (ExamRegistration.user_id == User.id) & (ExamRegistration.exam_id == exam_id))
            .where(User.role == UserRole.STUDENT, User.is_active)
        )
    }
    schools, states = Counter(), Counter()
    result = []
    for row in scores:
        if row["user_id"] not in profiles:
            continue
        rank = len(result) + 1
        name, school, state, grade, nominated = profiles[row["user_id"]]
        schools[school] += 1
        states[state] += 1
        result.append({
            "rank": rank,
            "school_rank": schools[school] if school else None,
            "school": school, "state": state, "grade": grade,
            "state_rank": states[state] if state else None,
            "nominated": nominated,
            **row,
            "full_name": name,
        })
    return result


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    minimum: float = Field(ge=0, le=100)
    accuracy: float = Field(ge=0, le=100)
    rank_limit: int | None = Field(None, ge=1, le=1000000)
    papers: int = Field(ge=1, le=10000)
    grades: list[Grade] = Field(max_length=len(Grade))
    seats: int = Field(ge=1, le=10000)
    review: bool
    programme: str = Field(min_length=1, max_length=100, pattern=r"\S")


def public_rules(exam):
    if exam.selection:
        return {k:v for k,v in exam.selection.items() if k != "approved"} | {"final": "approved" in exam.selection}


async def evaluate(db, exam, rows):
    rules = exam.selection
    counts = dict((await db.execute(select(ExamAttempt.user_id, func.count(func.distinct(ExamAttempt.exam_id)))
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .join(ExamRegistration, (ExamRegistration.exam_id == Exam.id) &
              (ExamRegistration.user_id == ExamAttempt.user_id))
        .where(Exam.is_published, ExamAttempt.status != AttemptStatus.IN_PROGRESS,
               ExamAttempt.user_id.in_([r["user_id"] for r in rows]))
        .group_by(ExamAttempt.user_id))).all()) if rules else {}
    answered = dict((await db.execute(select(AttemptAnswer.attempt_id, func.count())
        .where(AttemptAnswer.attempt_id.in_([r["attempt_id"] for r in rows]),
               AttemptAnswer.selected_index.is_not(None)).group_by(AttemptAnswer.attempt_id))).all())
    places = 0
    for row in rows:
        n = answered.get(row["attempt_id"], 0)
        row["accuracy"] = round(100 * (n - row["wrong_count"]) / n, 2) if n else (
            0 if exam.mode == ExamMode.ONLINE else None)
        row["percent"] = round(row["score"] * 100 / exam.total_marks, 2)
        if not rules:
            continue
        row["papers"] = counts.get(row["user_id"], 0)
        failed = []
        if row["percent"] < rules["minimum"]:
            failed.append("Minimum score")
        if (row["accuracy"] or 0) < rules["accuracy"]:
            failed.append("Minimum accuracy")
        if rules["rank_limit"] and row["rank"] > rules["rank_limit"]:
            failed.append("Overall rank")
        if row["papers"] < rules["papers"]:
            failed.append("Completed exams")
        if rules["grades"] and row["grade"] not in rules["grades"]:
            failed.append("Eligible classes")
        row["missing"] = failed
        if not failed:
            places += 1
        if "approved" in rules:
            row["decision"] = "Selected" if row["user_id"] in rules["approved"] else "Not selected"
        elif failed:
            row["decision"] = "Not eligible"
        elif places > rules["seats"]:
            row["decision"] = "Waitlisted"
        else:
            row["decision"] = "Shortlisted" if rules["review"] else "Selected"
    return rows


@router.put("/{exam_id}/selection")
async def selection(exam_id: int, revision: int, data: Rules | None = None,
                    db: AsyncSession = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if not exam or not exam.is_published or exam.archived or (exam.selection and "approved" in exam.selection):
        raise HTTPException(409, "Selection is closed.")
    check_revision(exam, revision)
    if data and data.accuracy and exam.mode == ExamMode.OFFLINE:
        raise HTTPException(422, "Offline papers do not record accuracy.")
    exam.selection = data.model_dump(mode="json") if data else None
    exam.revision += 1
    await db.commit()
    return public_rules(exam)


@router.post("/{exam_id}/selection/approve")
async def approve_selection(exam_id: int, revision: int, students: list[int],
                            db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis),
                            _: User = Depends(require_roles(UserRole.ADMIN))):
    await _close_expired(db, redis, ExamAttempt.exam_id == exam_id)
    exam = await db.get(Exam, exam_id, with_for_update=True, populate_existing=True)
    if not exam or not exam.is_published or not exam.selection or "approved" in exam.selection:
        raise HTTPException(409, "Selection is closed.")
    check_revision(exam, revision)
    if await db.scalar(select(ExamAttempt.id).where(ExamAttempt.exam_id == exam_id,
                                                   ExamAttempt.status == AttemptStatus.IN_PROGRESS)):
        raise HTTPException(409, "Wait for active attempts to finish.")
    rows = await evaluate(db, exam, await _rankings(db, redis, exam_id))
    chosen = [r["user_id"] for r in rows if r["decision"] in ("Shortlisted", "Selected")]
    if not chosen or chosen != students:
        raise HTTPException(409, "The shortlist changed. Refresh and review it again.")
    exam.selection = {**exam.selection, "approved": chosen}
    exam.revision += 1
    await db.commit()
    return {"count": len(chosen)}


@router.get("/{exam_id}/leaderboard")
async def leaderboard(exam_id: int, scope: Literal["overall", "grade", "school", "state"] = "overall",
                      period: Literal["all", "week", "month"] = "all", db: AsyncSession = Depends(get_db),
                      redis: Redis = Depends(get_redis), user: User = Depends(require_roles(UserRole.STUDENT))):
    exam = await db.get(Exam, exam_id)
    if not exam or not exam.is_published:
        raise HTTPException(404, "Exam not found")
    await _close_expired(db, redis, ExamAttempt.user_id == user.id)
    overall = await _rankings(db, redis, exam_id)
    me = next((r for r in overall if r["user_id"] == user.id), None)
    if not me:
        raise HTTPException(403, "Complete the exam to view the leaderboard.")
    await evaluate(db, exam, overall)
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    since = {"all": None, "week": day-timedelta(days=day.weekday()), "month": day.replace(day=1)}[period]
    if since:
        since = since.astimezone(timezone.utc)
    def group(rows):
        return rows if scope == "overall" else [r for r in rows if me[scope] and me[scope] == r[scope]]
    rows = group(await _rankings(db, redis, exam_id, since) if since else overall)
    rank = next((i for i,r in enumerate(rows,1) if r["user_id"] == user.id), None)
    last = await db.scalar(select(ExamAttempt.submitted_at).where(ExamAttempt.user_id == user.id,
        ExamAttempt.exam_id == exam_id, ExamAttempt.status != AttemptStatus.IN_PROGRESS)
        .order_by(ExamAttempt.submitted_at.desc()).limit(1))
    previous = None
    if rank and last:
        prior = group(await _rankings(db, redis, exam_id, since, _utc(last)))
        previous = next((i for i,r in enumerate(prior,1) if r["user_id"] == user.id), None)
    visible = [{"rank":i,"score":r["score"],"mine":i == rank} for i,r in enumerate(rows,1)
               if i <= 10 or (rank and abs(rank-i) <= 1)]
    return {"rank": rank, "previous": previous, "total": len(rows), "rows": visible,
            "personal": {k:me[k] for k in ("accuracy","percent","papers","decision","missing") if k in me},
            "rules": public_rules(exam)}


@router.get("")
async def list_exams(
    redis: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    if user.role == UserRole.STUDENT:
        await _close_expired(db, redis, ExamAttempt.user_id == user.id)
    query = select(Exam).order_by(Exam.created_at.desc(), Exam.id.desc())
    if user.role != UserRole.ADMIN:
        query = query.where(Exam.is_published, (~Exam.archived) | Exam.id.in_(select(_visible(user).subquery().c.exam_id)))
    exams = list(await db.scalars(query))
    rolls = await exam_rolls(db, user)
    user_attempts = list(
        (
            await db.scalars(
                select(ExamAttempt)
                .where(
                    ExamAttempt.user_id == user.id,
                    ExamAttempt.exam_id.in_([exam.id for exam in exams]),
                )
                .order_by(ExamAttempt.started_at.desc(), ExamAttempt.id.desc())
            )
        ).all()
    ) if exams and user.role == UserRole.STUDENT else []
    latest = {}
    completed = {}
    history = {}
    for attempt in user_attempts:
        latest.setdefault(attempt.exam_id, attempt)
        if attempt.status != AttemptStatus.IN_PROGRESS:
            completed.setdefault(attempt.exam_id, attempt)
            history.setdefault(attempt.exam_id, []).append({
                "id": attempt.id, "score": attempt.score, "submitted_at": attempt.submitted_at
            })
    result = []
    for exam in exams:
        attempt = latest.get(exam.id)
        entry = {
            "id": exam.id,
            "title": exam.title,
            "subject": exam.subject,
            "grade": exam.grade.value,
            "mode": exam.mode.value,
            "duration_mins": exam.duration_mins,
            "total_marks": exam.total_marks,
            "proctoring_enabled": exam.proctoring_enabled,
            "is_published": exam.is_published,
            "archived": exam.archived,
            "revision": exam.revision,
            "selection": public_rules(exam),
            "registrations": len(rolls[exam.id]),
            "history": history.get(exam.id, []),
            "schedule": exam.schedule,
            "email_admit": bool(access.RESEND_KEY and access.SENDER),
            "negative_marking": exam.negative_marking,
            "show_solutions": exam.show_solutions,
            "roll": rolls[exam.id][0] if user.role == UserRole.STUDENT and rolls[exam.id] else None,
            "active_id": attempt.id if attempt and attempt.status == AttemptStatus.IN_PROGRESS else None,
            "my_attempt": None,
        }
        if exam.id in completed:
            attempt = completed[exam.id]
            ranked = await _rankings(db, redis, exam.id)
            best = next((row for row in ranked if row["user_id"] == user.id), None)
            if not best:
                entry["history"] = []
                result.append(entry)
                continue
            if exam.selection:
                await evaluate(db, exam, ranked)
            entry["my_attempt"] = {
                "decision": best.get("decision"),
                "id": attempt.id,
                "status": attempt.status.value,
                "score": attempt.score,
                "rank": best["rank"],
                "school_rank": best["school_rank"],
                "state_rank": best["state_rank"],
                "nominated": best["nominated"],
                "best_score": best["score"],
            }
        elif attempt:
            entry["my_attempt"] = {"id": attempt.id, "status": attempt.status.value, "score": 0, "rank": None}
        result.append(entry)
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_exam(
    data: ExamCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    exam = Exam(**data.model_dump(exclude={"questions"}),
                questions=[Question(**q.model_dump()) for q in data.questions])
    db.add(exam)
    await db.commit()
    await db.refresh(exam)
    return {"id": exam.id, "title": exam.title, "is_published": exam.is_published, "revision": exam.revision}


@router.put("/{exam_id}/draft")
async def edit_draft(exam_id: int, data: ExamCreate, revision: int, db: AsyncSession = Depends(get_db),
                     _: User = Depends(require_roles(UserRole.ADMIN))):
    exam = await db.scalar(select(Exam).where(Exam.id == exam_id).options(selectinload(Exam.questions)).with_for_update())
    if not exam or exam.is_published or data.is_published:
        raise HTTPException(409, "Only unpublished drafts can be edited")
    check_revision(exam, revision)
    if exam.mode == ExamMode.OFFLINE and exam.questions and not data.questions:
        raise HTTPException(409, "Keep existing offline questions when editing.")
    if exam.mode != data.mode:
        raise HTTPException(409, "Keep the draft mode or create a new exam")
    for field, value in data.model_dump(exclude={"questions", "is_published"}).items():
        setattr(exam, field, value)
    exam.revision += 1
    exam.questions = [Question(**q.model_dump()) for q in data.questions]
    await db.commit()
    return {"id": exam.id, "title": exam.title, "is_published": False, "revision": exam.revision}


@router.post("/questions/import")
async def import_questions(file: UploadFile, _: User = Depends(require_roles(UserRole.ADMIN))) -> list[QuestionCreate]:
    rows = await read_sheet(file, "section", "prompt", "a", "b", "c", "d", "correct", "marks", limit=500)
    questions = []
    for line, row in rows:
        try:
            answer = row.get("correct", "").strip().upper()
            questions.append(QuestionCreate(
                section=row.get("section", ""), prompt=row.get("prompt", ""),
                options=[row.get(key, "") for key in "abcd"], correct_index=["A", "B", "C", "D"].index(answer),
                marks=row.get("marks", ""), source=row.get("source", ""), explanation=row.get("explanation", ""),
            ))
        except ValidationError as exc:
            error = exc.errors()[0]
            raise HTTPException(422, f"Row {line}, {error['loc'][0]}: {error['msg']}") from exc
        except ValueError as exc:
            raise HTTPException(422, f"Row {line}: correct must be A, B, C or D") from exc
    return questions


@router.get("/{exam_id}/questions")
async def question_bank(
    exam_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[dict]:
    questions = await db.scalars(select(Question).where(Question.exam_id == exam_id).order_by(Question.id))
    return [{
        "translations": question.translations or {}, "section": question.section, "prompt": question.prompt, "options": question.options,
        "correct_index": question.correct_index, "marks": question.marks,
        "source": question.source, "explanation": question.explanation,
    } for question in questions]


def check_revision(exam: Exam, revision: int):
    if exam.revision != revision:
        raise HTTPException(409, "This paper changed. Reload before continuing.")


@router.post("/{exam_id}/publish")
async def publish_exam(exam_id: int, revision: int, db: AsyncSession = Depends(get_db),
                       _: User = Depends(require_roles(UserRole.ADMIN))):
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if not exam:
        raise HTTPException(404, "Exam not found")
    check_revision(exam, revision)
    if exam.is_published and not exam.archived:
        raise HTTPException(409, "This paper is already published.")
    exam.is_published = True
    exam.archived = False
    exam.revision += 1
    await db.commit()
    return {"id": exam.id, "is_published": True}


@router.post("/{exam_id}/archive")
async def archive_exam(exam_id: int, revision: int, db: AsyncSession = Depends(get_db),
                       _: User = Depends(require_roles(UserRole.ADMIN))):
    from app.commerce import ProductExam, Order
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if not exam or not exam.is_published:
        raise HTTPException(409, "Only published papers can be withdrawn.")
    check_revision(exam, revision)
    if await db.scalar(select(Order.id).join(ProductExam, ProductExam.product_id == Order.product_id)
                       .where(ProductExam.exam_id == exam_id)):
        raise HTTPException(409, "This paper has orders. Pause product sales instead.")
    exam.archived = True
    exam.revision += 1
    await db.commit()
    return {"archived": True}


@router.post("/{exam_id}/copy", status_code=201)
async def copy_exam(exam_id: int, db: AsyncSession = Depends(get_db),
                    _: User = Depends(require_roles(UserRole.ADMIN))):
    exam = await db.scalar(select(Exam).options(selectinload(Exam.questions)).where(Exam.id == exam_id))
    if not exam:
        raise HTTPException(404, "Exam not found")
    draft = Exam(title=exam.title[:190] + " (copy)", grade=exam.grade, subject=exam.subject, mode=exam.mode,
                 duration_mins=exam.duration_mins, total_marks=exam.total_marks, negative_marking=exam.negative_marking,
                 proctoring_enabled=exam.proctoring_enabled, show_solutions=exam.show_solutions,
                 questions=[Question(section=q.section, prompt=q.prompt, translations=q.translations, options=q.options,
                                     correct_index=q.correct_index, marks=q.marks, source=q.source,
                                     explanation=q.explanation) for q in sorted(exam.questions, key=lambda q:q.id)])
    db.add(draft)
    await db.commit()
    return {"id":draft.id, "title":draft.title}


@router.delete("/{exam_id}", status_code=204)
async def delete_draft(exam_id: int, revision: int, db: AsyncSession = Depends(get_db),
                       _: User = Depends(require_roles(UserRole.ADMIN))) -> None:
    from app.commerce import ProductExam
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if not exam or exam.is_published:
        raise HTTPException(409, "Only unused drafts can be deleted.")
    check_revision(exam, revision)
    for model in (ExamRegistration, ExamAttempt, ScholarNomination, ProductExam):
        if await db.scalar(select(model.exam_id).where(model.exam_id == exam_id)):
            raise HTTPException(409, "This draft has linked records.")
    if await db.scalar(select(AttemptAnswer.question_id).join(Question).where(Question.exam_id == exam_id)):
        raise HTTPException(409, "This draft has linked records.")
    await db.delete(exam)
    await db.commit()


@router.post("/{exam_id}/start", response_model=AttemptStartResponse, status_code=201)
async def start_exam(
    exam_id: int,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict:
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if exam is None or not exam.is_published or exam.archived:
        raise HTTPException(status_code=404, detail="Published exam not found")
    if exam.mode != ExamMode.ONLINE:
        raise HTTPException(status_code=400, detail="Offline exams cannot be started online")

    active = await db.scalar(
        select(ExamAttempt)
        .where(
            ExamAttempt.exam_id == exam.id,
            ExamAttempt.user_id == user.id,
            ExamAttempt.status == AttemptStatus.IN_PROGRESS,
        )
        .with_for_update()
    )
    if active:
        if _is_expired(active):
            await _finalize_attempt(db, redis, active, exam, auto_submitted=True)
        else:
            raise HTTPException(status_code=409, detail="An attempt is already active on this account")

    await register_students(db, exam, user)
    now = datetime.now(timezone.utc)
    attempt = ExamAttempt(
        exam_id=exam.id,
        user_id=user.id,
        status=AttemptStatus.IN_PROGRESS,
        started_at=now,
        server_expires_at=now + timedelta(minutes=exam.duration_mins),
    )
    db.add(attempt)
    await db.flush()
    lock_key = active_lock_key(exam.id, user.id)
    if not await acquire_lock(redis, lock_key, attempt.id, exam.duration_mins * 60):
        await db.rollback()
        raise HTTPException(status_code=409, detail="An attempt is already active on this account")
    attempt_id = attempt.id
    try:
        await db.commit()
    except SQLAlchemyError as error:
        await db.rollback()
        await release_lock(redis, lock_key, attempt_id)
        raise HTTPException(status_code=500, detail="Could not start exam attempt") from error
    set_auth_cookie(response, user)
    return {
        "id": attempt.id,
        "exam_id": exam.id,
        "title": exam.title,
        "server_expires_at": _utc(attempt.server_expires_at),
        "server_now": now,
        "proctoring_enabled": exam.proctoring_enabled,
    }


@router.get("/attempts/{attempt_id}")
async def get_attempt(
    attempt_id: int,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    user: User = Depends(get_current_user),
) -> dict:
    attempt = await _attempt_for_user(db, attempt_id, user.id, lock=True)
    exam = await db.get(Exam, attempt.exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    if attempt.status == AttemptStatus.IN_PROGRESS and _is_expired(attempt):
        await _finalize_attempt(db, redis, attempt, exam, auto_submitted=True)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        result = await _result_from_database(db, attempt, exam)
        return {
            "id": attempt.id,
            "exam_id": exam.id,
            "title": exam.title,
            "status": attempt.status.value,
            "result": result,
        }

    questions = list(
        (
            await db.scalars(
                select(Question).where(Question.exam_id == exam.id).order_by(Question.id)
            )
        ).all()
    )
    answers = await read_answers(redis, attempt.id) or attempt.checkpoint or {}
    return {
        "id": attempt.id,
        "exam_id": exam.id,
        "title": exam.title,
        "subject": exam.subject,
        "duration_mins": exam.duration_mins,
        "total_marks": exam.total_marks,
        "proctoring_enabled": exam.proctoring_enabled,
        "server_expires_at": _utc(attempt.server_expires_at),
        "server_now": datetime.now(timezone.utc),
        "strike_count": attempt.strike_count,
        "status": attempt.status.value,
        "questions": [
            {
                "id": question.id,
                "section": question.section,
                "translations": {lang: {"prompt": text["prompt"], "options": text["options"]}
                                 for lang, text in (question.translations or {}).items()},
                "prompt": question.prompt,
                "options": question.options,
                "marks": question.marks,
                "selected_index": answers.get(str(question.id), {}).get("selected_index"),
                "marked_for_review": answers.get(str(question.id), {}).get("marked_for_review", False),
            }
            for question in questions
        ],
    }


@router.post("/attempts/{attempt_id}/autosave")
async def autosave(
    attempt_id: int,
    data: AutosaveRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    user: User = Depends(get_current_user),
) -> dict:
    attempt = await _attempt_for_user(db, attempt_id, user.id, lock=True)
    exam = await db.get(Exam, attempt.exam_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise HTTPException(status_code=409, detail="Exam attempt is already closed")
    if _is_expired(attempt):
        return await _finalize_attempt(db, redis, attempt, exam, auto_submitted=True)
    question_ids = set(
        (
            await db.scalars(select(Question.id).where(Question.exam_id == exam.id))
        ).all()
    )
    if any(answer.question_id not in question_ids for answer in data.answers):
        raise HTTPException(status_code=422, detail="Answer references a question outside this exam")
    remaining = ceil((_utc(attempt.server_expires_at) - datetime.now(timezone.utc)).total_seconds())
    attempt.checkpoint = await save_answers(redis, attempt.id, data.answers, remaining, attempt.checkpoint)
    await db.commit()
    # Keep a long paper authenticated while the student is actively saving.
    set_auth_cookie(response, user)
    return {"saved": len(data.answers), "server_expires_at": _utc(attempt.server_expires_at)}


@router.post("/attempts/{attempt_id}/proctor-event")
async def record_proctor_event(
    attempt_id: int,
    data: ProctorEventRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    user: User = Depends(get_current_user),
) -> dict:
    attempt = await _attempt_for_user(db, attempt_id, user.id, lock=True)
    exam = await db.get(Exam, attempt.exam_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise HTTPException(status_code=409, detail="Exam attempt is already closed")
    if not exam.proctoring_enabled:
        raise HTTPException(status_code=400, detail="Proctoring is not enabled for this exam")
    if _is_expired(attempt):
        result = await _finalize_attempt(db, redis, attempt, exam, auto_submitted=True)
        return {"strike_count": attempt.strike_count, "auto_submitted": True, "result": result}
    db.add(ProctoringEvent(attempt_id=attempt.id, event_type=data.event_type))
    attempt.strike_count += 1
    if attempt.strike_count >= 3:
        result = await _finalize_attempt(db, redis, attempt, exam, auto_submitted=True)
        return {"strike_count": attempt.strike_count, "auto_submitted": True, "result": result}
    await db.commit()
    return {"strike_count": attempt.strike_count, "auto_submitted": False}


@router.post("/attempts/{attempt_id}/submit")
async def submit_attempt(
    attempt_id: int,
    data: AutosaveRequest = AutosaveRequest(),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    user: User = Depends(get_current_user),
) -> dict:
    attempt = await _attempt_for_user(db, attempt_id, user.id, lock=True)
    exam = await db.get(Exam, attempt.exam_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        return await _result_from_database(db, attempt, exam)
    question_ids = set(
        (await db.scalars(select(Question.id).where(Question.exam_id == exam.id))).all()
    )
    if any(answer.question_id not in question_ids for answer in data.answers):
        raise HTTPException(status_code=422, detail="Answer references a question outside this exam")
    if data.answers and not _is_expired(attempt):
        remaining = ceil((_utc(attempt.server_expires_at) - datetime.now(timezone.utc)).total_seconds())
        await save_answers(redis, attempt.id, data.answers, remaining, attempt.checkpoint)
    return await _finalize_attempt(
        db, redis, attempt, exam, auto_submitted=_is_expired(attempt)
    )


@router.get("/{exam_id}/rankings")
async def rankings(
    exam_id: int,
    redis: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    exam = await db.get(Exam, exam_id)
    if exam is None or (not exam.is_published and user.role != UserRole.ADMIN):
        raise HTTPException(status_code=404, detail="Exam not found")
    if user.role in (UserRole.ADMIN, *SCHOOL_ROLES):
        await _close_expired(db, redis, ExamAttempt.exam_id == exam_id)
    rows = await _rankings(db, redis, exam_id)
    if user.role == UserRole.ADMIN:
        return await evaluate(db, exam, rows)
    if user.role in SCHOOL_ROLES:
        shared = {registration.user_id: registration.roll for registration in await db.scalars(
            _visible(user).where(ExamRegistration.exam_id == exam_id, StudentProfile.share_school_results)
        )}
        return [{"roll": shared[row["user_id"]], "full_name": row["full_name"], "score": row["score"],
                 "school_rank": row["school_rank"]} for row in rows if row["user_id"] in shared]
    return [{k:v for k,v in row.items() if k not in ("school","state","grade")} for row in rows if row["user_id"] == user.id]


@router.put("/{exam_id}/scholars/{user_id}")
async def nominate(exam_id: int, user_id: int, nominated: bool, db: AsyncSession = Depends(get_db),
                   admin: User = Depends(require_roles(UserRole.ADMIN))):
    paper = await db.get(Exam, exam_id, with_for_update=True)
    if nominated and paper and paper.selection:
        raise HTTPException(409, "Use the selection rules for this exam.")
    eligible = await db.scalar(
        select(ExamAttempt.id).join(Exam).join(User, User.id == ExamAttempt.user_id)
        .join(ExamRegistration, (ExamRegistration.user_id == User.id) & (ExamRegistration.exam_id == Exam.id)).where(
            User.is_active,
            ExamAttempt.exam_id == exam_id, ExamAttempt.user_id == user_id,
            ExamAttempt.status != AttemptStatus.IN_PROGRESS, Exam.is_published, User.role == UserRole.STUDENT,
        )
    )
    if not eligible:
        raise HTTPException(404, "No published student result")
    entry = await db.get(ScholarNomination, (exam_id, user_id))
    if nominated and not entry:
        db.add(ScholarNomination(exam_id=exam_id, user_id=user_id, nominated_by=admin.id))
    elif not nominated and entry:
        await db.delete(entry)
    await db.commit()
    return {"nominated": nominated}


@router.post("/{exam_id}/offline-marks", response_model=OfflineMarksImport)
async def import_offline_marks(
    exam_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    exam = await db.get(Exam, exam_id, with_for_update=True)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    if exam.mode != ExamMode.OFFLINE:
        raise HTTPException(status_code=400, detail="Marks can only be imported for offline exams")
    if not exam.is_published or exam.archived:
        raise HTTPException(409, "Publish the offline exam before importing marks")
    rows = await rows_by_email(file, "score", "wrong_count")
    try:
        records = []
        for line_number, (email, row) in enumerate(rows.items(), start=2):
            score = float(row.get("score") or "")
            wrong_count = int(row.get("wrong_count") or "")
            if not isfinite(score) or score < 0 or score > exam.total_marks or not 0 <= wrong_count <= 2147483647:
                raise ValueError(f"Line {line_number}: score or wrong_count is out of range")
            records.append((email, score, wrong_count))
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=f"Invalid marks: {error}") from error
    users = list(await db.scalars(
        select(User).where(User.email.in_(rows), User.role == UserRole.STUDENT)
    ))
    users_by_email = {account.email: account for account in users}
    missing = [email for email, _, _ in records if email not in users_by_email]
    if missing:
        raise HTTPException(status_code=422, detail=f"Unknown user email: {missing[0]}")

    from app.commerce import require_access
    roster = dict((await db.execute(select(ExamRegistration.user_id, Organization.admin_user_id)
        .outerjoin(Organization, Organization.id == ExamRegistration.school_id)
        .where(ExamRegistration.exam_id == exam.id, ExamRegistration.user_id.in_([u.id for u in users])))).all())
    for student in users:
        if not student.is_active or student.id not in roster:
            raise HTTPException(422, "Register every student for this paper before importing marks.")
        try:
            await require_access(db, student.id, "exam", exam.id)
        except HTTPException as err:
            if err.status_code != 402 or not roster[student.id]:
                raise
            await require_access(db, roster[student.id], "exam", exam.id)
    now = datetime.now(timezone.utc)
    existing = list(
        (
            await db.scalars(
                select(ExamAttempt).where(
                    ExamAttempt.exam_id == exam.id,
                    ExamAttempt.user_id.in_([account.id for account in users]),
                )
            )
        ).all()
    )
    by_user = {attempt.user_id: attempt for attempt in existing}
    imported = updated = 0
    for email, score, wrong_count in records:
        account = users_by_email[email]
        attempt = by_user.get(account.id)
        if attempt is None:
            attempt = ExamAttempt(
                exam_id=exam.id,
                user_id=account.id,
                started_at=now,
                server_expires_at=now,
            )
            db.add(attempt)
            imported += 1
        else:
            updated += 1
        attempt.status = AttemptStatus.SUBMITTED
        attempt.score = score
        attempt.wrong_count = wrong_count
        attempt.strike_count = 0
        attempt.submitted_at = now
    await db.execute(update(Exam).where(Exam.id == exam.id).values(results_version=Exam.results_version + 1))
    await db.commit()
    return {"imported": imported, "updated": updated}


def _certificate_code(attempt: ExamAttempt) -> str:
    message = f"participation/{attempt.id}/{attempt.user_id}/{attempt.exam_id}"
    signature = hmac.digest(JWT_SECRET.encode(), message.encode(), "sha256").hex()[:32]
    return f"{attempt.id}-{signature}"


@router.get("/attempts/{attempt_id}/certificate")
async def certificate(
    attempt_id: int, lang: Language = "en",
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.STUDENT)),
) -> Response:
    attempt = await _attempt_for_user(db, attempt_id, user.id)
    exam = await db.get(Exam, attempt.exam_id)
    if (attempt.status == AttemptStatus.IN_PROGRESS or not exam.is_published or
            not await db.scalar(select(ExamRegistration.id).where(ExamRegistration.exam_id == exam.id,
                                                                   ExamRegistration.user_id == attempt.user_id))):
        raise HTTPException(409, "This result is not available yet")
    tr = translations(lang)
    code = _certificate_code(attempt)
    query = "" if lang == "en" else f"?lang={lang}"
    url = f"{FRONTEND_ORIGIN.rstrip('/')}/verify{query}#{code}"
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=landscape(A4))
    canvas.setTitle("Vidyadron | " + tr("Certificate of participation"))
    canvas.setStrokeColorRGB(.14, .34, .87)
    canvas.setLineWidth(2)
    canvas.roundRect(26, 26, 790, 543, 14)
    canvas.setFillColorRGB(.14, .34, .87)
    draw_text(canvas, tr("VIDYADRON"), 68, 500, 320, 18, "Helvetica-Bold")
    canvas.setFillColorRGB(.06, .15, .29)
    draw_text(canvas, tr("Certificate of participation"), 68, 430, 700, 44, "Helvetica-Bold")
    draw_text(canvas, tr("Presented to"), 68, 362, 600, 16)
    draw_text(canvas, user.full_name, 68, 310, 700, 38, "Helvetica-Bold")
    draw_text(canvas, tr("For participating in"), 68, 256, 600, 16)
    draw_text(canvas, tr(exam.title), 68, 213, 700, 28, "Helvetica-Bold")
    draw_text(canvas, f"{tr(exam.mode.value)}   /   {attempt.submitted_at:%d/%m/%Y}", 68, 167, 530)
    draw_text(canvas, tr("Scan the QR code or visit the verification link below."), 68, 120, 540, 12)
    draw_text(canvas, url, 68, 101, 540, 11)
    canvas.linkURL(url, (68, 99, 608, 115))
    draw_text(canvas, tr("Participation only. This document confers no degree or government-recognised qualification."), 68, 65, 550, 11)
    draw_qr(canvas, url, 648, 52, 130)
    canvas.save()
    return await private_pdf(f"certificates/{lang}/participation-{attempt_id}.pdf", buffer.getvalue())


@router.get("/verify/{code}")
async def verify_certificate(code: str, db: AsyncSession = Depends(get_db)) -> dict:
    number, _, _ = code.partition("-")
    invalid = HTTPException(404, "No matching participation certificate")
    if not code.isascii() or not number.isdecimal() or len(number) > 10 or int(number) > 2147483647:
        raise invalid
    attempt = await db.get(ExamAttempt, int(number))
    if not attempt or not hmac.compare_digest(code, _certificate_code(attempt)):
        raise invalid
    exam = await db.get(Exam, attempt.exam_id)
    if (attempt.status == AttemptStatus.IN_PROGRESS or not exam.is_published or
            not await db.scalar(select(ExamRegistration.id).where(ExamRegistration.exam_id == exam.id,
                                                                   ExamRegistration.user_id == attempt.user_id))):
        raise invalid
    owner = await db.get(User, attempt.user_id)
    return {
        "exam": exam.title,
        "initials": " ".join(part[0] + "." for part in owner.full_name.split()),
        "date": attempt.submitted_at.date(),
    }
