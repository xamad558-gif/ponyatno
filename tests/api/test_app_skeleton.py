"""S2: the application shell. Nothing here needs a database."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import OperationalError

from server.core.db import get_session
from server.core.settings import Settings, get_settings

SECRET = "s" * 40


class Body(BaseModel):
    password: str
    age: int


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:1/none")
    monkeypatch.setenv("JWT_SECRET", SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def app(env):
    from server.main import create_app

    application = create_app()

    @application.post("/probe/body")
    def body(payload: Body) -> dict:
        return {}

    @application.get("/probe/crash")
    def crash() -> dict:
        raise RuntimeError("secret detail")

    return application


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


def assert_error(response, status: int, code: str) -> dict:
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    return body["error"]


def test_health_needs_neither_token_nor_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_reports_a_lost_database(app, client):
    class Broken:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    app.dependency_overrides[get_session] = lambda: Broken()
    assert_error(client.get("/ready"), 503, "not_ready")


def test_ready_answers_when_the_database_does(app, client):
    class Working:
        def execute(self, *_):
            return None

    app.dependency_overrides[get_session] = lambda: Working()
    assert client.get("/ready").json() == {"status": "ready"}


def test_an_unknown_route_uses_the_common_shape(client):
    assert_error(client.get("/nowhere"), 404, "not_found")


def test_a_wrong_method_uses_the_common_shape(client):
    assert_error(client.post("/health"), 405, "method_not_allowed")


def test_validation_errors_never_echo_the_input(client):
    response = client.post("/probe/body", json={"password": "hunter2", "age": "old"})
    error = assert_error(response, 422, "validation_error")
    assert error["details"]["errors"]
    assert "hunter2" not in response.text


def test_an_unexpected_error_hides_its_detail(client):
    response = client.get("/probe/crash")
    assert_error(response, 500, "internal_error")
    assert "secret detail" not in response.text


def test_cors_allows_only_the_configured_origin(client):
    def preflight(origin: str):
        return client.options(
            "/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )

    allowed = preflight("http://localhost:5173")
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in preflight("http://evil.example").headers


@pytest.mark.parametrize("secret", ["", "short", "x" * 31])
def test_a_weak_secret_stops_the_start(monkeypatch, secret):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:1/none")
    monkeypatch.setenv("JWT_SECRET", secret)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_a_missing_secret_stops_the_start(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:1/none")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_a_missing_database_url_stops_the_start(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("JWT_SECRET", SECRET)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_origins_are_split_and_trimmed(env, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test,")
    assert Settings(_env_file=None).cors_origin_list == ["http://a.test", "http://b.test"]
