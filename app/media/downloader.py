from __future__ import annotations

from pathlib import Path

from aiogram import Bot


class MediaTooLargeError(ValueError):
    pass


async def download_telegram_file(bot: Bot, file_id: str, destination: Path, max_bytes: int) -> Path:
    telegram_file = await bot.get_file(file_id)
    if telegram_file.file_size and telegram_file.file_size > max_bytes:
        raise MediaTooLargeError(f"Media exceeds {max_bytes} bytes")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        await bot.download_file(telegram_file.file_path, destination=output)
    if destination.stat().st_size > max_bytes:
        destination.unlink(missing_ok=True)
        raise MediaTooLargeError(f"Media exceeds {max_bytes} bytes")
    return destination

