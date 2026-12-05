"""Learner: reordering a word list in one statement (G2).

Agreed with Ahmed 21.11.2026 (Д-57).

Revision ID: 005_learner_list_order
Revises: 004_revisions_withdrawal

Д-57. ``UNIQUE(learning_list_id, position)`` on ``list_item`` becomes
``DEFERRABLE INITIALLY IMMEDIATE``. Nothing else changes: no column, no table,
no data. Without it PostgreSQL checks uniqueness row by row, so swapping two
words (``SET position = 3 - position``) fails on the first row. A deferrable
constraint is checked at the end of the statement, so one UPDATE reorders the
list. INITIALLY IMMEDIATE keeps the ordinary behaviour for every other
statement: a real duplicate is still rejected at once.

Only Ahmed's table is touched (``list_item``).
"""

from __future__ import annotations

from alembic import op

revision = "005_learner_list_order"
down_revision = "004_revisions_withdrawal"
branch_labels = None
depends_on = None

NAME = "uq_list_item_learning_list_id_position"
COLUMNS = ["learning_list_id", "position"]


def upgrade() -> None:
    op.drop_constraint(op.f(NAME), "list_item", type_="unique")
    op.create_unique_constraint(op.f(NAME), "list_item", COLUMNS,
                                deferrable=True, initially="IMMEDIATE")


def downgrade() -> None:
    op.drop_constraint(op.f(NAME), "list_item", type_="unique")
    op.create_unique_constraint(op.f(NAME), "list_item", COLUMNS)
