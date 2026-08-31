from __future__ import annotations

import logging
import tempfile
import time
import uuid
from datetime import date, datetime
from pathlib import Path

from aiogram import Bot
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from app.ai.base import AIProvider
from app.config import Settings
from app.db.models import GenerationHistory, Media, Post, User
from app.db.session import Database
from app.domain import AlbumContext, MediaItem, MediaType, PostStatus, ensure_transition
from app.media.downloader import download_telegram_file
from app.media.video import extract_representative_frames
from app.posts.builder import build_publication_text, replace_body
from app.utils import calculate_age, timezone

logger = logging.getLogger(__name__)


class PostService:
    def __init__(self, db: Database, bot: Bot, ai: AIProvider, settings: Settings) -> None:
        self.db, self.bot, self.ai, self.settings = db, bot, ai, settings

    async def create_draft(self, *, telegram_user_id: int, message_id: int, update_id: int | None, telegram_timestamp: datetime, comment: str | None, media_items: list[MediaItem], media_group_id: str | None = None) -> uuid.UUID | None:
        event_date = telegram_timestamp.astimezone(timezone(self.settings.timezone)).date()
        post = Post(
            telegram_user_id=telegram_user_id, telegram_message_id=message_id,
            telegram_update_id=update_id, telegram_timestamp=telegram_timestamp,
            event_date=event_date, original_comment=comment, media_group_id=media_group_id,
            status=PostStatus.COLLECTING.value,
        )
        async with self.db.session() as session:
            await session.execute(insert(User).values(telegram_user_id=telegram_user_id).on_conflict_do_nothing(index_elements=[User.telegram_user_id]))
            existing = await session.scalar(select(Post.id).where(Post.telegram_user_id == telegram_user_id, Post.telegram_message_id == message_id))
            if existing:
                return None
            session.add(post)
            await session.flush()
            for item in media_items:
                session.add(Media(post_id=post.id, telegram_file_id=item.file_id, telegram_file_unique_id=item.file_unique_id, media_type=item.media_type.value, media_group_id=media_group_id, position=item.position))
        return post.id

    async def collect_media_group_item(
        self,
        *,
        telegram_user_id: int,
        message_id: int,
        update_id: int | None,
        telegram_timestamp: datetime,
        comment: str | None,
        media_group_id: str,
        media_item: MediaItem,
    ) -> uuid.UUID | None:
        event_date = telegram_timestamp.astimezone(timezone(self.settings.timezone)).date()
        proposed_id = uuid.uuid4()
        async with self.db.session() as session:
            await session.execute(
                insert(User)
                .values(telegram_user_id=telegram_user_id)
                .on_conflict_do_nothing(index_elements=[User.telegram_user_id])
            )
            await session.execute(
                insert(Post)
                .values(
                    id=proposed_id,
                    telegram_user_id=telegram_user_id,
                    telegram_message_id=message_id,
                    telegram_update_id=update_id,
                    telegram_timestamp=telegram_timestamp,
                    event_date=event_date,
                    original_comment=comment,
                    media_group_id=media_group_id,
                    status=PostStatus.COLLECTING.value,
                    milestone=False,
                )
                .on_conflict_do_nothing(
                    constraint="uq_post_user_media_group",
                )
            )
            post = await session.scalar(
                select(Post)
                .where(
                    Post.telegram_user_id == telegram_user_id,
                    Post.media_group_id == media_group_id,
                )
                .with_for_update()
            )
            if not post:
                raise RuntimeError("Cannot create media-group draft")
            if post.status != PostStatus.COLLECTING.value:
                return None
            if comment and not post.original_comment:
                post.original_comment = comment
            count = await session.scalar(
                select(func.count(Media.id)).where(Media.post_id == post.id)
            )
            if (count or 0) < self.settings.max_media_group_items:
                await session.execute(
                    insert(Media)
                    .values(
                        post_id=post.id,
                        telegram_file_id=media_item.file_id,
                        telegram_file_unique_id=media_item.file_unique_id,
                        media_type=media_item.media_type.value,
                        media_group_id=media_group_id,
                        position=message_id,
                    )
                    .on_conflict_do_nothing(
                        constraint="uq_media_post_file",
                    )
                )
            return post.id

    async def recoverable_drafts(self) -> list[tuple[uuid.UUID, int]]:
        async with self.db.session() as session:
            await session.execute(
                update(Post)
                .where(
                    Post.status == PostStatus.PROCESSING.value,
                    Post.processing_kind == "generation",
                )
                .values(status=PostStatus.COLLECTING.value, processing_kind=None)
            )
            rows = await session.execute(
                select(Post.id, Post.telegram_user_id).where(
                    Post.status == PostStatus.COLLECTING.value
                )
            )
            return list(rows.tuples())

    async def generate(self, post_id: uuid.UUID, previous_caption: str | None = None) -> str:
        started = time.monotonic()
        async with self.db.session() as session:
            post = await session.scalar(select(Post).where(Post.id == post_id).options(selectinload(Post.media)))
            if not post:
                raise LookupError(post_id)
            current = PostStatus(post.status)
            ensure_transition(current, PostStatus.PROCESSING)
            post.status = PostStatus.PROCESSING.value
            post.processing_kind = "generation"
            await session.flush()
            event_date, comment = post.event_date, post.original_comment
            media_rows = [(row.telegram_file_id, row.telegram_file_unique_id, row.media_type, row.position) for row in post.media]

        try:
            with tempfile.TemporaryDirectory(prefix="family-album-") as temp:
                ai_media = await self._prepare_media(media_rows, Path(temp))
                age = calculate_age(self.settings.child_birth_date, event_date) if self.settings.child_birth_date else None
                context = AlbumContext(event_date=event_date, child_name=self.settings.child_name, child_age=age, humor_level=self.settings.humor_level, emoji_enabled=self.settings.emoji_enabled, caption_length=self.settings.caption_length, custom_style_prompt=self.settings.custom_style_prompt)
                result = await self.ai.generate_post(ai_media, comment, context, previous_caption)
            final = build_publication_text(event_date, result.post)
            async with self.db.session() as session:
                post = await session.get(Post, post_id)
                if not post or PostStatus(post.status) != PostStatus.PROCESSING:
                    raise RuntimeError("Draft changed during generation")
                post.generated_caption = result.post.caption
                post.final_caption = final
                post.milestone = result.post.milestone
                post.milestone_type = result.post.milestone_type
                post.milestone_description = result.post.milestone_description
                post.status = PostStatus.PREVIEW.value
                post.processing_kind = None
                session.add(GenerationHistory(post_id=post_id, provider=result.provider, model=result.model, prompt_version=result.prompt_version, generated_caption=result.post.caption, raw_response=result.raw_response, input_tokens=result.input_tokens, output_tokens=result.output_tokens, estimated_cost=result.estimated_cost))
            logger.info("post_generated", extra={"event": "post_generated", "post_id": str(post_id), "provider": result.provider, "model": result.model, "duration": round(time.monotonic() - started, 3), "success": True, "input_tokens": result.input_tokens, "output_tokens": result.output_tokens})
            return final
        except Exception:
            async with self.db.session() as session:
                post = await session.get(Post, post_id)
                if post and post.status == PostStatus.PROCESSING.value:
                    post.status = PostStatus.ERROR.value
                    post.processing_kind = None
            logger.exception("post_generation_failed", extra={"event": "post_generation_failed", "post_id": str(post_id), "duration": round(time.monotonic() - started, 3), "success": False})
            raise

    async def edit(self, post_id: uuid.UUID, telegram_user_id: int, text: str) -> str:
        async with self.db.session() as session:
            post = await session.get(Post, post_id)
            if not post or post.telegram_user_id != telegram_user_id or post.status != PostStatus.PREVIEW.value:
                raise LookupError(post_id)
            post.final_caption = replace_body(post.event_date, text)
            return post.final_caption

    async def edit_date(self, post_id: uuid.UUID, telegram_user_id: int, value: date) -> str:
        async with self.db.session() as session:
            post = await session.get(Post, post_id)
            if not post or post.telegram_user_id != telegram_user_id or post.status != PostStatus.PREVIEW.value:
                raise LookupError(post_id)
            post.event_date = value
            body = (post.final_caption or "").split("\n\n", 1)[-1]
            post.final_caption = replace_body(value, body)
            return post.final_caption

    async def cancel(self, post_id: uuid.UUID, telegram_user_id: int) -> bool:
        async with self.db.session() as session:
            post = await session.get(Post, post_id)
            if not post or post.telegram_user_id != telegram_user_id or post.status not in {PostStatus.PREVIEW.value, PostStatus.ERROR.value, PostStatus.COLLECTING.value}:
                return False
            post.status = PostStatus.CANCELLED.value
            return True

    async def get_final_caption(self, post_id: uuid.UUID, telegram_user_id: int) -> str | None:
        async with self.db.session() as session:
            post = await session.get(Post, post_id)
            return post.final_caption if post and post.telegram_user_id == telegram_user_id else None

    async def _prepare_media(self, rows: list[tuple[str, str, str, int]], directory: Path) -> list[MediaItem]:
        result: list[MediaItem] = []
        for file_id, unique_id, media_type, position in rows:
            if media_type == MediaType.PHOTO.value:
                path = await download_telegram_file(self.bot, file_id, directory / f"photo-{position}.jpg", self.settings.max_media_bytes)
                result.append(MediaItem(file_id, unique_id, MediaType.PHOTO, position, path, "image/jpeg"))
            else:
                video = await download_telegram_file(self.bot, file_id, directory / f"video-{position}.mp4", self.settings.max_media_bytes)
                frames = await extract_representative_frames(video, directory / f"frames-{position}", self.settings.video_frame_count, self.settings.video_processing_timeout)
                result.extend(MediaItem(file_id, f"{unique_id}-{i}", MediaType.PHOTO, i, frame, "image/jpeg") for i, frame in enumerate(frames))
        return result
