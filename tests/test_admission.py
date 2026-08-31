import asyncio

import pytest

from app.ai.admission import AIAdmissionGate, AIQueueFullError


async def test_admission_limits_active_and_waiting_jobs() -> None:
    gate = AIAdmissionGate(concurrency=1, max_queue=1, wait_seconds=1)
    waiter_entered = asyncio.Event()

    async def waiter() -> None:
        async with gate.slot():
            waiter_entered.set()

    async with gate.slot():
        task = asyncio.create_task(waiter())
        await asyncio.sleep(0.02)
        with pytest.raises(AIQueueFullError):
            async with gate.slot():
                pass
    await task
    assert waiter_entered.is_set()


async def test_admission_wait_timeout() -> None:
    gate = AIAdmissionGate(concurrency=1, max_queue=1, wait_seconds=0.01)
    async with gate.slot():
        with pytest.raises(AIQueueFullError, match="Timed out"):
            async with gate.slot():
                pass
