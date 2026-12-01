from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SQLEnum
from sqlalchemy import ForeignKey, Integer
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.models.enums import ComputeEnum, GoalEnum

if TYPE_CHECKING:
    from src.models.user import User


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skills: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    hours_per_week: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    weeks_available: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    team_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    compute: Mapped[ComputeEnum] = mapped_column(
        SQLEnum(ComputeEnum, name="compute_enum", create_type=False),
        nullable=False,
        default=ComputeEnum.laptop,
    )
    goal: Mapped[GoalEnum] = mapped_column(
        SQLEnum(GoalEnum, name="goal_enum", create_type=False),
        nullable=False,
        default=GoalEnum.startup,
    )
    interests: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="profile")
