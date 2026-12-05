"""Learner-side rules that read content tables (agreed with Ahmed 21.11.2026).

Same division of labour as ``server/content/services`` (Д-15): a CHECK cannot
read another table and we use no triggers, so these rules live here, and each
has a test (``tests/integration/test_subsystems.py``). Д-39 (G1), the third
rule of the package, is already in ``ReviewCardService`` (``NotRussian``).

* ``suspend_cards`` - Д-61 (а), Д-52: withdrawing a word or a grammar rule
  suspends its cards; history stays, the queue skips them.
* ``reorder_list`` - Д-57 (G2): the new order in one statement.

Functions take a SQLAlchemy ``Connection`` or ``Session`` and never commit:
the caller owns the transaction.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text


class ListMismatch(Exception):
    """The new order is not a permutation of the words in the list. HTTP 422."""


def suspend_cards(db, *, lexeme_id: int | None = None,
                  grammar_rule_id: int | None = None) -> int:
    """Д-61 (а): suspend the cards of a withdrawn word or rule.

    For a word this includes the cards on its verb forms. Already suspended
    cards keep their original ``suspended_at``. Returns the number suspended.
    """
    if (lexeme_id is None) == (grammar_rule_id is None):
        raise ValueError("give exactly one of lexeme_id, grammar_rule_id")
    if lexeme_id is not None:
        where = ("(lexeme_id = :id OR verb_form_id IN "
                 "(SELECT id FROM verb_form WHERE verb_lexeme_id = :id))")
        key = lexeme_id
    else:
        where, key = "grammar_rule_id = :id", grammar_rule_id
    res = db.execute(text(
        "UPDATE review_card SET status = 'suspended', suspended_at = now() "
        f"WHERE status = 'active' AND {where}"), {"id": key})
    return res.rowcount


def reorder_list(db, *, learning_list_id: int, lexeme_ids: Sequence[int]) -> None:
    """Д-57: positions 1..n in the given order, in one UPDATE."""
    current = {r[0] for r in db.execute(text(
        "SELECT lexeme_id FROM list_item WHERE learning_list_id = :l"),
        {"l": learning_list_id})}
    if set(lexeme_ids) != current or len(lexeme_ids) != len(current):
        raise ListMismatch(learning_list_id)
    db.execute(text(
        "UPDATE list_item i SET position = o.pos "
        "FROM unnest(CAST(:ids AS bigint[])) WITH ORDINALITY AS o(lexeme_id, pos) "
        "WHERE i.learning_list_id = :l AND i.lexeme_id = o.lexeme_id"),
        {"l": learning_list_id, "ids": list(lexeme_ids)})
