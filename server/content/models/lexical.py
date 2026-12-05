"""content group 2/5 — lexical: concept, lexeme, sentence, lexeme_sentence,
verb_profile, verb_form.

Tables 6–11 of 31. Owner: content subsystem.

The core idea of this group: **Russian is not a privileged column.** A
``concept`` has no language; a ``lexeme`` is that concept realised in one
language. "Translation" is not a field, it is a query — every lexeme sharing
a ``concept_id``. Adding Chinese means inserting rows, not altering tables.

The direction a user learns (``target_lang`` / ``explain_lang``) lives on
``user_account``, not in this schema. V1 fixes it to 'ru'; the tables do not
know that.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Computed,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import (
    LexemeStatus,
    Aspect,
    Gender,
    Number,
    PartOfSpeech,
    PublishStatus,
    Tense,
    enum_check,
    stress_checks,
)
from ...core.db_types import lang_code

# Translations of one sentence share a group id. It is a logical grouping key,
# not a foreign key: no sentence_group table exists, because the group has no
# attributes of its own.
#
# The sequence exists, but is deliberately NOT the column default. If it were,
# inserting three translations without an explicit group_id would silently
# produce three different groups — the exact bug we are guarding against.
# With no default, the same mistake raises NOT NULL immediately.
#
# The service allocates once and reuses:
#     gid = session.execute(sentence_group_seq.next_value()).scalar()
#     for lang, text in translations: Sentence(group_id=gid, ...)
#
# Alembic autogenerate does not detect sequences: CREATE/DROP SEQUENCE is
# written by hand in 001_initial, alongside the extension and the domain.
sentence_group_seq = Sequence("sentence_group_seq", metadata=Base.metadata)


class Concept(Base, IdMixin, TimestampMixin):
    """A meaning, independent of any language.

    The image belongs here, not on the lexeme: a picture of a window is the
    same picture whatever language names it.
    """

    __tablename__ = "concept"

    slug: Mapped[str] = mapped_column(Text, nullable=False)
    topic_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="SET NULL")
    )
    level_code: Mapped[str | None] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT")
    )
    # 003: a real picture row instead of a bare storage key, so the picture
    # carries alt text and a license and can be reused (Д-45).
    image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )
    note: Mapped[str | None] = mapped_column(Text)

    lexemes: Mapped[list["Lexeme"]] = relationship(
        back_populates="concept", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("slug"),
        Index("ix_concept_topic_id", "topic_id"),
        Index("ix_concept_level_code", "level_code"),
        Index("ix_concept_image_id", "image_id"),
    )


class Lexeme(Base, IdMixin, TimestampMixin):
    """One concept realised in one language.

    A verb is a lexeme with ``pos = 'verb'`` plus a :class:`VerbProfile`; it
    is not a separate entity, so lists, lessons and review cards can point at
    words and verbs through the same foreign key.
    """

    __tablename__ = "lexeme"

    concept_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("concept.id", ondelete="CASCADE"), nullable=False
    )
    lang: Mapped[str] = mapped_column(lang_code)

    form: Mapped[str] = mapped_column(Text, nullable=False)
    # Display form carrying the stress mark (сто́л). Never searched: the
    # combining acute is an invisible character that would break matching.
    stressed_form: Mapped[str | None] = mapped_column(Text)

    pos: Mapped[str] = mapped_column(Text, nullable=False)
    gender: Mapped[str | None] = mapped_column(Text)
    plural_form: Mapped[str | None] = mapped_column(Text)
    transliteration: Mapped[dict | None] = mapped_column(JSONB)
    audio_key: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)

    # Order of the meanings of one concept in one language: 1 is the main
    # one, shown first (дядя -> 1: خال, 2: عم). Not UNIQUE on purpose - an
    # editor may briefly give two meanings the same number; the API sorts by
    # ORDER BY position, id, which is deterministic either way.
    position: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="1"
    )

    # Normalised search key for all three languages (002): lower-case, ё -> е,
    # French accents and ligatures folded, Arabic harakat/tatweel removed and
    # the hamza-carrying alef variants unified. й and и stay different letters
    # (мой is not мои). One SQL function, search_norm(), is used here AND by
    # the query, so the two can never drift apart.
    #
    # Trap: CREATE OR REPLACE FUNCTION does NOT recompute stored values of a
    # generated column. Any change to search_norm() must rebuild this column
    # in the same migration; tests/test_search_norm.py compares the column to
    # the function over every row.
    search_form: Mapped[str] = mapped_column(
        Text, Computed("search_norm(form)", persisted=True)
    )

    # 004: a word that students have seen is withdrawn, never deleted (Д-52).
    # The default keeps imports and inserts that do not mention it working.
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=LexemeStatus.ACTIVE.value,
        comment="active | withdrawn - опубликованное не удаляют (Д-52)",
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    concept: Mapped[Concept] = relationship(back_populates="lexemes")
    verb_profile: Mapped["VerbProfile | None"] = relationship(
        back_populates="lexeme",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="VerbProfile.lexeme_id",
    )

    __table_args__ = (
        UniqueConstraint("concept_id", "lang", "form"),
        enum_check("status", LexemeStatus, name="status_known"),
        CheckConstraint(
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
            name="withdrawn_at_matches_status",
        ),
        enum_check("pos", PartOfSpeech, name="pos_valid"),
        enum_check("gender", Gender, name="gender_valid"),
        CheckConstraint(
            "gender IS NULL OR pos IN ('noun', 'adj', 'pronoun')",
            name="gender_allowed_pos",
        ),
        CheckConstraint("position > 0", name="position_positive"),
        *stress_checks("form", "stressed_form"),
        # Serves "all meanings of this concept in this language, in order".
        Index("ix_lexeme_concept_id_lang_position", "concept_id", "lang", "position"),
        # Trigram index for dictionary search. Requires pg_trgm, created in
        # 001_initial before this index.
        Index(
            "ix_lexeme_search_form_trgm",
            "search_form",
            postgresql_using="gin",
            postgresql_ops={"search_form": "gin_trgm_ops"},
        ),
    )


class Sentence(Base, IdMixin, TimestampMixin):
    """One sentence in one language. Translations share ``group_id``."""

    __tablename__ = "sentence"

    # No server default on purpose — see the note on sentence_group_seq.
    group_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    lang: Mapped[str] = mapped_column(lang_code)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    stressed_text: Mapped[str | None] = mapped_column(Text)
    # Inflection markup for the UI: the changeable part of a word in square
    # brackets, ``Я уч[у́сь] в университе́т[е].``. It repeats the text, so a
    # CHECK ties it back: brackets and stress removed, it must equal ``text``.
    # ``text`` itself stays clean - search and speech synthesis read it.
    marked_text: Mapped[str | None] = mapped_column(Text)
    audio_key: Mapped[str | None] = mapped_column(Text)
    level_code: Mapped[str | None] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=PublishStatus.DRAFT
    )

    __table_args__ = (
        # One sentence per language per group. Without this, two Arabic
        # translations of the same sentence can coexist and the UI picks one
        # at random.
        # (group_id, lang) also serves every lookup by group_id alone.
        UniqueConstraint("group_id", "lang"),
        enum_check("status", PublishStatus, name="status_valid"),
        *stress_checks("text", "stressed_text"),
        CheckConstraint(
            "marked_text IS NULL OR replace(replace(replace(marked_text, '[', ''), "
            "']', ''), chr(769), '') = \"text\"",
            name="marked_text_matches",
        ),
        Index("ix_sentence_level_code", "level_code"),
    )


class LexemeSentence(Base, TimestampMixin):
    """Which words a sentence illustrates.

    Composite primary key: duplicate links are impossible without a separate
    unique constraint.
    """

    __tablename__ = "lexeme_sentence"

    lexeme_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("lexeme.id", ondelete="CASCADE"),
        primary_key=True,
    )
    sentence_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sentence.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # 'target' marks the word this sentence is teaching *in this link* — it
    # is a property of the lexeme↔sentence pair, not of the sentence. The same
    # sentence can be the target example for открывать in a verb lesson and
    # for окно in a vocabulary lesson, so never add
    # UNIQUE(sentence_id) WHERE role='target': that would block reuse.
    # The contract's target_lexeme_id comes from the current context.
    role: Mapped[str] = mapped_column(Text, nullable=False, default="example")
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")

    __table_args__ = (
        enum_check("role", ("target", "example", "collocation"), name="role_valid"),
        CheckConstraint("position > 0", name="position_positive"),
        Index("ix_lexeme_sentence_sentence_id", "sentence_id"),
    )


class VerbProfile(Base, TimestampMixin):
    """Verb-specific data. One row per verb lexeme; the lexeme id is the key.

    Deliberately a separate table, not columns on ``lexeme``: nine columns
    that are NULL for every noun is not a schema, it is a habit.
    """

    __tablename__ = "verb_profile"

    lexeme_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("lexeme.id", ondelete="CASCADE"),
        primary_key=True,
    )
    aspect: Mapped[str] = mapped_column(Text, nullable=False)
    # The other member of the нсв/св pair. Stored from day one, taught later:
    # the column costs nothing now, a migration later costs a lot.
    aspect_pair_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="SET NULL")
    )
    reflexive: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    # Generation inputs: forms are built from the stems and the pattern, not
    # from the infinitive ending (писать → пишу breaks any ending rule).
    conjugation_pattern: Mapped[str | None] = mapped_column(Text)
    present_stem: Mapped[str | None] = mapped_column(Text)
    past_stem: Mapped[str | None] = mapped_column(Text)
    government: Mapped[str | None] = mapped_column(Text)  # 'кому? — дат.'
    is_irregular: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    icon: Mapped[str | None] = mapped_column(Text)

    lexeme: Mapped[Lexeme] = relationship(
        back_populates="verb_profile", foreign_keys=[lexeme_id]
    )

    __table_args__ = (
        enum_check("aspect", Aspect, name="aspect_valid"),
        # A verb cannot be its own aspect pair.
        CheckConstraint(
            "aspect_pair_id IS NULL OR aspect_pair_id <> lexeme_id",
            name="pair_not_self",
        ),
        Index("ix_verb_profile_aspect_pair_id", "aspect_pair_id"),
    )


class VerbForm(Base, IdMixin, TimestampMixin):
    """One inflected form.

    Rows, not columns. ``я_form``/``ты_form``/… as fixed columns would make
    adding the past tense a schema change; here it is six inserts.

    Shape of the data:

        present / future : person 1|2|3, number sg|pl, gender NULL
        past singular    : person NULL,  number sg,    gender m|f|n
        past plural      : person NULL,  number pl,    gender NULL
    """

    __tablename__ = "verb_form"

    verb_lexeme_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="CASCADE"), nullable=False
    )
    tense: Mapped[str] = mapped_column(Text, nullable=False)
    person: Mapped[int | None] = mapped_column(Integer)
    number: Mapped[str] = mapped_column(Text, nullable=False)
    gender: Mapped[str | None] = mapped_column(Text)

    form: Mapped[str] = mapped_column(Text, nullable=False)
    stressed_form: Mapped[str | None] = mapped_column(Text)
    audio_key: Mapped[str | None] = mapped_column(Text)

    # Provenance: regular forms are produced from the pattern, irregular ones
    # are stored as exceptions, and everything is checked before publishing.
    is_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    __table_args__ = (
        # NULLS NOT DISTINCT is essential: with default NULL semantics every
        # past-tense row (person IS NULL) could be inserted twice, because
        # NULL <> NULL inside a unique index. PostgreSQL 15+.
        UniqueConstraint(
            "verb_lexeme_id",
            "tense",
            "person",
            "number",
            "gender",
            postgresql_nulls_not_distinct=True,
        ),
        enum_check("tense", Tense, name="tense_valid"),
        enum_check("number", Number, name="number_valid"),
        enum_check("gender", Gender, name="gender_valid"),
        CheckConstraint("person IS NULL OR person IN (1, 2, 3)", name="person_valid"),
        *stress_checks("form", "stressed_form"),
        # The single most valuable constraint in the schema: it rejects a past
        # form carrying a person, and a present form carrying a gender —
        # the two mistakes a conjugation generator makes.
        CheckConstraint(
            "(tense IN ('present', 'future') "
            "  AND person IS NOT NULL AND gender IS NULL) "
            "OR (tense = 'past' AND person IS NULL AND ("
            "     (number = 'sg' AND gender IS NOT NULL) "
            "  OR (number = 'pl' AND gender IS NULL)))",
            name="shape_valid",
        ),
        # No separate index on (verb_lexeme_id, tense): the UNIQUE above
        # starts with exactly those columns and already serves the lookup.
    )
