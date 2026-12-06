from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.models.enums import VerdictEnum

if TYPE_CHECKING:
    from src.models.idea import IdeaVersion


class Verdict(Base):
    __tablename__ = "verdicts"
    # Two requests that store the same result at the same time keep one row.
    __table_args__ = (UniqueConstraint("version_id", "run_id", name="uq_verdicts_version_run"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("idea_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    verdict: Mapped[VerdictEnum] = mapped_column(
        # Store the value ("NO-GO"), not the Python name ("NO_GO").
        SQLEnum(
            VerdictEnum,
            name="verdict_enum",
            create_type=False,
            values_callable=lambda enum: [member.value for member in enum],
        ),
        nullable=False,
    )
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    card: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # Relationships
    version: Mapped[IdeaVersion] = relationship(
        "IdeaVersion", back_populates="verdicts"
    )
    dimension_scores: Mapped[list[DimensionScore]] = relationship(
        "DimensionScore",
        back_populates="verdict_rel",
        cascade="all, delete-orphan",
    )


class DimensionScore(Base):
    __tablename__ = "dimension_scores"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    verdict_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("verdicts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dimension: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    # Empty when the dimension could not be scored.
    score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    conf: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    evidence: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    # Relationships
    verdict_rel: Mapped[Verdict] = relationship(
        "Verdict", back_populates="dimension_scores"
    )
