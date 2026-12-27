"""Skema siç ishte para migrimeve.

Për databazat ekzistuese shënohet vetëm me `flask db stamp 0001`.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _id():
    return sa.Column("id", sa.Integer(), primary_key=True)


def _created():
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False)


def _parent(name, table):
    return sa.Column(name, sa.Integer(), sa.ForeignKey(f"{table}.id", ondelete="CASCADE"), nullable=False)


def upgrade():
    op.create_table(
        "users",
        _id(),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("theme", sa.String(10), nullable=False, server_default="light"),
        _created(),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "subjects",
        _id(),
        _parent("user_id", "users"),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("color", sa.String(20), nullable=False),
        _created(),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "materials",
        _id(),
        _parent("subject_id", "subjects"),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.String(255)),
        sa.Column("mime_type", sa.String(100)),
        sa.Column("summary", sa.Text()),
        _created(),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "quizzes",
        _id(),
        _parent("subject_id", "subjects"),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("questions_json", sa.JSON(), nullable=False),
        _created(),
    )
    op.create_table(
        "quiz_attempts",
        _id(),
        _parent("quiz_id", "quizzes"),
        _parent("user_id", "users"),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("answers_json", sa.JSON(), nullable=False),
        _created(),
    )


def downgrade():
    for table in ("quiz_attempts", "quizzes", "materials", "subjects", "users"):
        op.drop_table(table)
