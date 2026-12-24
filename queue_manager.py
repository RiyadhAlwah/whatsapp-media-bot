from __future__ import annotations
import asyncio
import logging
from collections.abc import Awaitable, Callable

log = logging.getLogger("queue")

class QueueManager:
    def __init__(self, workers: int, max_size: int):
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=max_size)
        self.workers_count = max(1, workers)
        self.tasks: list[asyncio.Task] = []
        self.active_users: set[str] = set()

    async def start(self) -> None:
        self.tasks = [asyncio.create_task(self._worker(i)) for i in range(self.workers_count)]

    async def stop(self) -> None:
        for t in self.tasks:
            t.cancel()

    def submit(self, user: str, job: Callable[[], Awaitable[None]]) -> bool:
        if user in self.active_users or self.queue.full():
            return False
        self.active_users.add(user)

        async def wrapped():
            try:
                await job()
            finally:
                self.active_users.discard(user)
        self.queue.put_nowait(wrapped)
        return True

    async def _worker(self, idx: int) -> None:
        while True:
            job = await self.queue.get()
            try:
                await job()
            except Exception:
                log.exception("فشل مهمة في الطابور")
            finally:
                self.queue.task_done()

    @property
    def pending(self) -> int:
        return self.queue.qsize()
