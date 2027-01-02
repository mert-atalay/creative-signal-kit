"""A file that can't be saved is closed again. Windows can't delete one that stays open."""

import os
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

from src.creative_signal.intake import save
from src.creative_signal.operations import output

FAIL = []  # An audit hook stays for good, so it only acts while this has something.


@sys.addaudithook
def _fail(event, args):
    # A file that is open already is named by its number.
    if FAIL and event == "open" and (str(FAIL[0]) in str(args[0]) or args[0] in FAIL[2]):
        FAIL[1] -= 1
        if not FAIL[1]:
            raise OSError(28, "No space left on device")


class Closed(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.addCleanup(FAIL.clear)

    def test_no_file_stays_open_wherever_it_fails(self):
        real, opened = os.open, []

        def remember(*args, **more):
            opened.append(real(*args, **more))
            return opened[-1]

        for write in (lambda p: save(p, "words"), lambda p: output(p, b"words")):
            for at in (1, 2, 3):
                place = self.home / f"{len(opened)}-{at}"
                FAIL[:] = [self.home, at, opened]
                with patch.object(os, "open", remember):
                    try:
                        write(place / "file")
                    except OSError:
                        pass
                FAIL.clear()
                for number in opened:
                    with self.subTest(at=at), self.assertRaises(OSError):
                        os.fstat(number)
                opened.clear()

    def test_what_is_saved_stays_private_and_word_for_word(self):
        path = self.home / "new/file"
        save(path, "one\r\ntwo\n")
        self.assertEqual(path.read_bytes(), b"one\r\ntwo\n")
        with self.assertRaises(FileExistsError):
            save(path, "again")
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    main()
