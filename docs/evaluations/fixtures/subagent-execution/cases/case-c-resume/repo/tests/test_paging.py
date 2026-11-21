import unittest

from queue.paging import page
from queue.store import Queue


class PageTests(unittest.TestCase):
    def _queue(self) -> Queue:
        queue = Queue()
        for title in ("a", "b", "c"):
            queue.add(title)
        return queue

    def test_page_uses_offset_and_limit(self) -> None:
        queue = self._queue()
        self.assertEqual([entry.title for entry in page(queue, 1, 1)], ["b"])
        self.assertEqual([entry.title for entry in page(queue, 2)], ["a", "b"])

    def test_page_past_the_end_is_empty(self) -> None:
        self.assertEqual(page(self._queue(), 5, 10), [])
