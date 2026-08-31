import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.posts.publisher import AlreadyHandledError, Publisher


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def execute(self, _statement):
        return SimpleNamespace(rowcount=0)

    async def commit(self):
        return None

    async def rollback(self):
        return None


class FakeDatabase:
    def session(self):
        return FakeSession()


async def test_duplicate_publish_never_calls_telegram() -> None:
    bot = SimpleNamespace(send_message=AsyncMock(), send_photo=AsyncMock(), send_video=AsyncMock(), send_media_group=AsyncMock())
    publisher = Publisher(FakeDatabase(), bot, -100123)  # type: ignore[arg-type]
    with pytest.raises(AlreadyHandledError):
        await publisher.publish(uuid.uuid4(), 42)
    bot.send_message.assert_not_awaited()
    bot.send_photo.assert_not_awaited()
    bot.send_video.assert_not_awaited()
    bot.send_media_group.assert_not_awaited()

