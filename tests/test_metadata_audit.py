"""Structural audit of the mapped schema.

Two levels of checking, deliberately separate:

    metadata audit (this file) — the engineering of the model. Pure Python,
        no database, runs in milliseconds, guards every table anyone adds.
    migration test             — what PostgreSQL actually built: partial
        indexes, NULLS NOT DISTINCT, the lang_code DOMAIN, the sequence,
        pg_trgm. Those are verified by
        ``alembic upgrade head → inspect → downgrade base → upgrade head``.

This file is the permanent guard. It was written after the content subsystem
and before the learner subsystem precisely so that the thirteen tables added
next are held to the same rules without anyone re-reading them by hand.
"""

from __future__ import annotations

from collections import defaultdict

import pytest
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.exc import NoReferencedTableError

import server.models  # noqa: F401 — registers every table
from server.core.base import Base

MAX_IDENTIFIER = 63  # PostgreSQL truncates silently beyond this

metadata = Base.metadata
TABLES = list(metadata.sorted_tables)


def test_expected_tables_are_registered():
    """Catches a model file nobody imported in server/models.py — the classic
    way a table silently vanishes from create_all and autogenerate."""
    names = set(metadata.tables)
    content = {
        "level", "topic", "lesson", "lesson_item",
        "concept", "lexeme", "sentence", "lexeme_sentence",
        "verb_profile", "verb_form",
        "grammar_rule", "dialogue", "dialogue_line", "exercise",
        "content_review",
        "media_asset", "image_spot",
    }
    assert {"user_account"} | content <= names


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_every_foreign_key_declares_ondelete(table):
    """No FK may inherit the default NO ACTION by accident.

    CASCADE for children, RESTRICT for content in use, SET NULL for historical
    records — every one of them a decision, written down.
    """
    for fk in table.foreign_keys:
        assert fk.ondelete is not None, (
            f"{table.name}.{fk.parent.name} → {fk._colspec}: no ON DELETE. "
            f"Choose CASCADE / RESTRICT / SET NULL explicitly."
        )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_foreign_key_targets_exist(table):
    """A ForeignKey('lexeme.id') pointing at a table nobody imported fails
    only at DDL time — here it fails in the test suite instead."""
    for fk in table.foreign_keys:
        try:
            fk.column  # resolves the target
        except NoReferencedTableError as exc:  # pragma: no cover
            pytest.fail(f"{table.name}.{fk.parent.name}: {exc}")


def _is_partial(ix) -> bool:
    """A partial index covers only the rows matching its predicate.

    ``(attempt_id, quiz_question_id) WHERE quiz_question_id IS NOT NULL`` does
    nothing for free-practice rows, so it must not be counted as coverage for
    attempt_id — nor treated as making a plain index on attempt_id redundant.
    """
    return ix.dialect_kwargs.get("postgresql_where") is not None


def _covering_prefixes(table) -> set[str]:
    """Every column that is already the FIRST column of some index-backed
    structure: a full index, a unique constraint, or the primary key.

    A B-tree on (lesson_id, position) serves lookups on lesson_id, so
    demanding a separate index on lesson_id would only add a duplicate to
    maintain. Partial indexes are excluded — see _is_partial.
    """
    prefixes = set()
    for ix in table.indexes:
        if _is_partial(ix):
            continue
        cols = list(ix.columns)
        if cols:
            prefixes.add(cols[0].name)
    for c in table.constraints:
        if isinstance(c, UniqueConstraint) and c.columns:
            prefixes.add(list(c.columns)[0].name)
    if table.primary_key and table.primary_key.columns:
        prefixes.add(list(table.primary_key.columns)[0].name)
    return prefixes


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_every_foreign_key_is_indexed(table):
    """PostgreSQL creates no index for a foreign key.

    Without one, every JOIN is a scan and every delete on the parent scans the
    child table to enforce RESTRICT/CASCADE.
    """
    covered = _covering_prefixes(table)
    for fk in table.foreign_keys:
        col = fk.parent.name
        assert col in covered, (
            f"{table.name}.{col} is a foreign key with no index. "
            f"Add Index('ix_{table.name}_{col}', '{col}') — or make it the "
            f"leading column of an existing composite index."
        )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_check_constraints_are_named(table):
    """The ``ck`` naming convention needs %(constraint_name)s, and an unnamed
    constraint cannot be dropped in downgrade."""
    for c in table.constraints:
        if isinstance(c, CheckConstraint):
            assert c.name is not None, f"{table.name}: unnamed CHECK ({c.sqltext})"
            assert str(c.name).startswith("ck_"), (
                f"{table.name}: CHECK named {c.name!r} does not follow the "
                f"convention"
            )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_identifier_lengths(table):
    """PostgreSQL truncates identifiers at 63 characters, silently. Two long
    names can collapse into one and the migration fails at create time."""
    assert len(table.name) <= MAX_IDENTIFIER, table.name
    for ix in table.indexes:
        assert len(str(ix.name)) <= MAX_IDENTIFIER, ix.name
    for c in table.constraints:
        if c.name is not None:
            assert len(str(c.name)) <= MAX_IDENTIFIER, c.name


def test_constraint_and_index_names_are_globally_unique():
    """Index names are schema-scoped in PostgreSQL: a duplicate is a hard
    error at migration time, not a warning."""
    seen: dict[str, list[str]] = defaultdict(list)
    for table in TABLES:
        for ix in table.indexes:
            seen[str(ix.name)].append(table.name)
        for c in table.constraints:
            if c.name is not None and not isinstance(c, ForeignKeyConstraint):
                seen[str(c.name)].append(table.name)
    clashes = {n: t for n, t in seen.items() if len(t) > 1}
    assert not clashes, f"duplicate identifiers: {clashes}"


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_no_redundant_indexes(table):
    """Two indexes on the same column list cost writes and buy nothing.

    Also flags an index that is a strict prefix of another: (a) is already
    served by (a, b).
    """
    signatures = {}
    for ix in table.indexes:
        if _is_partial(ix):
            continue  # a filtered index is not interchangeable with a full one
        if not ix.columns:
            continue  # expression index (lower(email)): not comparable by columns
        cols = tuple(c.name for c in ix.columns)
        assert cols not in signatures, (
            f"{table.name}: {ix.name} duplicates {signatures[cols]} on {cols}"
        )
        signatures[cols] = ix.name

    for cols, name in signatures.items():
        for other, other_name in signatures.items():
            if cols != other and other[: len(cols)] == cols:
                pytest.fail(
                    f"{table.name}: {name} on {cols} is redundant — "
                    f"{other_name} on {other} already covers it"
                )

    # A UNIQUE constraint and the primary key own an index too. An ordinary
    # index that is a prefix of one is redundant: this is the case the loop
    # above cannot see, because constraints are not in table.indexes. It let
    # seven such indexes into 001_initial.
    owned = {
        tuple(c.name for c in con.columns): con.name or "PRIMARY KEY"
        for con in table.constraints
        if isinstance(con, UniqueConstraint) or con is table.primary_key
    }
    for cols, name in signatures.items():
        for other, other_name in owned.items():
            if other[: len(cols)] == cols:
                pytest.fail(
                    f"{table.name}: {name} on {cols} is redundant — the index "
                    f"behind {other_name} on {other} already serves it"
                )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_tables_have_a_primary_key(table):
    assert table.primary_key.columns, f"{table.name} has no primary key"
