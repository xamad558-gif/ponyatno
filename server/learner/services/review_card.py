"""Spaced review of words (SM-2, ФТ-7).

A card is created when a student finishes a lesson (its words) and when a
teacher sets a word list. Each review is graded by the student: again, hard,
good or easy. SM-2 then sets the next date — a word that keeps coming back
right is shown more and more rarely, a forgotten one comes back at once.

The platform teaches Russian, so a card is only ever for a Russian word: a
translation lexeme (Arabic, English, French) is refused here, because the
database cannot tell it from a Russian one (gap G1).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ...content.services import question_bank as bank
from ...core.constants import CardStatus, CardType
from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.personal import ReviewCard

GRADES = {"again": 1, "hard": 3, "good": 4, "easy": 5}
MIN_EASE, MAX_EASE = 1.3, 3.0
RELEARN = timedelta(minutes=10)
SESSION_SIZE = 20


class NotRussian(ValueError):
    """A review card must be about a Russian word."""


@dataclass(frozen=True)
class Schedule:
    ease: float
    interval_days: int
    repetitions: int
    lapses: int


def sm2(current: Schedule, quality: int) -> Schedule:
    """One SM-2 step. ``quality`` is 0–5; below 3 the word was not recalled."""
    q = max(0, min(5, quality))
    ease = current.ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)
    ease = round(max(MIN_EASE, min(MAX_EASE, ease)), 2)
    if q < 3:
        return Schedule(ease, 0, 0, current.lapses + 1)
    repetitions = current.repetitions + 1
    if repetitions == 1:
        interval = 1
    elif repetitions == 2:
        interval = 6
    else:
        interval = max(1, round(current.interval_days * ease))
    return Schedule(ease, interval, repetitions, current.lapses)


class ReviewCardService:
    def __init__(self, session: Session, clock: Callable[[], datetime] | None = None) -> None:
        self.session = session
        self.now = clock or (lambda: datetime.now(UTC))

    def add_words(self, user_id: int, lexeme_ids: Iterable[int]) -> int:
        """Meaning cards for these words, due now. Existing cards are kept as they are."""
        ids = list(dict.fromkeys(lexeme_ids))
        for lexeme_id in ids:
            if not bank.is_russian_word(self.session, lexeme_id):
                raise NotRussian(lexeme_id)
        if not ids:
            return 0
        now = self.now()
        result = self.session.execute(
            insert(ReviewCard)
            .values([{"user_id": user_id, "card_type": CardType.MEANING, "lexeme_id": i, "due_at": now,
                      "created_at": now, "updated_at": now} for i in ids])
            .on_conflict_do_nothing(
                index_elements=["user_id", "lexeme_id", "card_type"],
                index_where=ReviewCard.lexeme_id.is_not(None),
            )
        )
        return result.rowcount or 0

    def due_now(self, user_id: int, lexeme_ids: Iterable[int]) -> int:
        """Bring these words' cards forward to now, keeping their history.

        Homework asks for a review today: a word the student already met in a
        lesson may be scheduled days ahead, and the list could not be done
        before then. Only the date moves; interval and ease stay, so the next
        grade continues the student's own schedule."""
        ids = list(dict.fromkeys(lexeme_ids))
        if not ids:
            return 0
        now = self.now()
        result = self.session.execute(
            update(ReviewCard)
            .where(ReviewCard.user_id == user_id, ReviewCard.lexeme_id.in_(ids),
                   ReviewCard.card_type == CardType.MEANING, ReviewCard.due_at > now)
            .values(due_at=now, updated_at=now)
        )
        return result.rowcount or 0

    def due(self, user: UserAccount, limit: int = SESSION_SIZE) -> list[ReviewCard]:
        return list(self.session.scalars(
            select(ReviewCard)
            # A suspended card (its word or rule was withdrawn) keeps its history
            # but is not offered (Д-61а).
            .where(ReviewCard.user_id == user.id, ReviewCard.status == CardStatus.ACTIVE,
                   ReviewCard.due_at <= self.now())
            .order_by(ReviewCard.due_at, ReviewCard.id)
            .limit(limit)
        ))

    def counts(self, user: UserAccount) -> tuple[int, int, datetime | None]:
        """(due now, all cards, next due date after now)."""
        cards = self.session.scalars(select(ReviewCard).where(ReviewCard.user_id == user.id, ReviewCard.status == CardStatus.ACTIVE)
        ).all()
        now = self.now()
        later = [c.due_at for c in cards if c.due_at > now]
        return sum(c.due_at <= now for c in cards), len(cards), min(later) if later else None

    def review(self, user: UserAccount, card_id: int, grade: str) -> ReviewCard:
        card = self.session.get(ReviewCard, card_id)
        if card is None or card.user_id != user.id:
            raise ApiError(404, "card_not_found", "Card not found.")
        if grade not in GRADES:
            raise ApiError(422, "grade_invalid", "Grade must be again, hard, good or easy.")
        step = sm2(Schedule(float(card.ease), card.interval_days, card.repetitions, card.lapses), GRADES[grade])
        now = self.now()
        card.ease = Decimal(f"{step.ease:.2f}")
        card.interval_days = step.interval_days
        card.repetitions = step.repetitions
        card.lapses = step.lapses
        card.last_reviewed_at = now
        card.due_at = now + (RELEARN if step.interval_days == 0 else timedelta(days=step.interval_days))
        self.session.flush()
        return card
