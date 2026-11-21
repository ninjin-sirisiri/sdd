"""In-memory activity feed."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    id: int
    title: str
    created_at: str


class Feed:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._next_id = 1

    def add(self, title: str, created_at: str) -> Entry:
        entry = Entry(self._next_id, title, created_at)
        self._next_id += 1
        self._entries.append(entry)
        return entry

    def entries(self) -> list[Entry]:
        raise NotImplementedError("listing is not implemented yet")
