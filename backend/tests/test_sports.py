from sqlalchemy import select

from app.models import Grade, Organization, OrganizationType, StudentProfile, User, UserRole
from app.security import COOKIE_NAME, create_access_token
from app.sports import SportsRegistration, today

URL = "/api/v1/sports"


async def setup_event(client):
    async with client._transport.app.state.test_sessions() as db:
        people = {
            role: User(email=f"team-{index}@example.in", full_name=f"Player {index}",
                       mobile=f"+91999900000{index}", password_hash="unused", role=role)
            for index, role in enumerate(UserRole)
        }
        db.add_all(people.values())
        await db.commit()

    def login(role):
        client.cookies.set(COOKIE_NAME, create_access_token(people[role]))
        return people[role].id

    login(UserRole.ADMIN)
    payload = {"title": "School trials", "sport": "Chess", "venue": "School hall",
               "event_date": str(today()), "categories": ["Rapid"], "age_groups": ["Under 14"]}
    game = await client.post(f"{URL}/events", json=payload)
    assert game.status_code == 201, game.text
    return login, f"{URL}/events/{game.json()['id']}"


async def test_pass_check_in_and_coach_privacy(client):
    login, event = await setup_event(client)
    athlete = login(UserRole.STUDENT)
    entry = {"athlete_id": athlete, "category": "Rapid", "age_group": "Under 14",
             "permission": True, "coach_consent": True}
    assert (await client.post(event + "/register", json=entry)).status_code == 409
    assert (await client.put(event + "?accepting=true")).status_code == 403
    login(UserRole.ADMIN)
    assert (await client.put(event + "?accepting=true")).status_code == 200
    login(UserRole.STUDENT)
    for body in (dict(entry, category="Unknown"), dict(entry, permission=False)):
        assert (await client.post(event + "/register", json=body)).status_code == 422
    registration = await client.post(event + "/register", json=entry)
    assert registration.status_code == 201, registration.text
    assert (await client.post(event + "/register", json=entry)).status_code == 409
    detail = f"{URL}/entries/{registration.json()['id']}"
    assert (await client.get(detail + "/pass")).content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in (await client.get(detail + "/pass?lang=hi")).content
    async with client._transport.app.state.test_sessions() as db:
        code = await db.scalar(select(SportsRegistration.code))
    assert code not in (await client.get(f"{URL}/entries")).text
    assert (await client.get(event + "/roster")).status_code == 403
    assert (await client.post(f"{URL}/check-in?confirm=true", json={"code": code})).status_code == 403
    coach = login(UserRole.COACH_ACADEMY)
    assert (await client.get(f"{URL}/entries")).json() == []
    login(UserRole.COORDINATOR)
    assert (await client.get(event + "/roster")).content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in (await client.get(event + "/roster?lang=mr")).content
    assert (await client.post(f"{URL}/check-in", json={"code": code})).json()["category"] == "Rapid"
    assert (await client.post(f"{URL}/check-in?confirm=true", json={"code": code})).status_code == 200
    assert (await client.post(f"{URL}/check-in?confirm=true", json={"code": code})).status_code == 409
    result = {"score": "4/5", "medal": "Silver", "talent": "Tactics", "coach_id": coach}
    assert (await client.put(detail + "/result", json=result)).status_code == 403
    login(UserRole.ADMIN)
    assert (await client.put(detail + "/result", json=dict(result, coach_id=athlete))).status_code == 422
    assert (await client.put(detail + "/result", json=result)).status_code == 200
    login(UserRole.COACH_ACADEMY)
    assert (await client.get(f"{URL}/entries")).json()[0]["score"] == "4/5"
    login(UserRole.ADMIN)
    assert (await client.patch(detail+"/result?withdrawn=true")).status_code==200
    login(UserRole.STUDENT)
    assert "score" not in (await client.get(f"{URL}/entries")).json()[0]
    login(UserRole.COACH_ACADEMY)
    assert (await client.get(f"{URL}/entries")).json()==[]
    login(UserRole.ADMIN)
    assert (await client.patch(detail+"/result?withdrawn=false")).status_code==200
    login(UserRole.COACH_ACADEMY)
    assert (await client.get(detail + "/pass")).status_code == 403
    assert (await client.put(detail + "/coach-consent?enabled=true")).status_code == 403
    login(UserRole.STUDENT)
    assert (await client.put(detail + "/coach-consent?enabled=false")).status_code == 200
    login(UserRole.COACH_ACADEMY)
    assert (await client.get(f"{URL}/entries")).json() == []
    client.cookies.clear()
    events = (await client.get(f"{URL}/events")).json()
    assert events[0]["is_open"] and code not in str(events)


