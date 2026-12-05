"""004_revisions_withdrawal - решения Д-61, Д-51, Д-52, Д-53.

Revision ID: 004_revisions_withdrawal
Revises: 003_images

Миграция закрывает замечания рецензии 15.11.2026, касающиеся модели данных:

* Д-61  `lesson_progress.lesson_revision` - результат привязан к редакции
        урока, на которой он получен (закрывает F1);
        `review_card.status` - карточка отозванного контента
        приостанавливается, а не удаляется.
* Д-51  `quiz.content_version` - версия банка, из которого сгенерирован тест.
        Точный состав выданного теста - строки `quiz_question` со снимками;
        отдельный список идентификаторов не хранится (изменено 19.11).
* Д-52  состояние отзыва у `lesson`, `lexeme`, `exercise`, `grammar_rule` -
        опубликованное не удаляют (расширено 19.11).
* Д-53  CHECK на `quiz_question.kind` - тот же перечень, что у
        `exercise.kind` (закрывает F3).

Имена ограничений: полное имя - только через op.f(), короткое - через
соглашение Д-22 (`ck_<таблица>_<имя>`). Поиск ограничений по шаблону не
используется: имена детерминированы соглашением.

Проверено 19.11.2026 на PostgreSQL 16: цикл 003 -> 004 -> 003 -> 004 и
base -> 004; схема совпадает с моделями (compare_metadata, тексты CHECK).
"""
from alembic import op
import sqlalchemy as sa

revision = "004_revisions_withdrawal"
down_revision = "003_images"
branch_labels = None
depends_on = None

# Значения заморожены здесь: миграция не импортирует живые перечни.
LESSON_002 = ("draft", "review", "published")
LESSON_004 = (*LESSON_002, "withdrawn")
CONTENT_003 = ("draft", "published")            # exercise, grammar_rule
CONTENT_004 = (*CONTENT_003, "withdrawn")
# Таблицы, у которых опубликованное отзывается (Д-52), и их прежний перечень.
WITHDRAWABLE = [
    ("lesson", LESSON_002, LESSON_004),
    ("exercise", CONTENT_003, CONTENT_004),
    ("grammar_rule", CONTENT_003, CONTENT_004),
]


