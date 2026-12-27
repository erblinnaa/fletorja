"""Cache i përgjigjeve AI dhe hash-i i përmbajtjes së materialit.

Revision ID: 0003
Revises: 0002
"""
import hashlib

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("materials", sa.Column("content_hash", sa.String(64), nullable=True))
    op.create_index("ix_materials_content_hash", "materials", ["content_hash"])
    op.create_table(
        "ai_cache",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "kind", "key", name="uq_ai_cache_entry"),
    )
    connection = op.get_bind()
    for material_id, content in connection.execute(sa.text("SELECT id, content FROM materials")).all():
        digest = hashlib.sha256(" ".join(content.split()).encode("utf-8")).hexdigest()
        connection.execute(
            sa.text("UPDATE materials SET content_hash = :digest WHERE id = :id"),
            {"digest": digest, "id": material_id},
        )


def downgrade():
    op.drop_table("ai_cache")
    op.drop_index("ix_materials_content_hash", table_name="materials")
    with op.batch_alter_table("materials") as batch:
        batch.drop_column("content_hash")
