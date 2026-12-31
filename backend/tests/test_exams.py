from datetime import datetime, timedelta, timezone

from app.models import AttemptStatus, ExamAttempt, User, UserRole


def student_payload():
    return {
        "email": "student@example.in",
        "mobile": "9876543210",
        "full_name": "Aarav Student",
        "password": "StrongPass123",
        "grade": "8",
        "date_of_birth": "2000-01-01",
        "interest_category": "Mathematics",
    }


async def admin_login(client):
    response = await client.post("/api/v1/auth/register/student", json=student_payload())
    assert response.status_code == 201
    async with client._transport.app.state.test_sessions() as db:
        user = await db.get(User, response.json()["id"])
        user.role = UserRole.ADMIN
        await db.commit()
    return response.json()["id"]


def exam_payload(*, mode="ONLINE", proctoring=False, question_count=5, marks=1):
    return {
        "title": f"{mode.title()} Demo Exam",
        "subject": "Mathematics",
        "grade": "8",
        "mode": mode,
        "duration_mins": 30,
        "total_marks": marks * question_count,
        "negative_marking": 0.5,
        "proctoring_enabled": proctoring,
        "is_published": True,
        "questions": [
            {
                "section": "Section A" if index < 3 else "Section B",
                "prompt": f"Question {index + 1}",
                "options": ["A", "B", "C", "D"],
                "correct_index": 1,
                "marks": marks,
            }
            for index in range(question_count)
        ],
    }


async def create_exam(client, **options):
    response = await client.post("/api/v1/exams", json=exam_payload(**options))
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def learner(client):
    response = await client.post("/api/v1/auth/register/student", json=student_payload() | {
        "email":"learner@example.in", "mobile":"9354321111"})
    assert response.status_code == 201
    return response.json()["id"]


async def test_attempt_expiry_is_server_authoritative_and_auto_submits(client):
    await admin_login(client)
    exam_id = await create_exam(client)
    await learner(client)
    attempt_id = (await client.post(f"/api/v1/exams/{exam_id}/start")).json()["id"]
    active = (await client.get(f"/api/v1/exams/attempts/{attempt_id}")).json()
    deadline = datetime.fromisoformat(active["server_expires_at"])
    assert deadline.utcoffset() == timedelta(0)
    assert deadline > datetime.fromisoformat(active["server_now"])
    async with client._transport.app.state.test_sessions() as db:
        attempt = await db.get(ExamAttempt, attempt_id)
        attempt.server_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()
    response = await client.post(f"/api/v1/exams/attempts/{attempt_id}/submit")
    assert response.status_code == 200
    assert response.json()["status"] == "AUTO_SUBMITTED"
    assert response.json()["score"] == 0


async def test_single_active_attempt_lock_blocks_second_start(client):
    await admin_login(client)
    exam_id = await create_exam(client)
    user_id = await learner(client)
    first = await client.post(f"/api/v1/exams/{exam_id}/start")
    async with client._transport.app.state.test_sessions() as db:
        attempt = await db.get(ExamAttempt, first.json()["id"])
        attempt.status = AttemptStatus.SUBMITTED
        attempt.submitted_at = datetime.now(timezone.utc)
        await db.commit()
    second = await client.post(f"/api/v1/exams/{exam_id}/start")
    assert first.status_code == 201
    assert second.status_code == 409
    assert f"exam:{exam_id}:user:{user_id}:active" in client._transport.app.state.test_redis.data


async def test_third_proctoring_strike_auto_submits(client):
    await admin_login(client)
    exam_id = await create_exam(client, proctoring=True)
    await learner(client)
    attempt_id = (await client.post(f"/api/v1/exams/{exam_id}/start")).json()["id"]
    questions = (await client.get(f"/api/v1/exams/attempts/{attempt_id}")).json()["questions"]
    await client.post(
        f"/api/v1/exams/attempts/{attempt_id}/autosave",
        json={"answers": [{"question_id": questions[0]["id"], "selected_index": 1}]},
    )
    for event_type in ("TAB_SWITCH", "TAB_SWITCH", "FULLSCREEN_EXIT"):
        response = await client.post(
            f"/api/v1/exams/attempts/{attempt_id}/proctor-event",
            json={"event_type": event_type},
        )
    assert response.json()["strike_count"] == 3
    assert response.json()["auto_submitted"] is True
    assert response.json()["result"]["status"] == "AUTO_SUBMITTED"
    assert response.json()["result"]["score"] == 1


