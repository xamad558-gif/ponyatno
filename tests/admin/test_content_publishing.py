"""Publishing lessons from the administration (ФТ-10, Д-52): withdraw, publish again."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.api import v1 as content_v1
from server.content.publishing import admin_content
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings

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
        yield conn
        trans.rollback()


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(admin_content)
    app.include_router(content_v1)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    settings = Settings(_env_file=None, database_url=DSN, jwt_secret=SECRET)
    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


def one(db, sql: str, **params):
    return db.execute(text(sql), params).scalar_one()


def person(db, role: str) -> dict:
    uid = one(db, "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, "
                  "explain_lang) VALUES (:e, 'x', :r, :r, 'ar', 'ru', 'ar') RETURNING id",
              e=f"{role}@x.org", r=role)
    token = jwt.encode({"sub": str(uid), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256")
    return {"id": uid, "h": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def course(db):
    """One topic with two published lessons with a step each, and an empty draft."""
    db.execute(text("INSERT INTO level (code, title, position) VALUES ('a1', '{\"ru\": \"A1\"}', 1)"))
    topic = one(db, "INSERT INTO topic (level_code, slug, title, position, status) "
                    "VALUES ('a1', 'uni', '{\"ru\": \"Университет\"}', 1, 'published') RETURNING id")
    concept = one(db, "INSERT INTO concept (slug) VALUES ('student') RETURNING id")
    word = one(db, "INSERT INTO lexeme (concept_id, lang, form, pos, position) "
                   "VALUES (:c, 'ru', 'студент', 'noun', 1) RETURNING id", c=concept)
    author = person(db, "editor")["id"]
    ids = []
    for pos, (slug, status) in enumerate([("one", "published"), ("two", "published"), ("three", "draft")], 1):
        lesson = one(db, "INSERT INTO lesson (topic_id, slug, title, position, status, published_at, author_id) "
                         "VALUES (:t, :s, CAST(:ti AS jsonb), :p, :st, "
                         "CASE WHEN :st = 'published' THEN now() END, :a) RETURNING id",
                     a=author, t=topic, s=slug, ti=f'{{"ru": "Урок {pos}", "ar": "درس {pos}"}}', p=pos, st=status)
        if status == "published":
            db.execute(text("INSERT INTO lesson_item (lesson_id, item_type, position, lexeme_id) "
                            "VALUES (:l, 'vocabulary', 1, :w)"), {"l": lesson, "w": word})
        ids.append(lesson)
    return {"topic": topic, "lessons": ids}


def test_only_an_administrator_manages_lessons(client, db, course):
    for role in ("student", "teacher"):
        h = person(db, role)["h"]
        assert client.get("/api/v1/admin/content/lessons", headers=h).status_code == 403
        assert client.post(f"/api/v1/admin/content/lessons/{course['lessons'][0]}/withdraw",
                           headers=h).status_code == 403
    assert client.get("/api/v1/admin/content/lessons").status_code == 401


def test_the_list_shows_every_lesson_in_course_order_with_its_state(client, db, course):
    r = client.get("/api/v1/admin/content/lessons", headers=person(db, "admin")["h"])
    assert r.status_code == 200
    body = r.json()
    assert (body["total"], body["published"], body["withdrawn"]) == (3, 2, 0)
    assert [i["id"] for i in body["items"]] == course["lessons"]
    first = body["items"][0]
    assert (first["title"], first["status"], first["items"], first["level"]) == ("Урок 1", "published", 1, "a1")
    assert body["items"][2]["items"] == 0


def test_a_withdrawn_lesson_leaves_the_course_and_comes_back(client, db, course):
    admin = person(db, "admin")
    student = person(db, "student")
    first, second, _ = course["lessons"]
    stations = lambda: [s["id"] for s in client.get(f"/api/v1/content/topics/{course['topic']}",
                                                    headers=student["h"]).json()["lessons"]]
    assert stations() == [first, second]

    r = client.post(f"/api/v1/admin/content/lessons/{first}/withdraw", headers=admin["h"])
    assert r.status_code == 200
    assert r.json()["status"] == "withdrawn" and r.json()["withdrawn_at"]
    published_at = r.json()["published_at"]
    assert stations() == [second]
    assert client.get(f"/api/v1/content/lessons/{first}", headers=student["h"]).status_code == 404

    r = client.post(f"/api/v1/admin/content/lessons/{first}/publish", headers=admin["h"])
    assert r.status_code == 200
    assert r.json()["status"] == "published" and r.json()["withdrawn_at"] is None
    assert r.json()["published_at"] == published_at  # the first publication date is kept
    assert stations() == [first, second]
    review = db.execute(text("SELECT reviewer_id, revision, decision FROM content_review "
                             "WHERE lesson_id = :l"), {"l": first}).one()
    assert tuple(review) == (admin["id"], 1, "approved")


def test_wrong_transitions_are_refused_with_a_reason(client, db, course):
    h = person(db, "admin")["h"]
    first, _, empty = course["lessons"]
    r = client.post(f"/api/v1/admin/content/lessons/{first}/publish", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "lesson_already_published")
    r = client.post(f"/api/v1/admin/content/lessons/{empty}/withdraw", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "lesson_not_published")
    r = client.post(f"/api/v1/admin/content/lessons/{empty}/publish", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "lesson_empty")
    r = client.post("/api/v1/admin/content/lessons/999999/publish", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "lesson_not_found")
