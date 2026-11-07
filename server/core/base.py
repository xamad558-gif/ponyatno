"""Declarative base and shared column mixins.

Everything in the schema — both subsystems — inherits from this ``Base`` and
shares one ``MetaData``, one naming convention and one Alembic history.

Keep this file small. It holds the base, the convention and the mixins; value
sets live in ``constants.py`` and custom types in ``db_types.py``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Identity, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Without an explicit convention, Alembic invents names for indexes, unique
# constraints and CHECKs. Those names cannot be reproduced in ``downgrade``,
# which is exactly what breaks the upgrade → downgrade → upgrade cycle.
#
# ``column_0_N_name`` (all columns) is used for indexes and unique constraints
# because most of ours are composite. Foreign keys stay on ``column_0_name``:
# every FK in this schema is single-column, so the longer form would only
# push names toward PostgreSQL's 63-character identifier limit for nothing.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdMixin:
    """``bigint GENERATED ALWAYS AS IDENTITY`` surrogate key.

    Chosen over uuid: smaller and sequential, so B-tree indexes on the
    high-write tables (``attempt_answer``) stay compact. Do not combine with
    ``autoincrement`` or an explicit ``Sequence`` — Identity alone.
    """

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )


class TimestampMixin:
    """UTC creation and modification times.

    ``updated_at`` is maintained by the application layer (SQLAlchemy's
    ``onupdate``), not by a database trigger. The rule that makes this safe:
    **every write goes through the application.** Bulk SQL run by hand will
    not refresh it.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
