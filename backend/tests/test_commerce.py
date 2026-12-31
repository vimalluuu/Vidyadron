import hmac
import json
from unittest.mock import AsyncMock, Mock

import pytest

from app import commerce
from app.models import Exam, ExamMode, Grade, Organization, OrganizationType, User, UserRole
from app.security import COOKIE_NAME, create_access_token
from app.sports import SportsEvent, today

STORE = "/api/v1/commerce"


@pytest.fixture
async def shop(client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_local")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "key")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "local")
    monkeypatch.setattr(commerce, "MODE", "test")
    monkeypatch.setattr(commerce, "send_email", AsyncMock())
    monkeypatch.setattr(commerce.razorpay.Order, "create", Mock(side_effect=lambda data, **kw: {
        "id": "order_" + data["receipt"], **data,
    }))
    async with client._transport.app.state.test_sessions() as db:
        users = [
            User(email=f"{i}@example.in", full_name=f"User {i}", mobile=str(9000000000 + i),
                 role=role, password_hash="unused")
            for i, role in enumerate((UserRole.ADMIN, UserRole.STUDENT, UserRole.SCHOOL_ADMIN, UserRole.STUDENT))
        ]
        db.add_all(users)
        await db.flush()
        db.add(Organization(name="School", org_type=OrganizationType.SCHOOL, admin_user_id=users[2].id,
                            contact_email=users[2].email, contact_mobile=users[2].mobile))
        for i in (1, 2):
            db.add(Exam(title=f"Test {i}", subject="English", mode=ExamMode.ONLINE, grade=Grade.GRADE_7,
                        duration_mins=10, total_marks=50, is_published=False))
        db.add(SportsEvent(sport="Chess", title="Trial", event_date=today(), venue="Court", categories=["A"],
                           age_groups=["U12"], accepting=False))
        await db.commit()

    def login(index):
        client.cookies.clear()
        client.cookies.set(COOKIE_NAME, create_access_token(users[index]))

    login(0)
    return login


async def capture(client, order_id, amount, secret="local", payment_id="pay_1"):
    entity = {"id": payment_id, "order_id": order_id, "amount": amount, "status": "captured", "currency": "INR"}
    raw = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": entity}}}).encode()
    signature = hmac.new(secret.encode(), raw, "sha256").hexdigest()
    return await client.post(f"{STORE}/webhook", content=raw, headers={"X-Razorpay-Signature": signature})


async def test_paid_pack_requires_exact_signed_capture_and_separate_school_licence(client, shop, monkeypatch):
    assert len((await client.get(f"{STORE}/resources")).json()["exams"]) == 2
    pack = dict(kind="mock_test_pack", title="Two tests", exam_ids=[1, 2], amount_paise=1200, school_amount_paise=4500)
    assert (await client.post(f"{STORE}/products", json=pack)).status_code == 201
    assert (await client.post(f"{STORE}/products", json=pack)).status_code == 409
    assert (await client.get(f"{STORE}/products")).json() == []
    for exam_id in (1, 2):
        assert (await client.post(f"/api/v1/exams/{exam_id}/publish?revision=0")).status_code == 200
    shop(1)
    assert (await client.post(f"{STORE}/products", json=pack)).status_code == 403
    assert (await client.post("/api/v1/exams/1/start")).status_code == 402
    order = (await client.post(f"{STORE}/orders/1", json={"amount": 1})).json()
    assert order["amount"] == 1200
    assert (await client.post(f"{STORE}/orders/1")).json() == order
    assert (await capture(client, order["order_id"], 1200, "invalid")).status_code == 400
    assert (await capture(client, order["order_id"], 1199)).status_code == 400
    assert (await client.get(f"{STORE}/purchases")).json() == []
    for _ in range(2):
        assert (await capture(client, order["order_id"], 1200)).status_code == 204
    assert commerce.send_email.await_count == 1
    receipt = STORE + "/products/1/receipt"
    ledger = STORE + "/ledger?year=" + str(today().year)
    assert (await client.get(receipt)).content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in (await client.get(receipt+"?lang=mr")).content
    assert (await client.get(ledger)).status_code == 403
    shop(3)
    assert (await client.get(receipt)).status_code == 404
    shop(0)
    assert (await client.delete(STORE+"/products/1")).status_code == 409
    assert (await client.put(STORE+"/products/1",json={"title":"Repriced","amount_paise":500})).status_code == 409
    assert (await client.post("/api/v1/exams/1/archive?revision=1")).status_code == 409
    assert (await client.put(STORE+"/products/1?archived=true")).status_code == 200
    assert (await client.get(STORE+"/products")).json() == []
    assert (await client.put(STORE+"/products/1?archived=false")).status_code == 200
    report = (await client.get(ledger)).text
    assert "pay_1" in report and "12.00" in report and "@example" not in report
    shop(1)
    assert len((await client.get(f"{STORE}/purchases")).json()) == 1
    assert (await client.post(f"{STORE}/orders/1")).status_code == 409
    assert (await client.post("/api/v1/exams/2/start")).status_code == 201
    shop(2)
    school = (await client.post(f"{STORE}/orders/1")).json()
    assert school["amount"] == 4500
    assert (await capture(client, school["order_id"], 4500)).status_code == 409
    assert (await capture(client, school["order_id"], 4500, payment_id="pay_2")).status_code == 204
    assert (await client.get(f"{STORE}/purchases")).json()[0]["school_license"]
    monkeypatch.setattr(commerce, "MODE", "live")
    assert (await client.get(f"{STORE}/purchases")).json() == []
    assert (await client.post(f"{STORE}/orders/1")).status_code == 503


async def test_sports_checkout_requires_open_event_and_configured_provider(client, shop, monkeypatch):
    product = dict(kind="sports_event_entry", title="Chess trial", event_id=1, amount_paise=2000)
    assert (await client.post(f"{STORE}/products", json=product)).status_code == 201
    shop(1)
    assert (await client.post(f"{STORE}/orders/1")).status_code == 409
    async with client._transport.app.state.test_sessions() as db:
        event = await db.get(SportsEvent, 1)
        event.accepting = True
        await db.commit()
    monkeypatch.delenv("RAZORPAY_WEBHOOK_SECRET")
    assert (await client.post(f"{STORE}/orders/1")).status_code == 503
    assert not (await client.get(f"{STORE}/products")).json()[0]["checkout"]
    assert not commerce.razorpay.Order.create.called


async def test_school_trial_licence_only_covers_connected_athletes(client, shop):
    from app.models import StudentProfile
    product = dict(kind="sports_event_entry", title="Chess", event_id=1, amount_paise=2000,
                   school_amount_paise=7500)
    assert (await client.post(STORE + "/products", json=product)).status_code == 201
    event = "/api/v1/sports/events/1"
    assert (await client.put(event + "?accepting=true")).status_code == 200
    async with client._transport.app.state.test_sessions() as db:
        db.add(StudentProfile(user_id=2, school_id=1, grade=Grade.GRADE_7, interest_category="Chess"))
        await db.commit()
    shop(2)
    entry = dict(athlete_id=2, permission=True, category="A", age_group="U12")
    assert (await client.post(event + "/register", json=entry)).status_code == 402
    order = (await client.post(STORE + "/orders/1")).json()
    assert order["amount"] == 7500
    assert (await capture(client, order["order_id"], 7500)).status_code == 204
    assert (await client.post(event + "/register", json=dict(entry, athlete_id=4))).status_code == 403
    assert (await client.post(event + "/register", json=dict(entry, coach_consent=True))).status_code == 403
    assert (await client.post(event + "/register", json=entry)).status_code == 201
    shop(1)
    assert (await client.post(STORE + "/orders/1")).status_code == 409
    assert (await client.get("/api/v1/sports/entries/1/pass")).content.startswith(b"%PDF")


async def test_pdf_key_is_private_and_download_is_owner_only(client, shop, monkeypatch):
    storage = Mock()
    storage.head_object.return_value = {"ContentType": "application/pdf", "ContentLength": 300}
    storage.generate_presigned_url.return_value = "https://example.test/signed"
    monkeypatch.setattr("app.storage.boto3.client", lambda *args, **kwargs: storage)
    for name in ("R2_BUCKET_NAME", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "local")
    monkeypatch.setenv("R2_ENDPOINT_URL", "https://example.test")
    product = dict(kind="pyq_pdf", title="Question paper", amount_paise=1500, pdf_key="pyq/../private.pdf")
    assert (await client.post(f"{STORE}/products", json=product)).status_code == 422
    product["pdf_key"] = "pyq/english.pdf"
    assert (await client.post(f"{STORE}/products", json=product)).status_code == 201
    shop(1)
    assert "pyq/english.pdf" not in (await client.get(f"{STORE}/products")).text
    url = f"{STORE}/products/1/download"
    assert (await client.get(url)).status_code == 404
    order = (await client.post(f"{STORE}/orders/1")).json()
    assert (await capture(client, order["order_id"], 1500)).status_code == 204
    assert (await client.get(url)).headers["location"] == "https://example.test/signed"
    storage.generate_presigned_url.assert_called_with(
        "get_object", Params={"Bucket": "local", "Key": "pyq/english.pdf"}, ExpiresIn=300,
    )
    shop(3)
    assert (await client.get(url)).status_code == 404
