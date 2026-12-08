"""Groups, the teacher report and the student's own progress — and who may see what."""

from __future__ import annotations

from sqlalchemy import text

from test_attempts_api import (  # noqa: F401 — fixtures are shared by import
    client, db, engine, exercise, lesson_id, register, send, start,
)


def teacher_with_code(client, email="olga@x.org", group="ИДБ-23-19", **invite) -> tuple[dict, int, str]:
    t = register(client, email, role="teacher")
    g = client.post("/api/v1/groups", json={"name": group}, headers=t)
    assert g.status_code == 201, g.text
    gid = g.json()["id"]
    code = client.post(f"/api/v1/groups/{gid}/invites", json=invite, headers=t).json()["code"]
    return t, gid, code


def join(client, headers, code):
    return client.post("/api/v1/groups/join", json={"code": code}, headers=headers)


# --- joining --------------------------------------------------------------------

def test_a_student_joins_with_the_code_and_the_teacher_sees_them(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    r = join(client, s, code.lower())            # typed in lower case: still accepted
    assert r.status_code == 200 and r.json()["already_member"] is False
    assert client.get("/api/v1/me/groups", headers=s).json()[0]["name"] == "ИДБ-23-19"
    assert client.get("/api/v1/groups", headers=t).json()[0]["members"] == 1
    assert len(code) == 8


def test_joining_twice_does_not_use_the_code_twice(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    join(client, s, code)
    assert join(client, s, code).json()["already_member"] is True
    assert db.execute(text("SELECT uses_count FROM group_invite")).scalar_one() == 1


def test_the_code_is_stored_only_as_a_hash(client, db):
    _, _, code = teacher_with_code(client)
    assert db.execute(text("SELECT count(*) FROM group_invite WHERE token_hash = :c"), {"c": code}).scalar_one() == 0


def test_a_wrong_expired_or_used_up_code_says_the_same(client, db):
    _, _, code = teacher_with_code(client, max_uses=1)
    first, second = register(client, "a@x.org"), register(client, "b@x.org")
    assert join(client, first, code).status_code == 200
    full = join(client, second, code)
    wrong = join(client, second, "WRONGCODE")
    db.execute(text("UPDATE group_invite SET max_uses = 5, expires_at = now() - interval '1 day'"))
    expired = join(client, second, code)
    assert full.status_code == wrong.status_code == expired.status_code == 404
    assert full.json() == wrong.json() == expired.json()


# --- separation of roles and ownership ---------------------------------------------

def test_a_student_cannot_create_a_group_or_read_a_report(client, db):
    _, gid, _ = teacher_with_code(client)
    s = register(client, "amal@x.org")
    assert client.post("/api/v1/groups", json={"name": "X"}, headers=s).status_code == 403
    assert client.get(f"/api/v1/groups/{gid}/report", headers=s).status_code == 403


def test_a_teacher_does_not_join_groups_or_have_student_progress(client, db):
    t, _, code = teacher_with_code(client)
    assert join(client, t, code).status_code == 403
    assert client.get("/api/v1/me/progress", headers=t).status_code == 403


def test_another_teachers_group_does_not_exist_for_you(client, db):
    _, gid, _ = teacher_with_code(client)
    other = register(client, "ivan@x.org", role="teacher")
    assert client.get(f"/api/v1/groups/{gid}/report", headers=other).status_code == 404
    assert client.post(f"/api/v1/groups/{gid}/invites", json={}, headers=other).status_code == 404
    assert client.get("/api/v1/groups", headers=other).json() == []


def test_the_report_shows_only_members_and_their_errors(client, db):
    t, gid, code = teacher_with_code(client)
    member, outsider = register(client, "amal@x.org"), register(client, "omar@x.org")
    join(client, member, code)
    a = start(client, member, db)
    send(client, member, a, exercise(db, "bukvy_1"), {"id": "b"})
    b = start(client, outsider, db)
    send(client, outsider, b, exercise(db, "bukvy_1"), {"id": "c"})
    report = client.get(f"/api/v1/groups/{gid}/report", headers=t).json()
    assert [s["name"] for s in report["students"]] == ["amal"]
    errors = {e["grammar_code"]: e for e in report["errors"]}
    assert errors["phon_letters"]["answers"] == 1     # the outsider's answer is not counted


# --- the student's progress -----------------------------------------------------------

def stations(client, h) -> dict[str, dict]:
    body = client.get("/api/v1/me/progress", headers=h).json()
    return {l["slug"]: l for lv in body["levels"] for tp in lv["topics"] for l in tp["lessons"]}


def test_stations_open_one_after_another(client, db):
    h = register(client, "amal@x.org")
    before = stations(client, h)
    assert before["bukvy_1"]["open"] and not before["bukvy_2"]["open"]
    locked = client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, "bukvy_2")}, headers=h)
    assert locked.status_code == 403
    assert locked.json()["error"]["code"] == "lesson_locked"
    a = start(client, h, db)
    client.post(f"/api/v1/me/attempts/{a}/finish", headers=h)
    after = stations(client, h)
    assert after["bukvy_1"]["status"] == "completed"
    assert after["bukvy_2"]["open"] and not after["bukvy_3"]["open"]


