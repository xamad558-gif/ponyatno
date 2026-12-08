"""Response shapes of ``GET /content/lessons/{id}`` (contract §8).

The v2 models are the contract as written. v1 is the same response without
what migration 003 added to the type unions: ``scene`` items and ``locate``
exercises, which a client built on the earlier contract rejects (ADR 0003).
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

LangCode = Literal["ru", "ar", "en", "fr"]


class Media(BaseModel):
    asset_id: str
    url: str
    duration_ms: int | None = None


class Image(Media):
    width: int | None = None
    height: int | None = None
    alt_explain: str | None = None


class Point(BaseModel):
    x: float
    y: float


class ImageSpot(Point):
    position: int


class TargetText(BaseModel):
    id: int
    text: str
    # Added after v1 froze; optional, so an old client simply ignores it.
    stressed_text: str | None = None
    marked_text: str | None = None
    audio: Media | None = None


class ExplainText(BaseModel):
    id: int
    text: str


class Example(BaseModel):
    sentence_group_id: int
    target: TargetText
    explain: ExplainText | None = None
    target_lexeme_id: int | None = None


class Explanation(BaseModel):
    lexeme_id: int
    form: str
    note: str | None = None


class Lexeme(BaseModel):
    id: int
    form: str
    stressed_form: str | None = None
    pos: str
    gender: Literal["m", "f", "n"] | None = None
    plural_form: str | None = None
    transliteration: dict[str, str] = Field(default_factory=dict)
    audio: Media | None = None


class ItemBase(BaseModel):
    item_id: int
    position: int


class VocabularyItem(ItemBase):
    type: Literal["vocabulary"] = "vocabulary"
    concept_id: int
    lexeme: Lexeme
    explanations: list[Explanation] = Field(default_factory=list)
    image: Image | None = None
    examples: list[Example] = Field(default_factory=list)


class VerbProfile(BaseModel):
    aspect: Literal["нсв", "св"]
    aspect_pair: dict | None = None
    reflexive: bool
    government: str | None = None


class VerbForm(BaseModel):
    id: int
    tense: Literal["present", "past", "future"]
    person: int | None = None
    number: Literal["sg", "pl"]
    gender: Literal["m", "f", "n"] | None = None
    form: str
    stressed_form: str | None = None
    audio: Media | None = None


class VerbItem(ItemBase):
    type: Literal["verb"] = "verb"
    concept_id: int
    lexeme: Lexeme
    explanations: list[Explanation] = Field(default_factory=list)
    image: Image | None = None
    profile: VerbProfile
    tenses_in_lesson: list[str]
    forms: list[VerbForm]
    examples: list[Example] = Field(default_factory=list)


class SentenceItem(ItemBase):
    type: Literal["sentence"] = "sentence"
    sentence_group_id: int
    target: TargetText
    explain: ExplainText | None = None
    grammar_code: str | None = None


class GrammarItem(ItemBase):
    type: Literal["grammar"] = "grammar"
    grammar_rule_id: int
    code: str
    title_target: str
    title_explain: str | None = None
    explanation_explain: str | None = None
    explanation_format: Literal["markdown_basic"] = "markdown_basic"
    examples: list[Example] = Field(default_factory=list)


class DialogueLine(BaseModel):
    position: int
    speaker: str
    target: TargetText
    explain: ExplainText | None = None
    image: Image | None = None
    speaker_point: Point | None = None


class DialogueItem(ItemBase):
    type: Literal["dialogue"] = "dialogue"
    dialogue_id: int
    title_target: str
    title_explain: str | None = None
    audio: Media | None = None
    youtube_id: str | None = None
    lines: list[DialogueLine]


class ExerciseOption(BaseModel):
    id: str
    text_target: str | None = None
    # A choice written in the student's language (a meaning, a sound
    # comparison); absent when the option is Russian text.
    text_explain: str | None = None
    image: Image | None = None
    # v2 only, added after v1 froze (Д-35): why this choice is wrong, in the
    # student's language. Sent with client-mode exercises, which already carry
    # their answer in `validation`, so it reveals nothing new.
    feedback_explain: str | None = None


class FillRow(BaseModel):
    """One word of a fill-in, shown on its own line with a picture of its meaning."""
    text: str
    image: Image | None = None


class ExerciseItem(ItemBase):
    type: Literal["exercise"] = "exercise"
    exercise_id: int
    exercise_type: Literal[
        "mcq", "fill_blank", "match", "order", "listen", "conjugation", "locate"
    ]
    answer_mode: Literal["client", "server"]
    prompt_target: str | None = None
    prompt_explain: str | None = None
    hint_explain: str | None = None
    options: list[ExerciseOption] = Field(default_factory=list)
    grammar_code: str | None = None
    validation: dict | None = None
    # v2 only (Д-35): for a fill-in, why a wrong entry in each gap is wrong,
    # keyed like `validation.blanks`. Client mode only, as above.
    blank_feedback_explain: dict[str, str] = Field(default_factory=dict)
    image: Image | None = None
    spots: list[ImageSpot] = Field(default_factory=list)
    # v2 only: a fill-in split into words, each with its own gaps and picture.
    # The gaps are the same as in `prompt_target`, so grading does not change.
    rows: list[FillRow] = Field(default_factory=list)


class SceneSpot(ImageSpot):
    concept_id: int
    lexeme_id: int
    form: str
    stressed_form: str | None = None
    explain: str | None = None


class SceneItem(ItemBase):
    type: Literal["scene"] = "scene"
    image: Image
    spots: list[SceneSpot]


LessonItem = Annotated[
    Union[
        VocabularyItem, VerbItem, SentenceItem,
        GrammarItem, DialogueItem, ExerciseItem, SceneItem,
    ],
    Field(discriminator="type"),
]


class MissingExplanation(BaseModel):
    item_id: int | None = None
    field: str
    requested_lang: LangCode
    used_lang: LangCode | None = None


class LangInfo(BaseModel):
    target: LangCode
    explain_requested: LangCode
    explain_used: LangCode | None = None
    fallback_lang: LangCode | None = None
    missing_explanations: list[MissingExplanation] = Field(default_factory=list)


class LevelRef(BaseModel):
    code: str
    title_target: str
    title_explain: str | None = None


class TopicRef(BaseModel):
    id: int
    slug: str
    title_target: str
    title_explain: str | None = None


class LessonResponse(BaseModel):
    lesson_id: int
    revision: int
    published_at: str
    level: LevelRef
    topic: TopicRef
    title_target: str
    title_explain: str | None = None
    objective_explain: str | None = None
    cover_image: Image | None = None
    lang: LangInfo
    items: list[LessonItem]


# --- v1 ------------------------------------------------------------------------

class ExerciseItemV1(ExerciseItem):
    exercise_type: Literal[
        "mcq", "fill_blank", "match", "order", "listen", "conjugation"
    ]


LessonItemV1 = Annotated[
    Union[
        VocabularyItem, VerbItem, SentenceItem,
        GrammarItem, DialogueItem, ExerciseItemV1,
    ],
    Field(discriminator="type"),
]


class LessonResponseV1(LessonResponse):
    items: list[LessonItemV1]


def to_v1(lesson: LessonResponse) -> LessonResponseV1:
    """Drop what a v1 client cannot read.

    ``position`` keeps its stored value, so gaps may appear: the learner
    subsystem stores ``item_id`` and ``position``, and they must mean the same
    thing in both versions. A declared gap with no ``item_id`` is dropped too,
    because ``item_id`` was required when v1 was frozen.
    """
    items = [
        item for item in lesson.items
        if not isinstance(item, SceneItem)
        and not (isinstance(item, ExerciseItem) and item.exercise_type == "locate")
    ]
    kept = {item.item_id for item in items}
    # Gaps in the v2-only explanations of wrong answers are not v1's to report.
    missing = [
        entry for entry in lesson.lang.missing_explanations
        if entry.item_id in kept and not entry.field.endswith(".feedback")
    ]
    data = lesson.model_dump()
    data["items"] = [item.model_dump() for item in items]
    # The explanations of wrong answers are a v2 addition (Д-35): a v1
    # client gets the empty values its schema allows, never the texts.
    for entry in data["items"]:
        if entry["type"] == "exercise":
            entry["blank_feedback_explain"] = {}
            entry["rows"] = []
            for option in entry["options"]:
                option["feedback_explain"] = None
    data["lang"]["missing_explanations"] = [entry.model_dump() for entry in missing]
    return LessonResponseV1.model_validate(data)


# --- course map (levels, topics, lessons as stations) ------------------------

class LessonStation(BaseModel):
    """One lesson as a station on the topic map, in course order."""

    id: int
    slug: str
    position: int
    title: str
    title_explain: str | None = None
    objective_explain: str | None = None


class TopicSummary(BaseModel):
    id: int
    slug: str
    position: int
    title: str
    title_explain: str | None = None
    lessons_count: int


class LevelSummary(BaseModel):
    code: str
    position: int
    title: str
    title_explain: str | None = None
    topics: list[TopicSummary]


class LevelsResponse(BaseModel):
    explain_lang: str
    levels: list[LevelSummary]


class TopicMap(BaseModel):
    id: int
    slug: str
    level_code: str
    position: int
    title: str
    title_explain: str | None = None
    explain_lang: str
    lessons: list[LessonStation]


# --- question bank ---------------------------------------------------------------

class BankLesson(BaseModel):
    id: int
    title: str
    title_explain: str | None = None
    topic: str
    level: str  # level code, so a form can group lessons by level
    questions: int
    words: int


class BankGrammar(BaseModel):
    code: str
    title: str
    title_explain: str | None = None
    level: str
    questions: int


class BankOverview(BaseModel):
    lessons: list[BankLesson]
    grammar: list[BankGrammar]
