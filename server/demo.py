"""Demonstration data: the lessons and six accounts, with one command.

    DEMO_PASSWORD=... python -m server.demo

Run it on an empty database after ``alembic upgrade head``. It loads the
lessons (``server.content.seed``) and prepares the accounts of the
demonstration script:

    admin@demo.test      administrator, Russian interface
    olga@demo.test       teacher with the group «ИДБ-23-19»
    amal@demo.test       student, explanations in Arabic, in the group
    moussa@demo.test     student, native Bambara, explanations in French, in the group
    layla@demo.test      student who finished the lessons of unit 1: its unit test is open
    reviewer@demo.test   language reviewer (editor): every lesson open, nothing recorded

All six share the password from ``DEMO_PASSWORD`` (it is read from the
environment so it never lands in the shell history). Running it again resets
the passwords, languages and the states above and adds nothing twice; it never
turns an account of another role into a demonstration account.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .admin.create import create_admin
from .content.reviewer import reviewer
from .content.seed import seed
from .core.models import UserAccount
from .learner.models.personal import LessonProgress
from .learner.models.workspace import GroupMember, StudyGroup
from .learner.services.accounts import hasher
from .learner.services.progress import course_order

GROUP = "ИДБ-23-19"


@dataclass(frozen=True)
class Person:
    email: str
    full_name: str
    role: str
    native: str
    explain: str
    ui: str


TEACHER = Person("olga@demo.test", "Ольга Ивановна", "teacher", "ru", "ru", "ru")
STUDENTS = (
    Person("amal@demo.test", "Amal", "student", "ar", "ar", "ar"),
    Person("moussa@demo.test", "Moussa", "student", "bm", "fr", "fr"),
    Person("layla@demo.test", "Layla", "student", "ar", "ar", "ar"),
)
IN_GROUP = ("amal@demo.test", "moussa@demo.test")
UNIT_DONE = "layla@demo.test"


def _find(session: Session, email: str) -> UserAccount | None:
    return session.scalars(select(UserAccount).where(func.lower(UserAccount.email) == email.lower())).first()


def person(session: Session, who: Person, password: str) -> UserAccount:
    row = _find(session, who.email)
    if row is None:
        row = UserAccount(email=who.email, role=who.role)
        session.add(row)
    elif row.role != who.role:
        raise ValueError(f"{who.email} already belongs to a {row.role}; use another database")
    row.full_name = who.full_name
    row.password_hash = hasher.hash(password)
    row.native_lang, row.explain_lang, row.ui_lang = who.native, who.explain, who.ui
    row.is_active = True
    session.flush()
    return row


def group(session: Session, teacher: UserAccount, members: list[UserAccount]) -> StudyGroup:
    row = session.scalars(select(StudyGroup).where(StudyGroup.teacher_id == teacher.id, StudyGroup.name == GROUP)).first()
    if row is None:
        row = StudyGroup(teacher_id=teacher.id, name=GROUP)
        session.add(row)
        session.flush()
    row.is_active = True
    for student in members:
        member = session.get(GroupMember, (row.id, student.id))
        if member is None:
            session.add(GroupMember(study_group_id=row.id, user_id=student.id, status="active",
                                    joined_at=datetime.now(UTC)))
        elif member.status != "active":
            member.status, member.joined_at = "active", datetime.now(UTC)
    session.flush()
    return row


def finish_first_unit(session: Session, student: UserAccount) -> int:
    """Every lesson of the first unit completed; the unit test itself is left to the demonstration."""
    stations = course_order(session)
    first = stations[0].topic.id
    lessons = [s.lesson for s in stations if s.topic.id == first]
    now = datetime.now(UTC)
    for lesson in lessons:
        row = session.get(LessonProgress, (student.id, lesson.id))
        if row is None:
            row = LessonProgress(user_id=student.id, lesson_id=lesson.id)
            session.add(row)
        row.status, row.score = "completed", 90
        row.lesson_revision = lesson.revision  # the revision the result belongs to (Д-61)
        row.started_at = row.started_at or now
        row.completed_at = row.completed_at or now
    session.flush()
    return len(lessons)


def prepare(session: Session, password: str) -> dict[str, object]:
    if len(password) < 8:
        raise ValueError("the password needs at least 8 characters")
    lessons = seed(session)
    create_admin(session, email="admin@demo.test", full_name="Администратор", password=password)
    reviewer(session, email="reviewer@demo.test", full_name="Проверка языка", password=password)
    teacher = person(session, TEACHER, password)
    students = {s.email: person(session, s, password) for s in STUDENTS}
    group(session, teacher, [students[e] for e in IN_GROUP])
    done = finish_first_unit(session, students[UNIT_DONE])
    return {"lessons": len(lessons.lessons), "accounts": 6, "unit_1_lessons_done": done}


def main() -> None:
    from .core.db import get_engine

    parser = argparse.ArgumentParser(description="Load the lessons and the demonstration accounts.")
    parser.parse_args()
    password = os.environ.get("DEMO_PASSWORD")
    if not password:
        parser.error("set DEMO_PASSWORD in the environment")
    with Session(get_engine()) as session:
        result = prepare(session, password)
        session.commit()
    print(f"demonstration data ready: {result}")


if __name__ == "__main__":
    main()
