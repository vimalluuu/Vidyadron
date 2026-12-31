from datetime import timedelta

from app.models import User, UserRole, StudentProfile, Grade, Organization, OrganizationType
from app.dependencies import get_current_user
from app.sports import today
from test_exams import exam_payload

BASE = "/api/v1"
EXAMS = BASE + "/exams"
SPORT = BASE + "/sports/events"
SHOP = BASE + "/commerce"
CMS = BASE + "/publications"
RULES = dict(programme="Science scholars", seats=1, minimum=50, accuracy=50, rank_limit=3,
             papers=1, grades=["8"], review=True)


async def actors(client):
    app = client._transport.app
    async with app.state.test_sessions() as db:
        users = [User(email=f"fixture{i}@example.org", mobile=str(9000000000+i), full_name="Fixture "+str(i),
                      password_hash="unused", role=role)
                 for i,role in enumerate([UserRole.ADMIN, UserRole.STUDENT, UserRole.STUDENT, UserRole.STUDENT,
                                          UserRole.SCHOOL_ADMIN, UserRole.COORDINATOR, UserRole.COACH_ACADEMY])]
        db.add_all(users)
        await db.flush()
        db.add(Organization(name="Example", org_type=OrganizationType.SCHOOL, admin_user_id=users[4].id,
                            contact_email=users[4].email, contact_mobile=users[4].mobile))
        await db.flush()
        for i in range(1,4):
            db.add(StudentProfile(user_id=users[i].id, grade=Grade.GRADE_8 if i<3 else Grade.GRADE_7,
                                  school_id=1 if i<3 else None, state="Maharashtra", interest_category="Maths"))
        await db.commit()

    def switch(index):
        client.cookies.clear()
        app.dependency_overrides[get_current_user] = lambda: users[index]
        return users[index]
    switch(0)
    return switch


async def test_student_board_rules_and_approval(client):
    switch = await actors(client)
    exam = EXAMS + "/1"
    paper = exam_payload(question_count=2)
    assert (await client.post(EXAMS, json=paper)).status_code == 201
    assert (await client.post(exam+"/start")).status_code == 403
    assert (await client.put(exam+"/selection?revision=0", json=RULES)).status_code == 200
    for i, choices in [(1,[1,0]),(2,[1,1]),(3,[1,1]),(1,[1,1])]:
        switch(i)
        attempt = (await client.post(exam+"/start")).json()["id"]
        path = EXAMS+f"/attempts/{attempt}"
        data = {"answers":[{"question_id":j+1,"selected_index":v} for j,v in enumerate(choices)]}
        assert (await client.post(path+"/submit",json=data)).status_code == 200
    board = (await client.get(exam+"/leaderboard")).json()
    assert board["rank"] == 3 and board["previous"] == 3
    assert board["personal"]["decision"] == "Waitlisted"
    assert board["personal"]["accuracy"] == 100 and board["personal"]["papers"] == 1
    for row in board["rows"]:
        assert set(row) == {"rank","score","mine"}
    for scope,total in [("school",2),("grade",2),("state",3)]:
        response = await client.get(exam+f"/leaderboard?scope={scope}&period=week")
        assert response.json()["total"] == total
    switch(3)
    assert (await client.get(exam+"/leaderboard")).json()["personal"]["missing"] == ["Eligible classes"]
    winner = switch(2)
    assert (await client.get(exam+"/leaderboard?period=month")).json()["personal"]["decision"]=="Shortlisted"
    switch(0)
    rows = (await client.get(exam+"/rankings")).json()
    assert len(rows)==3 and rows[0]["user_id"]==winner.id
    assert (await client.put(exam+"/selection?revision=1",json=RULES|{"review":False})).status_code==200
    assert (await client.get(exam+"/rankings")).json()[0]["decision"]=="Selected"
    approve = exam+"/selection/approve?revision=2"
    assert (await client.post(approve, json=[100])).status_code==409
    assert (await client.post(approve, json=[winner.id])).status_code==200
    assert (await client.put(exam+"/selection?revision=3",json=RULES)).status_code==409
    assert (await client.post(exam+"/archive?revision=3")).status_code==200
    assert (await client.delete(exam+"?revision=4")).status_code==409
    switch(2)
    assert (await client.post(exam+"/start")).status_code==404
    board = (await client.get(exam+"/leaderboard")).json()
    assert board["rules"]["final"] and "approved" not in board["rules"]
    assert board["personal"]["decision"]=="Selected"
    assert (await client.get(EXAMS)).json()[0]["archived"]
    switch(0)
    assert (await client.post(exam+"/publish?revision=4")).status_code==200


