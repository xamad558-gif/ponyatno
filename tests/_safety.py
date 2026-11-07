"""The only place a test may get a database address from.

Migration tests run ``downgrade base``, which drops every application table.
They used to read ``DATABASE_URL``, the variable the README tells developers
to point at the real database, so following the README could wipe it (finding
R1 of the 2026-11-05 review).

``safe_test_dsn()`` runs at import time in every module that touches a
database, so an unsafe address stops the run before any connection is opened.
Missing configuration is an error, never a default and never a skip.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

TEST_SUFFIX = "_test"

# libpq lets these replace the database or host named in the URL, so a URL
# ending in ``_test`` could still connect somewhere else.
OVERRIDING_PARAMS = {"dbname", "database", "service", "host", "hostaddr", "port"}


class UnsafeTestDatabase(RuntimeError):
    """The configured address is not provably a disposable test database."""


def _target(url) -> tuple[str | None, int | None, str | None]:
    return url.host, url.port, url.database


def safe_test_dsn(env: Mapping[str, str] | None = None) -> str:
    """Return ``TEST_DATABASE_URL`` after proving it is safe to destroy."""
    env = os.environ if env is None else env

    raw = env.get("TEST_DATABASE_URL")
    if not raw:
        raise UnsafeTestDatabase(
            "TEST_DATABASE_URL is not set. Database tests refuse to run "
            "without an explicit test database; see .env.example."
        )

    try:
        url = make_url(raw)
    except ArgumentError as exc:
        raise UnsafeTestDatabase("TEST_DATABASE_URL cannot be parsed.") from exc

    if not url.drivername.startswith("postgresql"):
        raise UnsafeTestDatabase("TEST_DATABASE_URL must point at PostgreSQL.")

    name = url.database or ""
    if not name.endswith(TEST_SUFFIX) or name == TEST_SUFFIX:
        raise UnsafeTestDatabase(
            f"Database {name!r} does not end in {TEST_SUFFIX!r}; refusing to "
            "run tests that may drop its tables."
        )

    overrides = OVERRIDING_PARAMS.intersection(key.lower() for key in url.query)
    if overrides:
        raise UnsafeTestDatabase(
            f"TEST_DATABASE_URL must not set {sorted(overrides)} in its query "
            "string: they can redirect the connection to another database."
        )

    app_raw = env.get("DATABASE_URL")
    if app_raw:
        try:
            same = _target(make_url(app_raw)) == _target(url)
        except ArgumentError:
            same = False
        if same:
            raise UnsafeTestDatabase(
                "TEST_DATABASE_URL and DATABASE_URL name the same database."
            )

    return raw
