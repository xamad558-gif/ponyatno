"""Shared fixtures.

``support_sql`` hands the two SQL functions that migration 002 creates to
tests that build the schema with ``Base.metadata.create_all`` instead of
Alembic. They are read from the migration itself, never copied, so the test
schema cannot drift from the real one.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

MIGRATION = (
    Path(__file__).resolve().parent.parent
    / "migrations" / "versions" / "002_search_lang_integrity.py"
)


@pytest.fixture(scope="session")
def support_sql() -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("migration_002", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {"create": [module.CREATE_SEARCH_NORM, module.CREATE_IS_LANG_MAP]}
