"""Queue paging helpers."""

from queue.store import Entry, Queue


def page(queue: Queue, limit: int, offset: int = 0) -> list[Entry]:
    """Return at most ``limit`` entries starting at ``offset``, in queue order."""
    return queue.all()[offset : offset + limit]
