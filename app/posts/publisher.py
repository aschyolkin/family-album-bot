from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.types import InputMediaPhoto, InputMediaVideo
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.db.models import Post
from app.db.session import Database
from app.domain import MediaType, PostStatus

logger = logging.getLogger(__name__)


class AlreadyHandledError(RuntimeError):
    pass


class Publisher:
    def __init__(self, db: Database, bot: Bot, channel_id: int) -> None:
        self.db, self.bot, self.channel_id = db, bot, channel_id

    async def publish(self, post_id: uuid.UUID, telegram_user_id: int) -> list[int]:
        # Claim and commit before the Telegram request. A network-ambiguous failure is
        # made terminal and is never retried automatically, favoring no duplicate post.
        async with self.db.session() as session:
            claimed = await session.execute(
                update(Post).where(
                    Post.id == post_id,
                    Post.telegram_user_id == telegram_user_id,
                    Post.status == PostStatus.PREVIEW.value,
                ).values(
                    status=PostStatus.PROCESSING.value,
                    processing_kind="publication",
                )
            )
            if claimed.rowcount != 1:
                raise AlreadyHandledError(str(post_id))

        async with self.db.session() as session:
            post = await session.scalar(select(Post).where(Post.id == post_id).options(selectinload(Post.media)))
            if not post or not post.final_caption:
                raise LookupError(post_id)
            caption = post.final_caption
            media = [(row.telegram_file_id, row.media_type) for row in post.media]

        try:
            message_ids = await self._send(caption, media)
        except Exception:
            async with self.db.session() as session:
                post = await session.get(Post, post_id)
                if post and post.status == PostStatus.PROCESSING.value:
                    post.status = PostStatus.CANCELLED.value
                    post.processing_kind = None
            logger.exception("publication_failed", extra={"event": "publication_failed", "post_id": str(post_id), "success": False})
            raise

        async with self.db.session() as session:
            post = await session.get(Post, post_id)
            if not post:
                raise LookupError(post_id)
            post.status = PostStatus.PUBLISHED.value
            post.processing_kind = None
            post.channel_message_id = message_ids[0]
            post.channel_message_ids = message_ids
            post.published_at = datetime.now(UTC)
        logger.info("post_published", extra={"event": "post_published", "post_id": str(post_id), "success": True})
        return message_ids

    async def _send(self, caption: str, media: list[tuple[str, str]]) -> list[int]:
        if not media:
            message = await self.bot.send_message(self.channel_id, caption)
            return [message.message_id]
        if len(media) == 1:
            file_id, kind = media[0]
            message = await (self.bot.send_photo(self.channel_id, file_id, caption=caption) if kind == MediaType.PHOTO.value else self.bot.send_video(self.channel_id, file_id, caption=caption))
            return [message.message_id]
        group = []
        for index, (file_id, kind) in enumerate(media):
            kwargs = {"media": file_id, "caption": caption if index == 0 else None}
            group.append(InputMediaPhoto(**kwargs) if kind == MediaType.PHOTO.value else InputMediaVideo(**kwargs))
        messages = await self.bot.send_media_group(self.channel_id, group)
        return [message.message_id for message in messages]
