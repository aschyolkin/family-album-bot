from __future__ import annotations

from aiogram import Bot
from aiogram.enums import ChatMemberStatus, ChatType
from sqlalchemy import select, text

from app.config import Settings
from app.db.models import AlbumSettings, Child
from app.db.session import Database


async def check_database(db: Database) -> None:
    async with db.session() as session:
        await session.execute(text("SELECT 1"))


async def check_telegram(bot: Bot, channel_id: int) -> None:
    me = await bot.get_me()
    chat = await bot.get_chat(channel_id)
    if chat.type != ChatType.CHANNEL:
        raise RuntimeError("TELEGRAM_CHANNEL_ID is not a channel")
    membership = await bot.get_chat_member(channel_id, me.id)
    if membership.status not in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}:
        raise RuntimeError("Bot is not a channel administrator")
    if membership.status == ChatMemberStatus.ADMINISTRATOR and not getattr(membership, "can_post_messages", False):
        raise RuntimeError("Bot lacks the Post Messages permission in the channel")


async def seed_album_settings(db: Database, settings: Settings) -> None:
    async with db.session() as session:
        existing = await session.scalar(select(Child).limit(1))
        if existing:
            return
        child = Child(name=settings.child_name, birth_date=settings.child_birth_date)
        session.add(child)
        await session.flush()
        session.add(AlbumSettings(child_id=child.id, timezone=settings.timezone, humor_level=settings.humor_level, emoji_enabled=settings.emoji_enabled, caption_length=settings.caption_length, custom_style_prompt=settings.custom_style_prompt))

