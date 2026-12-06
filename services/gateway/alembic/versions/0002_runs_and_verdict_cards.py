"""Runs with their owner, full verdict cards, unscored dimensions

Revision ID: 0002_runs_and_verdict_cards
Revises: 0001_initial_schema
Create Date: 2026-12-06 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_runs_and_verdict_cards"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "idea_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ideas.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("state", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cache_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_runs_user_id", "runs", ["user_id"])
    op.create_index("ix_runs_idea_id", "runs", ["idea_id"])

    op.add_column("verdicts", sa.Column("run_id", sa.String(length=64), nullable=True))
    op.add_column(
        "verdicts",
        sa.Column("card", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
    )
    op.add_column(
        "verdicts",
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_verdicts_run_id", "verdicts", ["run_id"])
    op.create_unique_constraint("uq_verdicts_version_run", "verdicts", ["version_id", "run_id"])
    op.create_unique_constraint("uq_idea_versions_number", "idea_versions", ["idea_id", "version"])
    op.alter_column("dimension_scores", "score", existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM dimension_scores WHERE score IS NULL")
    op.alter_column("dimension_scores", "score", existing_type=sa.Float(), nullable=False)
    op.drop_constraint("uq_idea_versions_number", "idea_versions", type_="unique")
    op.drop_constraint("uq_verdicts_version_run", "verdicts", type_="unique")
    op.drop_index("ix_verdicts_run_id", table_name="verdicts")
    op.drop_column("verdicts", "created_at")
    op.drop_column("verdicts", "card")
    op.drop_column("verdicts", "run_id")
    op.drop_table("runs")
