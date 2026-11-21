import unittest

from notes.report import heading


class HeadingTests(unittest.TestCase):
    def test_underlines_with_matching_length(self) -> None:
        self.assertEqual(heading("Daily"), "Daily\n=====")

    def test_ignores_surrounding_space(self) -> None:
        self.assertEqual(heading("  Daily  "), "Daily\n=====")