async def test_draft_safety_store_and_offline_registration(client):
    switch = await actors(client)
    paper = exam_payload(mode="OFFLINE",question_count=1)|{"is_published":False}
    assert (await client.post(EXAMS,json=paper)).status_code==201
    exam = EXAMS+"/1"
    path = exam+"/draft?revision=0"
    assert (await client.put(path,json=paper|{"questions":[]})).status_code==409
    assert (await client.put(path,json=paper|{"subject":"New"})).status_code==200
    assert (await client.put(path,json=paper)).status_code==409
    assert (await client.post(exam+"/publish?revision=0")).status_code==409
    assert len((await client.get(exam+"/questions")).json())==1
    price = dict(title="Paid",amount_paise=500)
    item = SHOP+"/products/1"
    assert (await client.post(SHOP+"/products",json=price|dict(kind="exam_entry",exam_ids=[1]))).status_code==201
    assert (await client.delete(exam+"?revision=1")).status_code==409
    assert (await client.get(SHOP+"/inventory")).json()[0]["ready"] is False
    assert (await client.put(item,json=price|{"amount_paise":600})).status_code==200
    assert (await client.post(exam+"/publish?revision=1")).status_code==200
    assert (await client.get(SHOP+"/products")).json()[0]["amount_paise"]==600
    assert (await client.put(item+"?archived=true")).status_code==200
    assert (await client.get(SHOP+"/products")).json()==[]
    marks = {"file":("m.csv","email,score,wrong_count\nfixture1@example.org,1,0\n")}
    assert (await client.post(exam+"/offline-marks",files=marks)).status_code==422
    switch(1)
    assert (await client.post(exam+"/register")).status_code==402
    switch(0)
    assert (await client.delete(item)).status_code==200
    assert (await client.post(EXAMS,json=paper)).status_code==201
    assert (await client.delete(EXAMS+"/2?revision=0")).status_code==204
    assert (await client.get(EXAMS+"/2/questions")).json()==[]


async def test_event_and_resource_revisions(client):
    await actors(client)
    data = dict(title="Match",sport="Chess",venue="Hall",event_date=str(today()+timedelta(days=1)),
                categories=["Rapid"],age_groups=["Open"])
    assert (await client.post(SPORT,json=data)).status_code==201
    assert (await client.patch(SPORT+"/1",json=data|{"venue":"Club"})).status_code==200
    assert (await client.get(SPORT)).json()[0]["venue"]=="Club"
    assert (await client.patch(SPORT+"/1?archived=true")).status_code==200
    assert (await client.get(SPORT)).json()==[]
    assert (await client.get(SPORT+"/manage")).json()[0]["archived"]
    assert (await client.put(SPORT+"/1?accepting=true")).status_code==409
    assert (await client.patch(SPORT+"/1?archived=false")).status_code==200
    assert not (await client.get(SPORT)).json()[0]["accepting"]
    data = dict(kind="announcement",title="Original",authorised="on",language="mr")
    assert (await client.post(CMS,data=data)).status_code==201
    assert (await client.post(CMS,data=data|dict(replaces=1,title="Revised"))).status_code==201
    assert (await client.get(CMS+"?lang=mr")).json()[0]["replaces"]==1
    assert (await client.get(CMS+"/manage")).json()[1]["archived"]
    assert (await client.delete(CMS+"/2")).status_code==204
    assert (await client.get(CMS+"?lang=mr")).json()==[]
    assert (await client.put(CMS+"/1?published=true")).status_code==200


