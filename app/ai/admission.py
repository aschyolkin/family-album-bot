from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager


class AIQueueFullError(RuntimeError):
    pass


class AIAdmissionGate:
    def __init__(
        self,
        concurrency: int,
        max_queue: int,
        wait_seconds: float,
    ) -> None:
        self._semaphore = asyncio.Semaphore(max(1, concurrency))
        self._max_queue = max(0, max_queue)
        self._wait_seconds = wait_seconds
        self._waiting = 0
        self._counter_lock = asyncio.Lock()

    @asynccontextmanager
    async def slot(self):
        acquired = False
        async with self._counter_lock:
            if self._semaphore.locked() and self._waiting >= self._max_queue:
                raise AIQueueFullError("AI queue is full")
            self._waiting += 1
        try:
            try:
                async with asyncio.timeout(self._wait_seconds):
                    await self._semaphore.acquire()
                    acquired = True
            except TimeoutError as exc:
                raise AIQueueFullError("Timed out waiting for an AI slot") from exc
            finally:
                async with self._counter_lock:
                    self._waiting = max(0, self._waiting - 1)
            yield
        finally:
            if acquired:
                self._semaphore.release()
