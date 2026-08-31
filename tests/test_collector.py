import asyncio

from app.posts.collector import MediaGroupCollector


async def test_media_group_is_aggregated_once() -> None:
    calls: list[tuple[str, list[int]]] = []

    async def callback(group_id: str, items: list[int]) -> None:
        calls.append((group_id, items))

    collector = MediaGroupCollector[int](0.02, callback)
    await collector.add("group", 1)
    await collector.add("group", 2)
    await collector.add("group", 3)
    await asyncio.sleep(0.05)
    assert calls == [("group", [1, 2, 3])]
    await collector.close()


async def test_media_group_limit() -> None:
    calls: list[list[int]] = []

    async def callback(_group_id: str, items: list[int]) -> None:
        calls.append(items)

    collector = MediaGroupCollector[int](0.01, callback, max_items=2)
    for item in range(4):
        await collector.add("group", item)
    await asyncio.sleep(0.03)
    assert calls == [[0, 1]]

