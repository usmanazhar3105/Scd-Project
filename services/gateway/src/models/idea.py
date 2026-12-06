from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.models.enums import IdeaSourceEnum

if TYPE_CHECKING:
    from src.models.conversation import Conversation
    from src.models.user import User
    from src.models.verdict import Verdict


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    source: Mapped[IdeaSourceEnum] = mapped_column(
        SQLEnum(IdeaSourceEnum, name="idea_source_enum", create_type=False),
        nullable=False,
        default=IdeaSourceEnum.own,
    )

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="ideas")
    versions: Mapped[list[IdeaVersion]] = relationship(
        "IdeaVersion", back_populates="idea", cascade="all, delete-orphan"
    )
    conversation: Mapped[Conversation] = relationship(
        "Conversation",
        back_populates="idea",
        uselist=False,
        cascade="all, delete-orphan",
    )


class IdeaVersion(Base):
    __tablename__ = "idea_versions"
    __table_args__ = (UniqueConstraint("idea_id", "version", name="uq_idea_versions_number"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    idea_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ideas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    idea: Mapped[Idea] = relationship("Idea", back_populates="versions")
    verdicts: Mapped[list[Verdict]] = relationship(
        "Verdict", back_populates="version", cascade="all, delete-orphan"
    )
