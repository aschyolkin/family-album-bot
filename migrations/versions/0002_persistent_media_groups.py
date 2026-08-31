"""Persist Telegram media-group identity on drafts."""

import sqlalchemy as sa
from alembic import op

revision = "0002_persistent_media_groups"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("posts", sa.Column("media_group_id", sa.String(length=100), nullable=True))
    op.add_column("posts", sa.Column("processing_kind", sa.String(length=20), nullable=True))
    op.create_unique_constraint(
        "uq_post_user_media_group",
        "posts",
        ["telegram_user_id", "media_group_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_post_user_media_group", "posts", type_="unique")
    op.drop_column("posts", "processing_kind")
    op.drop_column("posts", "media_group_id")
