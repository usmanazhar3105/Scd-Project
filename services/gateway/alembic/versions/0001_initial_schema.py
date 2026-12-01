"""Initial database schema migration for idea-validator

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-27 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create Enums
    compute_enum = postgresql.ENUM(
        "laptop", "free_gpu", "paid", name="compute_enum", create_type=False
    )
    compute_enum.create(op.get_bind(), checkfirst=True)

    goal_enum = postgresql.ENUM(
        "startup", "portfolio", "course_project", name="goal_enum", create_type=False
    )
    goal_enum.create(op.get_bind(), checkfirst=True)

    idea_source_enum = postgresql.ENUM(
        "own", "generated", name="idea_source_enum", create_type=False
    )
    idea_source_enum.create(op.get_bind(), checkfirst=True)

    verdict_enum = postgresql.ENUM(
        "GO",
        "PIVOT",
        "NO-GO",
        "INSUFFICIENT_EVIDENCE",
        name="verdict_enum",
        create_type=False,
    )
    verdict_enum.create(op.get_bind(), checkfirst=True)

    # 2. Table: users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("hash", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"])

    # 3. Table: profiles
    op.create_table(
        "profiles",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("hours_per_week", sa.Integer(), nullable=False, default=0),
        sa.Column("weeks_available", sa.Integer(), nullable=False, default=0),
        sa.Column("team_size", sa.Integer(), nullable=False, default=1),
        sa.Column(
            "compute",
            sa.Enum("laptop", "free_gpu", "paid", name="compute_enum"),
            nullable=False,
        ),
        sa.Column(
            "goal",
            sa.Enum("startup", "portfolio", "course_project", name="goal_enum"),
            nullable=False,
        ),
        sa.Column("interests", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )

    # 4. Table: ideas
    op.create_table(
        "ideas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column(
            "source",
            sa.Enum("own", "generated", name="idea_source_enum"),
            nullable=False,
        ),
    )
    op.create_index("ix_ideas_id", "ideas", ["id"])
    op.create_index("ix_ideas_user_id", "ideas", ["user_id"])

    # 5. Table: idea_versions
    op.create_table(
        "idea_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "idea_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ideas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False, default=1),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_idea_versions_id", "idea_versions", ["id"])
    op.create_index("ix_idea_versions_idea_id", "idea_versions", ["idea_id"])

    # 6. Table: verdicts
    op.create_table(
        "verdicts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("idea_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "verdict",
            sa.Enum(
                "GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE", name="verdict_enum"
            ),
            nullable=False,
        ),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
    )
    op.create_index("ix_verdicts_id", "verdicts", ["id"])
    op.create_index("ix_verdicts_version_id", "verdicts", ["version_id"])

    # 7. Table: dimension_scores
    op.create_table(
        "dimension_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "verdict_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("verdicts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(length=100), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("conf", sa.Float(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )
    op.create_index("ix_dimension_scores_id", "dimension_scores", ["id"])
    op.create_index(
        "ix_dimension_scores_verdict_id", "dimension_scores", ["verdict_id"]
    )

    # 8. Table: approvals
    op.create_table(
        "approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column("decision", sa.String(length=50), nullable=False),
    )
    op.create_index("ix_approvals_id", "approvals", ["id"])
    op.create_index("ix_approvals_run_id", "approvals", ["run_id"])

    # 9. Table: traces_index
    op.create_table(
        "traces_index",
        sa.Column("run_id", sa.String(length=64), primary_key=True),
        sa.Column("cost", sa.Float(), nullable=False, default=0.0),
        sa.Column("latency", sa.Float(), nullable=False, default=0.0),
        sa.Column("status", sa.String(length=50), nullable=False, default="pending"),
    )
    op.create_index("ix_traces_index_run_id", "traces_index", ["run_id"])

    # 10. Table: conversations
    op.create_table(
        "conversations",
        sa.Column(
            "idea_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ideas.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("turns", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )


def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.drop_table("conversations")
    op.drop_table("traces_index")
    op.drop_table("approvals")
    op.drop_table("dimension_scores")
    op.drop_table("verdicts")
    op.drop_table("idea_versions")
    op.drop_table("ideas")
    op.drop_table("profiles")
    op.drop_table("users")

    # Drop custom enums
    verdict_enum = postgresql.ENUM(
        "GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE", name="verdict_enum"
    )
    verdict_enum.drop(op.get_bind(), checkfirst=True)

    idea_source_enum = postgresql.ENUM("own", "generated", name="idea_source_enum")
    idea_source_enum.drop(op.get_bind(), checkfirst=True)

    goal_enum = postgresql.ENUM(
        "startup", "portfolio", "course_project", name="goal_enum"
    )
    goal_enum.drop(op.get_bind(), checkfirst=True)

    compute_enum = postgresql.ENUM("laptop", "free_gpu", "paid", name="compute_enum")
    compute_enum.drop(op.get_bind(), checkfirst=True)
