from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SQLEnum
from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.models.enums import VerdictEnum

if TYPE_CHECKING:
    from src.models.idea import IdeaVersion


class Verdict(Base):
    __tablename__ = "verdicts"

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
        SQLEnum(VerdictEnum, name="verdict_enum", create_type=False),
        nullable=False,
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
    score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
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
