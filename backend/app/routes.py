import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import access
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import Organization, OrganizationType, SportsLead, StudentProfile, User, UserRole
from app.redis_client import get_redis
from app.schemas import (
    STATES, LoginRequest, NewPassword, ResetRequest, SchoolRegistration, SportsRegistration, StaffRegistration,
    StudentRegistration, UserResponse,
)
from app.security import COOKIE_NAME, hash_password, set_auth_cookie, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
protected = [Depends(access.protect_form)]
router.add_api_route("/guardian-code", access.request_consent, methods=["POST"], dependencies=protected)


@router.get("/options")
def options():
    return {"verify_guardian": access.VERIFY_EMAIL, "states": STATES,
            "reset": bool(access.RESEND_KEY and access.SENDER)}


async def register(data, response: Response, db: AsyncSession, tasks: BackgroundTasks, redis: Redis) -> User:
    school = isinstance(data, SchoolRegistration)
    guardian = None
    if not school and data.minor:
        guardian = data.guardian_email.lower()
        if access.VERIFY_EMAIL:
            token = await redis.getdel(f"vidyadron:guardian:{guardian}")
            if token != f"{data.email}:{data.guardian_code}":
                raise HTTPException(403, "Invalid or expired guardian code. Request a new code.")
    user = User(
        email=data.email, mobile=data.mobile, full_name=data.full_name,
        password_hash=hash_password(data.password),
        role=UserRole.SCHOOL_ADMIN if school else UserRole.STUDENT,
    )
    try:
        db.add(user)
        await db.flush()
        if school:
            db.add(Organization(
                name=data.organization_name, org_type=OrganizationType.SCHOOL, admin_user_id=user.id,
                contact_email=data.contact_email, contact_mobile=data.contact_mobile,
                grade_scope=[grade.value for grade in data.grade_scope],
            ))
        else:
            sports = isinstance(data, SportsRegistration)
            db.add(StudentProfile(
                user_id=user.id, grade=data.grade, state=data.state,
                interest_category=data.sport_category if sports else data.interest_category,
                guardian_email=guardian, guardian_consent_at=datetime.now(timezone.utc) if guardian else None,
            ))
            if sports:
                db.add(SportsLead(
                    user_id=user.id, full_name=data.full_name, mobile=data.mobile,
                    grade=data.grade, sport_category=data.sport_category,
                ))
        await db.commit()
        await db.refresh(user)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "An account with this email or mobile already exists")
    set_auth_cookie(response, user)
    if access.RESEND_KEY:
        tasks.add_task(access.send_email, user.email, "Welcome to Vidyadron",
                       "Your account is ready. Sign in to view exams, sports events and results.")
    return user