def test_the_error_list_needs_enough_answers_and_points_to_a_lesson(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    ids = db.execute(text(
        "SELECT e.id FROM exercise e JOIN lesson l ON l.id = e.lesson_id "
        "WHERE l.slug = 'bukvy_1' AND e.kind = 'mcq' AND e.answer_mode = 'client' ORDER BY e.id"
    )).scalars().all()
    for ex in ids[:3]:
        send(client, h, a, ex, {"id": "b"})      # three wrong
    few = client.get("/api/v1/me/errors", headers=h).json()["topics"][0]
    assert few["enough_data"] is False
    for ex in ids[:2]:
        send(client, h, a, ex, {"id": "a"})      # two right: five answers in all
    topic = client.get("/api/v1/me/errors", headers=h).json()["topics"][0]
    assert topic["enough_data"] is True
    assert (topic["answers"], topic["wrong"], topic["share"]) == (5, 3, 0.6)
    assert topic["recommended_lesson"]["id"] == lesson_id(db, "bukvy_1")
    assert topic["title_explain"]                 # explained in the student's language


# --- ending a membership, archiving a group ------------------------------------------

def test_the_teacher_removes_a_student_who_then_disappears_from_the_report(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    join(client, s, code)
    sid = client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"][0]["id"]
    assert client.delete(f"/api/v1/groups/{gid}/members/{sid}", headers=t).status_code == 204
    assert client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"] == []
    assert client.get("/api/v1/me/groups", headers=s).json() == []
    # The record is kept, only the status changes.
    assert db.execute(text("SELECT status FROM group_member")).scalar_one() == "removed"


def test_a_removed_student_cannot_come_back_with_the_old_code_but_can_with_a_new_one(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    join(client, s, code)
    sid = client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"][0]["id"]
    client.delete(f"/api/v1/groups/{gid}/members/{sid}", headers=t)
    assert join(client, s, code).status_code == 404
    new = client.post(f"/api/v1/groups/{gid}/invites", json={}, headers=t).json()["code"]
    assert join(client, s, new).status_code == 200
    assert len(client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"]) == 1


def test_a_student_leaves_a_group(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    join(client, s, code)
    assert client.delete(f"/api/v1/me/groups/{gid}", headers=s).status_code == 204
    assert client.get("/api/v1/me/groups", headers=s).json() == []
    assert client.get("/api/v1/groups", headers=t).json()[0]["members"] == 0
    assert client.delete(f"/api/v1/me/groups/{gid}", headers=s).status_code == 404


def test_nobody_else_can_remove_a_member(client, db):
    t, gid, code = teacher_with_code(client)
    s, other_student = register(client, "amal@x.org"), register(client, "omar@x.org")
    join(client, s, code)
    join(client, other_student, code)
    sid = client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"][0]["id"]
    other_teacher = register(client, "ivan@x.org", role="teacher")
    assert client.delete(f"/api/v1/groups/{gid}/members/{sid}", headers=other_teacher).status_code == 404
    assert client.delete(f"/api/v1/groups/{gid}/members/{sid}", headers=other_student).status_code == 403
    assert len(client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["students"]) == 2


def test_an_archived_group_is_gone_for_everyone_but_its_records_stay(client, db):
    t, gid, code = teacher_with_code(client)
    s = register(client, "amal@x.org")
    join(client, s, code)
    other = register(client, "ivan@x.org", role="teacher")
    assert client.delete(f"/api/v1/groups/{gid}", headers=other).status_code == 404
    assert client.delete(f"/api/v1/groups/{gid}", headers=t).status_code == 204
    assert client.get("/api/v1/groups", headers=t).json() == []
    assert client.get(f"/api/v1/groups/{gid}/report", headers=t).status_code == 404
    assert client.get("/api/v1/me/groups", headers=s).json() == []
    assert join(client, register(client, "new@x.org"), code).status_code == 404
    # The name is free again, and the archived group is still in the database.
    assert client.post("/api/v1/groups", json={"name": "ИДБ-23-19"}, headers=t).status_code == 201
    assert db.execute(text("SELECT count(*) FROM study_group")).scalar_one() == 2


def test_the_report_says_how_many_students_made_each_error(client, db):
    t, gid, code = teacher_with_code(client)
    amal, omar = register(client, "amal@x.org"), register(client, "omar@x.org")
    join(client, amal, code)
    join(client, omar, code)
    ex = exercise(db, "bukvy_1")
    send(client, amal, start(client, amal, db), ex, {"id": "b"})       # wrong
    send(client, omar, start(client, omar, db), ex, {"id": "a"})       # right
    topic = {e["grammar_code"]: e for e in client.get(f"/api/v1/groups/{gid}/report", headers=t).json()["errors"]}["phon_letters"]
    amal_id = client.get("/api/v1/auth/me", headers=amal).json()["id"]
    assert (topic["students"], topic["students_wrong"], topic["wrong_student_ids"]) == (2, 1, [amal_id])
