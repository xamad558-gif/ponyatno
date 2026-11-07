"""Single import point for every mapped table.

Explicit foreign-key types remove the *type-inference* ordering dependency;
importing every model removes the *metadata-resolution* one. A ``ForeignKey``
string is resolved against ``Base.metadata`` when DDL is emitted, so a table
that was never imported simply does not exist as far as ``create_all`` or
Alembic autogenerate is concerned.

Import this module — and nothing else — wherever the full schema is needed::

    # alembic/env.py
    import server.models  # noqa: F401  registers all tables
    from server.core.base import Base

    target_metadata = Base.metadata
"""

from __future__ import annotations

# core (1)
from server.core.models import UserAccount

# content — curriculum (4)
from server.content.models.curriculum import Lesson, LessonItem, Level, Topic

# content — lexical (6)
from server.content.models.lexical import (
    Concept,
    Lexeme,
    LexemeSentence,
    Sentence,
    VerbForm,
    VerbProfile,
    sentence_group_seq,
)

# content — learning material (4)
from server.content.models.material import (
    Dialogue,
    DialogueLine,
    Exercise,
    GrammarRule,
)

# content — workflow (1)
from server.content.models.workflow import ContentReview

# content — pictures (2), added in 003
from server.content.models.media import ImageSpot, MediaAsset
# learner — teacher workspace (7)
from server.learner.models.workspace import (
    Assignment,
    AssignmentUser,
    GroupInvite,
    GroupMember,
    LearningList,
    ListItem,
    StudyGroup,
)

# learner — personal learning (4)
from server.learner.models.personal import (
    Attempt,
    AttemptAnswer,
    LessonProgress,
    ReviewCard,
)

# learner — assessment (2)
from server.learner.models.assessment import Quiz, QuizQuestion

__all__ = [
    "UserAccount",
    "Level",
    "Topic",
    "Lesson",
    "LessonItem",
    "Concept",
    "Lexeme",
    "Sentence",
    "LexemeSentence",
    "VerbProfile",
    "VerbForm",
    "GrammarRule",
    "Dialogue",
    "DialogueLine",
    "Exercise",
    "ContentReview",
    "MediaAsset",
    "ImageSpot",
    "StudyGroup",
    "GroupInvite",
    "GroupMember",
    "LearningList",
    "ListItem",
    "Assignment",
    "AssignmentUser",
    "Attempt",
    "AttemptAnswer",
    "LessonProgress",
    "ReviewCard",
    "Quiz",
    "QuizQuestion",
    "sentence_group_seq",
]
