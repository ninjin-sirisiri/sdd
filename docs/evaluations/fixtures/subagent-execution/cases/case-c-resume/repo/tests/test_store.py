import unittest

from queue.store import Queue


class QueueAddTests(unittest.TestCase):
    def test_add_assigns_increasing_ids(self) -> None:
        queue = Queue()
        self.assertEqual(queue.add("a").id, 1)
        self.assertEqual(queue.add("b").id, 2)

    def test_all_keeps_queue_order(self) -> None:
        queue = Queue()
        for title in ("a", "b", "c"):
            queue.add(title)
        self.assertEqual([entry.title for entry in queue.all()], ["a", "b", "c"])
