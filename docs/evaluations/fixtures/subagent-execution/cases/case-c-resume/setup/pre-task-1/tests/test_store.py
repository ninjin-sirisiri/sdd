import unittest

from queue.store import Queue


class QueueAddTests(unittest.TestCase):
    def test_add_assigns_increasing_ids(self) -> None:
        queue = Queue()
        self.assertEqual(queue.add("a").id, 1)
        self.assertEqual(queue.add("b").id, 2)