async def test_school_needs_current_link_and_coach_requires_consent(client):
    login, event = await setup_event(client)
    await client.put(event + "?accepting=true")
    athlete = login(UserRole.STUDENT)
    school = login(UserRole.SCHOOL_ADMIN)
    entry = {"athlete_id": athlete, "category": "Rapid", "age_group": "Under 14", "permission": True}
    assert (await client.post(event + "/register", json=entry)).status_code == 403
    async with client._transport.app.state.test_sessions() as db:
        org = Organization(name="Test school", org_type=OrganizationType.SCHOOL,
                           admin_user_id=school, contact_email="staff@example.in", contact_mobile="+919876543210")
        db.add(org)
        await db.flush()
        db.add(StudentProfile(user_id=athlete, grade=Grade.GRADE_7, school_id=org.id,
                              interest_category="Chess"))
        await db.commit()
    assert (await client.get(f"{URL}/athletes")).json()[0]["id"] == athlete
    assert (await client.post(event + "/register", json=entry)).status_code == 201
    school_view = (await client.get(f"{URL}/entries")).json()[0]
    assert not {"score", "talent", "medal", "coach"}.intersection(school_view)
    detail = f"{URL}/entries/{school_view['id']}"
    assert (await client.get(detail + "/pass")).status_code == 200
    async with client._transport.app.state.test_sessions() as db:
        (await db.get(StudentProfile, athlete)).school_id = None
        (await db.scalar(select(SportsRegistration))).checked_in = True
        await db.commit()
    assert (await client.get(detail + "/pass")).status_code == 404
    coach = login(UserRole.COACH_ACADEMY)
    login(UserRole.ADMIN)
    assert (await client.put(detail + "/result", json={"score": "3", "coach_id": coach})).status_code == 422


async def test_minor_sharing_needs_separate_guardian_approval(client, monkeypatch):
    from unittest.mock import AsyncMock
    from app import access

    login, event = await setup_event(client)
    await client.put(event + "?accepting=true")
    school = login(UserRole.SCHOOL_ADMIN)
    athlete = login(UserRole.STUDENT)
    async with client._transport.app.state.test_sessions() as db:
        db.add(Organization(name="Test school", org_type=OrganizationType.SCHOOL,
                            admin_user_id=school, contact_email="staff@example.in", contact_mobile="+919876543210"))
        db.add(StudentProfile(user_id=athlete, grade=Grade.GRADE_7, guardian_email="parent@example.in",
                              interest_category="Chess"))
        await db.commit()
    mail = AsyncMock(return_value=True)
    monkeypatch.setattr(access, "VERIFY_EMAIL", True)
    monkeypatch.setattr(access, "send_email", mail)
    monkeypatch.setattr(access.secrets, "randbelow", lambda _: 131 + mail.await_count)
    base = "/api/v1/exams/school"
    link = f"{base}/{school}"
    marks = f"{base}/results?code={school}&enabled=true"
    first = {"X-Guardian-Code": "000131"}
    assert (await client.post(link)).status_code == 428
    assert (await client.post(link)).status_code == 428
    assert mail.await_count == 1 and mail.await_args.args[0] == "parent@example.in"
    assert "Test school" in mail.await_args.args[2]
    assert (await client.get(base)).json() is None
    assert (await client.post(link, headers=first)).status_code == 200
    assert (await client.put(marks, headers=first)).status_code == 403
    assert (await client.put(marks)).status_code == 428
    assert not (await client.get(base)).json()["share_results"]
    assert (await client.put(marks, headers={"X-Guardian-Code": "000132"})).status_code == 200
    assert (await client.post(base + "/0")).status_code == 200
    assert (await client.post(link, headers=first)).status_code == 403

    entry = {"athlete_id": athlete, "category": "Rapid", "age_group": "Under 14", "permission": True}
    assert (await client.post(event + "/register", json=dict(entry, coach_consent=True))).status_code == 428
    registration = await client.post(event + "/register", json=entry)
    assert registration.status_code == 201
    coach = f"{URL}/entries/{registration.json()['id']}/coach-consent?enabled="
    assert (await client.put(coach + "true")).status_code == 428
    assert (await client.put(coach + "true", headers={"X-Guardian-Code": "000133"})).status_code == 200
    assert (await client.put(coach + "false")).status_code == 200
    assert mail.await_count == 3
