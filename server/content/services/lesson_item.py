"""Business rules that need to read other tables.

The division of labour, fixed for the whole project:

    Ограничения целостности внутри одной записи контролируются СУБД,
    а бизнес-правила, требующие обращения к связанным сущностям,
    проверяются на уровне сервисного слоя.

A ``CHECK`` cannot query another table, and we deliberately use no triggers:
hidden logic inside the database is harder to read, test and explain than the
same rule written here. So everything below is a rule that spans rows.

Every invariant in this module has a matching test.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.constants import LessonItemType, PartOfSpeech
from ..models.curriculum import Lesson, LessonItem, Topic
from ..models.lexical import Lexeme, VerbProfile
from ..models.material import Dialogue, Exercise


class InvalidItem(Exception):
    """A cross-table rule was violated. Maps to HTTP 422."""


# --- lesson items ------------------------------------------------------------

class LessonItemService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        *,
        lesson_id: int,
        item_type: str,
        position: int,
        options: dict | None = None,
        **refs: int | None,
    ) -> LessonItem:
        """Create one lesson item after checking what the database cannot.

        The database already guarantees: exactly one reference, and the
        reference matching the declared type. What it cannot see from
        ``lesson_item`` is the *kind* of lexeme being pointed at.
        """
        if item_type == LessonItemType.VERB:
            lexeme_id = refs.get("lexeme_id")
            lexeme = self.session.get(Lexeme, lexeme_id) if lexeme_id else None
            if lexeme is None:
                raise InvalidItem("lexeme_id does not exist")
            if lexeme.pos != PartOfSpeech.VERB:
                raise InvalidItem(
                    f"item_type='verb' requires a lexeme with pos='verb', "
                    f"got pos={lexeme.pos!r}"
                )
            profile = self.session.get(VerbProfile, lexeme_id)
            if profile is None:
                raise InvalidItem(
                    "item_type='verb' requires a verb_profile for this lexeme"
                )

        # item_type='vocabulary' intentionally has NO restriction on pos.
        # A verb may be taught as plain vocabulary — читать for its meaning —
        # long before the lesson that teaches its conjugation. The difference
        # between 'vocabulary' and 'verb' is a teaching mode, not a part of
        # speech.

        item = LessonItem(
            lesson_id=lesson_id,
            item_type=item_type,
            position=position,
            options=options,
            **refs,
        )
        self.session.add(item)
        self.session.flush()
        return item


# --- aspect pairs ------------------------------------------------------------

class VerbProfileService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def set_aspect_pair(self, *, lexeme_id: int, pair_lexeme_id: int) -> None:
        """Link делать (НСВ) ↔ сделать (СВ).

        The database only guarantees a verb is not its own pair. It cannot
        check that the partner is a verb, in the same language, with a profile
        of the opposite aspect.
        """
        profile = self.session.get(VerbProfile, lexeme_id)
        if profile is None:
            raise InvalidItem("verb_profile does not exist")

        lexeme = self.session.get(Lexeme, lexeme_id)
        pair = self.session.get(Lexeme, pair_lexeme_id)
        if pair is None:
            raise InvalidItem("pair lexeme does not exist")
        if pair.pos != PartOfSpeech.VERB:
            raise InvalidItem("aspect pair must be a verb")
        if pair.lang != lexeme.lang:
            raise InvalidItem("aspect pair must be in the same language")

        pair_profile = self.session.get(VerbProfile, pair_lexeme_id)
        if pair_profile is None:
            raise InvalidItem("aspect pair must have a verb_profile")
        if pair_profile.aspect == profile.aspect:
            raise InvalidItem(
                f"aspect pair must have the opposite aspect "
                f"(both are {profile.aspect!r})"
            )

        profile.aspect_pair_id = pair_lexeme_id
        self.session.flush()

    # Reciprocity (делать → сделать AND сделать → делать) is enforced at
    # publish time, not here: requiring it on the first write would make the
    # very first link impossible to create.


# --- placement consistency ---------------------------------------------------

class PlacementService:
    """Level and topic are duplicated on several content tables so the hot
    generator query ``WHERE level_code = ? AND grammar_code = ?`` needs no
    joins. Duplication needs an invariant, or the generator will happily build
    an A1 test out of A2 material.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def check_exercise(self, exercise: Exercise) -> None:
        if exercise.lesson_id is not None:
            lesson = self.session.get(Lesson, exercise.lesson_id)
            if lesson is None:
                raise InvalidItem("lesson_id does not exist")
            topic = self.session.get(Topic, lesson.topic_id)
            if exercise.topic_id is not None and exercise.topic_id != lesson.topic_id:
                raise InvalidItem(
                    "exercise.topic_id must match the topic of its lesson"
                )
            if exercise.level_code != topic.level_code:
                raise InvalidItem(
                    "exercise.level_code must match the level of its lesson"
                )
        elif exercise.topic_id is not None:
            topic = self.session.get(Topic, exercise.topic_id)
            if topic is None:
                raise InvalidItem("topic_id does not exist")
            if exercise.level_code != topic.level_code:
                raise InvalidItem(
                    "exercise.level_code must match the level of its topic"
                )

    def check_dialogue(self, dialogue: Dialogue) -> None:
        topic = self.session.get(Topic, dialogue.topic_id)
        if topic is None:
            raise InvalidItem("topic_id does not exist")
        if dialogue.level_code != topic.level_code:
            raise InvalidItem(
                "dialogue.level_code must match the level of its topic"
            )


# --- answer grading ----------------------------------------------------------

def grade(session: Session, *, exercise_id: int, answer: dict) -> bool:
    """Compute correctness on the server, from ``exercise.correct``.

    The client never supplies the verdict. In ``answer_mode='client'`` it
    receives the validation data and shows instant feedback, but what it
    submits is the *answer* — exercise_id, item_instance_id, client_token,
    answer — and the server decides. An ``is_correct`` flag arriving from a
    browser is a display artefact, not a fact, and must never be written to
    attempt_answer as one. The comparison itself lives in ``grading.check``.
    """
    from .grading import UnknownExercise, check

    exercise = session.execute(
        select(Exercise).where(Exercise.id == exercise_id)
    ).scalar_one_or_none()
    if exercise is None:
        raise InvalidItem("exercise_id does not exist")
    try:
        return check(session, exercise_id, answer).is_correct
    except UnknownExercise:
        return exercise.correct == answer
