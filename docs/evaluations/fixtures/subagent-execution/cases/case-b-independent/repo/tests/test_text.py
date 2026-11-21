import unittest

from notes.text import normalize_space


class NormalizeSpaceTests(unittest.TestCase):
    def test_collapses_inner_runs(self) -> None:
        self.assertEqual(normalize_space("a  b\tc"), "a b c")

    def test_strips_ends(self) -> None:
        self.assertEqual(normalize_space("  hello \n"), "hello")