async def test_negative_marking_and_section_breakdown(client):
    await admin_login(client)
    exam_id = await create_exam(client, question_count=2, marks=2)
    await learner(client)
    attempt_id = (await client.post(f"/api/v1/exams/{exam_id}/start")).json()["id"]
    questions = (await client.get(f"/api/v1/exams/attempts/{attempt_id}")).json()["questions"]
    response = await client.post(
        f"/api/v1/exams/attempts/{attempt_id}/submit",
        json={
            "answers": [
                {"question_id": questions[0]["id"], "selected_index": 1},
                {"question_id": questions[1]["id"], "selected_index": 0},
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["score"] == 1.5
    assert response.json()["wrong_count"] == 1
    assert len(response.json()["section_breakdown"]) == 1


async def test_rankings_use_score_wrong_count_and_submission_time(client):
    await admin_login(client)
    exam_id = await create_exam(client)
    async with client._transport.app.state.test_sessions() as db:
        students = [
            User(
                email=f"rank-{index}@example.in",
                mobile=f"+9198765432{index:02}",
                full_name=f"Rank Student {index}",
                password_hash="not-used",
                role=UserRole.STUDENT,
            )
            for index in range(3)
        ]
        db.add_all(students)
        await db.flush()
        from app.exam_registrations import ExamRegistration
        db.add_all(ExamRegistration(exam_id=exam_id, user_id=u.id) for u in students)
        now = datetime.now(timezone.utc)
        db.add_all(
            [
                ExamAttempt(
                    exam_id=exam_id, user_id=students[0].id,
                    status=AttemptStatus.SUBMITTED, started_at=now,
                    server_expires_at=now, submitted_at=now + timedelta(minutes=2),
                    score=8, wrong_count=2,
                ),
                ExamAttempt(
                    exam_id=exam_id, user_id=students[1].id,
                    status=AttemptStatus.SUBMITTED, started_at=now,
                    server_expires_at=now, submitted_at=now + timedelta(minutes=3),
                    score=8, wrong_count=1,
                ),
                ExamAttempt(
                    exam_id=exam_id, user_id=students[2].id,
                    status=AttemptStatus.AUTO_SUBMITTED, started_at=now,
                    server_expires_at=now, submitted_at=now + timedelta(minutes=1),
                    score=8, wrong_count=1,
                ),
            ]
        )
        await db.commit()
    response = await client.get(f"/api/v1/exams/{exam_id}/rankings")
    assert response.status_code == 200
    assert [row["full_name"] for row in response.json()] == [
        "Rank Student 2", "Rank Student 1", "Rank Student 0"
    ]
    assert [row["rank"] for row in response.json()] == [1, 2, 3]


async def test_offline_csv_import_appears_in_rankings_and_updates(client):
    await admin_login(client)
    exam_id = await create_exam(client, mode="OFFLINE")
    async with client._transport.app.state.test_sessions() as db:
        db.add(
            User(
                email="offline@example.in",
                mobile="+919876543299",
                full_name="Offline Student",
                password_hash="not-used",
                role=UserRole.STUDENT,
            )
        )
        await db.commit()
    roster = {"file": ("roster.csv", "email\noffline@example.in\n", "text/csv")}
    assert (await client.post(f"/api/v1/exams/{exam_id}/register", files=roster)).status_code == 200
    content = "email,score,wrong_count\noffline@example.in,4,1\n"
    response = await client.post(
        f"/api/v1/exams/{exam_id}/offline-marks",
        files={"file": ("marks.csv", content, "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"imported": 1, "updated": 0}
    assert (await client.get(f"/api/v1/exams/{exam_id}/rankings")).json()[0]["score"] == 4
    update = await client.post(
        f"/api/v1/exams/{exam_id}/offline-marks",
        files={"file": ("marks.csv", "email,score,wrong_count\noffline@example.in,5,0\n", "text/csv")},
    )
    assert update.json() == {"imported": 0, "updated": 1}
    assert len((await client.get(f"/api/v1/exams/{exam_id}/rankings")).json()) == 1


async def test_school_upload_requires_link_and_admin_controls_results(client):
    await admin_login(client)
    admin_cookie = client.cookies["access_token"]
    exam_id = await create_exam(client, mode="OFFLINE")
    base = f"/api/v1/exams/{exam_id}"
    school = await client.post("/api/v1/auth/register/school", json={
        "email": "school@example.in", "mobile": "9654321123", "password": "Teacher123",
        "full_name": "School Admin", "organization_name": "Bright School",
        "contact_email": "school@example.in", "contact_mobile": "9654321123", "grade_scope": ["8"],
    })
    school_cookie = client.cookies["access_token"]
    code = school.json()["id"]
    student = student_payload() | {"email": "pupil@example.in", "mobile": "9987654321", "state": "Maharashtra"}
    assert (await client.post("/api/v1/auth/register/student", json=student)).status_code == 201
    student_cookie = client.cookies["access_token"]

    def switch(cookie):
        client.cookies.clear()
        client.cookies.set("access_token", cookie)

    roster = {"file": ("roster.csv", "email\npupil@example.in\n", "text/csv")}
    marks = {"file": ("marks.csv", "email,score,wrong_count\npupil@example.in,5,0\n", "text/csv")}
    switch(school_cookie)
    assert (await client.post(base + "/register", files=roster)).status_code == 422
    switch(student_cookie)
    assert (await client.get(f"/api/v1/exams/school?code={code}")).json()["name"] == "Bright School"
    assert (await client.post(f"/api/v1/exams/school/{code}")).status_code == 200
    assert (await client.post(base + "/register", files=roster)).status_code == 403
    switch(school_cookie)
    assert (await client.post(base + "/register", files=roster)).json()["added"] == 1
    assert (await client.post(base + "/register", files=roster)).json()["added"] == 0
    assert (await client.get(base + "/admit-cards")).content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in (await client.get(base + "/admit-cards?lang=hi")).content
    assert (await client.post(base + "/offline-marks", files=marks)).status_code == 403
    switch(admin_cookie)
    assert (await client.post(base + "/offline-marks", files=marks)).status_code == 200
    ranking = (await client.get(base + "/rankings")).json()[0]
    nomination = f"{base}/scholars/{ranking['user_id']}?nominated=true"
    assert (await client.put(nomination)).status_code == 200
    switch(student_cookie)
    assert (await client.put(nomination)).status_code == 403
    listing = (await client.get("/api/v1/exams")).json()[0]
    assert listing["roll"].startswith("VD-")
    assert listing["my_attempt"]["rank"] == 1
    assert listing["my_attempt"]["school_rank"] == listing["my_attempt"]["state_rank"] == 1
    assert listing["my_attempt"]["nominated"]
    switch(school_cookie)
    assert (await client.get(base + "/rankings")).json() == []
    switch(student_cookie)
    assert (await client.put(f"/api/v1/exams/school/results?code={code}&enabled=true")).status_code == 200
    switch(school_cookie)
    shared = (await client.get(base + "/rankings")).json()
    assert shared == [dict(roll=listing["roll"], full_name=student["full_name"], school_rank=1, score=5)]
    switch(student_cookie)
    attempt_id = listing["my_attempt"]["id"]
    certificate = f"/api/v1/exams/attempts/{attempt_id}/certificate"
    pdf = await client.get(certificate)
    assert pdf.content.startswith(b"%PDF") and b"/verify#" in pdf.content
    code = pdf.content.split(b"/verify#")[1].split(b")")[0].decode("ascii")
    marathi = (await client.get(certificate + "?lang=mr")).content
    assert b"NotoSansDevanagari" in marathi and f"/verify?lang=mr#{code}".encode() in marathi
    assert (await client.post("/api/v1/exams/school/0")).status_code == 200
    switch(school_cookie)
    assert (await client.get(base + "/admit-cards")).status_code == 404
    assert (await client.get(certificate)).status_code == 403
    assert (await client.get(base + "/rankings")).json() == []
    client.cookies.clear()
    verified = await client.get(f"/api/v1/exams/verify/{code}")
    assert verified.json()["initials"] == "A. S."
    assert "Aarav" not in verified.text and "score" not in verified.text
    assert (await client.get(f"/api/v1/exams/verify/{code}0")).status_code == 404


async def test_drafts_and_retake_keep_single_rank(client):
    await admin_login(client)
    draft = exam_payload() | {"is_published": False}
    exam_id = (await client.post("/api/v1/exams", json=draft)).json()["id"]
    assert (await client.post(f"/api/v1/exams/{exam_id}/start")).status_code == 403
    assert (await client.post(f"/api/v1/exams/{exam_id}/publish?revision=0")).status_code == 200
    student = student_payload() | {"email": "other@example.in", "mobile": "9987654321"}
    await client.post("/api/v1/auth/register/student", json=student)
    for _ in range(2):
        attempt = (await client.post(f"/api/v1/exams/{exam_id}/start")).json()["id"]
        url = f"/api/v1/exams/attempts/{attempt}"
        assert (await client.get(url + "/certificate")).status_code == 409
        assert (await client.post(url + "/submit")).status_code == 200
    assert len((await client.get("/api/v1/exams")).json()[0]["history"]) == 2
    assert len((await client.get(f"/api/v1/exams/{exam_id}/rankings")).json()) == 1

async def test_question_import_draft_lock_and_solution_review(client):
    await admin_login(client)
    base = "/api/v1/exams"
    header = "section,prompt,a,b,c,d,correct,marks,source,explanation\n"
    line = "Maths,3 times 4?,7,12,16,1,B,1,Original,Add 4 three times.\n"
    async def upload(text):
        return await client.post(base + "/questions/import", files={"file": ("q.csv", header + text)})
    assert (await upload(line.replace(",B,", ",E,"))).status_code == 422
    bank = (await upload(line)).json()
    assert bank[0]["correct_index"] == 1
    draft = exam_payload(question_count=1) | {"is_published": False}
    exam = base + "/" + str((await client.post(base, json=draft)).json()["id"])
    draft.update(questions=bank, show_solutions=True, schedule="School hall")
    assert (await client.put(exam + "/draft?revision=0", json=draft)).status_code == 200
    assert (await client.get(exam + "/questions")).json() == bank
    assert (await client.post(exam + "/publish?revision=1")).status_code == 200
    assert (await client.put(exam + "/draft?revision=0", json=draft)).status_code == 409
    student = student_payload() | {"email": "learner@example.in", "mobile": "9654321111"}
    await client.post("/api/v1/auth/register/student", json=student)
    assert (await client.get(exam + "/questions")).status_code == 403
    attempt = base + "/attempts/" + str((await client.post(exam + "/start")).json()["id"])
    active = await client.get(attempt)
    assert "correct_index" not in active.text and "explanation" not in active.text
    assert (await client.post(attempt + "/submit")).status_code == 200
    solutions = (await client.get(attempt)).json()["result"]["solutions"]
    assert solutions[0]["explanation"] == "Add 4 three times." and solutions[0]["selected_index"] is None


async def test_excel_marks_are_atomic_and_reject_formulas(client, monkeypatch):
    from io import BytesIO
    from openpyxl import Workbook
    from app import access
    await admin_login(client)
    exam = "/api/v1/exams/" + str(await create_exam(client, mode="OFFLINE"))
    admin_cookie = client.cookies["access_token"]
    student = student_payload() | {"email": "excel@example.in", "mobile": "9654321111"}
    await client.post("/api/v1/auth/register/student", json=student)
    assert (await client.post(exam + "/register")).status_code == 200

    async def fake_email(recipient, subject, text):
        assert recipient == student["email"] and "/dashboard#exam-" in text
        return True

    monkeypatch.setattr(access, "send_email", fake_email)
    assert (await client.post(exam + "/email-admit")).status_code == 200
    assert (await client.post(exam + "/email-admit")).status_code == 429
    client.cookies.clear()
    client.cookies.set("access_token", admin_cookie)

    async def upload(*records):
        book = Workbook()
        book.active.append(["email", "score", "wrong_count"])
        for record in records:
            book.active.append(record)
        output = BytesIO()
        book.save(output)
        return await client.post(exam + "/offline-marks", files={"file": ("marks.xlsx", output.getvalue())})

    row = [student["email"], 4.5, 1]
    assert (await upload(row, row)).status_code == 422
    assert (await upload([student["email"], "=1+2", 0])).status_code == 422
    assert (await client.get(exam + "/rankings")).json() == []
    assert (await upload(row)).json() == {"imported": 1, "updated": 0}
    assert (await client.get(exam + "/rankings")).json()[0]["score"] == 4.5


async def test_closed_browser_keeps_answers_after_cache_expiry(client):
    await admin_login(client)
    exam = await create_exam(client)
    await client.post("/api/v1/auth/register/student", json=student_payload() | {
        "email": "away@example.in", "mobile": "9123456789"})
    base = "/api/v1/exams"
    attempt = (await client.post(f"{base}/{exam}/start")).json()["id"]
    path = f"{base}/attempts/{attempt}"
    q = (await client.get(path)).json()["questions"][0]
    data = {"answers": [{"question_id": q["id"], "selected_index": 1}]}
    assert (await client.post(path + "/autosave", json=data)).status_code == 200
    state = client._transport.app.state
    state.test_redis.data.clear()
    assert (await client.get(path)).json()["questions"][0]["selected_index"] == 1
    async with state.test_sessions() as db:
        row = await db.get(ExamAttempt, attempt)
        row.server_expires_at = datetime.now(timezone.utc) - timedelta(days=2)
        await db.commit()
    paper = (await client.get(base)).json()[0]
    assert paper["active_id"] is None
    assert paper["my_attempt"]["score"] == 1 and paper["my_attempt"]["status"] == "AUTO_SUBMITTED"
    assert (await client.get(path)).json()["result"]["solutions"] == []
    assert any(key.startswith("vidyadron:rank:") for key in state.test_redis.data)
