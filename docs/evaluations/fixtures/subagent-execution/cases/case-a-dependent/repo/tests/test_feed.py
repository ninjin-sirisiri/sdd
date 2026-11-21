import unittest

from activity.feed import Feed


class FeedAddTests(unittest.TestCase):
    def test_add_assigns_increasing_ids(self) -> None:
        feed = Feed()
        first = feed.add("first", "2026-11-01T09:00:00")
        second = feed.add("second", "2026-11-01T10:00:00")
        self.assertEqual((first.id, second.id), (1, 2))

    def test_add_keeps_title_and_timestamp(self) -> None:
        feed = Feed()
        entry = feed.add("deploy", "2026-11-01T09:00:00")
        self.assertEqual(entry.title, "deploy")
        self.assertEqual(entry.created_at, "2026-11-01T09:00:00")