PUB_003 = "(status = 'published') = (published_at IS NOT NULL)"
PUB_004 = "(status IN ('published', 'withdrawn')) = (published_at IS NOT NULL)"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    # -- Д-61(1). Редакция урока в lesson_progress -------------------------
    # nullable -> заполнить текущей редакцией -> NOT NULL: одинаково верно на
    # пустой и на заполненной базе.
    op.add_column(
        "lesson_progress",
        sa.Column("lesson_revision", sa.Integer(), nullable=True,
                  comment="редакция урока, на которой получен результат (Д-61)"),
    )
    op.execute(
        "UPDATE lesson_progress p SET lesson_revision = l.revision "
        "FROM lesson l WHERE l.id = p.lesson_id AND p.lesson_revision IS NULL"
    )
    op.alter_column("lesson_progress", "lesson_revision", nullable=False)
    op.create_check_constraint(
        "lesson_revision_positive", "lesson_progress", "lesson_revision >= 1"
    )

    # -- Д-61(а). Приостановка карточки повторения -------------------------
    # Состояние, а не удаление: история повторений переживает отзыв.
    # Значение по умолчанию остаётся: новая карточка активна.
    # Отдельного индекса нет: очередь «на сегодня» уже обслуживает
    # ix_review_card_user_id_due_at (Д-42г - без дублирующих индексов).
    op.add_column(
        "review_card",
        sa.Column("status", sa.Text(), nullable=False, server_default="active",
                  comment="active | suspended - приостановлена при отзыве (Д-61а)"),
    )
    op.add_column("review_card", sa.Column("suspended_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "status_known", "review_card", "status IN ('active', 'suspended')"
    )
    op.create_check_constraint(
        "suspended_at_matches_status", "review_card",
        "(status = 'suspended') = (suspended_at IS NOT NULL)",
    )

    # -- Д-51. Версия содержания теста -------------------------------------
    op.add_column(
        "quiz",
        sa.Column("content_version", sa.Text(), nullable=True,
                  comment="версия банка упражнений на момент генерации (Д-51)"),
    )
    # Для старых тестов версия неизвестна и названа так прямо.
    op.execute("UPDATE quiz SET content_version = 'unknown-pre-004' "
               "WHERE content_version IS NULL")
    op.alter_column("quiz", "content_version", nullable=False)
    op.create_check_constraint(
        "content_version_not_blank", "quiz", "length(btrim(content_version)) > 0"
    )

    # -- Д-52. Отзыв вместо удаления ---------------------------------------
    # Таблицы со статусом: расширяется существующий CHECK, тем же именем.
    for table, _old, new in WITHDRAWABLE:
        op.drop_constraint(op.f(f"ck_{table}_status_valid"), table, type_="check")
        op.create_check_constraint("status_valid", table, _in("status", new))
        op.add_column(table, sa.Column("withdrawn_at", sa.DateTime(timezone=True)))
        op.create_check_constraint(
            "withdrawn_at_matches_status", table,
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
        )

    # Отозванный урок сохраняет дату публикации, и отозвать можно только
    # то, что было опубликовано: черновик удаляют, а не отзывают.
    op.drop_constraint(op.f("ck_lesson_published_at_matches_status"), "lesson", type_="check")
    op.create_check_constraint("published_at_matches_status", "lesson", PUB_004)

    # lexeme: статуса не было - вводится; новая лексема активна.
    op.add_column(
        "lexeme",
        sa.Column("status", sa.Text(), nullable=False, server_default="active",
                  comment="active | withdrawn - опубликованное не удаляют (Д-52)"),
    )
    op.add_column("lexeme", sa.Column("withdrawn_at", sa.DateTime(timezone=True)))
    op.create_check_constraint("status_known", "lexeme", "status IN ('active', 'withdrawn')")
    op.create_check_constraint(
        "withdrawn_at_matches_status", "lexeme",
        "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
    )

    # -- Д-53. Один перечень видов упражнений ------------------------------
    # Определение берётся у exercise.kind по имени: в момент миграции два
    # перечня совпадают по построению. Дальше их держит вместе общий
    # ExerciseKind в моделях и тест равенства перечней.
    kind_check = op.get_bind().execute(sa.text(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = 'ck_exercise_kind_valid'"
    )).scalar_one()
    assert kind_check.startswith("CHECK "), kind_check
    # Если в quiz_question уже лежит значение вне перечня, команда упадёт -
    # так и нужно: молча пропустить 'locat' значило бы оставить F3 открытой.
    op.create_check_constraint("kind_valid", "quiz_question", kind_check[len("CHECK "):])


def downgrade() -> None:
    # Точно в обратном порядке. Внимание: откат теряет состояние отзыва -
    # отозванное возвращается в черновики (lesson, exercise, grammar_rule) или
    # становится активным (lexeme). На общей базе откат не выполняется (R6).
    op.drop_constraint(op.f("ck_quiz_question_kind_valid"), "quiz_question", type_="check")

    op.drop_constraint(op.f("ck_lexeme_withdrawn_at_matches_status"), "lexeme", type_="check")
    op.drop_constraint(op.f("ck_lexeme_status_known"), "lexeme", type_="check")
    op.drop_column("lexeme", "withdrawn_at")
    op.drop_column("lexeme", "status")

    # Возврат в черновики требует снять дату публикации - как и до 004.
    op.drop_constraint(op.f("ck_lesson_published_at_matches_status"), "lesson", type_="check")
    op.execute("UPDATE lesson SET published_at = NULL WHERE status = 'withdrawn'")
    op.create_check_constraint("published_at_matches_status", "lesson", PUB_003)

    for table, old, _new in reversed(WITHDRAWABLE):
        op.drop_constraint(op.f(f"ck_{table}_withdrawn_at_matches_status"), table, type_="check")
        op.drop_column(table, "withdrawn_at")
        op.execute(f"UPDATE {table} SET status = 'draft' WHERE status = 'withdrawn'")
        op.drop_constraint(op.f(f"ck_{table}_status_valid"), table, type_="check")
        op.create_check_constraint("status_valid", table, _in("status", old))

    op.drop_constraint(op.f("ck_quiz_content_version_not_blank"), "quiz", type_="check")
    op.drop_column("quiz", "content_version")

    op.drop_constraint(op.f("ck_review_card_suspended_at_matches_status"), "review_card", type_="check")
    op.drop_constraint(op.f("ck_review_card_status_known"), "review_card", type_="check")
    op.drop_column("review_card", "suspended_at")
    op.drop_column("review_card", "status")

    op.drop_constraint(op.f("ck_lesson_progress_lesson_revision_positive"),
                       "lesson_progress", type_="check")
    op.drop_column("lesson_progress", "lesson_revision")
