"""Indekse te çelësat e huaj dhe lidhja e testit me materialin.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEXES = (
    ("subjects", "user_id"),
    ("materials", "subject_id"),
    ("quizzes", "subject_id"),
    ("quiz_attempts", "quiz_id"),
    ("quiz_attempts", "user_id"),
)


def upgrade():
    with op.batch_alter_table("quizzes") as batch:
        batch.add_column(sa.Column("material_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "quizzes_material_id_fkey", "materials", ["material_id"], ["id"], ondelete="SET NULL"
        )
    for table, column in (*INDEXES, ("quizzes", "material_id")):
        op.create_index(f"ix_{table}_{column}", table, [column])
    # Testet e vjetra lidhen nga titulli, vetëm kur një material i vetëm përputhet.
    matches = (
        "SELECT {what} FROM materials m WHERE m.subject_id = quizzes.subject_id "
        "AND substr('Test: ' || m.title, 1, 180) = quizzes.title"
    )
    op.execute(
        f"UPDATE quizzes SET material_id = ({matches.format(what='min(m.id)')}) "
        f"WHERE ({matches.format(what='count(*)')}) = 1"
    )


def downgrade():
    for table, column in (*INDEXES, ("quizzes", "material_id")):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
    with op.batch_alter_table("quizzes") as batch:
        batch.drop_constraint("quizzes_material_id_fkey", type_="foreignkey")
        batch.drop_column("material_id")
