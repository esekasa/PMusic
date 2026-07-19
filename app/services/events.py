import asyncio
import threading
from collections import defaultdict
from typing import Any
import uuid
from datetime import datetime, timezone

class EventBroker:
    """Fan out events safely, including events emitted by downloader threads."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread_id: int | None = None

    def bind_current_loop(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._thread_id = threading.get_ident()

    def subscribe(self, channel: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        self._subscribers[channel].add(queue)
        return queue

    def unsubscribe(self, channel: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers[channel].discard(queue)
        if not self._subscribers[channel]:
            self._subscribers.pop(channel, None)

    def publish(self, channel: str, event: dict[str, Any]) -> None:
        if self._loop and self._thread_id != threading.get_ident():
            self._loop.call_soon_threadsafe(self._publish_now, channel, event)
            return
        self._publish_now(channel, event)

    def _publish_now(self, channel: str, event: dict[str, Any]) -> None:
        for queue in tuple(self._subscribers.get(channel, ())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            queue.put_nowait(event)


broker = EventBroker()
LOG_CHANNEL = "__activity_logs__"


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log_activity(
    level: str,
    category: str,
    message: str,
    detail: str | None = None,
    batch_id: str | None = None,
    item_id: str | None = None,
) -> dict[str, Any]:
    """Print log to console and publish to log channel for real-time streaming."""
    entry = {
        "id": new_id(),
        "created_at": now(),
        "level": level.lower(),
        "category": category,
        "message": message,
        "detail": detail,
        "batch_id": batch_id,
        "item_id": item_id,
    }
    # Log ke console
    detail_str = f" | {detail}" if detail else ""
    print(f"[{level.upper()}] [{category}] {message}{detail_str}", flush=True)
    # Stream ke real-time log tab
    broker.publish(LOG_CHANNEL, entry)
    return entry