async def test_management_boundaries(client):
    switch=await actors(client)
    for i in [None,1,4,5,6]:
        if i is None:
            client._transport.app.dependency_overrides.pop(get_current_user)
        else:
            switch(i)
        denied = 401 if i is None else 403
        for verb,path in [("POST",EXAMS+"/1/copy"), ("PATCH",BASE+"/auth/staff/1?archived=true"),
                          ("PATCH",BASE+"/sports/entries/1/result?withdrawn=true"),("DELETE",BASE+"/notice?lang=mr"),
                          ("POST",EXAMS+"/1/archive?revision=0"),("DELETE",EXAMS+"/1?revision=0"),
                          ("PUT",EXAMS+"/1/selection?revision=0"),("POST",EXAMS+"/1/selection/approve?revision=0"),
                          ("GET",SPORT+"/manage"),("PATCH",SPORT+"/1?archived=true"),
                          ("GET",SHOP+"/inventory"),("PUT",SHOP+"/products/1?archived=true"),
                          ("DELETE",SHOP+"/products/1"),("DELETE",CMS+"/1")]:
            assert (await client.request(verb,path)).status_code==denied
        if i!=1:
            assert (await client.get(EXAMS+"/1/leaderboard")).status_code==denied


async def test_translated_paper_copy_and_private_solution(client):
    switch = await actors(client)
    draft = exam_payload(question_count=1)|{"show_solutions":True}
    edition = {"prompt":"घर", "options":["१","२","३","४"], "explanation":"Private answer"}
    draft["questions"][0].update(prompt="Home", translations={"mr":edition})
    assert (await client.post(EXAMS,json=draft)).status_code==201
    assert (await client.post(EXAMS+"/1/copy")).status_code==201
    assert not (await client.get(EXAMS)).json()[0]["is_published"]
    assert (await client.get(EXAMS+"/2/questions")).json()[0]["translations"]["mr"]==edition
    switch(1)
    a = (await client.post(EXAMS+"/1/start")).json()["id"]
    path = EXAMS+f"/attempts/{a}"
    question = (await client.get(path)).json()["questions"][0]
    assert question["prompt"]=="Home" and question["translations"]["mr"]["prompt"]=="घर"
    assert "explanation" not in str(question) and "correct_index" not in str(question)
    await client.post(path+"/submit")
    assert (await client.get(path)).json()["result"]["solutions"][0]["translations"]["mr"]==edition


async def test_eligibility_boundaries_and_whole_cohort(client):
    switch = await actors(client)
    paper = exam_payload(question_count=2)
    exam=EXAMS+"/1"
    await client.post(EXAMS,json=paper)
    assert (await client.put(exam+"/selection?revision=0",json=RULES|{"seats":0})).status_code==422
    rules=RULES|{"minimum":51,"accuracy":100,"papers":2}
    assert (await client.put(exam+"/selection?revision=0",json=rules)).status_code==200
    switch(1)
    a=(await client.post(exam+"/start")).json()["id"]
    assert (await client.get(exam+"/leaderboard")).status_code==403
    await client.post(EXAMS+f"/attempts/{a}/submit",json={"answers":[{"question_id":1,"selected_index":1}]})
    row=(await client.get(exam+"/leaderboard")).json()["personal"]
    assert row["decision"]=="Not eligible" and row["missing"]==["Minimum score","Completed exams"]
    assert row["accuracy"]==100 and row["percent"]==50
    switch(0)
    assert (await client.put(exam+"/selection?revision=1",json=RULES|{"accuracy":100})).status_code==200
    switch(1)
    assert (await client.get(EXAMS)).json()[0]["my_attempt"]["decision"]=="Shortlisted"
    switch(0)
    assert (await client.put(exam+"/selection?revision=2",content="null",headers={"content-type":"application/json"})).status_code==200
    assert (await client.get(EXAMS)).json()[0]["selection"] is None
