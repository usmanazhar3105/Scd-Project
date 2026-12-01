from sqlalchemy import Float, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class TraceIndex(Base):
    __tablename__ = "traces_index"

    run_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
        index=True,
    )
    cost: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )
    latency: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
    )
