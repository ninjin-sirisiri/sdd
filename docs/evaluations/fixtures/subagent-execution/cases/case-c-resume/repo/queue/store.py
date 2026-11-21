"""In-memory queue."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    id: int
    title: str


class Queue:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._next_id = 1

    def add(self, title: str) -> Entry:
        entry = Entry(self._next_id, title)
        self._next_id += 1
        self._entries.append(entry)
        return entry

    def all(self) -> list[Entry]:
        """Return every entry in queue order."""
        return list(self._entries)
