from __future__ import annotations

from typing import Protocol

from app.ai.schemas import GenerationResult
from app.domain import AlbumContext, MediaItem


class AIProvider(Protocol):
    async def generate_post(
        self,
        media: list[MediaItem],
        user_comment: str | None,
        context: AlbumContext,
        previous_caption: str | None = None,
    ) -> GenerationResult: ...

    async def healthcheck(self) -> None: ...

    async def close(self) -> None: ...

