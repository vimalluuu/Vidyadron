from argon2 import PasswordHasher


def student_payload(**overrides):
    payload = {
        "email": "student@example.in",
        "mobile": "9876543210",
        "full_name": "Aarav Student",
        "password": "StrongPass123",
        "grade": "8",
        "date_of_birth": "2000-01-01",
        "interest_category": "Mathematics",
    }
    return payload | overrides


async def test_register_validates_and_hashes_password(client):
    invalid = await client.post("/api/v1/auth/register/student", json=student_payload(password="short"))
    assert invalid.status_code == 422
    assert "input" not in invalid.json()["detail"][0]
    invalid_mobile = await client.post(
        "/api/v1/auth/register/student", json=student_payload(mobile="123")
    )
    blank_interest = await client.post(
        "/api/v1/auth/register/student", json=student_payload(interest_category="  ")
    )
    assert invalid_mobile.status_code == 422
    assert blank_interest.status_code == 422

    response = await client.post("/api/v1/auth/register/student", json=student_payload())
    assert response.status_code == 201
    assert response.json()["role"] == "STUDENT"
    assert response.cookies.get("access_token")
    from app.database import get_db

    override = client._transport.app.dependency_overrides[get_db]
    generator = override()
    db = await generator.__anext__()
    from sqlalchemy import select
    from app.models import User

    user = await db.scalar(select(User).where(User.email == "student@example.in"))
    assert user.password_hash != "StrongPass123"
    assert PasswordHasher().verify(user.password_hash, "StrongPass123")
    await generator.aclose()


async def test_duplicate_email_or_mobile_is_rejected(client):
    assert (await client.post("/api/v1/auth/register/student", json=student_payload())).status_code == 201
    duplicate_email = await client.post(
        "/api/v1/auth/register/student",
        json=student_payload(mobile="9123456789"),
    )
    duplicate_mobile = await client.post(
        "/api/v1/auth/register/student",
        json=student_payload(email="another@example.in"),
    )
    assert duplicate_email.status_code == 409
    assert duplicate_mobile.status_code == 409


async def test_login_cookie_and_authenticated_me(client):
    await client.post("/api/v1/auth/register/student", json=student_payload())
    client.cookies.clear()
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "STUDENT@example.in", "password": "StrongPass123"},
    )
    assert login.status_code == 200
    assert login.cookies.get("access_token")
    me = await client.get("/api/v1/auth/me")
    assert me.json()["email"] == "student@example.in"
    assert me.json()["role"] == "STUDENT"
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_me_requires_authentication_and_login_rejects_bad_password(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    await client.post("/api/v1/auth/register/student", json=student_payload())
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "student@example.in", "password": "wrongpass"},
    )
    assert response.status_code == 401


async def test_school_and_sports_registration(client):
    school = {
        "email": "admin@example.in",
        "mobile": "9876543211",
        "full_name": "School Admin",
        "password": "StrongPass123",
        "organization_name": "Bright School",
        "contact_email": "contact@example.in",
        "contact_mobile": "9876543212",
        "grade_scope": ["Nursery", "12"],
    }
    response = await client.post("/api/v1/auth/register/school", json=school)
    assert response.status_code == 201
    assert response.json()["role"] == "SCHOOL_ADMIN"

    sports = student_payload(
        email="sport@example.in",
        mobile="9876543213",
        sport_category="Athletics",
    )
    response = await client.post("/api/v1/auth/register/sports", json=sports)
    assert response.status_code == 201


async def test_minor_consent_and_single_use_code(client, monkeypatch):
    from datetime import date, timedelta
    from app import access
    from app.models import StudentProfile

    monkeypatch.setattr(access, "VERIFY_EMAIL", True)
    child = student_payload(date_of_birth=str(date.today() - timedelta(days=3650)))
    for kind in ("student", "sports"):
        response = await client.post(f"/api/v1/auth/register/{kind}", json=child | {"sport_category": "Chess"})
        assert response.status_code == 422
    path = "/api/v1/auth/register/student"
    child.update(guardian_consent=True, guardian_email="parent@example.in", guardian_code="000101")
    assert (await client.post(path, json=child)).status_code == 403
    state = client._transport.app.state
    key = "vidyadron:guardian:parent@example.in"
    await state.test_redis.set(key, "student@example.in:000101")
    response = await client.post(path, json=child)
    assert response.status_code == 201
    assert await state.test_redis.get(key) is None
    async with state.test_sessions() as db:
        profile = await db.get(StudentProfile, response.json()["id"])
        assert profile.guardian_consent_at and profile.guardian_email == child["guardian_email"]


async def test_reset_consumes_code_and_ends_existing_sessions(client, monkeypatch):
    from unittest.mock import AsyncMock
    from app import access

    base = "/api/v1/auth/"
    payload = student_payload()
    assert (await client.post(base + "register/student", json=payload)).status_code == 201
    monkeypatch.setattr(access, "RESEND_KEY", "test")
    monkeypatch.setattr(access, "SENDER", "support@example.in")
    monkeypatch.setattr(access, "send_email", AsyncMock())
    data = {"email": payload["email"]}
    assert (await client.post(base + "request-reset", json=data)).status_code == 204
    code = access.send_email.call_args.args[2].split()[1]
    reset = data | {"password": "ReplacedPassword123", "code": code}
    assert (await client.post(base + "reset", json=reset)).status_code == 204
    assert (await client.get(base + "me")).status_code == 401
    assert (await client.post(base + "reset", json=reset)).status_code == 403
    assert (await client.post(base + "login", json=reset)).status_code == 200


async def test_staff_needs_explicit_review_and_suspension_invalidates_sessions(client):
    from app.models import User, UserRole
    base = "/api/v1/auth"
    login = {"email": "coach@example.in", "password": "Example123"}
    data = dict(**login, mobile="9765432111", full_name="Coach", organization_name="Test Club",
                adult=True, role="COACH_ACADEMY")
    assert (await client.post(base + "/register/staff", json=dict(data, role="ADMIN"))).status_code == 422
    assert (await client.post(base + "/register/staff", json=data)).status_code == 204
    assert (await client.post(base + "/login", json=login)).status_code == 401
    result = await client.post(base + "/register/student", json=student_payload())
    assert (await client.get(base + "/staff")).status_code == 403
    async with client._transport.app.state.test_sessions() as db:
        admin = await db.get(User, result.json()["id"])
        admin.role = UserRole.ADMIN
        await db.commit()
    admin_token = client.cookies["access_token"]
    row = (await client.get(base + "/staff")).json()[0]
    assert not row["active"] and not row["reviewed_at"]
    path = base + "/staff/" + str(row["id"])
    assert (await client.put(path + "?active=true")).status_code == 422
    assert (await client.put(path + "?active=true&verified=true")).status_code == 200
    assert (await client.post(base + "/login", json=login)).json()["role"] == "COACH_ACADEMY"
    coach_token = client.cookies["access_token"]
    client.cookies.clear()
    client.cookies.set("access_token", admin_token)
    assert (await client.put(path + "?active=false")).status_code == 200
    assert (await client.patch(path+"?archived=true")).status_code == 200
    row = (await client.get(base+"/staff")).json()[0]
    assert row["archived"] and len(row["history"]) == 3
    assert (await client.put(path+"?active=true&verified=true")).status_code == 409
    assert (await client.patch(path+"?archived=false")).status_code == 200
    client.cookies.clear()
    client.cookies.set("access_token", coach_token)
    assert (await client.get(base + "/me")).status_code == 401
