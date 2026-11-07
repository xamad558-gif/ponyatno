"""001_initial - the complete V1 schema, 29 tables.

Revision ID: 001_initial
Revises:
Create Date: -

Written deliberately, not trusted to autogenerate. Five things autogenerate
does not produce, and every one of them matters here:

    CREATE EXTENSION pg_trgm      - dictionary search
    CREATE DOMAIN lang_code       - one definition for every language column
    CREATE SEQUENCE ..._group_seq - sequences are never autodetected
    partial indexes               - WHERE clauses on unique indexes
    UNIQUE NULLS NOT DISTINCT     - without it, past-tense forms duplicate

Order is the whole point. Objects are created outermost-first and dropped
innermost-first: a DOMAIN cannot be dropped while a column uses it, and an
extension cannot be dropped while an index depends on it.

No CASCADE anywhere in downgrade. If the order is wrong the migration must
fail loudly instead of papering over it.

This migration builds the schema and nothing else. Seed data and the import
of the prototype vocabulary are separate revisions.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None

# create_type=False: the domain is created by hand below so that its position
# in the ordering stays under our control.
LANG_CODE = postgresql.DOMAIN("lang_code", sa.Text(), create_type=False)

CREATE_LANG_CODE_DOMAIN = (
    "CREATE DOMAIN lang_code AS text NOT NULL "
    "CONSTRAINT ck_lang_code_supported CHECK ("
    "VALUE = 'ru' OR VALUE = 'ar' OR VALUE = 'en' OR VALUE = 'fr')"
)


def upgrade() -> None:
    # 1 - extension: pg_trgm must exist before ix_lexeme_search_form_trgm.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # 2 - domain: used by lexeme.lang, sentence.lang and the four language
    #     columns on user_account.
    op.execute(CREATE_LANG_CODE_DOMAIN)

    # 3 - sequence: sentence translation groups. Deliberately NOT a column
    #     default - the service allocates one value and reuses it for every
    #     translation, so a forgotten group_id raises NOT NULL instead of
    #     silently producing three separate groups.
    op.execute("CREATE SEQUENCE sentence_group_seq")

    # 4 & 5 - tables in foreign-key dependency order, each with its
    #     PRIMARY KEY / UNIQUE / CHECK / FOREIGN KEY constraints inline.
    op.create_table('level',
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("code ~ '^[a-z][a-z0-9_]*$'", name=op.f('ck_level_code_format')),
    sa.CheckConstraint('position > 0', name=op.f('ck_level_position_positive')),
    sa.PrimaryKeyConstraint('code', name=op.f('pk_level')),
    sa.UniqueConstraint('position', name=op.f('uq_level_position'))
    )

    op.create_table('user_account',
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('full_name', sa.Text(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('can_review_content', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('native_lang', LANG_CODE, nullable=False),
    sa.Column('ui_lang', LANG_CODE, nullable=False),
    sa.Column('explain_lang', LANG_CODE, nullable=False),
    sa.Column('target_lang', LANG_CODE, server_default='ru', nullable=False),
    sa.Column('timezone', sa.Text(), server_default='Europe/Moscow', nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('student', 'teacher', 'editor', 'admin')", name=op.f('ck_user_account_role_valid')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_account'))
    )

    op.create_table('grammar_rule',
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('level_code', sa.Text(), nullable=False),
    sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('explanation', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("code ~ '^[a-z][a-z0-9_]*$'", name=op.f('ck_grammar_rule_code_format')),
    sa.CheckConstraint("status IN ('draft', 'published')", name=op.f('ck_grammar_rule_status_valid')),
    sa.CheckConstraint('position > 0', name=op.f('ck_grammar_rule_position_positive')),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_grammar_rule_level_code'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_grammar_rule')),
    sa.UniqueConstraint('code', name=op.f('uq_grammar_rule_code')),
    sa.UniqueConstraint('level_code', 'position', name=op.f('uq_grammar_rule_level_code_position'))
    )

    op.create_table('sentence',
    sa.Column('group_id', sa.BigInteger(), nullable=False),
    sa.Column('lang', LANG_CODE, nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('stressed_text', sa.Text(), nullable=True),
    sa.Column('audio_key', sa.Text(), nullable=True),
    sa.Column('level_code', sa.Text(), nullable=True),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'published')", name=op.f('ck_sentence_status_valid')),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_sentence_level_code'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sentence')),
    sa.UniqueConstraint('group_id', 'lang', name=op.f('uq_sentence_group_id_lang'))
    )

    op.create_table('study_group',
    sa.Column('teacher_id', sa.BigInteger(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['teacher_id'], ['user_account.id'], name=op.f('fk_study_group_teacher_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_study_group')),
    sa.UniqueConstraint('teacher_id', 'name', name=op.f('uq_study_group_teacher_id_name'))
    )

    op.create_table('topic',
    sa.Column('level_code', sa.Text(), nullable=False),
    sa.Column('slug', sa.Text(), nullable=False),
    sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('description', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('icon', sa.Text(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'published')", name=op.f('ck_topic_status_valid')),
    sa.CheckConstraint('position > 0', name=op.f('ck_topic_position_positive')),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_topic_level_code'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_topic')),
    sa.UniqueConstraint('level_code', 'position', name=op.f('uq_topic_level_code_position')),
    sa.UniqueConstraint('level_code', 'slug', name=op.f('uq_topic_level_code_slug'))
    )

    op.create_table('concept',
    sa.Column('slug', sa.Text(), nullable=False),
    sa.Column('topic_id', sa.BigInteger(), nullable=True),
    sa.Column('level_code', sa.Text(), nullable=True),
    sa.Column('image_key', sa.Text(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_concept_level_code'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['topic_id'], ['topic.id'], name=op.f('fk_concept_topic_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_concept')),
    sa.UniqueConstraint('slug', name=op.f('uq_concept_slug'))
    )

    op.create_table('dialogue',
    sa.Column('topic_id', sa.BigInteger(), nullable=False),
    sa.Column('slug', sa.Text(), nullable=False),
    sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('audio_key', sa.Text(), nullable=True),
    sa.Column('youtube_id', sa.Text(), nullable=True),
    sa.Column('level_code', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'published')", name=op.f('ck_dialogue_status_valid')),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_dialogue_level_code'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['topic_id'], ['topic.id'], name=op.f('fk_dialogue_topic_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dialogue')),
    sa.UniqueConstraint('slug', name=op.f('uq_dialogue_slug'))
    )

    op.create_table('group_invite',
    sa.Column('study_group_id', sa.BigInteger(), nullable=False),
    sa.Column('created_by', sa.BigInteger(), nullable=False),
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('max_uses', sa.Integer(), server_default='50', nullable=False),
    sa.Column('uses_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('max_uses > 0', name=op.f('ck_group_invite_max_uses_positive')),
    sa.CheckConstraint('uses_count <= max_uses', name=op.f('ck_group_invite_uses_within_limit')),
    sa.CheckConstraint('uses_count >= 0', name=op.f('ck_group_invite_uses_count_non_negative')),
    sa.ForeignKeyConstraint(['created_by'], ['user_account.id'], name=op.f('fk_group_invite_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['study_group_id'], ['study_group.id'], name=op.f('fk_group_invite_study_group_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_group_invite')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_group_invite_token_hash'))
    )

    op.create_table('group_member',
    sa.Column('study_group_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.Text(), server_default='active', nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('active', 'removed')", name=op.f('ck_group_member_status_valid')),
    sa.ForeignKeyConstraint(['study_group_id'], ['study_group.id'], name=op.f('fk_group_member_study_group_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['user_account.id'], name=op.f('fk_group_member_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('study_group_id', 'user_id', name=op.f('pk_group_member'))
    )

    op.create_table('learning_list',
    sa.Column('owner_user_id', sa.BigInteger(), nullable=False),
    sa.Column('study_group_id', sa.BigInteger(), nullable=True),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('kind', sa.Text(), server_default='mixed', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('vocab', 'verb', 'mixed')", name=op.f('ck_learning_list_kind_valid')),
    sa.ForeignKeyConstraint(['owner_user_id'], ['user_account.id'], name=op.f('fk_learning_list_owner_user_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['study_group_id'], ['study_group.id'], name=op.f('fk_learning_list_study_group_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_learning_list'))
    )

    op.create_table('lesson',
    sa.Column('topic_id', sa.BigInteger(), nullable=False),
    sa.Column('slug', sa.Text(), nullable=False),
    sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('objective', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.Column('author_id', sa.BigInteger(), nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'published') = (published_at IS NOT NULL)", name=op.f('ck_lesson_published_at_matches_status')),
    sa.CheckConstraint("status IN ('draft', 'review', 'published')", name=op.f('ck_lesson_status_valid')),
    sa.CheckConstraint('position > 0', name=op.f('ck_lesson_position_positive')),
    sa.CheckConstraint('revision >= 1', name=op.f('ck_lesson_revision_positive')),
    sa.ForeignKeyConstraint(['author_id'], ['user_account.id'], name=op.f('fk_lesson_author_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['topic_id'], ['topic.id'], name=op.f('fk_lesson_topic_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lesson')),
    sa.UniqueConstraint('topic_id', 'position', name=op.f('uq_lesson_topic_id_position')),
    sa.UniqueConstraint('topic_id', 'slug', name=op.f('uq_lesson_topic_id_slug'))
    )

    op.create_table('content_review',
    sa.Column('lesson_id', sa.BigInteger(), nullable=False),
    sa.Column('reviewer_id', sa.BigInteger(), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('decision', sa.Text(), nullable=False),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("decision <> 'rejected' OR comment IS NOT NULL", name=op.f('ck_content_review_rejection_needs_comment')),
    sa.CheckConstraint("decision IN ('approved', 'rejected')", name=op.f('ck_content_review_decision_valid')),
    sa.CheckConstraint('revision >= 1', name=op.f('ck_content_review_revision_positive')),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_content_review_lesson_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['reviewer_id'], ['user_account.id'], name=op.f('fk_content_review_reviewer_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_content_review'))
    )

    op.create_table('dialogue_line',
    sa.Column('dialogue_id', sa.BigInteger(), nullable=False),
    sa.Column('sentence_id', sa.BigInteger(), nullable=False),
    sa.Column('speaker', sa.Text(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('position > 0', name=op.f('ck_dialogue_line_position_positive')),
    sa.ForeignKeyConstraint(['dialogue_id'], ['dialogue.id'], name=op.f('fk_dialogue_line_dialogue_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentence.id'], name=op.f('fk_dialogue_line_sentence_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dialogue_line')),
    sa.UniqueConstraint('dialogue_id', 'position', name=op.f('uq_dialogue_line_dialogue_id_position'))
    )

    op.create_table('lesson_progress',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('lesson_id', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.Text(), server_default='not_started', nullable=False),
    sa.Column('last_item_position', sa.Integer(), nullable=True),
    sa.Column('score', sa.Integer(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'completed') = (completed_at IS NOT NULL)", name=op.f('ck_lesson_progress_completed_at_matches_status')),
    sa.CheckConstraint("status IN ('not_started', 'in_progress', 'completed')", name=op.f('ck_lesson_progress_status_valid')),
    sa.CheckConstraint('score IS NULL OR score BETWEEN 0 AND 100', name=op.f('ck_lesson_progress_score_range')),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_lesson_progress_lesson_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['user_account.id'], name=op.f('fk_lesson_progress_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('user_id', 'lesson_id', name=op.f('pk_lesson_progress'))
    )

    op.create_table('lexeme',
    sa.Column('concept_id', sa.BigInteger(), nullable=False),
    sa.Column('lang', LANG_CODE, nullable=False),
    sa.Column('form', sa.Text(), nullable=False),
    sa.Column('stressed_form', sa.Text(), nullable=True),
    sa.Column('pos', sa.Text(), nullable=False),
    sa.Column('gender', sa.Text(), nullable=True),
    sa.Column('plural_form', sa.Text(), nullable=True),
    sa.Column('transliteration', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('audio_key', sa.Text(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('search_form', sa.Text(), sa.Computed("lower(translate(form, 'ёЁ', 'ее'))", persisted=True), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("gender IN ('m', 'f', 'n')", name=op.f('ck_lexeme_gender_valid')),
    sa.CheckConstraint("gender IS NULL OR pos IN ('noun', 'adj', 'pronoun')", name=op.f('ck_lexeme_gender_allowed_pos')),
    sa.CheckConstraint("pos IN ('noun', 'verb', 'adj', 'adv', 'prep', 'pronoun', 'numeral', 'phrase')", name=op.f('ck_lexeme_pos_valid')),
    sa.ForeignKeyConstraint(['concept_id'], ['concept.id'], name=op.f('fk_lexeme_concept_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lexeme')),
    sa.UniqueConstraint('concept_id', 'lang', 'form', name=op.f('uq_lexeme_concept_id_lang_form'))
    )

    op.create_table('quiz',
    sa.Column('author_id', sa.BigInteger(), nullable=False),
    sa.Column('study_group_id', sa.BigInteger(), nullable=True),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('level_code', sa.Text(), nullable=True),
    sa.Column('topic_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_code', sa.Text(), nullable=True),
    sa.Column('learning_list_id', sa.BigInteger(), nullable=True),
    sa.Column('question_count', sa.Integer(), nullable=False),
    sa.Column('kinds', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('seed', sa.BigInteger(), nullable=True),
    sa.Column('source', sa.Text(), server_default='procedural', nullable=False),
    sa.Column('status', sa.Text(), server_default='draft', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("source IN ('procedural', 'ai', 'teacher')", name=op.f('ck_quiz_source_valid')),
    sa.CheckConstraint("status IN ('draft', 'approved')", name=op.f('ck_quiz_status_valid')),
    sa.CheckConstraint('question_count BETWEEN 1 AND 50', name=op.f('ck_quiz_question_count_range')),
    sa.ForeignKeyConstraint(['author_id'], ['user_account.id'], name=op.f('fk_quiz_author_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['grammar_code'], ['grammar_rule.code'], name=op.f('fk_quiz_grammar_code'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['learning_list_id'], ['learning_list.id'], name=op.f('fk_quiz_learning_list_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_quiz_level_code'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['study_group_id'], ['study_group.id'], name=op.f('fk_quiz_study_group_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['topic_id'], ['topic.id'], name=op.f('fk_quiz_topic_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_quiz'))
    )

    op.create_table('assignment',
    sa.Column('study_group_id', sa.BigInteger(), nullable=False),
    sa.Column('teacher_id', sa.BigInteger(), nullable=False),
    sa.Column('assignment_type', sa.Text(), nullable=False),
    sa.Column('lesson_id', sa.BigInteger(), nullable=True),
    sa.Column('learning_list_id', sa.BigInteger(), nullable=True),
    sa.Column('quiz_id', sa.BigInteger(), nullable=True),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(assignment_type = 'lesson' AND lesson_id IS NOT NULL) OR (assignment_type = 'list' AND learning_list_id IS NOT NULL) OR (assignment_type = 'quiz' AND quiz_id IS NOT NULL)", name=op.f('ck_assignment_type_matches_ref')),
    sa.CheckConstraint("assignment_type IN ('lesson', 'list', 'quiz')", name=op.f('ck_assignment_type_valid')),
    sa.CheckConstraint('due_at IS NULL OR due_at > created_at', name=op.f('ck_assignment_due_after_creation')),
    sa.CheckConstraint('num_nonnulls(lesson_id, learning_list_id, quiz_id) = 1', name=op.f('ck_assignment_exactly_one_ref')),
    sa.ForeignKeyConstraint(['learning_list_id'], ['learning_list.id'], name=op.f('fk_assignment_learning_list_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_assignment_lesson_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['quiz_id'], ['quiz.id'], name=op.f('fk_assignment_quiz_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['study_group_id'], ['study_group.id'], name=op.f('fk_assignment_study_group_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['teacher_id'], ['user_account.id'], name=op.f('fk_assignment_teacher_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assignment'))
    )

    op.create_table('attempt',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), server_default='in_progress', nullable=False),
    sa.Column('quiz_id', sa.BigInteger(), nullable=True),
    sa.Column('lesson_id', sa.BigInteger(), nullable=True),
    sa.Column('lesson_revision', sa.Integer(), nullable=True),
    sa.Column('score', sa.Integer(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('quiz', 'practice', 'review')", name=op.f('ck_attempt_kind_valid')),
    sa.CheckConstraint("status IN ('in_progress', 'submitted', 'abandoned')", name=op.f('ck_attempt_status_valid')),
    sa.CheckConstraint('completed_at IS NULL OR completed_at >= started_at', name=op.f('ck_attempt_completed_after_start')),
    sa.CheckConstraint('score IS NULL OR score BETWEEN 0 AND 100', name=op.f('ck_attempt_score_range')),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_attempt_lesson_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['quiz_id'], ['quiz.id'], name=op.f('fk_attempt_quiz_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['user_account.id'], name=op.f('fk_attempt_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_attempt'))
    )

    op.create_table('lexeme_sentence',
    sa.Column('lexeme_id', sa.BigInteger(), nullable=False),
    sa.Column('sentence_id', sa.BigInteger(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('position', sa.Integer(), server_default='1', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('target', 'example', 'collocation')", name=op.f('ck_lexeme_sentence_role_valid')),
    sa.CheckConstraint('position > 0', name=op.f('ck_lexeme_sentence_position_positive')),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_lexeme_sentence_lexeme_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentence.id'], name=op.f('fk_lexeme_sentence_sentence_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('lexeme_id', 'sentence_id', name=op.f('pk_lexeme_sentence'))
    )

    op.create_table('list_item',
    sa.Column('learning_list_id', sa.BigInteger(), nullable=False),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=False),
    sa.Column('position', sa.Integer(), server_default='1', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('position > 0', name=op.f('ck_list_item_position_positive')),
    sa.ForeignKeyConstraint(['learning_list_id'], ['learning_list.id'], name=op.f('fk_list_item_learning_list_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_list_item_lexeme_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('learning_list_id', 'lexeme_id', name=op.f('pk_list_item')),
    sa.UniqueConstraint('learning_list_id', 'position', name=op.f('uq_list_item_learning_list_id_position'))
    )

    op.create_table('verb_form',
    sa.Column('verb_lexeme_id', sa.BigInteger(), nullable=False),
    sa.Column('tense', sa.Text(), nullable=False),
    sa.Column('person', sa.Integer(), nullable=True),
    sa.Column('number', sa.Text(), nullable=False),
    sa.Column('gender', sa.Text(), nullable=True),
    sa.Column('form', sa.Text(), nullable=False),
    sa.Column('stressed_form', sa.Text(), nullable=True),
    sa.Column('audio_key', sa.Text(), nullable=True),
    sa.Column('is_generated', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('is_verified', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(tense IN ('present', 'future')   AND person IS NOT NULL AND gender IS NULL) OR (tense = 'past' AND person IS NULL AND (     (number = 'sg' AND gender IS NOT NULL)   OR (number = 'pl' AND gender IS NULL)))", name=op.f('ck_verb_form_shape_valid')),
    sa.CheckConstraint("gender IN ('m', 'f', 'n')", name=op.f('ck_verb_form_gender_valid')),
    sa.CheckConstraint("number IN ('sg', 'pl')", name=op.f('ck_verb_form_number_valid')),
    sa.CheckConstraint("tense IN ('present', 'past', 'future')", name=op.f('ck_verb_form_tense_valid')),
    sa.CheckConstraint('person IS NULL OR person IN (1, 2, 3)', name=op.f('ck_verb_form_person_valid')),
    sa.ForeignKeyConstraint(['verb_lexeme_id'], ['lexeme.id'], name=op.f('fk_verb_form_verb_lexeme_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_verb_form')),
    sa.UniqueConstraint('verb_lexeme_id', 'tense', 'person', 'number', 'gender', name=op.f('uq_verb_form_verb_lexeme_id_tense_person_number_gender'), postgresql_nulls_not_distinct=True)
    )

    op.create_table('verb_profile',
    sa.Column('lexeme_id', sa.BigInteger(), nullable=False),
    sa.Column('aspect', sa.Text(), nullable=False),
    sa.Column('aspect_pair_id', sa.BigInteger(), nullable=True),
    sa.Column('reflexive', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('conjugation_pattern', sa.Text(), nullable=True),
    sa.Column('present_stem', sa.Text(), nullable=True),
    sa.Column('past_stem', sa.Text(), nullable=True),
    sa.Column('government', sa.Text(), nullable=True),
    sa.Column('is_irregular', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('icon', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("aspect IN ('нсв', 'св')", name=op.f('ck_verb_profile_aspect_valid')),
    sa.CheckConstraint('aspect_pair_id IS NULL OR aspect_pair_id <> lexeme_id', name=op.f('ck_verb_profile_pair_not_self')),
    sa.ForeignKeyConstraint(['aspect_pair_id'], ['lexeme.id'], name=op.f('fk_verb_profile_aspect_pair_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_verb_profile_lexeme_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('lexeme_id', name=op.f('pk_verb_profile'))
    )

    op.create_table('assignment_user',
    sa.Column('assignment_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.Text(), server_default='assigned', nullable=False),
    sa.Column('score', sa.Integer(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'completed') = (completed_at IS NOT NULL)", name=op.f('ck_assignment_user_completed_at_matches_status')),
    sa.CheckConstraint("status IN ('assigned', 'started', 'completed')", name=op.f('ck_assignment_user_status_valid')),
    sa.CheckConstraint('score IS NULL OR score BETWEEN 0 AND 100', name=op.f('ck_assignment_user_score_range')),
    sa.ForeignKeyConstraint(['assignment_id'], ['assignment.id'], name=op.f('fk_assignment_user_assignment_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['user_account.id'], name=op.f('fk_assignment_user_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('assignment_id', 'user_id', name=op.f('pk_assignment_user'))
    )

    op.create_table('exercise',
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('answer_mode', sa.Text(), nullable=False),
    sa.Column('level_code', sa.Text(), nullable=False),
    sa.Column('topic_id', sa.BigInteger(), nullable=True),
    sa.Column('lesson_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_code', sa.Text(), nullable=True),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=True),
    sa.Column('verb_form_id', sa.BigInteger(), nullable=True),
    sa.Column('prompt_target', sa.Text(), nullable=True),
    sa.Column('prompt_explain', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('hint_explain', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('correct', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("answer_mode IN ('client', 'server')", name=op.f('ck_exercise_answer_mode_valid')),
    sa.CheckConstraint("kind <> 'conjugation' OR grammar_code IS NOT NULL", name=op.f('ck_exercise_conjugation_needs_grammar_code')),
    sa.CheckConstraint("kind IN ('mcq', 'fill_blank', 'match', 'order', 'listen', 'conjugation')", name=op.f('ck_exercise_kind_valid')),
    sa.CheckConstraint("source IN ('authored', 'generated')", name=op.f('ck_exercise_source_valid')),
    sa.CheckConstraint("status IN ('draft', 'published')", name=op.f('ck_exercise_status_valid')),
    sa.CheckConstraint('num_nonnulls(lexeme_id, verb_form_id) <= 1', name=op.f('ck_exercise_at_most_one_target')),
    sa.ForeignKeyConstraint(['grammar_code'], ['grammar_rule.code'], name=op.f('fk_exercise_grammar_code'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_exercise_lesson_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['level_code'], ['level.code'], name=op.f('fk_exercise_level_code'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_exercise_lexeme_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['topic_id'], ['topic.id'], name=op.f('fk_exercise_topic_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['verb_form_id'], ['verb_form.id'], name=op.f('fk_exercise_verb_form_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_exercise'))
    )

    op.create_table('review_card',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('card_type', sa.Text(), nullable=False),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=True),
    sa.Column('verb_form_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_rule_id', sa.BigInteger(), nullable=True),
    sa.Column('ease', sa.Numeric(precision=3, scale=2), server_default='2.50', nullable=False),
    sa.Column('interval_days', sa.Integer(), server_default='0', nullable=False),
    sa.Column('repetitions', sa.Integer(), server_default='0', nullable=False),
    sa.Column('lapses', sa.Integer(), server_default='0', nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(card_type = 'meaning' AND lexeme_id IS NOT NULL) OR (card_type = 'verb_conjugation' AND verb_form_id IS NOT NULL) OR (card_type = 'grammar' AND grammar_rule_id IS NOT NULL)", name=op.f('ck_review_card_type_matches_ref')),
    sa.CheckConstraint("card_type IN ('meaning', 'verb_conjugation', 'grammar')", name=op.f('ck_review_card_card_type_valid')),
    sa.CheckConstraint('ease BETWEEN 1.30 AND 3.00', name=op.f('ck_review_card_ease_range')),
    sa.CheckConstraint('interval_days >= 0', name=op.f('ck_review_card_interval_non_negative')),
    sa.CheckConstraint('lapses >= 0', name=op.f('ck_review_card_lapses_non_negative')),
    sa.CheckConstraint('num_nonnulls(lexeme_id, verb_form_id, grammar_rule_id) = 1', name=op.f('ck_review_card_exactly_one_ref')),
    sa.CheckConstraint('repetitions >= 0', name=op.f('ck_review_card_repetitions_non_negative')),
    sa.ForeignKeyConstraint(['grammar_rule_id'], ['grammar_rule.id'], name=op.f('fk_review_card_grammar_rule_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_review_card_lexeme_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['user_account.id'], name=op.f('fk_review_card_user_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['verb_form_id'], ['verb_form.id'], name=op.f('fk_review_card_verb_form_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_review_card'))
    )

    op.create_table('lesson_item',
    sa.Column('lesson_id', sa.BigInteger(), nullable=False),
    sa.Column('item_type', sa.Text(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('options', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=True),
    sa.Column('sentence_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_rule_id', sa.BigInteger(), nullable=True),
    sa.Column('dialogue_id', sa.BigInteger(), nullable=True),
    sa.Column('exercise_id', sa.BigInteger(), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(item_type IN ('vocabulary', 'verb') AND lexeme_id IS NOT NULL) OR (item_type = 'sentence' AND sentence_id IS NOT NULL) OR (item_type = 'grammar'  AND grammar_rule_id IS NOT NULL) OR (item_type = 'dialogue' AND dialogue_id IS NOT NULL) OR (item_type = 'exercise' AND exercise_id IS NOT NULL)", name=op.f('ck_lesson_item_type_matches_ref')),
    sa.CheckConstraint("item_type IN ('vocabulary', 'verb', 'sentence', 'grammar', 'dialogue', 'exercise')", name=op.f('ck_lesson_item_item_type_valid')),
    sa.CheckConstraint('num_nonnulls(lexeme_id, sentence_id, grammar_rule_id, dialogue_id, exercise_id) = 1', name=op.f('ck_lesson_item_exactly_one_ref')),
    sa.CheckConstraint('position > 0', name=op.f('ck_lesson_item_position_positive')),
    sa.ForeignKeyConstraint(['dialogue_id'], ['dialogue.id'], name=op.f('fk_lesson_item_dialogue_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['exercise_id'], ['exercise.id'], name=op.f('fk_lesson_item_exercise_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['grammar_rule_id'], ['grammar_rule.id'], name=op.f('fk_lesson_item_grammar_rule_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['lesson_id'], ['lesson.id'], name=op.f('fk_lesson_item_lesson_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_lesson_item_lexeme_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentence.id'], name=op.f('fk_lesson_item_sentence_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lesson_item')),
    sa.UniqueConstraint('lesson_id', 'position', name=op.f('uq_lesson_item_lesson_id_position'))
    )

    op.create_table('quiz_question',
    sa.Column('quiz_id', sa.BigInteger(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('exercise_id', sa.BigInteger(), nullable=True),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=True),
    sa.Column('verb_form_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_code', sa.Text(), nullable=True),
    sa.Column('prompt_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('options_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('correct_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('position > 0', name=op.f('ck_quiz_question_position_positive')),
    sa.ForeignKeyConstraint(['exercise_id'], ['exercise.id'], name=op.f('fk_quiz_question_exercise_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_quiz_question_lexeme_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['quiz_id'], ['quiz.id'], name=op.f('fk_quiz_question_quiz_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['verb_form_id'], ['verb_form.id'], name=op.f('fk_quiz_question_verb_form_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_quiz_question')),
    sa.UniqueConstraint('quiz_id', 'position', name=op.f('uq_quiz_question_quiz_id_position'))
    )

    op.create_table('attempt_answer',
    sa.Column('attempt_id', sa.BigInteger(), nullable=False),
    sa.Column('client_token', sa.UUID(), nullable=False),
    sa.Column('item_instance_id', sa.UUID(), nullable=True),
    sa.Column('quiz_question_id', sa.BigInteger(), nullable=True),
    sa.Column('exercise_id', sa.BigInteger(), nullable=True),
    sa.Column('lexeme_id', sa.BigInteger(), nullable=True),
    sa.Column('verb_form_id', sa.BigInteger(), nullable=True),
    sa.Column('grammar_code', sa.Text(), nullable=True),
    sa.Column('error_code', sa.Text(), nullable=True),
    sa.Column('is_correct', sa.Boolean(), nullable=False),
    sa.Column('answer', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('question_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('duration_ms', sa.Integer(), nullable=True),
    sa.Column('answered_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('duration_ms IS NULL OR duration_ms >= 0', name=op.f('ck_attempt_answer_duration_non_negative')),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempt.id'], name=op.f('fk_attempt_answer_attempt_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['exercise_id'], ['exercise.id'], name=op.f('fk_attempt_answer_exercise_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['lexeme_id'], ['lexeme.id'], name=op.f('fk_attempt_answer_lexeme_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['quiz_question_id'], ['quiz_question.id'], name=op.f('fk_attempt_answer_quiz_question_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['verb_form_id'], ['verb_form.id'], name=op.f('fk_attempt_answer_verb_form_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_attempt_answer')),
    sa.UniqueConstraint('attempt_id', 'client_token', name=op.f('uq_attempt_answer_attempt_id_client_token'))
    )

    # 6 - ordinary indexes, including the functional unique index on
    #     lower(email), which a plain UniqueConstraint cannot express.
    op.create_index('uq_user_account_email_lower', 'user_account', [sa.literal_column('lower(email)')], unique=True)
    op.create_index('ix_grammar_rule_level_code', 'grammar_rule', ['level_code'], unique=False)
    op.create_index('ix_sentence_group_id', 'sentence', ['group_id'], unique=False)
    op.create_index('ix_sentence_level_code', 'sentence', ['level_code'], unique=False)
    op.create_index('ix_study_group_teacher_id', 'study_group', ['teacher_id'], unique=False)
    op.create_index('ix_topic_level_code', 'topic', ['level_code'], unique=False)
    op.create_index('ix_concept_level_code', 'concept', ['level_code'], unique=False)
    op.create_index('ix_concept_topic_id', 'concept', ['topic_id'], unique=False)
    op.create_index('ix_dialogue_level_code', 'dialogue', ['level_code'], unique=False)
    op.create_index('ix_dialogue_topic_id', 'dialogue', ['topic_id'], unique=False)
    op.create_index('ix_group_invite_created_by', 'group_invite', ['created_by'], unique=False)
    op.create_index('ix_group_invite_study_group_id', 'group_invite', ['study_group_id'], unique=False)
    op.create_index('ix_group_member_user_id', 'group_member', ['user_id'], unique=False)
    op.create_index('ix_learning_list_owner_user_id', 'learning_list', ['owner_user_id'], unique=False)
    op.create_index('ix_learning_list_study_group_id', 'learning_list', ['study_group_id'], unique=False)
    op.create_index('ix_lesson_author_id', 'lesson', ['author_id'], unique=False)
    op.create_index('ix_lesson_topic_id_status', 'lesson', ['topic_id', 'status'], unique=False)
    op.create_index('ix_content_review_lesson_id_created_at', 'content_review', ['lesson_id', 'created_at'], unique=False)
    op.create_index('ix_content_review_reviewer_id', 'content_review', ['reviewer_id'], unique=False)
    op.create_index('ix_dialogue_line_sentence_id', 'dialogue_line', ['sentence_id'], unique=False)
    op.create_index('ix_lesson_progress_lesson_id', 'lesson_progress', ['lesson_id'], unique=False)
    op.create_index('ix_lesson_progress_user_id_status', 'lesson_progress', ['user_id', 'status'], unique=False)
    op.create_index('ix_lexeme_concept_id_lang', 'lexeme', ['concept_id', 'lang'], unique=False)
    op.create_index('ix_quiz_author_id_created_at', 'quiz', ['author_id', 'created_at'], unique=False)
    op.create_index('ix_quiz_grammar_code', 'quiz', ['grammar_code'], unique=False)
    op.create_index('ix_quiz_learning_list_id', 'quiz', ['learning_list_id'], unique=False)
    op.create_index('ix_quiz_level_code', 'quiz', ['level_code'], unique=False)
    op.create_index('ix_quiz_study_group_id', 'quiz', ['study_group_id'], unique=False)
    op.create_index('ix_quiz_topic_id', 'quiz', ['topic_id'], unique=False)
    op.create_index('ix_assignment_learning_list_id', 'assignment', ['learning_list_id'], unique=False)
    op.create_index('ix_assignment_lesson_id', 'assignment', ['lesson_id'], unique=False)
    op.create_index('ix_assignment_quiz_id', 'assignment', ['quiz_id'], unique=False)
    op.create_index('ix_assignment_study_group_id_created_at', 'assignment', ['study_group_id', 'created_at'], unique=False)
    op.create_index('ix_assignment_teacher_id', 'assignment', ['teacher_id'], unique=False)
    op.create_index('ix_attempt_lesson_id', 'attempt', ['lesson_id'], unique=False)
    op.create_index('ix_attempt_quiz_id', 'attempt', ['quiz_id'], unique=False)
    op.create_index('ix_attempt_user_id_started_at', 'attempt', ['user_id', 'started_at'], unique=False)
    op.create_index('ix_lexeme_sentence_sentence_id', 'lexeme_sentence', ['sentence_id'], unique=False)
    op.create_index('ix_list_item_lexeme_id', 'list_item', ['lexeme_id'], unique=False)
    op.create_index('ix_verb_form_verb_lexeme_id_tense', 'verb_form', ['verb_lexeme_id', 'tense'], unique=False)
    op.create_index('ix_verb_profile_aspect_pair_id', 'verb_profile', ['aspect_pair_id'], unique=False)
    op.create_index('ix_assignment_user_user_id_status', 'assignment_user', ['user_id', 'status'], unique=False)
    op.create_index('ix_exercise_grammar_code', 'exercise', ['grammar_code'], unique=False)
    op.create_index('ix_exercise_lesson_id', 'exercise', ['lesson_id'], unique=False)
    op.create_index('ix_exercise_level_code_grammar_code_status', 'exercise', ['level_code', 'grammar_code', 'status'], unique=False)
    op.create_index('ix_exercise_lexeme_id', 'exercise', ['lexeme_id'], unique=False)
    op.create_index('ix_exercise_topic_id', 'exercise', ['topic_id'], unique=False)
    op.create_index('ix_exercise_verb_form_id', 'exercise', ['verb_form_id'], unique=False)
    op.create_index('ix_review_card_grammar_rule_id', 'review_card', ['grammar_rule_id'], unique=False)
    op.create_index('ix_review_card_lexeme_id', 'review_card', ['lexeme_id'], unique=False)
    op.create_index('ix_review_card_user_id_due_at', 'review_card', ['user_id', 'due_at'], unique=False)
    op.create_index('ix_review_card_verb_form_id', 'review_card', ['verb_form_id'], unique=False)
    op.create_index('ix_lesson_item_dialogue_id', 'lesson_item', ['dialogue_id'], unique=False)
    op.create_index('ix_lesson_item_exercise_id', 'lesson_item', ['exercise_id'], unique=False)
    op.create_index('ix_lesson_item_grammar_rule_id', 'lesson_item', ['grammar_rule_id'], unique=False)
    op.create_index('ix_lesson_item_lexeme_id', 'lesson_item', ['lexeme_id'], unique=False)
    op.create_index('ix_lesson_item_sentence_id', 'lesson_item', ['sentence_id'], unique=False)
    op.create_index('ix_quiz_question_exercise_id', 'quiz_question', ['exercise_id'], unique=False)
    op.create_index('ix_quiz_question_lexeme_id', 'quiz_question', ['lexeme_id'], unique=False)
    op.create_index('ix_quiz_question_verb_form_id', 'quiz_question', ['verb_form_id'], unique=False)
    op.create_index('ix_attempt_answer_attempt_id', 'attempt_answer', ['attempt_id'], unique=False)
    op.create_index('ix_attempt_answer_exercise_id', 'attempt_answer', ['exercise_id'], unique=False)
    op.create_index('ix_attempt_answer_lexeme_id', 'attempt_answer', ['lexeme_id'], unique=False)
    op.create_index('ix_attempt_answer_quiz_question_id', 'attempt_answer', ['quiz_question_id'], unique=False)
    op.create_index('ix_attempt_answer_verb_form_id', 'attempt_answer', ['verb_form_id'], unique=False)

    # 7 - partial indexes. Every predicate is load-bearing:
    #     * attempt_answer: one answer per quiz question, while free practice
    #       (quiz_question_id IS NULL) may legitimately repeat an exercise;
    #     * the errors-only index keeps the weakness query small;
    #     * review_card: NULL <> NULL inside a unique index, so one combined
    #       constraint would let duplicate cards through.
    op.create_index('uq_review_card_user_id_grammar_rule_id_card_type', 'review_card', ['user_id', 'grammar_rule_id', 'card_type'], unique=True, postgresql_where=sa.text('grammar_rule_id IS NOT NULL'))
    op.create_index('uq_review_card_user_id_lexeme_id_card_type', 'review_card', ['user_id', 'lexeme_id', 'card_type'], unique=True, postgresql_where=sa.text('lexeme_id IS NOT NULL'))
    op.create_index('uq_review_card_user_id_verb_form_id_card_type', 'review_card', ['user_id', 'verb_form_id', 'card_type'], unique=True, postgresql_where=sa.text('verb_form_id IS NOT NULL'))
    op.create_index('ix_attempt_answer_grammar_code_answered_at', 'attempt_answer', ['grammar_code', 'answered_at'], unique=False, postgresql_where=sa.text('NOT is_correct'))
    op.create_index('uq_attempt_answer_attempt_id_quiz_question_id', 'attempt_answer', ['attempt_id', 'quiz_question_id'], unique=True, postgresql_where=sa.text('quiz_question_id IS NOT NULL'))

    # 8 - trigram index for dictionary search over the generated search_form
    #     column (e-with-diaeresis folded, lower-cased).
    op.create_index('ix_lexeme_search_form_trgm', 'lexeme', ['search_form'], unique=False, postgresql_using='gin', postgresql_ops={'search_form': 'gin_trgm_ops'})


def downgrade() -> None:
    # Exactly the reverse. No DROP ... CASCADE: a wrong order must fail.
    op.drop_index('ix_lexeme_search_form_trgm', table_name='lexeme')
    op.drop_index('uq_attempt_answer_attempt_id_quiz_question_id', table_name='attempt_answer')
    op.drop_index('ix_attempt_answer_grammar_code_answered_at', table_name='attempt_answer')
    op.drop_index('uq_review_card_user_id_verb_form_id_card_type', table_name='review_card')
    op.drop_index('uq_review_card_user_id_lexeme_id_card_type', table_name='review_card')
    op.drop_index('uq_review_card_user_id_grammar_rule_id_card_type', table_name='review_card')
    op.drop_index('ix_attempt_answer_verb_form_id', table_name='attempt_answer')
    op.drop_index('ix_attempt_answer_quiz_question_id', table_name='attempt_answer')
    op.drop_index('ix_attempt_answer_lexeme_id', table_name='attempt_answer')
    op.drop_index('ix_attempt_answer_exercise_id', table_name='attempt_answer')
    op.drop_index('ix_attempt_answer_attempt_id', table_name='attempt_answer')
    op.drop_index('ix_quiz_question_verb_form_id', table_name='quiz_question')
    op.drop_index('ix_quiz_question_lexeme_id', table_name='quiz_question')
    op.drop_index('ix_quiz_question_exercise_id', table_name='quiz_question')
    op.drop_index('ix_lesson_item_sentence_id', table_name='lesson_item')
    op.drop_index('ix_lesson_item_lexeme_id', table_name='lesson_item')
    op.drop_index('ix_lesson_item_grammar_rule_id', table_name='lesson_item')
    op.drop_index('ix_lesson_item_exercise_id', table_name='lesson_item')
    op.drop_index('ix_lesson_item_dialogue_id', table_name='lesson_item')
    op.drop_index('ix_review_card_verb_form_id', table_name='review_card')
    op.drop_index('ix_review_card_user_id_due_at', table_name='review_card')
    op.drop_index('ix_review_card_lexeme_id', table_name='review_card')
    op.drop_index('ix_review_card_grammar_rule_id', table_name='review_card')
    op.drop_index('ix_exercise_verb_form_id', table_name='exercise')
    op.drop_index('ix_exercise_topic_id', table_name='exercise')
    op.drop_index('ix_exercise_lexeme_id', table_name='exercise')
    op.drop_index('ix_exercise_level_code_grammar_code_status', table_name='exercise')
    op.drop_index('ix_exercise_lesson_id', table_name='exercise')
    op.drop_index('ix_exercise_grammar_code', table_name='exercise')
    op.drop_index('ix_assignment_user_user_id_status', table_name='assignment_user')
    op.drop_index('ix_verb_profile_aspect_pair_id', table_name='verb_profile')
    op.drop_index('ix_verb_form_verb_lexeme_id_tense', table_name='verb_form')
    op.drop_index('ix_list_item_lexeme_id', table_name='list_item')
    op.drop_index('ix_lexeme_sentence_sentence_id', table_name='lexeme_sentence')
    op.drop_index('ix_attempt_user_id_started_at', table_name='attempt')
    op.drop_index('ix_attempt_quiz_id', table_name='attempt')
    op.drop_index('ix_attempt_lesson_id', table_name='attempt')
    op.drop_index('ix_assignment_teacher_id', table_name='assignment')
    op.drop_index('ix_assignment_study_group_id_created_at', table_name='assignment')
    op.drop_index('ix_assignment_quiz_id', table_name='assignment')
    op.drop_index('ix_assignment_lesson_id', table_name='assignment')
    op.drop_index('ix_assignment_learning_list_id', table_name='assignment')
    op.drop_index('ix_quiz_topic_id', table_name='quiz')
    op.drop_index('ix_quiz_study_group_id', table_name='quiz')
    op.drop_index('ix_quiz_level_code', table_name='quiz')
    op.drop_index('ix_quiz_learning_list_id', table_name='quiz')
    op.drop_index('ix_quiz_grammar_code', table_name='quiz')
    op.drop_index('ix_quiz_author_id_created_at', table_name='quiz')
    op.drop_index('ix_lexeme_concept_id_lang', table_name='lexeme')
    op.drop_index('ix_lesson_progress_user_id_status', table_name='lesson_progress')
    op.drop_index('ix_lesson_progress_lesson_id', table_name='lesson_progress')
    op.drop_index('ix_dialogue_line_sentence_id', table_name='dialogue_line')
    op.drop_index('ix_content_review_reviewer_id', table_name='content_review')
    op.drop_index('ix_content_review_lesson_id_created_at', table_name='content_review')
    op.drop_index('ix_lesson_topic_id_status', table_name='lesson')
    op.drop_index('ix_lesson_author_id', table_name='lesson')
    op.drop_index('ix_learning_list_study_group_id', table_name='learning_list')
    op.drop_index('ix_learning_list_owner_user_id', table_name='learning_list')
    op.drop_index('ix_group_member_user_id', table_name='group_member')
    op.drop_index('ix_group_invite_study_group_id', table_name='group_invite')
    op.drop_index('ix_group_invite_created_by', table_name='group_invite')
    op.drop_index('ix_dialogue_topic_id', table_name='dialogue')
    op.drop_index('ix_dialogue_level_code', table_name='dialogue')
    op.drop_index('ix_concept_topic_id', table_name='concept')
    op.drop_index('ix_concept_level_code', table_name='concept')
    op.drop_index('ix_topic_level_code', table_name='topic')
    op.drop_index('ix_study_group_teacher_id', table_name='study_group')
    op.drop_index('ix_sentence_level_code', table_name='sentence')
    op.drop_index('ix_sentence_group_id', table_name='sentence')
    op.drop_index('ix_grammar_rule_level_code', table_name='grammar_rule')
    op.drop_index('uq_user_account_email_lower', table_name='user_account')

    op.drop_table('attempt_answer')
    op.drop_table('quiz_question')
    op.drop_table('lesson_item')
    op.drop_table('review_card')
    op.drop_table('exercise')
    op.drop_table('assignment_user')
    op.drop_table('verb_profile')
    op.drop_table('verb_form')
    op.drop_table('list_item')
    op.drop_table('lexeme_sentence')
    op.drop_table('attempt')
    op.drop_table('assignment')
    op.drop_table('quiz')
    op.drop_table('lexeme')
    op.drop_table('lesson_progress')
    op.drop_table('dialogue_line')
    op.drop_table('content_review')
    op.drop_table('lesson')
    op.drop_table('learning_list')
    op.drop_table('group_member')
    op.drop_table('group_invite')
    op.drop_table('dialogue')
    op.drop_table('concept')
    op.drop_table('topic')
    op.drop_table('study_group')
    op.drop_table('sentence')
    op.drop_table('grammar_rule')
    op.drop_table('user_account')
    op.drop_table('level')

    op.execute("DROP SEQUENCE sentence_group_seq")
    op.execute("DROP DOMAIN lang_code")
    op.execute("DROP EXTENSION pg_trgm")
