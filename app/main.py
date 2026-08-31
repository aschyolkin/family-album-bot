from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.ai.deepseek import DeepSeekProvider
from app.bot.handlers import AlbumHandlers
from app.bot.middlewares import AllowedUsersMiddleware, UpdateIdempotencyMiddleware
from app.config import get_settings
from app.db.session import Database
from app.logging import configure_logging
from app.posts.publisher import Publisher
from app.posts.service import PostService
from app.startup import check_database, check_telegram, seed_album_settings

logger = logging.getLogger(__name__)


async def run() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    bot = Bot(settings.telegram_bot_token.get_secret_value())
    db = Database(settings.database_url)
    ai = DeepSeekProvider(settings)
    service = PostService(db, bot, ai, settings)
    publisher = Publisher(db, bot, settings.telegram_channel_id)
    handlers = AlbumHandlers(service, publisher, settings.media_group_debounce_seconds, settings.max_media_group_items)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.message.outer_middleware(AllowedUsersMiddleware(settings.allowed_telegram_user_ids))
    dispatcher.callback_query.outer_middleware(AllowedUsersMiddleware(settings.allowed_telegram_user_ids))
    dispatcher.message.outer_middleware(UpdateIdempotencyMiddleware(db))
    dispatcher.callback_query.outer_middleware(UpdateIdempotencyMiddleware(db))
    dispatcher.include_router(handlers.router)
    try:
        await check_database(db)
        await seed_album_settings(db, settings)
        await check_telegram(bot, settings.telegram_channel_id)
        await ai.healthcheck()
        recovered = await handlers.recover_drafts()
        me = await bot.get_me()
        logger.info("startup_ok", extra={"event": "startup_ok", "bot_id": me.id, "provider": ai.name, "model": ai.model, "recovered_drafts": recovered, "success": True})
        await bot.delete_webhook(drop_pending_updates=False)
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        await handlers.collector.close()
        await ai.close()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(run())
