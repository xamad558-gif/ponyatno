"""The unit test (ФТ-12): open after the unit's lessons, 70% to pass, and the next unit waits for it."""

from __future__ import annotations

import uuid

from sqlalchemy import text

from test_attempts_api import (  # noqa: F401 — fixtures are shared by import
    client, db, engine, lesson_id, register, start,
)

UNIT = "SELECT topic_id FROM lesson WHERE slug = 'bukvy_1'"


def unit(db) -> int:
    return db.execute(text(UNIT)).scalar_one()


def finish_unit(client, h, db):
    for slug in ("bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie"):
        a = start(client, h, db, slug)
        assert client.post(f"/api/v1/me/attempts/{a}/finish", headers=h).status_code == 200


def sit(client, h, db, right: bool) -> dict:
    paper = client.post(f"/api/v1/me/units/{unit(db)}/test", headers=h)
    assert paper.status_code == 200, paper.text
    paper = paper.json()
    for q in paper["questions"]:
        correct = db.execute(text("SELECT correct_snapshot FROM quiz_question WHERE id = :q"), {"q": q["id"]}).scalar_one()
        answer = correct if right else ({"id": "zzz"} if "id" in correct else {"blanks": {"1": "щ"}})
        client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/answers", headers=h,
                    json={"client_token": str(uuid.uuid4()), "question_id": q["id"], "answer": answer})
    result = client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/finish", headers=h).json()
    return {"paper": paper, "result": result}


def next_unit_opens(client, h, db) -> int:
    return client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, "udarenie")}, headers=h).status_code


def test_the_unit_test_opens_only_after_every_lesson_of_the_unit(client, db):
    h = register(client, "amal@x.org")
    state = client.get(f"/api/v1/me/units/{unit(db)}/test", headers=h).json()
    assert (state["exists"], state["available"], state["pass_score"]) == (True, False, 70)
    locked = client.post(f"/api/v1/me/units/{unit(db)}/test", headers=h)
    assert (locked.status_code, locked.json()["error"]["code"]) == (403, "unit_test_locked")
    finish_unit(client, h, db)
    assert client.get(f"/api/v1/me/units/{unit(db)}/test", headers=h).json()["available"] is True


def test_the_paper_draws_from_the_whole_unit_and_hides_the_answers(client, db):
    h = register(client, "amal@x.org")
    finish_unit(client, h, db)
    paper = client.post(f"/api/v1/me/units/{unit(db)}/test", headers=h).json()
    assert len(paper["questions"]) == 10
    assert "correct" not in str(paper["questions"])
    lessons = db.execute(text(
        "SELECT count(DISTINCT e.lesson_id) FROM quiz_question q JOIN exercise e ON e.id = q.exercise_id "
        "WHERE q.id = ANY(:ids)"), {"ids": [q["id"] for q in paper["questions"]]}).scalar_one()
    assert lessons >= 2
    again = client.post(f"/api/v1/me/units/{unit(db)}/test", headers=h).json()
    assert again["attempt_id"] == paper["attempt_id"]          # reopening resumes the sitting


def test_below_70_the_next_unit_stays_locked_and_a_retake_can_pass(client, db):
    h = register(client, "amal@x.org")
    finish_unit(client, h, db)
    assert next_unit_opens(client, h, db) == 403

    failed = sit(client, h, db, right=False)
    assert failed["result"]["score"] < 70
    assert failed["result"]["unit"] == {"topic_id": unit(db), "passed": False, "pass_score": 70}
    assert next_unit_opens(client, h, db) == 403

    passed = sit(client, h, db, right=True)
    assert passed["paper"]["attempt_id"] != failed["paper"]["attempt_id"]
    assert passed["result"]["score"] == 100 and passed["result"]["unit"]["passed"] is True
    assert next_unit_opens(client, h, db) == 201

    state = client.get(f"/api/v1/me/units/{unit(db)}/test", headers=h).json()
    assert (state["attempts"], state["best_score"], state["passed"]) == (2, 100, True)


def test_the_course_map_shows_the_test_station(client, db):
    h = register(client, "amal@x.org")
    body = client.get("/api/v1/me/progress", headers=h).json()
    topic = next(tp for lv in body["levels"] for tp in lv["topics"] if tp["id"] == unit(db))
    assert topic["unit_test"]["exists"] and not topic["unit_test"]["available"]
    finish_unit(client, h, db)
    sit(client, h, db, right=True)
    body = client.get("/api/v1/me/progress", headers=h).json()
    topic = next(tp for lv in body["levels"] for tp in lv["topics"] if tp["id"] == unit(db))
    assert topic["unit_test"]["passed"] is True
    unit2 = next(l for lv in body["levels"] for tp in lv["topics"] for l in tp["lessons"] if l["slug"] == "udarenie")
    assert unit2["open"] is True


def test_a_teacher_has_no_unit_test(client, db):
    t = register(client, "olga@x.org", role="teacher")
    assert client.post(f"/api/v1/me/units/{unit(db)}/test", headers=t).status_code == 403
    assert client.get("/api/v1/me/units/999999/test", headers=register(client, "a@x.org")).status_code == 404
