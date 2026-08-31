"""Initial schema."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("users", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("telegram_user_id", sa.BigInteger(), nullable=False, unique=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("children", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("name", sa.String(100)), sa.Column("birth_date", sa.Date()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("album_settings", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("child_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("children.id"), unique=True, nullable=False), sa.Column("timezone", sa.String(100), nullable=False), sa.Column("humor_level", sa.String(20), nullable=False), sa.Column("emoji_enabled", sa.Boolean(), nullable=False), sa.Column("caption_length", sa.String(20), nullable=False), sa.Column("custom_style_prompt", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("posts", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("telegram_user_id", sa.BigInteger(), nullable=False), sa.Column("telegram_message_id", sa.BigInteger(), nullable=False), sa.Column("telegram_update_id", sa.BigInteger()), sa.Column("telegram_timestamp", sa.DateTime(timezone=True), nullable=False), sa.Column("event_date", sa.Date(), nullable=False), sa.Column("original_comment", sa.Text()), sa.Column("generated_caption", sa.Text()), sa.Column("final_caption", sa.Text()), sa.Column("status", sa.String(20), nullable=False), sa.Column("milestone", sa.Boolean(), nullable=False), sa.Column("milestone_type", sa.String(50)), sa.Column("milestone_description", sa.String(300)), sa.Column("channel_message_id", sa.BigInteger()), sa.Column("channel_message_ids", postgresql.JSONB()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("published_at", sa.DateTime(timezone=True)), sa.UniqueConstraint("telegram_user_id", "telegram_message_id", name="uq_post_user_message"))
    op.create_index("ix_posts_telegram_user_id", "posts", ["telegram_user_id"])
    op.create_index("ix_posts_status", "posts", ["status"])
    op.create_table("media", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("post_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False), sa.Column("telegram_file_id", sa.Text(), nullable=False), sa.Column("telegram_file_unique_id", sa.Text(), nullable=False), sa.Column("media_type", sa.String(20), nullable=False), sa.Column("media_group_id", sa.String(100)), sa.Column("position", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.UniqueConstraint("post_id", "telegram_file_unique_id", name="uq_media_post_file"))
    op.create_index("ix_media_post_id", "media", ["post_id"])
    op.create_index("ix_media_media_group_id", "media", ["media_group_id"])
    op.create_index("ix_media_group_position", "media", ["media_group_id", "position"])
    op.create_table("generation_history", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("post_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False), sa.Column("provider", sa.String(50), nullable=False), sa.Column("model", sa.String(100), nullable=False), sa.Column("prompt_version", sa.String(30), nullable=False), sa.Column("generated_caption", sa.Text(), nullable=False), sa.Column("raw_response", postgresql.JSONB()), sa.Column("input_tokens", sa.Integer()), sa.Column("output_tokens", sa.Integer()), sa.Column("estimated_cost", sa.Numeric(12, 8)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_generation_history_post_id", "generation_history", ["post_id"])
    op.create_table("processed_updates", sa.Column("update_id", sa.BigInteger(), primary_key=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))


def downgrade() -> None:
    op.drop_table("processed_updates")
    op.drop_table("generation_history")
    op.drop_table("media")
    op.drop_table("posts")
    op.drop_table("album_settings")
    op.drop_table("children")
    op.drop_table("users")

