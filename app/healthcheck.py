from __future__ import annotations

import argparse
import asyncio

from aiogram import Bot

from app.ai.deepseek import DeepSeekProvider
from app.config import get_settings
from app.db.session import Database
from app.startup import check_database, check_telegram


async def check(local_only: bool) -> None:
    settings = get_settings()
    db = Database(settings.database_url)
    bot = Bot(settings.telegram_bot_token.get_secret_value())
    ai = DeepSeekProvider(settings)
    try:
        await check_database(db)
        if not local_only:
            await check_telegram(bot, settings.telegram_channel_id)
            await ai.healthcheck()
    finally:
        await ai.close()
        await bot.session.close()
        await db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="Check configuration and database only")
    args = parser.parse_args()
    asyncio.run(check(args.local))
    print("OK")


if __name__ == "__main__":
    main()

