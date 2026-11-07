"""Custom PostgreSQL types.

``lang_code`` is a DOMAIN, not a table and not a Python alias. One definition
governs every language column in the schema (``lexeme.lang``,
``sentence.lang``, ``user_account.explain_lang`` …), so adding Chinese is one
line in one migration instead of an ``ALTER`` on every table.

``create_type=False`` is deliberate: SQLAlchemy will NOT emit
``CREATE DOMAIN`` on its own. The domain is created and dropped explicitly in
``001_initial`` so that ordering is under our control —

    upgrade:   CREATE EXTENSION → CREATE DOMAIN → tables → constraints → indexes
    downgrade: indexes → tables → DROP DOMAIN → DROP EXTENSION

Dropping the domain before the columns that use it fails, and autogenerate
does not know that.
"""

from __future__ import annotations

from sqlalchemy import Text
from sqlalchemy.dialects.postgresql import DOMAIN

from .constants import SUPPORTED_LANGS

_LANG_CHECK = " OR ".join(f"VALUE = '{code}'" for code in SUPPORTED_LANGS)

lang_code = DOMAIN(
    "lang_code",
    Text(),
    check=_LANG_CHECK,
    not_null=True,
    create_type=False,
)

CREATE_LANG_CODE_DOMAIN = (
    f"CREATE DOMAIN lang_code AS text NOT NULL "
    f"CONSTRAINT ck_lang_code_supported CHECK ({_LANG_CHECK})"
)
DROP_LANG_CODE_DOMAIN = "DROP DOMAIN IF EXISTS lang_code"
