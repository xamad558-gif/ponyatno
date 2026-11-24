"""A client built on the contract as it stood before migration 003.

Deliberately separate from ``server/content/schemas.py``: importing the server's
models would make this test agree with itself. Only the parts that decide
whether an old client can read a lesson are kept.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


class Item(BaseModel):
    item_id: int
    position: int


class Vocabulary(Item):
    type: Literal["vocabulary"]


class Verb(Item):
    type: Literal["verb"]


class Sentence(Item):
    type: Literal["sentence"]


class Grammar(Item):
    type: Literal["grammar"]


class Dialogue(Item):
    type: Literal["dialogue"]


class Exercise(Item):
    type: Literal["exercise"]
    exercise_type: Literal["mcq", "fill_blank", "match", "order", "listen", "conjugation"]


OldItem = Annotated[
    Union[Vocabulary, Verb, Sentence, Grammar, Dialogue, Exercise],
    Field(discriminator="type"),
]


class Missing(BaseModel):
    item_id: int
    field: str


class Lang(BaseModel):
    missing_explanations: list[Missing]


class OldLesson(BaseModel):
    lesson_id: int
    lang: Lang
    items: list[OldItem]
