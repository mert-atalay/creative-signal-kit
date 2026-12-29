from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from tools.review_walkthrough import demo


class Walkthrough(TestCase):
    def test_new_destination_only(self):
        with (
            TemporaryDirectory() as d,
            patch(
                "socket.socket.connect", side_effect=AssertionError("Network disabled")
            ),
        ):
            where = Path(d).resolve() / "new"
            report = demo(where)
            self.assertFalse(report["network"])
            html = Path(report["file"]).read_text(encoding="utf8")
            self.assertIn("Still hot at the summit.", html)
            self.assertIn("Keep the map dry.", html)
            self.assertIn("Distinct concept", html)
            self.assertIn("1 comparison ·", html)
            self.assertNotIn("1 comparisons ·", html)
            self.assertNotIn("Kilnleaf", html)
            with self.assertRaises(FileExistsError):
                demo(where)
