import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from action_trim.cli import main


class OutputErrorTests(unittest.TestCase):
    def test_unwritable_report_destinations(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            blocker = root / "file"
            blocker.write_text("keep", encoding="utf-8")
            for destination in (root, blocker / "report.json"):
                with self.subTest(destination=destination):
                    with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
                        status = main([directory, "--format", "json", "--output", str(destination)])
                    self.assertEqual(status, 2)
                    self.assertIn(str(destination), err.getvalue())
                    self.assertEqual(out.getvalue(), "")
            self.assertEqual(blocker.read_text(encoding="utf-8"), "keep")
