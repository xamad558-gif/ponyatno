"""content group 5/5 - pictures: media_asset, image_spot. Added in 003.

Tables 30-31. Owner: content subsystem.

Pictures are part of how a word is learnt in this platform, not decoration:
a scene with numbered words, a campus map that leads to rooms, a picture
behind every dialogue line. So a picture is a row with its own description
(alt text in the translation languages), source and license, and the points
drawn on it are rows with real foreign keys.

Sound is deliberately NOT moved here. It needs no points, no crop and no alt
text; ``audio_key`` columns stay where they are (Д-43).

Deletion policy:
  * a point belongs to its picture        -> CASCADE
  * a picture or a row a point refers to  -> RESTRICT, so nothing a published
    lesson shows can disappear from under it
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import (
    ImageMime,
    ImageSource,
    PublishStatus,
    enum_check,
    lang_map_checks,
    percent_check,
)


class MediaAsset(Base, IdMixin, TimestampMixin):
    """One picture file.

    ``storage_key`` is the object key in MinIO and never leaves the server;
    the API returns ``{asset_id, url, alt, width, height}``.

    ``alt`` describes the picture for a screen reader, per translation
    language: ``{"en": "A lecture hall with a whiteboard", "ar": "..."}``.
    The database only checks the keys (Д-42б). "A published lesson needs an
    English alt for every picture it shows" reads other tables, so it is a
    service rule (Д-32, Д-15).

    No crop columns: a word cut out of a scene is saved by the editor as its
    own file. A derived-picture model is deferred (Д-43).
    """

    __tablename__ = "media_asset"

    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    mime: Mapped[str] = mapped_column(Text, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    alt: Mapped[dict | None] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    # Free text on purpose: 'own photo', 'CC BY 4.0, Wikimedia Commons, ...',
    # 'generated, model X'. Required, so no picture enters without one.
    license: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=PublishStatus.DRAFT
    )

    spots: Mapped[list["ImageSpot"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
        order_by="ImageSpot.position",
    )

    __table_args__ = (
        UniqueConstraint("storage_key"),
        enum_check("mime", ImageMime, name="mime_valid"),
        enum_check("source", ImageSource, name="source_valid"),
        enum_check("status", PublishStatus, name="status_valid"),
        # An SVG may have no pixel size; a raster picture has both.
        CheckConstraint("(width IS NULL) = (height IS NULL)", name="size_pair"),
        CheckConstraint(
            "width IS NULL OR (width > 0 AND height > 0)", name="size_positive"
        ),
        CheckConstraint("length(btrim(license)) > 0", name="license_not_blank"),
        *lang_map_checks("alt"),
    )


class ImageSpot(Base, IdMixin, TimestampMixin):
    """A numbered point on a picture, pointing at exactly one row.

    One table serves the three kinds of point in the design:

        concept_id  a word in a scene            (lecture hall -> доска)
        topic_id    a place on the level map     (campus -> университет)
        lesson_id   a room on a topic plan       (university -> деканат)

    Three nullable foreign keys and ``num_nonnulls(...) = 1`` - the same
    pattern as ``lesson_item`` (Д-03), for the same reason: a polymorphic
    ``ref_id`` could not be checked by the database.

    ``x`` and ``y`` are percent of the picture's width and height, measured
    from the top-left corner. They do not mirror for Arabic: the picture
    itself is not mirrored, only the text around it.
    """

    __tablename__ = "image_spot"

    asset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    x: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    y: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)

    concept_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("concept.id", ondelete="RESTRICT")
    )
    topic_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="RESTRICT")
    )
    lesson_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="RESTRICT")
    )

    asset: Mapped[MediaAsset] = relationship(back_populates="spots")

    __table_args__ = (
        # The number shown on the picture; also covers lookups by asset_id.
        UniqueConstraint("asset_id", "position"),
        CheckConstraint("position > 0", name="position_positive"),
        percent_check("x"),
        percent_check("y"),
        CheckConstraint(
            "num_nonnulls(concept_id, topic_id, lesson_id) = 1",
            name="exactly_one_ref",
        ),
        Index("ix_image_spot_concept_id", "concept_id"),
        Index("ix_image_spot_topic_id", "topic_id"),
        Index("ix_image_spot_lesson_id", "lesson_id"),
    )
