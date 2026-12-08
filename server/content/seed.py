"""The demonstration lessons: the course starts from zero.

    python -m server.content.seed

1. ``bukvy_1`` — Pre-A1, the first letters. The course begins here.
2. «В университете» — A1. It assumes reading, conjugation and the
   prepositional of place, so it comes after Pre-A1.

Every lesson is a ``rki-lesson/1`` file read by the same importer. Running it
twice changes nothing: an existing lesson is left alone.

The account it creates cannot log in: its password hash matches no password.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import server.models  # noqa: F401 — registers every table

from ..core.models import UserAccount
from .importers.rki_lesson import import_lesson
from .models.curriculum import Level

SEED_DATA = Path(__file__).parent / "seed_data"
DATA = SEED_DATA / "university_lesson.json"
# Pre-A1, units 1–6 in course order. A unit is a topic; its lessons keep
# their position inside it.
PRE_A1 = [
    "bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie",
    "udarenie", "reduktsiya", "oglushenie", "intonatsiya", "zvuki_povtorenie",
    "privet", "kto_eto", "chto_eto", "otkuda", "vezhlivo", "znakomstvo_povtorenie",
    "on_ona_ono", "moy_moya", "semya", "mnozhestvennoe", "veshchi_povtorenie",
    "komandy", "chisla_1", "chisla_2", "kakoy_den", "zanyatie_povtorenie",
    "ya_znayu", "on_chitaet", "my_vy_oni", "moy_den", "pre_a1_povtorenie",
]
FIRST_LESSONS = [SEED_DATA / f"{slug}.json" for slug in PRE_A1]
# The order of the course. Pre-A1 comes first: a student who cannot read yet
# starts there, not in the middle of A1.
LEVELS = [
    ("pre_a1", 1, {"ru": "Pre-A1", "ar": "ما قبل A1", "en": "Pre-A1", "fr": "Pré-A1"}),
    ("a1", 2, {"ru": "A1", "ar": "المستوى A1", "en": "Level A1", "fr": "Niveau A1"}),
]
STRESS = "́"
AUTHOR_EMAIL = "content-seed@ponyatno.local"


@dataclass
class SeedResult:
    lessons: dict[str, int]
    created: bool

    @property
    def first_lesson_id(self) -> int:
        return next(iter(self.lessons.values()))


def plain(text: str) -> str:
    return text.replace(STRESS, "").replace("[", "").replace("]", "")


def stressed(text: str) -> str | None:
    """The stressed form, or nothing if the text carries no mark."""
    clean = text.replace("[", "").replace("]", "")
    return clean if STRESS in clean else None


def author(session: Session) -> UserAccount:
    found = session.scalars(select(UserAccount).filter_by(email=AUTHOR_EMAIL)).first()
    if found:
        return found
    row = UserAccount(
        email=AUTHOR_EMAIL,
        password_hash="!",
        full_name="Content seed",
        role="editor",
        native_lang="ru",
        ui_lang="ru",
        explain_lang="ru",
    )
    session.add(row)
    session.flush()
    return row


def ensure_levels(session: Session) -> None:
    """Create the levels and put them in course order.

    A database seeded before Pre-A1 existed has A1 at position 1. It moves
    out of the way first, because position is UNIQUE and checked per row.
    """
    rows = {row.code: row for row in session.scalars(select(Level))}
    misplaced = [rows[code] for code, position, _ in LEVELS
                 if code in rows and rows[code].position != position]
    for offset, row in enumerate(misplaced, 1):
        row.position = 1000 + offset
    session.flush()
    for code, position, title in LEVELS:
        if code in rows:
            rows[code].position = position
            # New languages are added; a title already edited stays as it is.
            rows[code].title = {**title, **(rows[code].title or {})}
        else:
            session.add(Level(code=code, position=position, title=title))
    session.flush()


def seed(session: Session) -> SeedResult:
    ensure_levels(session)
    writer = author(session)
    lessons: dict[str, int] = {}
    created = False
    for path in FIRST_LESSONS + [DATA]:
        doc = json.loads(path.read_text(encoding="utf8"))
        result = import_lesson(session, doc, writer.id)
        lessons[doc["lesson"]["slug"]] = result.lesson_id
        created |= result.created
    return SeedResult(lessons=lessons, created=created)


def main() -> None:
    from ..core.db import get_engine

    with Session(get_engine()) as session:
        result = seed(session)
        session.commit()
    state = "created" if result.created else "already present"
    for slug, lesson_id in result.lessons.items():
        print(f"lesson {lesson_id} {slug}: {state}")


if __name__ == "__main__":
    main()
