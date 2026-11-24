"""Administration: only an administrator gets in, and what they may do."""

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
from server.admin.api import admin
from server.admin.create import create_admin
from server.admin.service import hasher
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.learner.api import auth

DSN = safe_test_dsn()
SECRET = "s" * 40
PASSWORD = "admin pass 42"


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
    app.include_router(auth)
    app.include_router(admin)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    settings = Settings(_env_file=None, database_url=DSN, jwt_secret=SECRET)
    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


def make(db, role: str, email: str, password: str = PASSWORD) -> int:
    explain = "ar" if role == "student" else "ru"
    return db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES (:e, :h, :n, :r, 'ar', :x, :x) RETURNING id"
    ), {"e": email, "h": hasher.hash(password), "n": email.split("@")[0], "r": role, "x": explain}).scalar_one()


def bearer(user_id: int) -> dict:
    token = jwt.encode({"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def boss(db) -> dict:
    return bearer(make(db, "admin", "boss@x.org"))


def login(client, email: str, password: str) -> int:
    return client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code


# --- who gets in ------------------------------------------------------------------

ENDPOINTS = [
    ("get", "/api/v1/admin/overview", None),
    ("get", "/api/v1/admin/accounts", None),
    ("post", "/api/v1/admin/accounts", {"email": "n@x.org", "full_name": "N", "role": "teacher", "password": PASSWORD}),
    ("post", "/api/v1/admin/accounts/1/deactivate", None),
    ("post", "/api/v1/admin/accounts/1/activate", None),
    ("post", "/api/v1/admin/accounts/1/password", {"password": PASSWORD}),
]


@pytest.mark.parametrize("role", ["student", "teacher", "editor"])
def test_no_other_role_gets_in(client, db, role):
    headers = bearer(make(db, role, f"{role}@x.org"))
    for method, path, body in ENDPOINTS:
        response = getattr(client, method)(path, headers=headers, **({"json": body} if body else {}))
        assert response.status_code == 403, (role, path, response.text)


def test_without_a_token_nobody_gets_in(client):
    for method, path, body in ENDPOINTS:
        response = getattr(client, method)(path, **({"json": body} if body else {}))
        assert response.status_code == 401, path


# --- what an administrator sees --------------------------------------------------------

def test_the_overview_counts_accounts_by_role_and_state(client, db, boss):
    make(db, "student", "s1@x.org")
    off = make(db, "student", "s2@x.org")
    db.execute(text("UPDATE user_account SET is_active = false WHERE id = :i"), {"i": off})
    body = client.get("/api/v1/admin/overview", headers=boss).json()
    before = db.execute(text("SELECT count(*) FROM user_account WHERE role='student' AND is_active")).scalar_one()
    assert body["accounts"]["student"]["active"] == before
    assert body["accounts"]["student"]["inactive"] >= 1
    assert body["accounts"]["admin"]["active"] >= 1
    assert set(body) == {"accounts", "lessons_published", "groups_active"}


def test_the_list_filters_and_never_shows_a_password(client, db, boss):
    make(db, "teacher", "olga.find@x.org")
    make(db, "student", "amal.find@x.org")
    response = client.get("/api/v1/admin/accounts", params={"role": "teacher", "q": "FIND"}, headers=boss)
    body = response.json()
    assert [a["email"] for a in body["items"]] == ["olga.find@x.org"]
    assert body["total"] == 1
    assert "password" not in response.text and "hash" not in response.text


# --- creating accounts --------------------------------------------------------------------

def test_an_administrator_creates_each_role(client, db, boss):
    made = {}
    for role in ("teacher", "editor", "student", "admin"):
        response = client.post("/api/v1/admin/accounts", headers=boss, json={
            "email": f"new.{role}@x.org", "full_name": role, "role": role, "password": PASSWORD, "explain_lang": "fr"})
        assert response.status_code == 201, response.text
        made[role] = response.json()
        assert login(client, f"new.{role}@x.org", PASSWORD) == 200
    assert (made["teacher"]["ui_lang"], made["teacher"]["explain_lang"]) == ("ru", "ru")
    assert made["editor"]["can_review_content"] and made["editor"]["explain_lang"] == "fr"
    assert (made["student"]["ui_lang"], made["student"]["explain_lang"]) == ("fr", "fr")
    assert not made["teacher"]["can_review_content"]


def test_an_e_mail_is_taken_whatever_its_case(client, db, boss):
    make(db, "student", "taken@x.org")
    response = client.post("/api/v1/admin/accounts", headers=boss, json={
        "email": "TAKEN@x.org", "full_name": "T", "role": "teacher", "password": PASSWORD})
    assert (response.status_code, response.json()["error"]["code"]) == (409, "email_taken")


def test_a_student_interface_is_never_russian(client, boss):
    response = client.post("/api/v1/admin/accounts", headers=boss, json={
        "email": "ru@x.org", "full_name": "R", "role": "student", "password": PASSWORD, "ui_lang": "ru"})
    assert response.status_code == 422


def test_a_short_password_is_refused(client, boss):
    response = client.post("/api/v1/admin/accounts", headers=boss, json={
        "email": "short@x.org", "full_name": "S", "role": "teacher", "password": "short"})
    assert response.status_code == 422


# --- switching off and on ------------------------------------------------------------------

def test_a_switched_off_account_can_neither_sign_in_nor_use_its_token(client, db, boss):
    sid = make(db, "student", "off@x.org")
    token = bearer(sid)
    assert client.post(f"/api/v1/admin/accounts/{sid}/deactivate", headers=boss).json()["is_active"] is False
    assert login(client, "off@x.org", PASSWORD) == 401
    assert client.get("/api/v1/auth/me", headers=token).status_code == 401
    assert client.post(f"/api/v1/admin/accounts/{sid}/activate", headers=boss).json()["is_active"] is True
    assert login(client, "off@x.org", PASSWORD) == 200


def test_an_administrator_cannot_switch_themselves_off(client, db):
    me = make(db, "admin", "me@x.org")
    response = client.post(f"/api/v1/admin/accounts/{me}/deactivate", headers=bearer(me))
    assert (response.status_code, response.json()["error"]["code"]) == (409, "cannot_deactivate_self")


def test_an_unknown_account_is_404(client, boss):
    assert client.post("/api/v1/admin/accounts/999999999/deactivate", headers=boss).status_code == 404
    assert client.post("/api/v1/admin/accounts/999999999/password", headers=boss, json={"password": PASSWORD}).status_code == 404


# --- passwords --------------------------------------------------------------------------------

def test_a_new_password_replaces_the_old_one(client, db, boss):
    sid = make(db, "teacher", "forgot@x.org")
    response = client.post(f"/api/v1/admin/accounts/{sid}/password", headers=boss, json={"password": "brand new 77"})
    assert response.status_code == 204 and response.content == b""
    assert login(client, "forgot@x.org", PASSWORD) == 401
    assert login(client, "forgot@x.org", "brand new 77") == 200


# --- the first administrator --------------------------------------------------------------------

def test_the_first_administrator_is_made_by_the_script(db):
    with Session(bind=db, join_transaction_mode="create_savepoint") as s:
        row = create_admin(s, email="First@Admin.org", full_name="A", password=PASSWORD, ui_lang="ar")
        again = create_admin(s, email="first@admin.org", full_name="B", password="other pass 9")
        assert again.id == row.id and (again.role, again.full_name, again.ui_lang) == ("admin", "B", "ru")
        assert hasher.verify(again.password_hash, "other pass 9")


def test_the_script_never_turns_another_role_into_an_administrator(db):
    make(db, "student", "amal.script@x.org")
    with Session(bind=db, join_transaction_mode="create_savepoint") as s, pytest.raises(ValueError):
        create_admin(s, email="amal.script@x.org", full_name="A", password=PASSWORD)


def test_the_lessons_system_author_is_not_a_person_to_manage(client, db, boss):
    from server.content.seed import AUTHOR_EMAIL, author
    with Session(bind=db, join_transaction_mode="create_savepoint") as s:
        system = author(s).id
    listed = [a["email"] for a in client.get("/api/v1/admin/accounts", params={"limit": 200}, headers=boss).json()["items"]]
    assert AUTHOR_EMAIL not in listed
    assert client.post(f"/api/v1/admin/accounts/{system}/deactivate", headers=boss).status_code == 404