@router.post("/register/student", response_model=UserResponse, status_code=201, dependencies=protected)
async def register_student(data: StudentRegistration, response: Response, tasks: BackgroundTasks,
                           db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    return await register(data, response, db, tasks, redis)


@router.post("/register/school", response_model=UserResponse, status_code=201, dependencies=protected)
async def register_school(data: SchoolRegistration, response: Response, tasks: BackgroundTasks,
                          db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    return await register(data, response, db, tasks, redis)


@router.post("/register/sports", response_model=UserResponse, status_code=201, dependencies=protected)
async def register_sports(data: SportsRegistration, response: Response, tasks: BackgroundTasks,
                          db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    return await register(data, response, db, tasks, redis)


@router.post("/register/staff", dependencies=protected, status_code=204)
async def apply_staff(data: StaffRegistration, db: AsyncSession = Depends(get_db)) -> None:
    user = User(email=data.email, mobile=data.mobile, full_name=data.full_name, role=UserRole(data.role),
                is_active=False, password_hash=hash_password(data.password))
    try:
        db.add(user)
        await db.flush()
        db.add(Organization(name=data.organization_name, admin_user_id=user.id, staff_application=True,
                            contact_email=user.email, contact_mobile=user.mobile,
                            org_type=OrganizationType.SCHOOL if user.role == UserRole.COORDINATOR else OrganizationType.ACADEMY))
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "An account or application with this email or mobile already exists")


@router.get("/staff", dependencies=[Depends(require_roles(UserRole.ADMIN))])
async def staff(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(select(User, Organization).join(Organization, Organization.admin_user_id == User.id)
                            .where(Organization.staff_application).order_by(User.id.desc()))
    return [{"id": org.id, "organization": org.name, "name": user.full_name, "role": user.role,
             "email": user.email, "mobile": user.mobile, "active": user.is_active, "reviewed_at": org.reviewed_at, "history": org.review_history or [], "archived":org.archived}
            for user, org in rows]


@router.patch("/staff/{org_id}")
async def archive_staff(org_id: int, archived: bool, db: AsyncSession = Depends(get_db),
                        admin: User = Depends(require_roles(UserRole.ADMIN))):
    org = await db.get(Organization, org_id, with_for_update=True)
    if not org or not org.staff_application:
        raise HTTPException(404, "Staff application not found")
    user = await db.get(User, org.admin_user_id, with_for_update=True)
    if user.is_active or not org.reviewed_at:
        raise HTTPException(409, "Suspend or decline access before archiving.")
    org.archived = archived
    org.review_history = [*(org.review_history or []), {"admin":admin.id,"archived":archived,
                                                       "at":datetime.now(timezone.utc).isoformat()}]
    await db.commit()
    return {"archived":archived}


@router.put("/staff/{org_id}")
async def review_staff(org_id: int, active: bool, tasks: BackgroundTasks, verified: bool = False,
                       db: AsyncSession = Depends(get_db), admin: User = Depends(require_roles(UserRole.ADMIN))):
    org = await db.get(Organization, org_id, with_for_update=True)
    if not org or not org.staff_application:
        raise HTTPException(404, "Staff application not found")
    user = await db.get(User, org.admin_user_id, with_for_update=True)
    if org.archived:
        raise HTTPException(409, "Restore this application first.")
    if user.role not in (UserRole.COORDINATOR, UserRole.COACH_ACADEMY) or (active and not verified):
        raise HTTPException(422, "Independently verify the role, organisation and contact details before approval.")
    if org.reviewed_at and user.is_active == active:
        return {"active": active}
    user.is_active = active
    user.session_version += 1
    org.reviewed_by = admin.id
    org.reviewed_at = datetime.now(timezone.utc)
    org.review_history = [*(org.review_history or []), {"admin":admin.id, "active":active,
                                                       "at":org.reviewed_at.isoformat()}]
    await db.commit()
    if access.RESEND_KEY:
        tasks.add_task(access.send_email, user.email, "Vidyadron staff access",
                       "Staff access approved. Sign in to your dashboard." if active else
                       "Staff access is inactive. Contact your coordinator about your application.")
    return {"active": active}


@router.post("/login", response_model=UserResponse, dependencies=protected)
async def login(data: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)) -> User:
    user = await db.scalar(select(User).where(User.email == data.email))
    if user is None or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    set_auth_cookie(response, user)
    return user


@router.post("/request-reset", dependencies=protected, status_code=204)
async def request_reset(data: ResetRequest, tasks: BackgroundTasks, db: AsyncSession = Depends(get_db),
                        redis: Redis = Depends(get_redis)) -> None:
    if not access.RESEND_KEY or not access.SENDER:
        raise HTTPException(503, "Password recovery email is not configured")
    email = data.email.lower()
    user = await db.scalar(select(User).where(User.email == email, User.is_active))
    if await redis.set(f"vidyadron:reset-wait:{email}", "1", nx=True, ex=60) and user:
        code = f"{secrets.randbelow(1000000):06d}"
        await redis.set(f"vidyadron:reset:{email}", code, ex=600)
        tasks.add_task(access.send_email, email, "Reset your Vidyadron password",
                       f"Enter {code} to reset your password within 10 minutes. Ignore unexpected requests.")


@router.post("/reset", dependencies=protected, status_code=204)
async def reset(data: NewPassword, db: AsyncSession = Depends(get_db),
                redis: Redis = Depends(get_redis)) -> None:
    email = data.email.lower()
    code = await redis.getdel(f"vidyadron:reset:{email}")
    if not code or not secrets.compare_digest(code, data.code):
        raise HTTPException(403, "Invalid or expired code. Request a new one.")
    user = await db.scalar(select(User).where(User.email == email, User.is_active).with_for_update())
    if not user:
        raise HTTPException(403, "Invalid or expired code. Request a new one.")
    user.password_hash = hash_password(data.password)
    user.session_version += 1
    await db.commit()


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
