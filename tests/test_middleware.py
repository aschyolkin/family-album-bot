from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.bot.middlewares import AllowedUsersMiddleware


async def test_allowed_user_reaches_handler() -> None:
    middleware = AllowedUsersMiddleware(frozenset({42}))
    handler = AsyncMock(return_value="ok")
    event = SimpleNamespace(from_user=SimpleNamespace(id=42))
    assert await middleware(handler, event, {}) == "ok"
    handler.assert_awaited_once()


async def test_unknown_user_does_not_reach_handler() -> None:
    middleware = AllowedUsersMiddleware(frozenset({42}))
    handler = AsyncMock()
    event = SimpleNamespace(from_user=SimpleNamespace(id=7))
    assert await middleware(handler, event, {}) is None
    handler.assert_not_awaited()

