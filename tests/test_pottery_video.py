"""The stand-in for ffprobe in pottery.py says what ffprobe says."""

from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from pottery import EXAMPLE, FILM, SAVED_AGAIN, film
from src.creative_signal.intake import mp4

VIDEO = EXAMPLE / "my-ads/media/wheel.mp4"


class Video(TestCase):
    def test_the_example_video_is_the_known_one(self):
        self.assertEqual(film(VIDEO), FILM)

    @skipUnless(which("ffprobe"), "Needs ffprobe")
    def test_ffprobe_says_the_same(self):
        self.assertEqual(mp4(VIDEO), FILM)
        with TemporaryDirectory() as folder:
            again = Path(folder) / "again.mp4"
            again.write_bytes(VIDEO.read_bytes() + SAVED_AGAIN)
            self.assertEqual(mp4(again), film(again))
            self.assertNotEqual(film(again)["sha256"], FILM["sha256"])
