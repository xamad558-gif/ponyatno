"""R1: an unsafe address must be refused before any SQL. No database needed."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from _safety import UnsafeTestDatabase, safe_test_dsn

GOOD = "postgresql+psycopg://app:app@localhost:55432/lingualife_test"
APP = "postgresql+psycopg://app:app@localhost:55432/lingualife"
TESTS = Path(__file__).resolve().parent

DB_MODULES = [
    TESTS / "test_migration_roundtrip.py",
    TESTS / "test_migration_003.py",
    TESTS / "content" / "test_lesson_item_constraints.py",
]


def test_a_test_database_is_accepted():
    assert safe_test_dsn({"TEST_DATABASE_URL": GOOD, "DATABASE_URL": APP}) == GOOD


@pytest.mark.parametrize(
    "env",
    [
        pytest.param({}, id="missing"),
        pytest.param({"TEST_DATABASE_URL": ""}, id="empty"),
        pytest.param({"DATABASE_URL": GOOD}, id="database-url-is-not-a-fallback"),
        pytest.param({"TEST_DATABASE_URL": APP}, id="application-database"),
        pytest.param({"TEST_DATABASE_URL": "not a url"}, id="unparsable"),
        pytest.param(
            {"TEST_DATABASE_URL": "postgresql+psycopg://app:app@localhost:55432/_test"},
            id="suffix-only",
        ),
        pytest.param(
            {"TEST_DATABASE_URL": "postgresql+psycopg://app:app@localhost:55432/test"},
            id="no-suffix",
        ),
        pytest.param(
            {"TEST_DATABASE_URL": "postgresql+psycopg://app:app@localhost:55432/"},
            id="no-database",
        ),
        pytest.param({"TEST_DATABASE_URL": "sqlite:///x_test"}, id="not-postgres"),
        pytest.param(
            {"TEST_DATABASE_URL": GOOD + "?dbname=lingualife"}, id="dbname-override"
        ),
        pytest.param({"TEST_DATABASE_URL": GOOD + "?service=prod"}, id="service-override"),
        pytest.param({"TEST_DATABASE_URL": GOOD + "?host=prod"}, id="host-override"),
        pytest.param(
            {"TEST_DATABASE_URL": GOOD, "DATABASE_URL": GOOD}, id="same-as-application"
        ),
    ],
)
def test_unsafe_addresses_are_refused(env):
    with pytest.raises(UnsafeTestDatabase):
        safe_test_dsn(env)


@pytest.mark.parametrize("path", DB_MODULES, ids=lambda p: p.name)
def test_database_modules_refuse_before_any_sql(path, monkeypatch):
    """Importing the module is enough: nothing may connect or call Alembic."""
    calls = []
    monkeypatch.setattr("subprocess.run", lambda *a, **k: calls.append(a))
    monkeypatch.setattr("sqlalchemy.create_engine", lambda *a, **k: calls.append(a))
    monkeypatch.setenv("TEST_DATABASE_URL", APP)

    spec = importlib.util.spec_from_file_location(f"guard_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    with pytest.raises(UnsafeTestDatabase):
        spec.loader.exec_module(module)

    assert calls == []
