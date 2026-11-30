import asyncio
import logging
from collections.abc import Callable

from invoice_agent.mail.ingest import MailIngest
from invoice_agent.mail.watcher import MailWatcher
from invoice_agent.maintenance.periodic import Periodic

log = logging.getLogger(__name__)

type WatcherFactory = Callable[[Callable[[], None]], MailWatcher]


class MailRuntime:
    def __init__(self, ingest: MailIngest, *, poll_seconds: float, watcher: WatcherFactory | None = None) -> None:
        self.ingest = ingest
        self._poller = Periodic(ingest.run, interval=poll_seconds, name="mail")
        self._make_watcher = watcher
        self._watcher: MailWatcher | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task[int]] = set()

    def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._poller.start()
        if self._make_watcher is not None:
            self._watcher = self._make_watcher(self._wake)
            self._watcher.start()

    async def stop(self) -> None:
        if self._watcher is not None:
            await asyncio.to_thread(self._watcher.stop)
        await self._poller.stop()
        for task in list(self._tasks):
            await asyncio.gather(task, return_exceptions=True)
        await self.ingest.close()

    def _wake(self) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._read_new_mail)

    def _read_new_mail(self) -> None:
        task = asyncio.create_task(self.ingest.run(), name="mail-arrived")
        self._tasks.add(task)
        task.add_done_callback(self._finished)

    def _finished(self, task: asyncio.Task[int]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            log.error("reading new mail failed", exc_info=task.exception())
