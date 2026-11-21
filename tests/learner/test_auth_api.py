"""Accounts: register, log in, who am I — and what each role may not do."""

from __future__ import annotations

import os
import subprocess

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.learner.api import auth

DSN = safe_test_dsn()
SECRET = "s" * 40
PASSWORD = "correct horse 42"


@pytest.fixture(scope="module")
def engine():
    subprocess.run(
        ["alembic", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "DATABASE_URL": DSN},
    )
    eng = create_engine(DSN, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


def make_client(db, **overrides) -> TestClient:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(auth)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    settings = Settings(_env_file=None, database_url=DSN, jwt_secret=SECRET, **overrides)
    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def client(db):
    return make_client(db)


@pytest.fixture
def demo_client(db):
    """The demo setting: teachers may register themselves."""
    return make_client(db, allow_teacher_self_signup=True)


def student(email="amal@example.org", **over) -> dict:
    return {"email": email, "password": PASSWORD, "full_name": "Amal",
            "native_lang": "ar", "explain_lang": "ar", **over}


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def code(response) -> str:
    return response.json()["error"]["code"]


# --- registration -------------------------------------------------------------

def test_a_student_registers_and_is_logged_in_at_once(client):
    r = client.post("/api/v1/auth/register", json=student())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["account"]["role"] == "student"
    assert (body["account"]["explain_lang"], body["account"]["ui_lang"]) == ("ar", "ar")
    me = client.get("/api/v1/auth/me", headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "amal@example.org"


def test_the_password_is_stored_only_as_an_argon2_hash(client, db):
    client.post("/api/v1/auth/register", json=student())
    stored = db.execute(text("SELECT password_hash FROM user_account WHERE email = 'amal@example.org'")).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_one_email_one_account_whatever_the_case(client):
    assert client.post("/api/v1/auth/register", json=student()).status_code == 201
    again = client.post("/api/v1/auth/register", json=student(email="AMAL@Example.org"))
    assert again.status_code == 409
    assert code(again) == "email_taken"


def test_a_teacher_cannot_register_unless_the_demo_setting_allows_it(client):
    r = client.post("/api/v1/auth/register", json=student(email="t@example.org", role="teacher"))
    assert r.status_code == 403
    assert code(r) == "teacher_signup_disabled"


def test_with_the_demo_setting_a_teacher_gets_a_russian_interface(demo_client):
    r = demo_client.post("/api/v1/auth/register", json=student(email="t@example.org", role="teacher"))
    assert r.status_code == 201, r.text
    account = r.json()["account"]
    assert account["role"] == "teacher"
    assert (account["ui_lang"], account["explain_lang"]) == ("ru", "ru")


@pytest.mark.parametrize("change", [
    {"role": "admin"},
    {"role": "editor"},
    {"can_review_content": True},
    {"is_active": False},
])
def test_nobody_can_register_themselves_into_more_rights(demo_client, change):
    r = demo_client.post("/api/v1/auth/register", json=student(**change))
    assert r.status_code == 422


@pytest.mark.parametrize("change", [
    {"explain_lang": "ru"},          # Russian is the language being learned
    {"password": "short"},
    {"email": "not-an-email"},
    {"native_lang": "Arabic"},
])
def test_invalid_registrations_are_refused(client, change):
    assert client.post("/api/v1/auth/register", json=student(**change)).status_code == 422


# --- login ------------------------------------------------------------------------

def test_login_returns_a_token_that_names_the_account(client):
    client.post("/api/v1/auth/register", json=student())
    r = client.post("/api/v1/auth/login", json={"email": "Amal@example.org", "password": PASSWORD})
    assert r.status_code == 200, r.text
    claims = jwt.decode(r.json()["access_token"], SECRET, algorithms=["HS256"])
    assert claims["role"] == "student"
    assert claims["exp"] - claims["iat"] == 60 * 60


def test_a_wrong_password_and_an_unknown_email_look_the_same(client):
    client.post("/api/v1/auth/register", json=student())
    wrong = client.post("/api/v1/auth/login", json={"email": "amal@example.org", "password": "nope-nope"})
    unknown = client.post("/api/v1/auth/login", json={"email": "who@example.org", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_a_switched_off_account_can_neither_log_in_nor_use_its_token(client, db):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    db.execute(text("UPDATE user_account SET is_active = false WHERE email = 'amal@example.org'"))
    assert client.post("/api/v1/auth/login", json={"email": "amal@example.org", "password": PASSWORD}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


def test_an_account_without_a_usable_password_cannot_log_in(client, db):
    db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES ('seed@example.org', '!', 'Seed', 'editor', 'ru', 'ru', 'ru')"
    ))
    r = client.post("/api/v1/auth/login", json={"email": "seed@example.org", "password": "!"})
    assert r.status_code == 401


# --- who am I ---------------------------------------------------------------------

def test_without_a_token_nothing_is_told(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_a_forged_token_is_refused(client):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    forged = jwt.encode({**claims, "role": "admin"}, "x" * 40, "HS256")
    assert client.get("/api/v1/auth/me", headers=bearer(forged)).status_code == 401


def test_the_role_comes_from_the_account_not_from_the_token(client, db):
    """Changing the role in the database takes effect on the next request."""
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    db.execute(text("UPDATE user_account SET role = 'editor' WHERE email = 'amal@example.org'"))
    assert client.get("/api/v1/auth/me", headers=bearer(token)).json()["role"] == "editor"


# --- the student's own languages ---------------------------------------------------

def test_a_student_saves_new_languages_in_their_account(client):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    r = client.patch("/api/v1/auth/me", json={"ui_lang": "fr", "explain_lang": "fr"}, headers=bearer(token))
    assert r.status_code == 200, r.text
    assert (r.json()["ui_lang"], r.json()["explain_lang"]) == ("fr", "fr")
    me = client.get("/api/v1/auth/me", headers=bearer(token)).json()
    assert (me["ui_lang"], me["explain_lang"], me["native_lang"]) == ("fr", "fr", "ar")


def test_one_language_can_change_alone(client):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    r = client.patch("/api/v1/auth/me", json={"ui_lang": "en"}, headers=bearer(token))
    assert (r.json()["ui_lang"], r.json()["explain_lang"]) == ("en", "ar")


def test_an_empty_change_is_refused(client):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    r = client.patch("/api/v1/auth/me", json={}, headers=bearer(token))
    assert r.status_code == 422
    assert code(r) == "nothing_to_update"


@pytest.mark.parametrize("change", [
    {"explain_lang": "ru"},          # Russian is the language being learned
    {"ui_lang": "de"},               # no interface in German
    {"native_lang": "Arabic"},
    {"role": "admin"},               # rights are never self-service
    {"email": "other@example.org"},
    {"target_lang": "en"},
])
def test_a_student_cannot_change_anything_else(client, change):
    token = client.post("/api/v1/auth/register", json=student()).json()["access_token"]
    r = client.patch("/api/v1/auth/me", json=change, headers=bearer(token))
    assert r.status_code == 422
    me = client.get("/api/v1/auth/me", headers=bearer(token)).json()
    assert (me["role"], me["email"], me["explain_lang"], me["target_lang"]) == ("student", "amal@example.org", "ar", "ru")


def test_a_teacher_keeps_the_russian_interface(demo_client):
    token = demo_client.post("/api/v1/auth/register", json=student(email="t@example.org", role="teacher")).json()["access_token"]
    r = demo_client.patch("/api/v1/auth/me", json={"ui_lang": "en"}, headers=bearer(token))
    assert r.status_code == 403
    assert demo_client.get("/api/v1/auth/me", headers=bearer(token)).json()["ui_lang"] == "ru"


def test_changing_languages_needs_a_token(client):
    assert client.patch("/api/v1/auth/me", json={"ui_lang": "en"}).status_code == 401
