from unittest import TestCase
import tempfile
from pathlib import Path
from src.creative_signal import operations, studio_view


class Snapshot(TestCase):
    def test_empty_inbox(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = operations.Ledger(Path(d), {"cap": 0})
            page = studio_view.render(ledger, None).decode()
            self.assertIn("No comparisons yet", page)
            self.assertNotIn("https://", page)
            self.assertIn("Content-Security-Policy", page)

    def test_markup_is_escaped(self):
        self.assertNotIn("<script", studio_view.fmt("<script>"))
