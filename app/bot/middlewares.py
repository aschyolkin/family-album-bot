from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy.dialects.postgresql import insert

from app.db.models import ProcessedUpdate
from app.db.session import Database


class AllowedUsersMiddleware(BaseMiddleware):
    def __init__(self, allowed_ids: frozenset[int]) -> None:
        self.allowed_ids = allowed_ids

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]], event: TelegramObject, data: dict[str, Any]) -> Any:
        user = getattr(event, "from_user", None)
        if user and user.id not in self.allowed_ids:
            if isinstance(event, Message):
                await event.answer("Бот доступен только членам семьи.")
            elif isinstance(event, CallbackQuery):
                await event.answer("Нет доступа", show_alert=True)
            return None
        return await handler(event, data)


class UpdateIdempotencyMiddleware(BaseMiddleware):
    def __init__(self, db: Database) -> None:
        self.db = db

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]], event: TelegramObject, data: dict[str, Any]) -> Any:
        update = data.get("event_update")
        update_id = getattr(update, "update_id", None)
        if update_id is not None:
            async with self.db.session() as session:
                result = await session.execute(insert(ProcessedUpdate).values(update_id=update_id).on_conflict_do_nothing())
                if result.rowcount == 0:
                    return None
        return await handler(event, data)

