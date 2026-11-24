"""Practice attempts: the server grades, each student sees only their own."""

from __future__ import annotations

import os
import subprocess
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.seed import seed
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.learner.api import auth, groups_router, me_router

DSN = safe_test_dsn()
SECRET = "s" * 40


@pytest.fixture(scope="module")
def engine():
    subprocess.run(["alembic", "upgrade", "head"], check=True, capture_output=True,
                   env={**os.environ, "DATABASE_URL": DSN})
    eng = create_engine(DSN, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            seed(s)
            s.commit()
        yield conn
        trans.rollback()


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(auth)
    app.include_router(me_router)
    app.include_router(groups_router)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    settings = Settings(_env_file=None, database_url=DSN, jwt_secret=SECRET, allow_teacher_self_signup=True)
    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


def register(client, email: str, role: str = "student") -> dict:
    r = client.post("/api/v1/auth/register", json={
        "email": email, "password": "pass-12345", "full_name": email.split("@")[0],
        "role": role, "native_lang": "ar", "explain_lang": "ar"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def lesson_id(db, slug: str) -> int:
    return db.execute(text("SELECT id FROM lesson WHERE slug = :s"), {"s": slug}).scalar_one()


def exercise(db, slug: str, kind: str = "mcq", mode: str = "client") -> int:
    return db.execute(text(
        "SELECT e.id FROM exercise e JOIN lesson l ON l.id = e.lesson_id "
        "WHERE l.slug = :s AND e.kind = :k AND e.answer_mode = :m ORDER BY e.id LIMIT 1"
    ), {"s": slug, "k": kind, "m": mode}).scalar_one()


def start(client, headers, db, slug="bukvy_1") -> int:
    r = client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, slug)}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["attempt_id"]


def send(client, headers, attempt: int, ex: int, answer: dict, token: str | None = None, **extra):
    return client.post(f"/api/v1/me/attempts/{attempt}/answers", headers=headers,
                       json={"client_token": token or str(uuid.uuid4()), "exercise_id": ex, "answer": answer, **extra})


def test_starting_a_lesson_marks_it_in_progress(client, db):
    h = register(client, "amal@x.org")
    start(client, h, db)
    status = db.execute(text("SELECT status FROM lesson_progress")).scalar_one()
    assert status == "in_progress"


def test_the_server_grades_and_explains_in_the_student_language(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    ex = exercise(db, "bukvy_1")
    right = send(client, h, a, ex, {"id": "a"}).json()
    wrong = send(client, h, a, ex, {"id": "b"}).json()
    assert right["is_correct"] is True
    assert wrong["is_correct"] is False
    assert wrong["error_code"] == "wrong_letter"
    assert "ت" in wrong["feedback"]
    stored = db.execute(text("SELECT grammar_code FROM attempt_answer WHERE NOT is_correct")).scalar_one()
    assert stored == "phon_letters"


def test_a_verdict_sent_by_the_browser_is_ignored(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    r = send(client, h, a, exercise(db, "bukvy_1"), {"id": "b"}, is_correct=True)
    assert r.json()["is_correct"] is False
    assert db.execute(text("SELECT is_correct FROM attempt_answer")).scalar_one() is False


def test_a_retried_request_does_not_double_the_answer(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    token = str(uuid.uuid4())
    first = send(client, h, a, exercise(db, "bukvy_1"), {"id": "b"}, token=token).json()
    again = send(client, h, a, exercise(db, "bukvy_1"), {"id": "b"}, token=token).json()
    assert first == again
    assert db.execute(text("SELECT count(*) FROM attempt_answer")).scalar_one() == 1


def test_finishing_scores_first_answers_and_completes_the_lesson(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    ex = exercise(db, "bukvy_1")
    send(client, h, a, ex, {"id": "b"})          # first try wrong
    send(client, h, a, ex, {"id": "a"})          # retried until right: practice, not score
    r = client.post(f"/api/v1/me/attempts/{a}/finish", headers=h)
    assert r.json() == {"attempt_id": a, "score": 0, "correct": 0, "total": 1}
    status, score = db.execute(text("SELECT status, score FROM lesson_progress")).one()
    assert (status, score) == ("completed", 0)


def test_a_finished_attempt_takes_no_more_answers(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    client.post(f"/api/v1/me/attempts/{a}/finish", headers=h)
    r = send(client, h, a, exercise(db, "bukvy_1"), {"id": "a"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "attempt_closed"


def test_another_students_attempt_does_not_exist_for_you(client, db):
    amal = register(client, "amal@x.org")
    omar = register(client, "omar@x.org")
    a = start(client, amal, db)
    assert send(client, omar, a, exercise(db, "bukvy_1"), {"id": "a"}).status_code == 404
    assert client.post(f"/api/v1/me/attempts/{a}/finish", headers=omar).status_code == 404


def test_a_teacher_does_not_take_lessons_as_a_student(client, db):
    teacher = register(client, "olga@x.org", role="teacher")
    r = client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, "bukvy_1")}, headers=teacher)
    assert r.status_code == 403


def test_without_a_token_nothing_is_recorded(client, db):
    assert client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, "bukvy_1")}).status_code == 401


def test_an_exercise_of_another_lesson_is_refused(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db, "bukvy_1")
    r = send(client, h, a, exercise(db, "bukvy_2"), {"id": "a"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "exercise_not_in_lesson"


def test_a_test_question_is_not_answered_as_practice(client, db):
    h = register(client, "amal@x.org")
    a = start(client, h, db)
    r = send(client, h, a, exercise(db, "bukvy_1", mode="server"), {"id": "a"})
    assert r.status_code == 422


def test_an_unpublished_lesson_cannot_be_started(client, db):
    h = register(client, "amal@x.org")
    db.execute(text("UPDATE lesson SET status = 'draft', published_at = NULL WHERE slug = 'bukvy_3'"))
    r = client.post("/api/v1/me/attempts", json={"lesson_id": lesson_id(db, "bukvy_3")}, headers=h)
    assert r.status_code == 404


def test_reopening_a_lesson_resumes_the_open_attempt(client, db):
    h = register(client, "amal@x.org")
    first = start(client, h, db)
    assert start(client, h, db) == first
    client.post(f"/api/v1/me/attempts/{first}/finish", headers=h)
    assert start(client, h, db) != first
