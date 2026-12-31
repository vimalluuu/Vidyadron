async def test_school_kit_and_public_notice(client):
    for kit in ("poster", "registration", "brochure"):
        result = await client.get("/api/v1/kits/" + kit)
        assert result.content.startswith(b"%PDF")
        for lang in ("mr", "hi"):
            localized = await client.get(f"/api/v1/kits/{kit}?lang={lang}")
            assert b"NotoSansDevanagari" in localized.content
    assert (await client.get("/api/v1/kits/poster?lang=bad")).status_code == 422
    assert (await client.get("/api/v1/kits/students")).text.strip() == "email"
    assert (await client.get("/api/v1/kits/marks")).text.strip() == "email,score,wrong_count"
    assert (await client.get("/api/v1/notice")).json() == {}
    assert (await client.put("/api/v1/notice", json={})).status_code == 401


async def test_publications_require_admin_and_can_be_withdrawn(client, monkeypatch, tmp_path):
    from io import BytesIO
    from PIL import Image
    from app.models import User, UserRole

    monkeypatch.setattr("app.publications.LOCAL", tmp_path / "assets")
    monkeypatch.setattr("app.publications.storage_ready", lambda: False)
    base = "/api/v1/publications"
    assert (await client.get(base)).json() == []
    assert (await client.get(base + "/manage")).status_code == 401
    assert (await client.get(base+"?lang=bad")).status_code == 422
    account = await client.post("/api/v1/auth/register/student", json={
        "email": "editor@example.in", "mobile": "9876543210", "full_name": "Editor",
        "password": "Example123", "grade": "12", "date_of_birth": "2000-01-01", "interest_category": "English",
    })
    data = dict(kind="gallery", title="Sports camp", authorised="on")
    assert (await client.post(base, data=data)).status_code == 403
    async with client._transport.app.state.test_sessions() as db:
        editor = await db.get(User, account.json()["id"])
        editor.role = UserRole.ADMIN
        await db.commit()
    notice = dict(text="नवीन सूचना", label="परीक्षा", href="/exams")
    assert (await client.put("/api/v1/notice?lang=mr", json=notice)).status_code == 200
    assert (await client.get("/api/v1/notice?lang=mr")).json()["text"] == notice["text"]
    assert (await client.get("/api/v1/notice")).json() == {}
    assert (await client.delete("/api/v1/notice?lang=mr")).status_code==204
    assert (await client.get("/api/v1/notice?lang=mr")).json()=={}
    regional = dict(kind="announcement", title="हिन्दी सूचना", language="hi", authorised="on")
    assert (await client.post(base, data=regional)).status_code == 201
    assert (await client.get(base+"?lang=hi")).json()[0]["title"] == regional["title"]
    assert (await client.get(base+"?lang=mr")).json() == []
    assert (await client.post(base, data=data, files={"file": ("bad.jpg", b"not a photo")})).status_code == 422
    assert (await client.post(base, data=data | dict(kind="programme", description="Reading club", authorised="false"))).status_code == 422
    px = BytesIO()
    Image.new("RGB", (4, 4)).save(px, format="PNG")
    item = await client.post(base, data=dict(data, language=""), files={"file": ("../test.png", px.getvalue())})
    assert item.status_code == 201, item.text
    link = base + "/" + str(item.json()["id"])
    assert (await client.get(link + "/file")).headers["content-type"] == "image/webp"
    assert (await client.put(link + "?published=false")).status_code == 200
    assert (await client.get(link + "/file")).status_code == 404
    assert (await client.get(base)).json() == []
    assert not (await client.get(base + "/manage")).json()[0]["published"]
    pdf = await client.get("/api/v1/kits/poster")
    bulletin = dict(kind="state_exam", title="Class test", description="Sample notice", authorised="on",
                    grades=["4", "7"], category="0", state="Maharashtra")
    upload = {"file": ("notice.pdf", pdf.content)}
    assert (await client.post(base, data=dict(bulletin, state="unknown"), files=upload)).status_code == 422
    assert (await client.post(base, data=bulletin, files=upload)).status_code == 201
    assert (await client.get(base)).json()[0]["exam_info"] == {
        "state": "Maharashtra", "category": 0, "levels": ["4", "7"]}
    item = await client.post(base, data=data | dict(kind="poster"), files={"file": ("notice.pdf", pdf.content)})
    assert item.status_code == 201
    link = base + "/" + str(item.json()["id"])
    client.cookies.clear()
    assert (await client.get(link + "/file")).content == pdf.content
    assert "asset" not in (await client.get(base)).text


def test_devanagari_names_on_documents():
    from io import BytesIO
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase.pdfmetrics import getFont
    from app.pdf import draw_text

    buf = BytesIO()
    page = Canvas(buf)
    sample = "Class 8 - प्रज्ञा श्रीकांत देशमुख"
    assert all(ord(ch) in getFont("NotoDevanagari").face.charToGlyph for ch in sample)
    draw_text(page, sample, 10, 20, 400)
    page.save()
    assert b"NotoSansDevanagari" in buf.getvalue()
