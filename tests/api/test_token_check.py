"""S2: ``get_current_user`` against real rows in the test database.

Tokens are signed here because issuing them belongs to ``/auth/*``.
"""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.core.auth import get_current_user, require_roles
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings

DSN = safe_test_dsn()
SECRET = "s" * 40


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
def conn(engine):
    with engine.connect() as connection:
        trans = connection.begin()
        yield connection
        trans.rollback()


@pytest.fixture
def client(conn):
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/me")
    def me(user=Depends(get_current_user)) -> dict:
        return {"id": user.id}

    @app.get("/editors")
    def editors(user=Depends(require_roles("editor", "admin"))) -> dict:
        return {"id": user.id}

    def session():
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, database_url=DSN, jwt_secret=SECRET
    )
    return TestClient(app, raise_server_exceptions=False)


def make_user(conn, role: str = "student", active: bool = True) -> int:
    explain = "ru" if role != "student" else "ar"
    return conn.execute(
        text(
            "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, "
            "ui_lang, explain_lang, is_active) "
            "VALUES (:e, 'x', 'User', :r, 'ar', :x, :x, :a) RETURNING id"
        ),
        {"e": f"{role}-{active}@x.org", "r": role, "x": explain, "a": active},
    ).scalar_one()


def token(sub, *, secret: str = SECRET, algorithm: str = "HS256", minutes: int = 5, **claims) -> str:
    payload = {"sub": str(sub), "exp": datetime.now(UTC) + timedelta(minutes=minutes), **claims}
    return jwt.encode(payload, secret, algorithm=algorithm)


def get(client, value: str | None, path: str = "/me"):
    headers = {"Authorization": f"Bearer {value}"} if value is not None else {}
    return client.get(path, headers=headers)


def assert_unauthorized(response) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert response.headers["www-authenticate"] == "Bearer"


def test_a_valid_token_finds_its_user(client, conn):
    user = make_user(conn)
    response = get(client, token(user))
    assert response.status_code == 200
    assert response.json() == {"id": user}


def test_no_token(client):
    assert_unauthorized(get(client, None))


def test_a_malformed_header(client):
    assert_unauthorized(client.get("/me", headers={"Authorization": "Basic abc"}))


def test_garbage(client):
    assert_unauthorized(get(client, "not-a-token"))


def test_an_expired_token(client, conn):
    assert_unauthorized(get(client, token(make_user(conn), minutes=-1)))


def test_a_token_signed_with_another_secret(client, conn):
    assert_unauthorized(get(client, token(make_user(conn), secret="o" * 40)))


def test_an_unsigned_token_is_refused(client, conn):
    forged = jwt.encode(
        {"sub": str(make_user(conn)), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        None,
        algorithm="none",
    )
    assert_unauthorized(get(client, forged))


def test_another_algorithm_is_refused(client, conn):
    assert_unauthorized(get(client, token(make_user(conn), algorithm="HS512")))


def test_a_token_without_expiry_is_refused(client, conn):
    assert_unauthorized(get(client, jwt.encode({"sub": str(make_user(conn))}, SECRET, "HS256")))


def test_a_token_without_subject_is_refused(client):
    expires = datetime.now(UTC) + timedelta(minutes=5)
    assert_unauthorized(get(client, jwt.encode({"exp": expires}, SECRET, "HS256")))


def test_a_non_numeric_subject_is_refused(client):
    assert_unauthorized(get(client, token("abc")))


def test_an_unknown_user(client):
    assert_unauthorized(get(client, token(2_000_000_000)))


def test_a_deactivated_user(client, conn):
    assert_unauthorized(get(client, token(make_user(conn, active=False))))


def test_a_role_is_required_where_declared(client, conn):
    response = get(client, token(make_user(conn)), "/editors")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_an_allowed_role_passes(client, conn):
    assert get(client, token(make_user(conn, "editor")), "/editors").status_code == 200
