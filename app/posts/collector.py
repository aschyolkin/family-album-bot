from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field


@dataclass
class _Group[T]:
    items: list[T] = field(default_factory=list)
    task: asyncio.Task[None] | None = None


class MediaGroupCollector[T]:
    def __init__(self, delay: float, callback: Callable[[str, list[T]], Awaitable[None]], max_items: int = 10) -> None:
        self.delay = delay
        self.callback = callback
        self.max_items = max_items
        self._groups: dict[str, _Group[T]] = {}
        self._lock = asyncio.Lock()

    async def add(self, group_id: str, item: T) -> None:
        async with self._lock:
            group = self._groups.setdefault(group_id, _Group())
            if len(group.items) >= self.max_items:
                return
            group.items.append(item)
            if group.task:
                group.task.cancel()
            group.task = asyncio.create_task(self._flush_later(group_id))

    async def _flush_later(self, group_id: str) -> None:
        try:
            await asyncio.sleep(self.delay)
            async with self._lock:
                group = self._groups.pop(group_id, None)
            if group:
                await self.callback(group_id, group.items)
        except asyncio.CancelledError:
            return

    async def close(self) -> None:
        async with self._lock:
            tasks = [group.task for group in self._groups.values() if group.task]
            self._groups.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
