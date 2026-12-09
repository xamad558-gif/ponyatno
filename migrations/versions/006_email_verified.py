"""Learner: e-mail confirmation on sign-up.

Revision ID: 006_email_verified
Revises: 005_learner_list_order

One nullable column on ``user_account``: ``email_verified_at``. No table is
added (the schema stays at its frozen set of tables). The server default
``now()`` confirms every existing account and every account made by an
administrator, the demo or the seed; only a student who signs up while
confirmation is on starts with NULL, until they open the link.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "006_email_verified"
down_revision = "005_learner_list_order"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_account", sa.Column(
        "email_verified_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()))


def downgrade() -> None:
    op.drop_column("user_account", "email_verified_at")
