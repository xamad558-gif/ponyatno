"""A lesson file uploaded from the administration: checked first, loaded as a draft."""

from __future__ import annotations

import copy
import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.api import v1 as content_v1
from server.content.publishing import admin_content
from server.content.seed import ensure_levels
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings

DSN = safe_test_dsn()
SECRET = "s" * 40
SOURCE = Path(__file__).resolve().parents[2] / "server" / "content" / "seed_data" / "bukvy_1.json"
UPLOAD = "/api/v1/admin/content/lessons/upload"


def strip_media(value):
    """The test lesson names no pictures or recordings: those depend on the media folder."""
    if isinstance(value, dict):
        return {k: strip_media(v) for k, v in value.items() if k not in ("image", "audio")}
    if isinstance(value, list):
        return [strip_media(v) for v in value]
    return value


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
            ensure_levels(s)
            s.commit()  # releases the savepoint; the outer transaction still rolls back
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


def person(db, role: str) -> dict:
    uid = db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES (:e, 'x', :r, :r, 'ar', 'ru', 'ar') RETURNING id"), {"e": f"{role}@x.org", "r": role}).scalar_one()
    token = jwt.encode({"sub": str(uid), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256")
    return {"id": uid, "h": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def lesson_file() -> dict:
    doc = strip_media(json.loads(SOURCE.read_text(encoding="utf8")))
    doc["lesson"]["slug"] = "upload_check"
    doc["lesson"]["position"] = 90
    doc["lesson"]["revision"] = 1
    return doc


def lessons(db) -> int:
    return db.execute(text("SELECT count(*) FROM lesson")).scalar_one()


def test_only_an_administrator_uploads(client, db, lesson_file):
    for role in ("student", "teacher", "editor"):
        assert client.post(UPLOAD, json=lesson_file, headers=person(db, role)["h"]).status_code == 403


def test_a_check_says_what_would_happen_and_writes_nothing(client, db, lesson_file):
    before = lessons(db)
    r = client.post(UPLOAD, json=lesson_file, headers=person(db, "admin")["h"])
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] and body["action"] == "create" and body["errors"] == []
    assert (body["slug"], body["level"], body["revision"]) == ("upload_check", "pre_a1", 1)
    assert body["steps"] > 0 and body["exercises"] > 0
    assert lessons(db) == before


def test_a_new_lesson_is_loaded_as_a_draft_and_published_from_the_list(client, db, lesson_file):
    admin = person(db, "admin")
    r = client.post(f"{UPLOAD}?apply=true", json=lesson_file, headers=admin["h"])
    assert r.json()["ok"], r.json()
    lesson_id = r.json()["lesson_id"]
    status, items = db.execute(text(
        "SELECT status, (SELECT count(*) FROM lesson_item WHERE lesson_id = l.id) FROM lesson l WHERE id = :l"),
        {"l": lesson_id}).one()
    assert status == "draft" and items == r.json()["steps"]

    student = person(db, "student")["h"]
    assert client.get(f"/api/v1/content/lessons/{lesson_id}", headers=student).status_code == 404
    assert client.post(f"/api/v1/admin/content/lessons/{lesson_id}/publish", headers=admin["h"]).status_code == 200
    assert client.get(f"/api/v1/content/lessons/{lesson_id}", headers=student).status_code == 200


def test_the_same_revision_changes_nothing_and_says_why(client, db, lesson_file):
    h = person(db, "admin")["h"]
    client.post(f"{UPLOAD}?apply=true", json=lesson_file, headers=h)
    r = client.post(f"{UPLOAD}?apply=true", json=lesson_file, headers=h).json()
    assert not r["ok"] and r["action"] == "unchanged" and r["current_revision"] == 1
    assert "raise lesson.revision" in r["errors"][0]


def test_a_higher_revision_rebuilds_the_lesson_in_place(client, db, lesson_file):
    h = person(db, "admin")["h"]
    first = client.post(f"{UPLOAD}?apply=true", json=lesson_file, headers=h).json()["lesson_id"]
    client.post(f"/api/v1/admin/content/lessons/{first}/publish", headers=h)
    revised = copy.deepcopy(lesson_file)
    revised["lesson"]["revision"] = 2
    revised["lesson"]["title"]["ru"] = "Бу́квы — испра́вленный уро́к"
    r = client.post(f"{UPLOAD}?apply=true", json=revised, headers=h).json()
    assert r["ok"] and r["action"] == "revise" and r["lesson_id"] == first
    row = db.execute(text("SELECT revision, status, title->>'ru' FROM lesson WHERE id = :l"), {"l": first}).one()
    assert tuple(row) == (2, "published", "Бу́квы — испра́вленный уро́к")


def test_a_draft_can_be_corrected_before_it_is_published(client, db, lesson_file):
    h = person(db, "admin")["h"]
    first = client.post(f"{UPLOAD}?apply=true", json=lesson_file, headers=h).json()["lesson_id"]
    revised = copy.deepcopy(lesson_file)
    revised["lesson"]["revision"] = 2
    r = client.post(f"{UPLOAD}?apply=true", json=revised, headers=h).json()
    assert r["ok"] and r["lesson_id"] == first
    row = db.execute(text("SELECT revision, status, published_at FROM lesson WHERE id = :l"), {"l": first}).one()
    assert tuple(row) == (2, "draft", None)


def test_a_broken_file_is_refused_with_reasons(client, db, lesson_file):
    h = person(db, "admin")["h"]
    r = client.post(UPLOAD, json={"format": "other"}, headers=h).json()
    assert not r["ok"] and r["action"] == "invalid" and any("format" in e for e in r["errors"])

    broken = copy.deepcopy(lesson_file)
    broken["items"][0]["ref"] = "no_such_word"
    before = lessons(db)
    r = client.post(f"{UPLOAD}?apply=true", json=broken, headers=h).json()
    assert not r["ok"] and r["errors"]
    assert lessons(db) == before


def test_a_file_naming_a_missing_picture_is_refused(client, db, lesson_file):
    doc = copy.deepcopy(lesson_file)
    doc["concepts"][0]["image"] = {"file": "img/nowhere/missing.webp", "source": "x", "license": "x"}
    r = client.post(UPLOAD, json=doc, headers=person(db, "admin")["h"]).json()
    assert not r["ok"] and r["errors"] == ["media file not on the server: img/nowhere/missing.webp"]
